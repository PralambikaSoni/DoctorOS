# 06 — Pages & UI/UX (Version 1)

## 6.1 Application shell / navigation structure

**Layout:** Fixed left sidebar (staff/admin views) + top bar (search placeholder disabled in V1, user menu, notifications bell disabled in V1) + main content area. Patient Portal and public Website use a simpler top-nav-only layout (no sidebar — it's a lighter-weight surface).

**Sidebar items by role:**

| Sidebar item | Doctor | Receptionist | Admin |
|---|:---:|:---:|:---:|
| Dashboard | ✅ | ✅ | ✅ |
| Patients | ✅ | ✅ | ✅ (read-only) |
| Appointments | ✅ | ✅ | ✅ (read-only) |
| Queue | ✅ | ✅ | — |
| Consultations | ✅ | ✅ (status only) | — |
| Prescriptions | ✅ | ✅ (view only) | — |
| Billing | ✅ | ✅ | ✅ (read-only) |
| Reports | ✅ | ✅ (operational only) | ✅ |
| Clinic Website | ✅ (editor) | — (read-only link) | ✅ (read-only) |
| Settings | — | — | ✅ |
| Users | — | — | ✅ |
| Audit Logs | — | — | ✅ |

Patient role never sees this sidebar — they only ever see the Patient Portal shell (§6.15–6.18).

---

## 6.2 Login Page

**Why it exists:** Single entry point for all four roles.

**Components:** Email field, password field, "Log in" button, "Forgot password?" link (disabled/V2 in V1 — show as "Contact clinic admin" text instead), "New patient? Register" link → Patient Registration page.

**Navigation:** On success, redirect by role: Doctor/Receptionist/Admin → `/dashboard`; Patient → `/portal/dashboard`.

---

## 6.3 Patient Registration Page (public)

**Components:** Full name, email, phone, password, confirm password fields; "Register" button; link back to Login.

**Behavior:** On submit, calls `POST /auth/register-patient`. If phone matches an existing clinic-created patient record, show a confirmation step: "We found an existing record under this phone number — is this you?" before linking (R-PAT-02).

---

## 6.4 Dashboard (role-specific content, same route `/dashboard`)

**Components:**
- Doctor: "Today's Queue" widget (count + next patient card with "Start Consultation" button), "Pending Prescriptions" count, "Today's Revenue" card.
- Receptionist: "Today's Appointments" table (time, patient, status, quick check-in button), "Pending Payments" list.
- Admin: "Active Users" count, "Recent Audit Activity" table (last 10 entries, link to full Audit Logs page), quick links to Settings/Users.

**Filters:** none (date is implicitly "today"; historical views live on their respective module pages).

---

## 6.5 Patient List Page (`/patients`)

**Components:** Search bar (name/phone), "New Patient" button, table (Name, Phone, Age/DOB, Last Visit, Actions), pagination controls.

**Table row actions:** View profile, Edit, (Doctor only) Deactivate.

**Filters:** Active/Inactive toggle.

---

## 6.6 New Patient / Edit Patient (`/patients/new`, `/patients/{id}/edit`)

**Form fields:** Full name*, phone*, DOB, gender, email, address, blood group, emergency contact name/phone, known allergies.

**Behavior on New:** submitting checks phone dedup server-side; if a match is found, a modal appears: "A patient with this phone already exists — [View Existing] [Create Anyway]" (create-anyway is intentionally allowed but logged, per R-PAT-01 being a *warning* not a hard block).

---

## 6.7 Patient Profile Page (`/patients/{id}`)

**Layout:** Header card (name, age/DOB, phone, allergy banner if present) + tabs:

- **Overview tab:** contact info, family members list (with "Add Family Member" button), quick "Book Appointment" button.
- **Medical History tab:** table (Condition, Category, Notes, Recorded By, Date) + "Add Entry" button (Doctor only).
- **Visit Timeline tab:** vertical chronological card feed, read-only, each card links to its underlying record (appointment/consultation/prescription/invoice).
- **Documents tab:** file list with upload button, download/delete actions.
- **Billing tab:** invoice list for this patient with status badges.

**Modals:** Add Family Member (name, relationship, DOB, gender, allergies).

---

## 6.8 Appointments List / Calendar Page (`/appointments`)

**Views:** Day-list view (default) and simple calendar month view (read-only navigation, click a day to see that day's list).

**Components:** "New Appointment" button, date picker, status filter chips (Scheduled, Checked-in, Completed, Cancelled, No-show), table (Time, Patient, Subject [self/family member name], Reason, Status, Actions).

**Row actions:** Check-in (generates token), Reschedule, Cancel, View.

---

## 6.9 New Appointment Modal/Page

**Form:** Patient search-select (existing patients only, or "New Patient" shortcut), Subject radio (Self / Family Member — dropdown of that patient's family members), Date picker, Time slot picker (calls `available-slots`, disables taken slots), Reason for visit (free text), Source (auto-set: Receptionist/Walk-in toggle for staff; always "patient_portal" when booked by a patient).

**Validation:** Time slot must come from the live available-slots list — client cannot submit an arbitrary overlapping time (defense in depth alongside the server-side R-APPT-01 check).

---

## 6.10 Queue Page (`/queue`)

**Components:** Large token-number cards in a horizontal/grid layout, color-coded by status (Waiting = grey, Called = blue, In Consultation = orange, Done = green, Skipped = red), "Call Next" button, per-card action buttons (Call, Start Consultation, Skip, Mark Done).

**Behavior:** Auto-refreshes (polling) so the front desk and doctor see live state without manual reload.

---

## 6.11 Consultation Workspace (`/consultations/{id}`)

**Layout:** Two-column. Left column: patient context sidebar (allergy banner, medical history summary, last 3 visit timeline entries) — always visible, non-editable here. Right column: active form —

- Vitals row (BP, Pulse, Temp, Weight, Height — compact inline inputs)
- Chief Complaint (textarea)
- Clinical Notes (textarea)
- Diagnoses (repeatable rows: text + optional ICD code + "Primary" checkbox, add/remove)
- Lab Recommendations (repeatable rows: test name + notes, add/remove)
- Radiology Recommendations (repeatable rows: study name + notes, add/remove)
- Buttons: "Save Draft" (autosave-friendly), "Complete Consultation" (disabled until at least one diagnosis is entered — R-CONS-02), "Create Prescription →", "Create Invoice →"

**Receptionist view of same route:** read-only status banner only ("Consultation in progress since 10:42 AM") — no clinical fields rendered at all (R-CONS-01 enforced both in API response shape and template).

---

## 6.12 Prescription Page (`/prescriptions/{id}` or created inline from consultation)

**Components:** Medicine autocomplete search-add row (Medicine name, Dosage, Frequency, Duration days, Special instructions — repeatable), Advice textarea, "Add New Medicine" inline link (opens small modal: name, generic name, form, strength) for when the search finds nothing, "Preview PDF" button, "Generate & Lock PDF" button (with confirmation: "Once generated, this prescription cannot be edited. Continue?").

**Post-lock state:** all fields render read-only with a "Locked" badge; "Download PDF" replaces "Generate PDF".

---

## 6.13 Billing / Invoice Pages (`/billing`, `/billing/{id}`)

**List page (`/billing`):** filter chips by status, table (Invoice #, Patient, Date, Total, Status, Actions).

**Invoice detail/create page:** Patient (auto-filled if from consultation), line items table (Description, Qty, Unit Price, Line Total — add/remove rows, "Add Consultation Fee" quick-button, "Add from Prescription" quick-button that pulls prescribed tests as billable lines), Discount field, Tax field, computed Subtotal/Total (client-side live calc, server-authoritative on save), "Save Draft" / "Issue Invoice" buttons, "Record Payment" button (opens modal: Amount, Method, Reference note), Payment history table beneath, "Download Invoice PDF" / "Download Receipt PDF" per payment.

---

## 6.14 Reports Page (`/reports`)

**Components:** Report type tabs (Appointments Summary, Revenue Summary, Patient Visit History [Doctor only]), date range picker, results table + simple totals row. No charts in V1 (charts are a V2 analytics feature).

---

## 6.15 Clinic Website Editor (`/website/editor`) — Doctor/Admin

**Components:** Page list sidebar (Home, About, Services, Contact — plus "Add Page"), rich-text content editor for the selected page, "Publish/Unpublish" toggle, "Preview" button (opens public page in new tab).

---

## 6.16 Public Clinic Website Pages (`/`, `/about`, `/services`, `/contact`)

**Components:** Header (clinic name/logo, nav: Home/About/Services/Contact, "Book Appointment" / "Patient Login" buttons), page content block, doctor bio card (from `doctor_profile`), footer (address, phone, hours).

**"Book Appointment" behavior:** if not logged in → redirect to Login/Register; if logged in as patient → straight to New Appointment page.

---

## 6.17 Settings Page (`/settings`) — Admin only

**Components:** Sections for: Appointment slot length (minutes), Patient self-registration mode (auto-approve vs. requires admin approval), Invoice numbering prefix, general clinic toggles.

---

## 6.18 Users Page (`/users`) — Admin only

**Components:** Table (Name, Email, Role, Status, Last Login, Actions), "New User" button/form (Name, Email, Role, Temp Password), row actions: Edit, Reset Password, Deactivate/Reactivate.

---

## 6.19 Audit Logs Page (`/audit-logs`) — Admin only

**Components:** Filter bar (User, Entity Type, Date range), table (Timestamp, User, Action, Entity, Details expandable row). Read-only, no actions.

---

## 6.20 Patient Portal Pages (`/portal/...`)

- **Portal Dashboard:** next appointment card, latest prescription card (with download link), outstanding invoice card (with "Pay at clinic" note — no online payment in V1).
- **Portal Appointments:** list of own + family members' appointments (upcoming/past tabs), "Book New" button → same New Appointment flow scoped to self.
- **Portal Prescriptions:** list, each with "Download PDF."
- **Portal Invoices:** list with status badges, each with "Download PDF" for invoice and, if paid, the receipt.
- **Portal Profile:** editable contact fields only; name/DOB shown read-only with a note "Contact the clinic to correct these details."

---

## 6.21 Shared UI components used across pages

- **Status badge** — colored pill component reused for appointment status, invoice status, queue status, document category.
- **Confirmation modal** — reused for every destructive/irreversible action (cancel appointment, lock prescription, issue invoice, deactivate user).
- **Empty state** — consistent "No records yet" illustration+message block for every list/table when empty.
- **Pagination footer** — reused on every list page (Patients, Appointments, Billing, Audit Logs).
- **Toast notifications** — success/error feedback after every form submission, non-blocking.
