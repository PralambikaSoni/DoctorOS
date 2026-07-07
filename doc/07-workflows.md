# 07 — Workflows (Version 1)

## 7.1 Patient Registration (self-service, portal)

```mermaid
sequenceDiagram
    actor P as Visitor
    participant W as Clinic Website
    participant API as Auth API
    participant DB as Database

    P->>W: Click "Patient Login" → Register
    W->>P: Show registration form
    P->>W: Submit name, email, phone, password
    W->>API: POST /auth/register-patient
    API->>DB: Search patient by phone
    alt Existing patient found
        API->>W: Return "match found" prompt
        W->>P: "Is this you?" confirm
        P->>W: Confirm
        W->>API: Confirm-link request
        API->>DB: Create users row, link to existing patient.id
    else No match
        API->>DB: Create users row + new patient row
    end
    API->>DB: Write audit_log (auth.register)
    API->>W: 201 Created + tokens
    W->>P: Redirect to Portal Dashboard
```

**Textual explanation:** A visitor registers through the public website. The system always checks for an existing clinic-created patient record by phone before deciding whether to link or create new — this prevents the common real-world case where the receptionist already registered someone during a walk-in before they ever created a portal login.

---

## 7.2 Appointment Booking (patient-initiated, via portal)

```mermaid
sequenceDiagram
    actor Pt as Patient
    participant Portal as Patient Portal
    participant API as Appointments API
    participant DB as Database

    Pt->>Portal: Open "Book New Appointment"
    Portal->>API: GET /appointments/available-slots?date=
    API->>DB: Query existing appointments for date
    API->>Portal: Return open slot list
    Pt->>Portal: Select subject (self/family member), date, slot, reason
    Portal->>API: POST /appointments
    API->>DB: Re-check slot still free (R-APPT-01)
    alt Slot now taken (race condition)
        API->>Portal: 409 Conflict
        Portal->>Pt: "That slot was just taken — pick another"
    else Slot free
        API->>DB: Insert appointment (status=scheduled, source=patient_portal)
        API->>DB: Write audit_log (appointment.create)
        API->>Portal: 201 Created
        Portal->>Pt: Confirmation screen
    end
```

---

## 7.3 Walk-in Appointment (receptionist-initiated)

```mermaid
sequenceDiagram
    actor R as Receptionist
    participant UI as Appointments Page
    participant API as Appointments API
    participant DB as Database

    R->>UI: Click "New Appointment" → toggle Walk-in
    UI->>API: POST /appointments (source=walk_in, time=now)
    API->>DB: Insert appointment (status=scheduled)
    API->>UI: 201 Created
    R->>UI: Click "Check In" immediately
    UI->>API: PUT /appointments/{id}/check-in
    API->>DB: Get next token_number for today (max+1)
    API->>DB: Insert queue_token (status=waiting)
    API->>DB: Update appointment.status=checked_in
    API->>UI: Token number returned
    UI->>R: Show token card, print/display to patient
```

---

## 7.4 Consultation (start → complete)

```mermaid
sequenceDiagram
    actor D as Doctor
    participant UI as Queue Page
    participant CUI as Consultation Workspace
    participant API as Consultations API
    participant DB as Database

    D->>UI: Click "Start Consultation" on next token
    UI->>API: POST /consultations {appointment_id}
    API->>DB: Insert consultation (status=in_progress)
    API->>DB: Update queue_token.status=in_consultation
    API->>DB: Update appointment.status=in_consultation
    API->>CUI: Redirect to workspace
    D->>CUI: Enter vitals, chief complaint, notes
    CUI->>API: PUT /consultations/{id} (autosave / manual save)
    D->>CUI: Add diagnosis (at least one)
    CUI->>API: POST /consultations/{id}/diagnoses
    D->>CUI: (optional) Add lab/radiology recommendations
    D->>CUI: Click "Complete Consultation"
    CUI->>API: PUT /consultations/{id}/complete
    API->>DB: Validate >=1 diagnosis exists (R-CONS-02)
    API->>DB: Set completed_at, status=completed
    API->>DB: Update appointment.status=completed
    API->>DB: Insert visit_timeline_event (type=consultation)
    API->>CUI: 200 OK
    CUI->>D: Offer "Create Prescription" / "Create Invoice"
```

---

## 7.5 Prescription Generation

```mermaid
sequenceDiagram
    actor D as Doctor
    participant UI as Prescription Page
    participant API as Prescriptions API
    participant PDF as PDF Service
    participant DB as Database

    D->>UI: Search medicine, add dosage/frequency/duration
    UI->>API: POST /prescriptions/{id}/items (per item)
    D->>UI: Enter advice text
    D->>UI: Click "Generate & Lock PDF"
    UI->>API: POST /prescriptions/{id}/generate-pdf
    API->>DB: Set is_locked=true
    API->>PDF: prescription_pdf(prescription, doctor_profile, clinic)
    PDF->>API: file path
    API->>DB: Store pdf_path
    API->>DB: Insert visit_timeline_event (type=prescription)
    API->>DB: Write audit_log (prescription.lock)
    API->>UI: 200 OK + pdf URL
    UI->>D: Show "Download PDF" / print
```

---

## 7.6 Billing & Payment

```mermaid
sequenceDiagram
    actor Staff as Doctor/Receptionist
    participant UI as Invoice Page
    participant API as Billing API
    participant PDF as PDF Service
    participant DB as Database

    Staff->>UI: Create Invoice (from consultation)
    UI->>API: POST /billing/invoices
    API->>DB: Insert invoice (status=draft) + invoice_items
    API->>UI: 201 Created
    Staff->>UI: Click "Issue Invoice"
    UI->>API: PUT /billing/invoices/{id}/issue
    API->>DB: status=issued (line items now locked, R-BILL-01)
    Staff->>UI: Click "Record Payment"
    UI->>API: POST /billing/invoices/{id}/payments
    API->>DB: Insert payment row
    API->>DB: Recalculate: sum(payments) vs total
    API->>DB: Update invoice.status (partially_paid | paid) [R-BILL-02]
    API->>DB: Insert receipt row
    API->>PDF: receipt_pdf(payment, invoice, clinic)
    PDF->>API: file path
    API->>DB: Store receipt.pdf_path
    API->>DB: Insert visit_timeline_event (type=invoice)
    API->>UI: 200 OK
    UI->>Staff: Show updated status + "Download Receipt"
```

---

## 7.7 Report Generation

```mermaid
sequenceDiagram
    actor U as Doctor/Receptionist
    participant UI as Reports Page
    participant API as Reports API
    participant DB as Database

    U->>UI: Select report type + date range
    UI->>API: GET /reports/{type}?date_from=&date_to=
    API->>DB: Aggregate query across relevant tables
    API->>UI: JSON result set
    UI->>U: Render table + totals
```

---

## 7.8 Doctor Login → Dashboard

```mermaid
sequenceDiagram
    actor D as Doctor
    participant UI as Login Page
    participant API as Auth API
    participant Dash as Dashboard

    D->>UI: Submit email/password
    UI->>API: POST /auth/login
    API->>API: Verify hash, check role, issue JWTs
    API->>UI: 200 OK {access_token, role=doctor}
    UI->>Dash: Redirect to /dashboard
    Dash->>Dash: Fetch today's queue, pending Rx, revenue (parallel calls)
    Dash->>D: Render doctor-specific widgets
```

---

## 7.9 Receptionist Workflow (typical day, narrative)

1. Log in → Dashboard shows today's appointment list and pending payments.
2. New walk-ins are registered (or found via phone search) and checked in, generating tokens (§7.3).
3. Scheduled patients arrive → receptionist checks them in from the Appointments list, generating a token.
4. Queue page is monitored; receptionist does not start consultations (doctor-only) but can mark a token "skipped" if a patient leaves.
5. After each consultation, receptionist (or doctor) creates the invoice and records payment at checkout (§7.6).
6. End of day: receptionist can pull the Revenue Summary report (§7.7) for cash reconciliation.

---

## 7.10 Admin Workflow (narrative)

1. Log in → Dashboard shows active user count and recent audit activity.
2. Onboarding: create Doctor and Receptionist accounts (Users page), set Clinic Profile details, configure Settings (slot length, registration approval mode).
3. Ongoing: periodically reviews Audit Logs; manages user deactivation when staff leave; triggers manual DB backup before major changes.
4. Admin never touches clinical modules (Consultations/Prescriptions) per R-SEC-02.

---

## 7.11 Patient Portal Workflow (narrative)

1. Patient registers or logs in (§7.1/§7.8-equivalent for patient role).
2. Portal Dashboard shows next appointment / latest prescription / outstanding invoice at a glance.
3. Patient books a new appointment for self or a family member (§7.2).
4. After a visit, patient returns to the portal to download their prescription PDF and check invoice/payment status — no online payment in V1, so the invoice simply displays "Pending — Pay at Clinic" until staff record the payment, at which point it flips to "Paid" with a downloadable receipt.
