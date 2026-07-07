# 09 — Business Rules & Security Architecture (Version 1)

## 9.1 Business rules (numbered for reference from other docs)

### Patients
- **R-PAT-01 — Dedup on phone.** Creating a patient with a phone number that already exists triggers a warning with a link to the existing record; creation is still allowed (not hard-blocked) but is flagged in the audit log as `patient.create_despite_duplicate_warning`.
- **R-PAT-02 — Self-registration linking.** If a patient self-registers via the portal with a phone/email matching an existing staff-created record, the new login is linked to that existing `patient` row rather than creating a second one, after a confirmation step.
- **R-PAT-03 — No hard delete.** Patients are never hard-deleted; `is_active=false` only, to preserve billing/clinical history integrity.

### Family Members
- **R-FAM-01 — No independent login.** Family members never get their own `users` account in V1; all access is via the primary patient's portal login.

### Appointments & Queue
- **R-APPT-01 — No overlapping bookings.** Two appointments cannot share the same time block for the (implicit single) doctor; enforced server-side at creation and reschedule time, re-checked at submit time even if the client showed the slot as free (race condition safety, see workflow §7.2).
- **R-APPT-02 — Booking window.** Patients can only book into future slots within clinic operating hours (`clinic.opening_time`–`clinic.closing_time`); staff can override for special cases (e.g., emergency slot) — this override capability is staff-only.
- **R-QUEUE-01 — Daily token reset.** `token_number` restarts at 1 each `queue_date`; uniqueness enforced on `(queue_date, token_number)`.

### Consultation & Clinical Data
- **R-CONS-01 — Receptionist clinical visibility restriction.** Receptionist-facing API responses for `consultation` strip all clinical fields (`chief_complaint`, `vitals_*`, `clinical_notes`) and all `diagnosis` rows; they only ever see `status` and timestamps. This is enforced by using a distinct, narrower Pydantic response schema for that role — never by hiding fields in the UI alone.
- **R-CONS-02 — Cannot complete without diagnosis.** A consultation cannot transition to `completed` unless at least one `diagnosis` row exists.

### Prescriptions
- **R-RX-01 — Lock on PDF generation.** Once `generate-pdf` is called, `prescription.is_locked=true` and no further edits to the prescription or its items are permitted through any endpoint. Corrections require a new consultation + new prescription, preserving a clean, tamper-evident history.

### Billing
- **R-BILL-01 — Line items locked after issuing.** `invoice_item` rows are only mutable while `invoice.status=draft`.
- **R-BILL-02 — Status auto-transition.** Invoice status is recalculated on every payment insert: `partially_paid` if `sum(payments.amount) < total`, `paid` if `>= total`. This is service-layer logic, never left to the client to set.
- **R-BILL-03 — Cancellation requires a reason.** Cancelling an issued invoice requires a non-empty reason string, stored in the audit log detail payload.

### General / Cross-cutting
- **R-SEC-01 — Patient data isolation.** Any endpoint reachable by the `patient` role derives the acting patient's scope from the authenticated JWT's `user_id` → linked `patient_id`; it is never accepted as a request parameter for that role. This is the single most important rule in the system and must be enforced at the service layer, not just the router layer, so it can't be bypassed by any future internal caller.
- **R-SEC-02 — Admin cannot author clinical records.** Even though Admin can view consultations/prescriptions for support purposes, no create/update endpoint for `consultation`, `diagnosis`, or `prescription` accepts the Admin role — only Doctor.
- **R-SEC-03 — No hard-delete of `users`.** Deactivation only, to preserve audit log referential integrity.
- **R-AUDIT-01 — Every mutating clinical/financial action is logged.** At minimum: patient create/update, appointment create/cancel/reschedule, consultation complete, diagnosis add, prescription lock, invoice issue/cancel, payment record, user create/deactivate, settings change.

## 9.2 Security architecture

### 9.2.1 Authentication
- Passwords hashed with **bcrypt** via `passlib`, never stored or logged in plaintext.
- **JWT** access tokens (short-lived, ~15–30 minutes) signed with a server-side secret (`core.config.JWT_SECRET`, loaded from environment variable, never committed to source).
- Refresh tokens (longer-lived, ~7 days) stored as **httpOnly, Secure, SameSite=Strict cookies** — never accessible to JavaScript, mitigating token theft via XSS.
- Access tokens carry `{user_id, role, exp}` in the payload; nothing sensitive (no password hash, no PII beyond what's needed for role checks).

### 9.2.2 Authorization
- Every protected route declares a required role (or set of roles) via a FastAPI dependency, e.g. `Depends(require_role("doctor", "receptionist"))`.
- Ownership checks (e.g., "is this the patient's own record?") are a **second layer** on top of role checks, implemented in the service layer per R-SEC-01.
- Role checks fail closed: an unrecognized or missing role always results in `403`, never a default-allow.

### 9.2.3 Session management
- Stateless on the backend — no server-side session table — which keeps the architecture ready for horizontal scaling / multi-instance deployment in V2/V3.
- Logout clears both the client-held access token and the refresh cookie; there is no server-side token blacklist in V1 (acceptable given the short access-token lifetime — flagged as a V2 hardening item: token revocation list for immediate logout-everywhere).

### 9.2.4 Input validation
- All request bodies validated through Pydantic schemas — type, length, and format constraints (e.g., phone number pattern, email format) are declared at the schema level, not re-implemented per-route.
- File uploads validated for MIME type and size limit (e.g., max 10MB, allowed types: pdf/jpg/png) before being written to disk.

### 9.2.5 SQL injection prevention
- SQLAlchemy ORM with parameterized queries throughout; **no raw string-interpolated SQL** anywhere in the codebase. Any genuinely necessary raw SQL (rare, e.g. a complex report aggregation) must use SQLAlchemy's `text()` with bound parameters, never f-string interpolation.

### 9.2.6 XSS prevention
- Jinja2 auto-escaping is left **on** everywhere by default; the only place raw HTML is rendered is the Clinic Website content (`website_page.content_html`), which must be sanitized server-side (allow-list of safe tags/attributes) before storage, not just on render.

### 9.2.7 CSRF considerations
- Because auth uses a Bearer token in an `Authorization` header (not an ambient cookie) for actual API calls, classic CSRF is largely mitigated for the JSON API. The refresh-token cookie is `SameSite=Strict`, which further blocks cross-site refresh abuse. Any future form that relies on cookie-based auth alone would need an explicit CSRF token — flagged as a design constraint to keep in mind if that pattern is ever introduced.

### 9.2.8 Audit logs
- Append-only `audit_log` table (see `03-database-schema.md`); no update/delete endpoint exists for it, by design.
- Captures `user_id`, `action`, `entity_type`, `entity_id`, a JSON detail payload, `ip_address`, and timestamp.

### 9.2.9 Backups
- V1: manual `scripts/backup_db.py` producing a timestamped copy of the SQLite file, run by the Admin before major changes or on a manual schedule (e.g., end of day).
- V2/V3: automated, scheduled, off-site backups — see `10-roadmap-v2-v3.md`.

## 9.3 Data validation summary (representative, not exhaustive — full field-level rules live alongside each schema in `04-api-design.md`)

| Field | Rule |
|---|---|
| `patient.phone` | Required, digits only, 10–15 chars |
| `patient.email` | Optional, valid email format if present |
| `user.email` | Required, unique, valid email format |
| `appointment.appointment_date` | Must not be in the past (staff override allowed for backdating walk-in records same-day) |
| `invoice_item.unit_price` | >= 0 |
| `payment.amount` | > 0, and cannot cause `sum(payments) > invoice.total` without an explicit "overpayment acknowledged" flag (edge case, logged) |
| `prescription_item.duration_days` | > 0 if provided |
