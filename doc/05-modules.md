# 05 — Module Breakdown (Version 1)

Each module below maps 1:1 to a folder in `app/modules/` (see `02-architecture-tech-stack.md`). For every module: Purpose, Responsibilities, Features, Business Logic highlights, Dependencies, Future Scope.

---

## 5.1 Authentication (`auth`)

**Purpose:** Verify identity and issue tokens for all four roles.

**Responsibilities:** Login, token refresh, logout, patient self-registration.

**Features:** Email+password login; JWT issuance; bcrypt password hashing; patient signup form.

**Business logic:** On patient self-registration, check phone/email against existing `patient` rows created by staff — if a match exists, link the new `users` row to that existing `patient.id` rather than creating a duplicate patient (R-PAT-02).

**Dependencies:** `core.security`, `modules.patients` (for the registration linking logic), `services.audit_service`.

**Future scope:** OTP/email verification (V2), "forgot password" email flow (V2), SSO for multi-clinic staff (V3).

---

## 5.2 Users / Role Management (`users`)

**Purpose:** Admin-controlled creation and lifecycle of staff accounts.

**Responsibilities:** CRUD for Doctor/Receptionist/Admin accounts; deactivation instead of deletion.

**Features:** User list with role filter; create-user form; reset-password action.

**Business logic:** A user can never be hard-deleted — only `is_active=false` — to preserve referential integrity for audit logs and historical records (R-SEC-03).

**Dependencies:** `core.security`, `services.audit_service`.

**Future scope:** Per-clinic role assignment when multi-tenant (V3); granular permission overrides beyond the four fixed roles.

---

## 5.3 Dashboard (rendered from multiple modules, no own DB table)

**Purpose:** Role-specific home screen summarizing what matters right now.

**Responsibilities:** Aggregate read-only queries from `appointments`, `billing`, `patients`.

**Features:**
- Doctor view: today's queue count, next patient, pending prescriptions to finalize, today's revenue snapshot.
- Receptionist view: today's appointment list, checked-in count, pending payments.
- Patient view: next appointment, latest prescription, outstanding invoice.
- Admin view: active user count, recent audit log entries, system health (DB size).

**Business logic:** Purely aggregation — no writes happen from the dashboard.

**Dependencies:** `appointments`, `billing`, `patients`, `reports` services.

**Future scope:** Configurable widgets, analytics charts (V2).

---

## 5.4 Doctor Profile & Clinic Profile (`clinic`)

**Purpose:** Store the identity information that appears on prescriptions, invoices, and the public website.

**Responsibilities:** Doctor bio/qualifications/signature; clinic name/address/hours/fee defaults.

**Features:** Profile edit forms; signature image upload used by `services.pdf_service` when rendering prescriptions.

**Business logic:** Clinic table is enforced single-row at the service layer in V1 (`get_or_create_clinic()` always returns row id=1).

**Dependencies:** `services.file_service` (signature/logo upload).

**Future scope:** Multiple doctors per clinic (V3 prerequisite work), multiple clinic locations.

---

## 5.5 Clinic Website (`website`)

**Purpose:** Public-facing marketing pages that also serve as the patient's entry point to book an appointment.

**Responsibilities:** CMS-lite content editing; public rendering.

**Features:** Editable pages (Home, About, Services, Contact); doctor bio pulled from `clinic.doctor_profile`; "Book Appointment" CTA linking into the patient auth/booking flow.

**Business logic:** Unpublished pages (`is_published=false`) never render publicly but remain visible in the admin editor.

**Dependencies:** `clinic` module (for doctor/clinic display data), `appointments` (booking CTA).

**Future scope:** Custom domain per clinic, themeable templates, SEO fields (V2/V3).

---

## 5.6 Patient Management (`patients`)

**Purpose:** Single source of truth for who the clinic treats.

**Responsibilities:** Patient CRUD, dedup logic, medical history, documents, visit timeline aggregation.

**Features:** Search/list with phone/name filter; patient profile page with tabs (Overview, Medical History, Visit Timeline, Documents, Billing); document upload.

**Business logic:**
- R-PAT-01: On create, search by exact phone match; warn and link instead of duplicating if found.
- Known allergies field is surfaced prominently (red banner) anywhere a patient's clinical record is opened, including in the Consultation workspace.

**Dependencies:** `services.file_service`, `services.audit_service`.

**Future scope:** Patient merge tool (for accidental duplicates), insurance/ID fields (V2).

---

## 5.7 Family Members (part of `patients` module)

**Purpose:** Let one account holder manage dependents (children, elderly parents) without each needing a separate login.

**Responsibilities:** CRUD scoped under a primary patient.

**Features:** "Add family member" from the patient profile; family members selectable as the *subject* of a new appointment.

**Business logic:** A family member never gets their own `users` login in V1 — all portal access is via the primary patient's account (R-FAM-01).

**Dependencies:** `patients`.

**Future scope:** Independent logins for adult family members (V2/V3).

---

## 5.8 Appointment Management & Queue/Token (`appointments`)

**Purpose:** Prevent scheduling chaos and give the front desk a live view of who's waiting.

**Responsibilities:** Slot booking with overlap prevention; status lifecycle; daily token generation.

**Features:** Calendar/list view for staff; slot picker for patients based on `available-slots`; check-in action generating a token; queue board (today's tokens, sortable, status buttons).

**Business logic:**
- R-APPT-01 (overlap prevention): two appointments cannot occupy the same doctor time slot; `duration_minutes` defines the block.
- R-QUEUE-01: token numbers reset to 1 each calendar day (`queue_date`).
- Walk-ins create an appointment with `source=walk_in` and `appointment_time=now()`, then immediately check in.

**Dependencies:** `patients`, `clinic` (for opening hours).

**Future scope:** Recurring appointments, multi-doctor calendars, SMS/WhatsApp reminders (V2).

---

## 5.9 Consultation, Diagnosis (`consultations`)

**Purpose:** The doctor's actual point-of-care workspace.

**Responsibilities:** Capture vitals, notes, diagnoses; transition the appointment/queue state; feed the prescription and billing modules.

**Features:** "Start Consultation" from queue; vitals form; free-text + structured diagnosis entry; "Complete Consultation" action that unlocks prescription/billing creation.

**Business logic:**
- R-CONS-01: Receptionist can view that a consultation exists and its status, but never its clinical fields (`chief_complaint`, `vitals_*`, `clinical_notes`, diagnoses) — enforced by a separate, restricted response schema for that role.
- Completing a consultation is what generates the `visit_timeline_event` row.

**Dependencies:** `appointments`, `patients` (allergy banner, history sidebar).

**Future scope:** Voice-to-text notes, templated complaint/diagnosis pickers, AI-assisted differential diagnosis (V3).

---

## 5.10 Medical History & Visit Timeline (part of `consultations`/`patients`)

**Purpose:** Give the doctor instant longitudinal context and give the patient a readable history.

**Responsibilities:** Doctor-curated chronic conditions/allergies/surgeries list; auto-generated event feed.

**Features:** Medical history tab (add/edit entries); visit timeline tab (read-only chronological cards: appointment → consultation → prescription → invoice).

**Business logic:** Visit timeline entries are **write-once, system-generated** — never manually created or edited, to preserve them as a reliable audit trail of what actually happened.

**Dependencies:** `patients`, `appointments`, `consultations`, `prescriptions`, `billing` (each writes a timeline event on its key transition).

**Future scope:** Filterable/exportable full history PDF (V2).

---

## 5.11 Prescription & Medicine Management (`prescriptions`)

**Purpose:** Replace paper prescriptions with a structured, printable, historically retrievable record.

**Responsibilities:** Prescription CRUD while unlocked; medicine reference list; PDF generation.

**Features:** Add-medicine autocomplete against `medicine` table (with inline "add new medicine" if not found); dosage/frequency/duration fields per item; advice/notes field; "Generate PDF" action.

**Business logic:**
- R-RX-01: once `generate-pdf` is called, `is_locked=true` — no further edits. To correct a mistake after locking, the doctor must create a fresh prescription referencing the same consultation is not allowed (1:1 constraint) — instead a documented **addendum** flow is used: a new `clinical_notes` entry noting the correction, and, if medically necessary, a wholly new consultation. This is intentional friction to protect prescription integrity as a legal-ish document.

**Dependencies:** `consultations`, `services.pdf_service`.

**Future scope:** Drug interaction warnings, dosage templates, e-signature compliance research, voice-to-prescription (V3).

---

## 5.12 Lab Test & Radiology Recommendations (part of `consultations`/`prescriptions`)

**Purpose:** Let the doctor record what diagnostics they want without needing an actual lab integration in V1.

**Responsibilities:** CRUD of recommendation rows tied to a consultation; status tracking (recommended/completed) updated manually.

**Features:** Add test/study from the consultation screen; shown on the visit timeline and printable alongside the prescription.

**Business logic:** No automated result ingestion in V1 — `status` is toggled manually by staff once a patient reports results back.

**Dependencies:** `consultations`.

**Future scope:** Lab partner API integration, automatic result upload (V3).

---

## 5.13 Billing: Invoices, Payments, Receipts (`billing`)

**Purpose:** Turn a consultation (plus any extra line items) into a payable, trackable invoice.

**Responsibilities:** Invoice CRUD while draft; issuing; payment recording; receipt generation.

**Features:** "Create Invoice" pre-filled from consultation fee + prescription-driven line items (optional); manual line-item add (for procedures, tests); discount/tax fields; "Record Payment" modal; receipt PDF.

**Business logic:**
- R-BILL-01: line items editable only while `status=draft`; issuing locks them.
- R-BILL-02: `invoice.status` auto-transitions: `issued` → `partially_paid` when `sum(payments.amount) < total`, → `paid` when `sum(payments.amount) >= total`.
- Payment method in V1 is **recorded, not processed** — no live Stripe charge; see `10-roadmap-v2-v3.md` for the V2 gateway integration plan.

**Dependencies:** `consultations`, `patients`, `services.pdf_service`.

**Future scope:** Live Stripe checkout, installment plans, insurance claims (V2/V3).

---

## 5.14 Patient Portal (`portal`)

**Purpose:** Self-service layer so patients don't need to call the clinic for routine information.

**Responsibilities:** Compose read-mostly, strictly self-scoped views across `appointments`, `prescriptions`, `billing`.

**Features:** Dashboard, appointment self-booking, prescription/invoice history and downloads, limited profile edit.

**Business logic:** Every portal service function takes `current_user` and derives `patient_id` server-side — the patient can never pass an arbitrary `patient_id` (R-SEC-01).

**Dependencies:** `patients`, `appointments`, `prescriptions`, `billing`.

**Future scope:** In-portal messaging with clinic, document upload by patient, family member independent logins (V2/V3).

---

## 5.15 Reports (`reports`)

**Purpose:** Turn operational data into decisions.

**Responsibilities:** Read-only aggregation endpoints.

**Features (V1 — basic only):** Appointments summary (by status/date range), revenue summary (billed vs collected vs pending), patient visit history (doctor-only clinical report).

**Business logic:** All reports are computed on-demand (no pre-aggregated tables in V1 — dataset size doesn't warrant it yet).

**Dependencies:** `appointments`, `billing`, `patients`, `consultations`.

**Future scope:** Trend charts, exportable analytics dashboards, forecasting (V2/V3 — see `10-roadmap-v2-v3.md`).

---

## 5.16 Settings, Audit Logs, Backup

**Purpose:** System configuration and accountability.

**Responsibilities:**
- **Settings:** clinic-wide toggles (e.g., appointment slot length, whether patient self-registration requires approval).
- **Audit Logs:** immutable append-only log of every significant action (`services.audit_service.log_action`).
- **Backup:** V1 ships a manual `scripts/backup_db.py` that copies the SQLite file with a timestamp — no scheduled/cloud backup yet.

**Dependencies:** all modules write to `audit_service`; `settings` is read by `appointments` (slot length) and `auth` (registration approval toggle).

**Future scope:** Scheduled automated backups to cloud storage, configurable role permissions, exportable audit reports (V2).

---

## 5.17 File Uploads / Documents (`services.file_service`, exposed via `patients` and `clinic`)

**Purpose:** Store and serve non-structured files (signatures, logos, patient documents).

**Responsibilities:** Save to `app/uploads/`, validate file type/size, generate a served URL, permission-check on read.

**Business logic:** Every download goes through `/api/v1/files/{id}` which re-checks the requester's permission against the owning entity before streaming — files are never served as static/public paths.

**Future scope:** Cloud object storage (S3-compatible) migration for V2/V3 multi-instance deployments.

---

## 5.18 PDF Generation (`services.pdf_service`)

**Purpose:** Produce the three printable documents the clinic legally/operationally needs: prescription, invoice, receipt.

**Responsibilities:** ReportLab templates pulling clinic branding (logo, name, address), doctor signature, and the relevant record's data.

**Dependencies:** `clinic` (branding), called from `prescriptions` and `billing`.

**Future scope:** Multi-language PDF templates, custom letterhead themes (V2/V3).
