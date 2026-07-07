# 03 — Database Schema (Version 1)

All tables use an integer surrogate primary key `id` unless noted. Timestamps `created_at` / `updated_at` (UTC datetime) are present on every table and omitted from the field lists below to avoid repetition — assume every table has them.

## 3.1 Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--o| DOCTOR_PROFILE : "has (if role=doctor)"
    USERS ||--o| PATIENT : "linked (if role=patient)"
    CLINIC ||--|| DOCTOR_PROFILE : "belongs to"
    CLINIC ||--o{ WEBSITE_PAGE : "has"

    PATIENT ||--o{ FAMILY_MEMBER : "has"
    PATIENT ||--o{ APPOINTMENT : "books"
    FAMILY_MEMBER ||--o{ APPOINTMENT : "books (on behalf)"
    PATIENT ||--o{ MEDICAL_HISTORY : "has"
    PATIENT ||--o{ VISIT_TIMELINE_EVENT : "has"
    PATIENT ||--o{ DOCUMENT : "uploads"

    APPOINTMENT ||--o| QUEUE_TOKEN : "generates"
    APPOINTMENT ||--o| CONSULTATION : "leads to"

    CONSULTATION ||--o{ DIAGNOSIS : "records"
    CONSULTATION ||--o| PRESCRIPTION : "produces"
    CONSULTATION ||--o{ LAB_TEST_RECOMMENDATION : "recommends"
    CONSULTATION ||--o{ RADIOLOGY_RECOMMENDATION : "recommends"
    CONSULTATION ||--o| VISIT_TIMELINE_EVENT : "logged as"

    PRESCRIPTION ||--o{ PRESCRIPTION_ITEM : "contains"
    PRESCRIPTION_ITEM }o--|| MEDICINE : "references"

    CONSULTATION ||--o| INVOICE : "billed as"
    INVOICE ||--o{ INVOICE_ITEM : "contains"
    INVOICE ||--o{ PAYMENT : "receives"
    PAYMENT ||--o| RECEIPT : "generates"

    USERS ||--o{ AUDIT_LOG : "performs"
    PATIENT ||--o{ AUDIT_LOG : "target of"
```

## 3.2 Table definitions

### 3.2.1 `users`
Central authentication table for all four roles.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | Integer | PK | |
| email | String(255) | UNIQUE, NOT NULL | Login identifier |
| hashed_password | String(255) | NOT NULL | bcrypt hash |
| role | Enum(doctor, receptionist, patient, admin) | NOT NULL | |
| full_name | String(150) | NOT NULL | |
| phone | String(20) | NULLABLE | |
| is_active | Boolean | DEFAULT true | Soft-disable instead of delete |
| last_login_at | DateTime | NULLABLE | |

**Why it exists:** single source of truth for login across all roles, so auth logic doesn't fork by role. **Future scalability:** add `clinic_id` FK when multi-tenant (V3).

### 3.2.2 `doctor_profile`
1:1 extension of a `users` row with `role=doctor`.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | Integer | PK | |
| user_id | Integer | FK → users.id, UNIQUE | |
| qualification | String(255) | NULLABLE | e.g. "MBBS, MD (Medicine)" |
| specialization | String(150) | NULLABLE | |
| registration_number | String(100) | NULLABLE | Medical council reg. no., printed on Rx |
| bio | Text | NULLABLE | Shown on clinic website |
| signature_image_path | String(255) | NULLABLE | Used on prescription PDF |
| years_of_experience | Integer | NULLABLE | |

### 3.2.3 `clinic`
Single-row table in V1 (enforced at the service layer, not the schema, so V3 can simply allow >1 row).

| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | Integer | PK | |
| name | String(200) | NOT NULL | |
| address | Text | NULLABLE | |
| phone | String(20) | NULLABLE | |
| email | String(255) | NULLABLE | |
| logo_path | String(255) | NULLABLE | |
| opening_time | Time | NULLABLE | |
| closing_time | Time | NULLABLE | |
| consultation_fee_default | Numeric(10,2) | NULLABLE | Default fee, overridable per appointment |
| timezone | String(50) | DEFAULT "Asia/Kolkata" | |

### 3.2.4 `website_page`
Editable clinic-website content blocks.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | Integer | PK | |
| slug | String(100) | UNIQUE, NOT NULL | e.g. "home", "about", "services", "contact" |
| title | String(200) | NOT NULL | |
| content_html | Text | NULLABLE | Sanitized rich text |
| is_published | Boolean | DEFAULT true | |
| sort_order | Integer | DEFAULT 0 | |

### 3.2.5 `patient`
The core clinical subject. Every patient has an optional `user_id` (if they've created a portal login) — a patient record can exist purely as clinic-entered data with no login at all.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | Integer | PK | |
| user_id | Integer | FK → users.id, NULLABLE, UNIQUE | Null until/unless patient registers portal access |
| full_name | String(150) | NOT NULL | |
| date_of_birth | Date | NULLABLE | |
| gender | Enum(male, female, other, unspecified) | DEFAULT unspecified | |
| phone | String(20) | NOT NULL | Primary contact + dedup key |
| email | String(255) | NULLABLE | |
| address | Text | NULLABLE | |
| blood_group | String(5) | NULLABLE | |
| emergency_contact_name | String(150) | NULLABLE | |
| emergency_contact_phone | String(20) | NULLABLE | |
| known_allergies | Text | NULLABLE | Flagged prominently in consultation UI |
| is_active | Boolean | DEFAULT true | Soft delete |

**Why `phone` is required and used as a dedup key:** front-desk registration flow checks for an existing patient by phone number before creating a duplicate (see R-PAT-01 in `09-business-rules-security.md`).

### 3.2.6 `family_member`
A dependent linked to a primary `patient` (e.g., a parent registering a child).

| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | Integer | PK | |
| primary_patient_id | Integer | FK → patient.id, NOT NULL | The account holder |
| full_name | String(150) | NOT NULL | |
| date_of_birth | Date | NULLABLE | |
| gender | Enum(male, female, other, unspecified) | DEFAULT unspecified | |
| relationship | String(50) | NOT NULL | e.g. "Son", "Spouse", "Mother" |
| known_allergies | Text | NULLABLE | |

**Note:** A family member can independently be the *subject* of an appointment/consultation — see `appointment.subject_type`.

### 3.2.7 `appointment`

| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | Integer | PK | |
| patient_id | Integer | FK → patient.id, NOT NULL | Account holder who booked |
| subject_type | Enum(self, family_member) | DEFAULT self | Who the appointment is *for* |
| family_member_id | Integer | FK → family_member.id, NULLABLE | Set when subject_type=family_member |
| appointment_date | Date | NOT NULL | |
| appointment_time | Time | NOT NULL | Start of slot |
| duration_minutes | Integer | DEFAULT 15 | |
| status | Enum(scheduled, checked_in, in_consultation, completed, cancelled, no_show) | DEFAULT scheduled | |
| source | Enum(patient_portal, receptionist, walk_in) | NOT NULL | |
| reason_for_visit | String(255) | NULLABLE | |
| created_by_user_id | Integer | FK → users.id, NOT NULL | Staff or patient who created it |

**Indexes:** `(appointment_date, appointment_time)` for overlap checks; `(patient_id)`.

### 3.2.8 `queue_token`
Generated when a patient checks in for a same-day appointment or walks in.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | Integer | PK | |
| appointment_id | Integer | FK → appointment.id, UNIQUE, NOT NULL | |
| token_number | Integer | NOT NULL | Resets daily (see R-QUEUE-01) |
| queue_date | Date | NOT NULL | |
| status | Enum(waiting, called, in_consultation, done, skipped) | DEFAULT waiting | |
| checked_in_at | DateTime | NOT NULL | |

**Index:** `(queue_date, token_number)` UNIQUE.

### 3.2.9 `consultation`

| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | Integer | PK | |
| appointment_id | Integer | FK → appointment.id, UNIQUE, NOT NULL | |
| doctor_user_id | Integer | FK → users.id, NOT NULL | |
| started_at | DateTime | NULLABLE | |
| completed_at | DateTime | NULLABLE | |
| chief_complaint | Text | NULLABLE | |
| vitals_bp | String(20) | NULLABLE | |
| vitals_pulse | String(10) | NULLABLE | |
| vitals_temperature | String(10) | NULLABLE | |
| vitals_weight | String(10) | NULLABLE | |
| vitals_height | String(10) | NULLABLE | |
| clinical_notes | Text | NULLABLE | |
| status | Enum(in_progress, completed) | DEFAULT in_progress | |

### 3.2.10 `diagnosis`

| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | Integer | PK | |
| consultation_id | Integer | FK → consultation.id, NOT NULL | |
| diagnosis_text | String(255) | NOT NULL | |
| icd_code | String(20) | NULLABLE | Optional structured code, future-facing |
| is_primary | Boolean | DEFAULT false | One primary diagnosis per consultation (enforced in service layer) |

### 3.2.11 `medicine`
Reference/master data, grows organically as the doctor prescribes.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | Integer | PK | |
| name | String(150) | NOT NULL, UNIQUE | |
| generic_name | String(150) | NULLABLE | |
| form | Enum(tablet, capsule, syrup, injection, ointment, drops, other) | DEFAULT tablet | |
| strength | String(50) | NULLABLE | e.g. "500mg" |
| is_active | Boolean | DEFAULT true | |

### 3.2.12 `prescription`

| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | Integer | PK | |
| consultation_id | Integer | FK → consultation.id, UNIQUE, NOT NULL | |
| issued_at | DateTime | NOT NULL | |
| advice | Text | NULLABLE | General instructions (diet, rest, follow-up) |
| is_locked | Boolean | DEFAULT false | Locked once PDF has been generated/shared — see R-RX-01 |
| pdf_path | String(255) | NULLABLE | Generated file location |

### 3.2.13 `prescription_item`

| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | Integer | PK | |
| prescription_id | Integer | FK → prescription.id, NOT NULL | |
| medicine_id | Integer | FK → medicine.id, NOT NULL | |
| dosage | String(50) | NOT NULL | e.g. "1-0-1" |
| frequency | String(50) | NULLABLE | e.g. "After food" |
| duration_days | Integer | NULLABLE | |
| special_instructions | String(255) | NULLABLE | |

### 3.2.14 `lab_test_recommendation`

| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | Integer | PK | |
| consultation_id | Integer | FK → consultation.id, NOT NULL | |
| test_name | String(150) | NOT NULL | |
| notes | String(255) | NULLABLE | |
| status | Enum(recommended, completed) | DEFAULT recommended | V1 tracks status only; no lab integration |

### 3.2.15 `radiology_recommendation`

| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | Integer | PK | |
| consultation_id | Integer | FK → consultation.id, NOT NULL | |
| study_name | String(150) | NOT NULL | e.g. "Chest X-ray PA view" |
| notes | String(255) | NULLABLE | |
| status | Enum(recommended, completed) | DEFAULT recommended | |

### 3.2.16 `medical_history`
Longitudinal, doctor-curated facts (distinct from the auto-built visit timeline).

| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | Integer | PK | |
| patient_id | Integer | FK → patient.id, NOT NULL | |
| condition | String(255) | NOT NULL | e.g. "Type 2 Diabetes", "Penicillin allergy" |
| category | Enum(chronic_condition, allergy, surgery, family_history, other) | NOT NULL | |
| notes | Text | NULLABLE | |
| recorded_by_user_id | Integer | FK → users.id, NOT NULL | |
| recorded_at | DateTime | NOT NULL | |

### 3.2.17 `visit_timeline_event`
Auto-generated feed of everything that happened to a patient, for the profile page timeline view.

| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | Integer | PK | |
| patient_id | Integer | FK → patient.id, NOT NULL | |
| event_type | Enum(appointment, consultation, prescription, invoice, document) | NOT NULL | |
| reference_id | Integer | NOT NULL | ID of the referenced row (polymorphic, resolved by event_type) |
| event_date | DateTime | NOT NULL | |
| summary | String(255) | NOT NULL | Human-readable one-liner, generated at write time |

### 3.2.18 `invoice`

| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | Integer | PK | |
| consultation_id | Integer | FK → consultation.id, NULLABLE, UNIQUE | Nullable to allow standalone invoices (e.g. procedure only) |
| patient_id | Integer | FK → patient.id, NOT NULL | |
| invoice_number | String(30) | UNIQUE, NOT NULL | Sequential, human-readable (e.g. `INV-2026-000123`) |
| invoice_date | Date | NOT NULL | |
| subtotal | Numeric(10,2) | NOT NULL | |
| discount | Numeric(10,2) | DEFAULT 0 | |
| tax | Numeric(10,2) | DEFAULT 0 | |
| total | Numeric(10,2) | NOT NULL | |
| status | Enum(draft, issued, partially_paid, paid, cancelled) | DEFAULT draft | |
| pdf_path | String(255) | NULLABLE | |

### 3.2.19 `invoice_item`

| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | Integer | PK | |
| invoice_id | Integer | FK → invoice.id, NOT NULL | |
| description | String(255) | NOT NULL | e.g. "Consultation Fee", "Lab Test — CBC" |
| quantity | Integer | DEFAULT 1 | |
| unit_price | Numeric(10,2) | NOT NULL | |
| line_total | Numeric(10,2) | NOT NULL | quantity × unit_price |

### 3.2.20 `payment`

| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | Integer | PK | |
| invoice_id | Integer | FK → invoice.id, NOT NULL | |
| amount | Numeric(10,2) | NOT NULL | |
| payment_method | Enum(cash, card, upi, bank_transfer, other) | NOT NULL | V1: recorded manually, no gateway call |
| paid_at | DateTime | NOT NULL | |
| recorded_by_user_id | Integer | FK → users.id, NOT NULL | |
| reference_note | String(150) | NULLABLE | e.g. UPI transaction ID entered manually |

### 3.2.21 `receipt`

| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | Integer | PK | |
| payment_id | Integer | FK → payment.id, UNIQUE, NOT NULL | |
| receipt_number | String(30) | UNIQUE, NOT NULL | |
| issued_at | DateTime | NOT NULL | |
| pdf_path | String(255) | NULLABLE | |

### 3.2.22 `document`
Generic file uploads attached to a patient (scanned reports, ID proof, old prescriptions).

| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | Integer | PK | |
| patient_id | Integer | FK → patient.id, NOT NULL | |
| uploaded_by_user_id | Integer | FK → users.id, NOT NULL | |
| file_name | String(255) | NOT NULL | |
| file_path | String(255) | NOT NULL | |
| file_type | String(50) | NULLABLE | MIME type |
| category | Enum(lab_report, prescription_external, id_proof, other) | DEFAULT other | |

### 3.2.23 `audit_log`

| Field | Type | Constraints | Notes |
|---|---|---|---|
| id | Integer | PK | |
| user_id | Integer | FK → users.id, NULLABLE | Null if system-generated |
| action | String(100) | NOT NULL | e.g. "prescription.create", "patient.update" |
| entity_type | String(50) | NOT NULL | |
| entity_id | Integer | NOT NULL | |
| details_json | Text | NULLABLE | Diff or context payload |
| ip_address | String(45) | NULLABLE | |
| performed_at | DateTime | NOT NULL | |

## 3.3 Normalization notes

All tables are in **3NF**: every non-key field depends on the whole primary key and nothing but the key (e.g., `invoice.total` is stored redundantly for historical/audit accuracy even though it's derivable from `invoice_item` rows — this is a deliberate, documented denormalization for billing integrity, not an oversight: an invoice's total must never silently change if item pricing logic changes later).

## 3.4 Future scalability notes

- Every table listed above can accept a `clinic_id` foreign key in V3 with a simple `ALTER TABLE ... ADD COLUMN clinic_id INTEGER DEFAULT 1` migration, since V1 has exactly one implicit clinic.
- `medicine` becomes a shared/global reference table across tenants in V3, or per-clinic — this is an open decision to revisit in `10-roadmap-v2-v3.md`.
- SQLite → PostgreSQL migration requires no schema redesign since SQLAlchemy models are DB-agnostic; only the connection string and a few dialect-specific column types (e.g., Enum handling) need review.
