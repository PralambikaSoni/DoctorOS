# 11 — Implementation Guide (Build Order for Version 1)

This is written as a chronological, dependency-ordered guide — build top to bottom. Each stage assumes the previous stage is working and tested before moving on.

## Stage 0 — Project Skeleton

1. Create the folder structure exactly as in `02-architecture-tech-stack.md` §2.4.
2. Set up `requirements.txt`: `fastapi`, `uvicorn`, `sqlalchemy`, `alembic`, `pydantic`, `passlib[bcrypt]`, `python-jose` (or `pyjwt`), `python-multipart`, `reportlab`, `jinja2`, `pytest`, `httpx`.
3. `app/core/config.py` — environment-based settings (DB URL, JWT secret, upload dir, token expiry).
4. `app/core/database.py` — engine, `SessionLocal`, `Base`, `get_db()` dependency.
5. `app/main.py` — bare FastAPI instance, health-check route (`GET /health`), CORS middleware if frontend/backend are ever split (not needed for Jinja2-only, but harmless to add early).
6. Verify: app boots, `/health` returns 200, empty SQLite file is created.

**Why first:** nothing else can be tested without a working app + DB connection.

## Stage 1 — Auth & Users (foundation for every other module's role checks)

1. `app/core/security.py` — password hashing functions, JWT encode/decode, `get_current_user()` dependency, `require_role(*roles)` dependency factory.
2. `modules/auth/models.py` — `User` table (per `03-database-schema.md` §3.2.1).
3. `modules/auth/schemas.py`, `services.py`, `router.py` — login, refresh, logout.
4. `modules/users/` — Admin CRUD for staff accounts.
5. `scripts/seed_data.py` — creates one Admin user and one Doctor user for local dev/testing.
6. Write integration tests: login success/failure, role-protected route returns 403 for wrong role.

**Why second:** every subsequent module's endpoints are protected by role dependencies built here — building modules before auth means retrofitting security later, which is exactly the anti-pattern this guide avoids.

## Stage 2 — Clinic Profile, Doctor Profile, Website (low-dependency, unblocks branding used everywhere else)

1. `modules/clinic/` — models, schemas, services, router (clinic profile + doctor profile).
2. `modules/website/` — models, schemas, services, router.
3. `services/file_service.py` — upload/serve logic, used here for logo/signature.
4. Seed clinic profile data via `seed_data.py`.

**Why third:** PDF generation (Stage 6+) needs clinic/doctor branding data to exist; building it now avoids blocking later.

## Stage 3 — Patients & Family Members

1. `modules/patients/models.py` — `Patient`, `FamilyMember`.
2. `services.py` — dedup-check logic (R-PAT-01), CRUD, medical history, documents.
3. `router.py` — all patient endpoints from `04-api-design.md` §4.6.
4. `services/audit_service.py` — build this now (first real usage), since patient create/update is the first auditable action.
5. Tests: dedup warning triggers correctly, soft-delete works, family member CRUD scoped correctly.

## Stage 4 — Appointments & Queue

1. `modules/appointments/models.py` — `Appointment`, `QueueToken`.
2. `services.py` — overlap prevention (R-APPT-01), available-slots calculation (reads `clinic.opening_time`/`closing_time`), check-in/token generation (R-QUEUE-01).
3. `router.py` — all endpoints from `04-api-design.md` §4.7.
4. Tests: overlap rejection, token numbering resets daily, walk-in flow end-to-end.

**Why fourth:** depends on Patients (Stage 3) and Clinic (Stage 2) for slot-hour data.

## Stage 5 — Consultations, Diagnosis, Medical History, Visit Timeline

1. `modules/consultations/models.py` — `Consultation`, `Diagnosis`, `LabTestRecommendation`, `RadiologyRecommendation`, `MedicalHistory`, `VisitTimelineEvent`.
2. `services.py` — start/update/complete consultation, R-CONS-01 (restricted receptionist schema), R-CONS-02 (diagnosis required to complete), visit timeline event creation.
3. `router.py`.
4. Tests: receptionist response strips clinical fields, complete blocked without diagnosis.

**Why fifth:** depends on Appointments (Stage 4).

## Stage 6 — Prescriptions & Medicine

1. `modules/prescriptions/models.py` — `Medicine`, `Prescription`, `PrescriptionItem`.
2. `services/pdf_service.py` — build the ReportLab prescription template now (first PDF use case).
3. `services.py` — item CRUD while unlocked, R-RX-01 lock-on-generate.
4. `router.py`.
5. Tests: locked prescription rejects edits, PDF generates and downloads correctly.

**Why sixth:** depends on Consultations (Stage 5) and PDF/branding groundwork (Stage 2).

## Stage 7 — Billing (Invoices, Payments, Receipts)

1. `modules/billing/models.py` — `Invoice`, `InvoiceItem`, `Payment`, `Receipt`.
2. `services.py` — invoice creation (optionally pre-filled from consultation), R-BILL-01 (lock on issue), R-BILL-02 (auto status transition), payment recording, receipt generation.
3. Extend `pdf_service.py` with invoice/receipt templates.
4. `router.py`.
5. Tests: status transitions correctly across partial/full payment, cancel requires reason (R-BILL-03).

## Stage 8 — Reports & Dashboard

1. `modules/reports/services.py` — aggregation queries across Patients/Appointments/Billing.
2. `router.py`.
3. Dashboard route in `main.py` or a thin `modules/dashboard` — composes calls to existing services per role (no new tables).

**Why eighth:** needs real data flowing through Stages 3–7 to be meaningfully testable.

## Stage 9 — Patient Portal

1. `modules/portal/services.py` — thin, read-mostly composition layer over Patients/Appointments/Prescriptions/Billing, always scoped via `current_user` → `patient_id` (R-SEC-01).
2. `router.py`.
3. Extend `modules/auth` with `register-patient` (R-PAT-02 linking logic) if not already done in Stage 1 as a stub.
4. Tests: patient A cannot access patient B's data under any endpoint (this is the single most important test suite in the whole project).

**Why ninth:** depends on everything else existing first, since the portal is a read/compose layer, not a new data domain.

## Stage 10 — Settings, Audit Logs, Backup

1. `modules/settings` (small — a handful of clinic-wide config values).
2. `modules/audit_logs` router exposing read access to the `audit_log` table already being written since Stage 3.
3. `scripts/backup_db.py`.

## Stage 11 — Frontend templates (interleaved in practice, listed last only for documentation clarity)

In real development, Jinja2 templates for each module's pages (per `06-pages-ui-ux.md`) should be built **immediately after that module's API is working**, not all at the end — e.g., build Patient List/Profile templates right after Stage 3, not after Stage 10. This guide lists backend stages in a clean dependency order; pair each backend stage with its corresponding frontend pages before moving to the next stage, so the app is demoable at every stage boundary.

## Database creation order (matches module build order)

`users` → `doctor_profile`, `clinic` → `website_page` → `patient`, `family_member` → `appointment`, `queue_token` → `consultation`, `diagnosis`, `lab_test_recommendation`, `radiology_recommendation`, `medical_history`, `visit_timeline_event` → `medicine`, `prescription`, `prescription_item` → `invoice`, `invoice_item`, `payment`, `receipt` → `document` → `audit_log`.

Use Alembic migrations from Stage 0 onward (`alembic init`, then one migration per stage) rather than `Base.metadata.create_all()` in production code, so schema evolution (including the eventual `clinic_id` additions in V3) is tracked and reversible.

## Testing strategy

- **Unit tests** (`tests/unit/`): one file per module's `services.py`, testing business rules in isolation with a test DB session (SQLite in-memory or a temp file), no HTTP layer involved.
- **Integration tests** (`tests/integration/`): FastAPI `TestClient`/`httpx.AsyncClient` hitting real routes, covering the full auth → action → response cycle per role, especially every R-SEC-* and R-*-01-style rule.
- Run the full suite before moving to the next stage — a stage is not "done" until its tests pass, not just until the happy path works manually.

## Deployment strategy (V1)

- Single server (on-premise clinic PC or a small cloud VM), Uvicorn behind Gunicorn (or Uvicorn workers directly for very low traffic), reverse-proxied by Nginx for TLS termination.
- SQLite file and `uploads/` directory on local disk, backed up via `scripts/backup_db.py` on a manual or cron schedule.
- `.env` file (never committed) holds `JWT_SECRET`, `DATABASE_URL`, `UPLOAD_DIR`.

## Migration strategy (toward V2/V3)

- Keep every schema change as an Alembic migration from day one — this is what makes the SQLite→PostgreSQL and single-tenant→multi-tenant migrations (`10-roadmap-v2-v3.md`) additive operations instead of rewrites.
- Any new V2/V3 field must be nullable or defaulted so it never breaks existing V1 rows.

## Summary — build order at a glance

```
Stage 0  Project skeleton
Stage 1  Auth & Users               ← unlocks role-protected everything else
Stage 2  Clinic/Doctor Profile, Website
Stage 3  Patients & Family Members
Stage 4  Appointments & Queue        (needs Stage 2, 3)
Stage 5  Consultations               (needs Stage 4)
Stage 6  Prescriptions & Medicine    (needs Stage 5)
Stage 7  Billing                     (needs Stage 5, uses PDF from Stage 6)
Stage 8  Reports & Dashboard         (needs Stage 3–7 data)
Stage 9  Patient Portal              (needs everything)
Stage 10 Settings / Audit / Backup   (audit hooks added incrementally since Stage 3)
Stage 11 Frontend — build alongside each backend stage, not at the end
```
