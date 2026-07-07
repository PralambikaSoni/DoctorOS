# 02 — Architecture & Technology Stack

## 2.1 Technology stack (final for V1)

| Layer | Choice | Why |
|---|---|---|
| Backend language/framework | **Python 3.11+, FastAPI** | Async-capable, automatic OpenAPI docs, first-class Pydantic integration, fast to build a modular monolith with |
| Data validation | **Pydantic v2** | Request/response schema validation, decouples DB models from API contracts |
| ORM | **SQLAlchemy 2.0 (declarative)** | Mature, works with SQLite now and Postgres later with near-zero code change |
| Database (dev) | **SQLite** | Zero-ops for a single-clinic install; file-based; trivially backed up |
| Database (future) | **PostgreSQL** | Planned migration path for V2/V3 scale — see `10-roadmap-v2-v3.md` |
| Frontend rendering | **Jinja2 templates + server-rendered HTML** | No SPA complexity needed for V1; matches "modular monolith," fast to ship |
| Frontend interactivity | **Vanilla JavaScript + CSS** (no framework) | Small surface area; forms, modals, table filters via plain JS/fetch calls to the REST API |
| Auth | **JWT (access + refresh), passlib/bcrypt hashing** | Stateless, SaaS-migration-friendly |
| Payments | **Stripe** — V1 ships the data model and a manual "record payment" flow; live Stripe checkout integration is V2 (see roadmap) | Avoids blocking V1 ship date on payment-gateway compliance/testing |
| PDF generation | **ReportLab** | Prescriptions, invoices, receipts as downloadable PDFs |
| API style | **REST**, versioned under `/api/v1/` | Predictable, documented automatically by FastAPI's OpenAPI schema |

## 2.2 Why Modular Monolithic Architecture (not microservices)

A single-clinic product with one deployment target does not need network-boundary service separation — that would only add operational overhead (multiple deployables, inter-service auth, distributed tracing) with zero benefit at this scale.

Instead, DoctorOS is one deployable FastAPI application, internally split into **modules** that behave like bounded contexts:

- Each module owns its own SQLAlchemy models, Pydantic schemas, service (business logic) layer, and API router.
- Modules communicate through **service-layer function calls**, never by reaching into another module's database tables directly. This is the rule that makes a future split into real services (or into SaaS tenant-scoped services) mechanical rather than a rewrite.
- Cross-cutting concerns (auth, audit logging, file storage, PDF generation) live in a shared `core/` and `services/` layer that every module can depend on, but modules never depend on each other's internals — only on their public service functions.

**Rule of thumb enforced across the whole codebase:** `modules/billing` may call `modules/patients.services.get_patient(id)`, but must never import `modules/patients.models.Patient` and query it directly. This one rule is what keeps the monolith "modular."

## 2.3 High-level component view

```mermaid
flowchart TB
    subgraph Client["Browser"]
        WEB[Jinja2-rendered pages + vanilla JS]
    end

    subgraph API["FastAPI Application (single deployable)"]
        AUTH[Auth Module]
        CORE[Core: config, DB session, security utils]
        MOD_PAT[Patients Module]
        MOD_APPT[Appointments/Queue Module]
        MOD_CONS[Consultation/Diagnosis Module]
        MOD_RX[Prescription/Medicine Module]
        MOD_BILL[Billing Module]
        MOD_WEB[Clinic Website Module]
        MOD_REP[Reports Module]
        SVC_PDF[PDF Service]
        SVC_AUDIT[Audit Log Service]
        SVC_FILES[File Upload Service]
    end

    DB[(SQLite)]

    WEB -->|HTTPS / REST JSON| AUTH
    WEB --> MOD_PAT
    WEB --> MOD_APPT
    WEB --> MOD_CONS
    WEB --> MOD_RX
    WEB --> MOD_BILL
    WEB --> MOD_WEB
    WEB --> MOD_REP

    MOD_APPT --> MOD_PAT
    MOD_CONS --> MOD_PAT
    MOD_CONS --> MOD_APPT
    MOD_RX --> MOD_CONS
    MOD_BILL --> MOD_CONS
    MOD_BILL --> MOD_RX
    MOD_REP --> MOD_PAT
    MOD_REP --> MOD_APPT
    MOD_REP --> MOD_BILL

    MOD_RX --> SVC_PDF
    MOD_BILL --> SVC_PDF
    AUTH --> SVC_AUDIT
    MOD_PAT --> SVC_FILES

    AUTH --> CORE
    MOD_PAT --> CORE
    MOD_APPT --> CORE
    MOD_CONS --> CORE
    MOD_RX --> CORE
    MOD_BILL --> CORE
    MOD_WEB --> CORE
    MOD_REP --> CORE
    CORE --> DB
```

## 2.4 Full folder structure (final for V1)

```
doctoros/
│
├── app/
│   ├── main.py                     # FastAPI app instance, router registration, startup events
│   │
│   ├── core/                       # Cross-cutting, framework-level concerns
│   │   ├── config.py                # Settings (env vars: DB URL, JWT secret, etc.) via Pydantic BaseSettings
│   │   ├── database.py              # SQLAlchemy engine, SessionLocal, Base, get_db() dependency
│   │   ├── security.py              # Password hashing, JWT encode/decode, role dependencies
│   │   └── exceptions.py            # Custom exception classes + FastAPI exception handlers
│   │
│   ├── modules/                     # One folder per bounded-context module
│   │   ├── auth/
│   │   │   ├── models.py             # User table (or reuse core User)
│   │   │   ├── schemas.py            # LoginRequest, TokenResponse, RegisterRequest, etc.
│   │   │   ├── services.py           # authenticate_user, issue_tokens, refresh_token
│   │   │   └── router.py             # POST /login, /refresh, /logout, /register (patient)
│   │   │
│   │   ├── users/                    # Admin-managed user/role accounts (Doctor/Receptionist/Admin)
│   │   │   ├── models.py
│   │   │   ├── schemas.py
│   │   │   ├── services.py
│   │   │   └── router.py
│   │   │
│   │   ├── clinic/                   # Clinic Profile + Doctor Profile
│   │   │   ├── models.py             # Clinic, DoctorProfile
│   │   │   ├── schemas.py
│   │   │   ├── services.py
│   │   │   └── router.py
│   │   │
│   │   ├── website/                  # Clinic Website content (public pages)
│   │   │   ├── models.py             # WebsitePage, WebsiteSection
│   │   │   ├── schemas.py
│   │   │   ├── services.py
│   │   │   └── router.py
│   │   │
│   │   ├── patients/
│   │   │   ├── models.py             # Patient, FamilyMember
│   │   │   ├── schemas.py
│   │   │   ├── services.py
│   │   │   └── router.py
│   │   │
│   │   ├── appointments/             # Appointments + Queue/Token
│   │   │   ├── models.py             # Appointment, QueueToken
│   │   │   ├── schemas.py
│   │   │   ├── services.py
│   │   │   └── router.py
│   │   │
│   │   ├── consultations/            # Consultation, Diagnosis, Medical History, Visit Timeline
│   │   │   ├── models.py
│   │   │   ├── schemas.py
│   │   │   ├── services.py
│   │   │   └── router.py
│   │   │
│   │   ├── prescriptions/            # Prescription, PrescriptionItem, Medicine,
│   │   │   │                         # LabTestRecommendation, RadiologyRecommendation
│   │   │   ├── models.py
│   │   │   ├── schemas.py
│   │   │   ├── services.py
│   │   │   └── router.py
│   │   │
│   │   ├── billing/                  # Invoice, InvoiceItem, Payment, Receipt
│   │   │   ├── models.py
│   │   │   ├── schemas.py
│   │   │   ├── services.py
│   │   │   └── router.py
│   │   │
│   │   ├── reports/                  # Read-only aggregation across modules
│   │   │   ├── schemas.py
│   │   │   ├── services.py
│   │   │   └── router.py
│   │   │
│   │   └── portal/                   # Patient Portal — thin module that composes
│   │       │                         # read-only views from patients/appointments/
│   │       │                         # prescriptions/billing scoped to current patient
│   │       ├── schemas.py
│   │       ├── services.py
│   │       └── router.py
│   │
│   ├── services/                     # Shared, cross-module technical services
│   │   ├── pdf_service.py             # ReportLab wrappers: prescription_pdf(), invoice_pdf(), receipt_pdf()
│   │   ├── audit_service.py           # log_action(user, action, entity, entity_id)
│   │   └── file_service.py            # save_upload(), get_upload_path(), delete_upload()
│   │
│   ├── models/
│   │   └── audit_log.py               # AuditLog model (shared, not owned by one module)
│   │
│   ├── middlewares/
│   │   ├── auth_middleware.py         # Attaches current_user to request state
│   │   └── error_middleware.py        # Global error formatting
│   │
│   ├── templates/                     # Jinja2 templates, mirrors page list in 06-pages-ui-ux.md
│   │   ├── base.html
│   │   ├── auth/
│   │   ├── dashboard/
│   │   ├── patients/
│   │   ├── appointments/
│   │   ├── consultations/
│   │   ├── prescriptions/
│   │   ├── billing/
│   │   ├── reports/
│   │   ├── settings/
│   │   ├── website/                   # public clinic website templates
│   │   └── portal/                    # patient portal templates
│   │
│   ├── static/
│   │   ├── css/
│   │   ├── js/
│   │   └── images/
│   │
│   └── uploads/                       # Runtime file storage (gitignored), served via file_service
│
├── db/
│   ├── doctoros.db                    # SQLite file (dev)
│   └── migrations/                    # Alembic migration scripts
│
├── tests/
│   ├── unit/                          # Per-module service-layer tests
│   ├── integration/                   # API endpoint tests (httpx/TestClient)
│   └── conftest.py
│
├── docs/                              # This documentation set
│
├── scripts/
│   ├── seed_data.py                   # Creates demo doctor/clinic/patients for local dev
│   └── backup_db.py                   # V1 manual backup script
│
├── alembic.ini
├── requirements.txt
├── .env.example
└── README.md
```

## 2.5 Design principles that must hold for the whole build

1. **No module imports another module's `models.py` directly.** Cross-module data access goes through `services.py` functions only.
2. **Every mutating action is auditable.** Any service function that creates/updates/deletes a clinically or financially significant record calls `audit_service.log_action(...)`.
3. **Schemas (Pydantic) are never the same class as ORM models.** `models.py` = DB shape. `schemas.py` = API contract shape. This is what allows the API to stay stable even if the DB evolves (e.g., for the Postgres/SaaS migration).
4. **All business rules live in `services.py`, never in `router.py`.** Routers only: validate the request via Pydantic, call a service function, return the response schema. This keeps business logic testable without spinning up HTTP.
5. **Tenant-readiness without building tenancy:** every table that will need to become tenant-scoped in V3 (Patient, Appointment, Invoice, etc.) already has the field ready to add (`clinic_id`) reserved conceptually — in V1 there is a single implicit clinic row, and `clinic_id` can be added as a nullable/defaulted column now or trivially in V2 without a breaking migration. See `10-roadmap-v2-v3.md` §3.
