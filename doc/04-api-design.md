# 04 — API Design (Version 1)

## 4.1 Conventions

- Base path: `/api/v1`
- Auth: `Authorization: Bearer <access_token>` header on every protected route.
- Content type: `application/json` for all requests/responses except file downloads (PDF) and uploads (`multipart/form-data`).
- Pagination: list endpoints accept `?page=1&page_size=20` and return:
  ```json
  { "items": [...], "total": 137, "page": 1, "page_size": 20 }
  ```
- Standard error shape:
  ```json
  { "error": { "code": "PATIENT_NOT_FOUND", "message": "Patient with id 42 does not exist" } }
  ```
- Standard HTTP status codes: `200` OK, `201` Created, `204` No Content (delete/soft-delete), `400` validation error, `401` unauthenticated, `403` forbidden (role/ownership), `404` not found, `409` conflict (e.g., overlapping appointment), `422` Pydantic validation failure.

## 4.2 Auth (`/api/v1/auth`)

| Method | Path | Role | Description |
|---|---|---|---|
| POST | `/auth/login` | any | Body: `{email, password}` → `{access_token, refresh_token, role, user_id}` |
| POST | `/auth/refresh` | any (valid refresh cookie) | Issues new access token |
| POST | `/auth/logout` | authenticated | Invalidates refresh cookie |
| POST | `/auth/register-patient` | public | Self-service patient signup. Body: `{full_name, email, phone, password}` → creates `users` (role=patient) + `patient` row |
| GET | `/auth/me` | authenticated | Returns current user's id, role, name |

**Example — login**
```
POST /api/v1/auth/login
{ "email": "dr.sharma@clinic.com", "password": "••••••••" }

200 OK
{
  "access_token": "eyJ...",
  "refresh_token": "eyJ...",   // also set as httpOnly cookie
  "role": "doctor",
  "user_id": 7
}
```

## 4.3 Users (`/api/v1/users`) — Admin only

| Method | Path | Description |
|---|---|---|
| GET | `/users` | List all staff users (doctor, receptionist, admin) |
| POST | `/users` | Create a staff user. Body: `{email, full_name, role, password, phone}` |
| GET | `/users/{id}` | Get single user |
| PUT | `/users/{id}` | Update name/phone/role/is_active |
| POST | `/users/{id}/reset-password` | Admin-triggered password reset, returns a temp password or reset link |
| DELETE | `/users/{id}` | Soft-deactivate (`is_active=false`), never a hard delete |

## 4.4 Clinic & Doctor Profile (`/api/v1/clinic`)

| Method | Path | Role | Description |
|---|---|---|---|
| GET | `/clinic/profile` | any authenticated | Clinic details |
| PUT | `/clinic/profile` | admin | Update clinic details |
| GET | `/clinic/doctor-profile` | any authenticated | Doctor's public profile |
| PUT | `/clinic/doctor-profile` | doctor | Update own profile |
| POST | `/clinic/doctor-profile/signature` | doctor | Upload signature image (multipart) |

## 4.5 Clinic Website (`/api/v1/website`)

| Method | Path | Role | Description |
|---|---|---|---|
| GET | `/website/pages` | public | List published pages (for public site nav) |
| GET | `/website/pages/{slug}` | public | Get one page's content |
| GET | `/website/pages/admin` | doctor | All pages incl. unpublished |
| POST | `/website/pages` | doctor | Create page |
| PUT | `/website/pages/{id}` | doctor | Edit content/publish state |
| DELETE | `/website/pages/{id}` | doctor | Remove page |

## 4.6 Patients (`/api/v1/patients`)

| Method | Path | Role | Description |
|---|---|---|---|
| GET | `/patients` | doctor, receptionist | List/search (`?q=`, `?phone=`) with pagination |
| POST | `/patients` | doctor, receptionist | Create patient. Dedup-checks by phone first (R-PAT-01) |
| GET | `/patients/{id}` | doctor, receptionist, owning patient | Full profile |
| PUT | `/patients/{id}` | doctor, receptionist, owning patient (limited fields) | Update demographics |
| DELETE | `/patients/{id}` | doctor | Soft-delete (`is_active=false`) |
| GET | `/patients/{id}/family-members` | doctor, receptionist, owning patient | List |
| POST | `/patients/{id}/family-members` | doctor, receptionist, owning patient | Add dependent |
| PUT | `/patients/{id}/family-members/{fm_id}` | doctor, receptionist, owning patient | Update |
| DELETE | `/patients/{id}/family-members/{fm_id}` | doctor, receptionist | Remove |
| GET | `/patients/{id}/medical-history` | doctor, receptionist (view only, no clinical detail), owning patient | List |
| POST | `/patients/{id}/medical-history` | doctor | Add entry |
| GET | `/patients/{id}/visit-timeline` | doctor, receptionist, owning patient | Chronological feed |
| GET | `/patients/{id}/documents` | doctor, receptionist, owning patient | List uploads |
| POST | `/patients/{id}/documents` | doctor, receptionist, owning patient | Upload (multipart) |
| DELETE | `/patients/{id}/documents/{doc_id}` | doctor, receptionist | Delete upload |

**Example — create patient**
```
POST /api/v1/patients
{
  "full_name": "Anjali Verma",
  "phone": "9876543210",
  "date_of_birth": "1990-04-12",
  "gender": "female",
  "email": "anjali@example.com"
}

201 Created
{ "id": 58, "full_name": "Anjali Verma", "phone": "9876543210", ... }

409 Conflict  (if phone already exists)
{ "error": { "code": "PATIENT_PHONE_EXISTS", "message": "A patient with this phone number already exists (id 12). Did you mean to open their record instead?" } }
```

## 4.7 Appointments & Queue (`/api/v1/appointments`)

| Method | Path | Role | Description |
|---|---|---|---|
| GET | `/appointments` | doctor, receptionist | List, filter by `date`, `status` |
| GET | `/appointments/me` | patient | Own + family members' appointments |
| POST | `/appointments` | doctor, receptionist, patient | Book. Body includes `patient_id` (or self, for patient role), `subject_type`, `family_member_id?`, `appointment_date`, `appointment_time`, `reason_for_visit` |
| GET | `/appointments/{id}` | doctor, receptionist, owning patient | Detail |
| PUT | `/appointments/{id}/reschedule` | doctor, receptionist, owning patient | Body: `{appointment_date, appointment_time}` — re-runs overlap check |
| PUT | `/appointments/{id}/cancel` | doctor, receptionist, owning patient | Sets status=cancelled |
| PUT | `/appointments/{id}/check-in` | receptionist | Generates queue token, sets status=checked_in |
| GET | `/appointments/available-slots` | any authenticated | Query: `?date=` → returns open slot list given clinic hours + existing bookings |
| GET | `/queue/today` | doctor, receptionist | Today's queue ordered by token_number |
| PUT | `/queue/{token_id}/status` | doctor, receptionist | Body: `{status}` (called, in_consultation, done, skipped) |

## 4.8 Consultations (`/api/v1/consultations`)

| Method | Path | Role | Description |
|---|---|---|---|
| POST | `/consultations` | doctor | Start consultation. Body: `{appointment_id}` → creates row, sets appointment.status=in_consultation |
| GET | `/consultations/{id}` | doctor, receptionist (limited fields) | Detail incl. vitals, notes |
| PUT | `/consultations/{id}` | doctor | Update vitals/notes/chief_complaint |
| PUT | `/consultations/{id}/complete` | doctor | Marks completed_at, sets appointment.status=completed, creates visit_timeline_event |
| POST | `/consultations/{id}/diagnoses` | doctor | Add diagnosis |
| PUT | `/consultations/{id}/diagnoses/{diag_id}` | doctor | Edit |
| DELETE | `/consultations/{id}/diagnoses/{diag_id}` | doctor | Remove |
| POST | `/consultations/{id}/lab-recommendations` | doctor | Add |
| POST | `/consultations/{id}/radiology-recommendations` | doctor | Add |

## 4.9 Prescriptions & Medicines (`/api/v1/prescriptions`, `/api/v1/medicines`)

| Method | Path | Role | Description |
|---|---|---|---|
| GET | `/medicines` | doctor | Search reference list (`?q=`) |
| POST | `/medicines` | doctor | Add new medicine to reference list |
| POST | `/prescriptions` | doctor | Body: `{consultation_id, advice, items: [{medicine_id, dosage, frequency, duration_days}]}` |
| GET | `/prescriptions/{id}` | doctor, receptionist, owning patient | Detail |
| PUT | `/prescriptions/{id}` | doctor | Edit — blocked if `is_locked=true` (R-RX-01) |
| POST | `/prescriptions/{id}/items` | doctor | Add item (only if not locked) |
| DELETE | `/prescriptions/{id}/items/{item_id}` | doctor | Remove item (only if not locked) |
| POST | `/prescriptions/{id}/generate-pdf` | doctor | Renders PDF, sets `is_locked=true`, returns file path/URL |
| GET | `/prescriptions/{id}/pdf` | doctor, receptionist, owning patient | Download |

## 4.10 Billing (`/api/v1/billing`)

| Method | Path | Role | Description |
|---|---|---|---|
| POST | `/billing/invoices` | doctor, receptionist | Create from consultation or standalone. Body: `{patient_id, consultation_id?, items: [{description, quantity, unit_price}], discount?, tax?}` |
| GET | `/billing/invoices` | doctor, receptionist | List, filter by `status`, `date` |
| GET | `/billing/invoices/{id}` | doctor, receptionist, owning patient | Detail |
| PUT | `/billing/invoices/{id}` | doctor, receptionist | Edit line items (only while `status=draft`) |
| PUT | `/billing/invoices/{id}/issue` | doctor, receptionist | draft → issued (locks line items) |
| PUT | `/billing/invoices/{id}/cancel` | doctor, receptionist | issued → cancelled (requires reason) |
| GET | `/billing/invoices/{id}/pdf` | doctor, receptionist, owning patient | Download |
| POST | `/billing/invoices/{id}/payments` | doctor, receptionist | Record payment. Body: `{amount, payment_method, reference_note?}` → auto-creates receipt, updates invoice.status |
| GET | `/billing/payments/{id}/receipt` | doctor, receptionist, owning patient | Download receipt PDF |

## 4.11 Reports (`/api/v1/reports`)

| Method | Path | Role | Description |
|---|---|---|---|
| GET | `/reports/appointments-summary` | doctor, receptionist | Counts by status/date range |
| GET | `/reports/revenue-summary` | doctor, receptionist | Total billed/collected/pending by date range |
| GET | `/reports/patient-visit-history` | doctor | `?patient_id=` — clinical report, doctor-only |

## 4.12 Patient Portal (`/api/v1/portal`)

All routes here are implicitly scoped to `current_user`'s linked `patient_id` — no `{id}` params, preventing any possibility of a patient guessing another patient's ID (R-SEC-01).

| Method | Path | Description |
|---|---|---|
| GET | `/portal/dashboard` | Summary: next appointment, latest prescription, pending invoice |
| GET | `/portal/appointments` | Own + family members' appointments |
| POST | `/portal/appointments` | Self-book |
| GET | `/portal/prescriptions` | Own + family members' prescriptions |
| GET | `/portal/invoices` | Own + family members' invoices/payment status |
| GET | `/portal/profile` | Own profile |
| PUT | `/portal/profile` | Edit limited self fields (phone, address, email — not DOB/name, which require staff correction) |

## 4.13 Files/Documents (`/api/v1/files`)

| Method | Path | Role | Description |
|---|---|---|---|
| GET | `/files/{id}` | scoped per resource | Streams the stored file, permission-checked against the owning patient/entity |

## 4.14 Audit Logs (`/api/v1/audit-logs`) — Admin only

| Method | Path | Description |
|---|---|---|
| GET | `/audit-logs` | Filter by `user_id`, `entity_type`, `date_from`, `date_to`, paginated |
