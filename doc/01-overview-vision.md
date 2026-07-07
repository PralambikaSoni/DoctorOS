# 01 — Project Overview & Vision

## 1.1 What DoctorOS is

DoctorOS is a **single-clinic management platform**. One doctor (or one clinic with one primary doctor) uses it to run their entire practice digitally.

It is explicitly **not**:
- A hospital management system (no multi-department, multi-doctor-per-specialty complexity)
- A multi-tenant SaaS product in Version 1 (no "sign up your clinic" flow, no per-tenant billing, no tenant isolation logic at the data layer)

It **is** designed so that Version 3 can introduce multi-tenancy without rewriting the core — see `10-roadmap-v2-v3.md` §3 for how.

## 1.2 Primary goal

Give a doctor an all-in-one operating system for their clinic:

- Public-facing **clinic website** (marketing + booking entry point)
- **Patient** records, including family members linked to a primary patient
- **Appointment** booking (patient-initiated and receptionist-initiated/walk-in)
- **Queue and token** management for the day's patients
- **Consultation** workspace (vitals, notes, diagnosis)
- **Digital prescriptions** with a medicine reference list
- **Billing**: invoices, payments (recorded manually in V1), receipts
- **Reports**: patient history, visit summaries, revenue snapshots
- **Patient Portal**: patients log in to see their own appointments, prescriptions, invoices
- A foundation for **future AI features** (V3) without needing architectural rework

## 1.3 What problem it solves

| Problem today | DoctorOS solution |
|---|---|
| Paper prescriptions, easily lost | Digital, PDF-exportable, permanently tied to patient record |
| Manual appointment books, double-booking | Slot-based appointment engine with overlap prevention |
| No visibility into patient history at point of care | Visit timeline + medical history pulled up automatically in consultation |
| Manual, error-prone billing | Structured invoice generation from consultation + prescription |
| No online presence for the clinic | Built-in clinic website module, editable by the doctor |
| No way for patients to self-serve | Patient portal for appointments, prescriptions, invoices |

## 1.4 Long-term vision (context only, not built now)

Eventually DoctorOS becomes a SaaS product where **every doctor gets their own subdomain/website** and clinic instance. Version 1 is deliberately scoped to a single clinic so the team ships something real and usable quickly, but every module is built with clear boundaries (see `02-architecture-tech-stack.md`) so tenant-scoping can be added later without touching business logic.

---

## 1.5 User Roles — full permission matrix

There are exactly **four roles** in V1. A user has exactly one role. There is no multi-role assignment in V1 (a person who is both doctor and admin simply gets the Admin role, which is a superset — see §1.5.5).

### 1.5.1 Doctor

**Who they are:** The clinician. In V1 there is exactly one active Doctor account per clinic instance, though the schema does not hard-block a second doctor user (see `03-database-schema.md`).

**Can access:**
- Dashboard (clinical + operational summary)
- Own Doctor Profile (bio, qualifications, specialization, signature image for prescriptions)
- Clinic Profile (shared with Admin)
- Clinic Website content editor
- Full Patient records (read/write) and Family Members
- Appointments — view all, create, reschedule, cancel, mark status
- Queue/Token — view and manage today's queue
- Consultation workspace — start, edit, complete consultations
- Diagnosis entry
- Prescription creation, editing (within edit-window rules, see `09-business-rules-security.md`), and PDF generation
- Medicine reference list — view, and add new entries as needed while prescribing
- Lab/Radiology recommendation entry
- Medical History and Visit Timeline — full read/write
- Billing — view/create invoices, record payments, view receipts
- Reports — full access
- File uploads/documents tied to a patient

**Cannot access:**
- User/role management (Admin only)
- Audit logs (Admin only)
- System settings (Admin only)

### 1.5.2 Receptionist

**Who they are:** Front-desk staff. Handles patient intake, scheduling, and billing, but not clinical content.

**Can access:**
- Dashboard (operational view only — today's appointments, queue, pending payments; no clinical widgets)
- Patient Management — create/edit patient demographic records, family members
- Appointments — full create/reschedule/cancel/check-in
- Queue/Token — generate and manage tokens
- Billing — create invoices, record payments, print/send receipts
- Reports — operational reports only (appointments, revenue), not clinical reports
- Clinic Profile — read-only
- Clinic Website — read-only (cannot edit content)

**Cannot access:**
- Consultation workspace (view-only at most — see business rule R-CONS-01 in `09-business-rules-security.md`)
- Diagnosis, Prescription creation/editing
- Doctor Profile editing
- Medical History clinical detail (can see visit *exists*, not clinical notes)
- User/role management, Audit logs, System settings

### 1.5.3 Patient

**Who they are:** The end customer, accessing the **Patient Portal** only. A Patient account is scoped strictly to their own data and their linked family members.

**Can access:**
- Patient Portal Dashboard (their own upcoming appointments, recent prescriptions, pending invoices)
- Their own Profile (contact info, limited self-edit)
- Their Family Members (view; add a new family member request goes through Receptionist/Doctor approval — see business rules)
- Appointment booking (self-service, subject to available slots) and viewing appointment history
- Their own Prescriptions (view + download PDF)
- Their own Medical History / Visit Timeline (read-only)
- Their own Invoices and Payment status (read-only, can view receipt)
- Clinic Website (public pages — same as an anonymous visitor, plus authenticated booking)

**Cannot access:**
- Any other patient's data (strictly enforced at the API layer — see `09-business-rules-security.md` R-SEC-01)
- Consultation workspace, Diagnosis entry
- Billing creation (view-only)
- Any staff-facing page

### 1.5.4 Admin

**Who they are:** System-level configurator. In a real single-doctor clinic this is often the doctor themself or a practice manager, but it is modeled as a distinct role because its permissions are fundamentally different (system config, not clinical/operational work).

**Can access:**
- Full Settings module
- User and Role Management (create/deactivate Receptionist, Patient, Doctor, Admin accounts; reset passwords)
- Audit Logs (read-only, full history)
- Backup trigger/download (V1: manual export; see `05-modules.md`)
- Clinic Profile — full read/write
- Everything a Doctor can see in read-only mode, for support purposes (Admin does not create prescriptions or clinical entries — that stays clinically owned by the Doctor role even if the same human logs in as Admin for config tasks)

**Cannot access (by design, not by omission):**
- Creating/editing prescriptions or diagnoses even though Admin can *view* them — this is a deliberate business rule (R-SEC-02) to keep an audit-clean separation between "who configured the system" and "who made a clinical decision."

### 1.5.5 One human, two roles

In a real single-doctor clinic, the doctor is often also the admin. DoctorOS handles this by giving that person **two separate user accounts** (e.g., `dr.sharma` with Doctor role for clinical work, `admin.sharma` with Admin role for configuration) rather than a combined role. This keeps the audit log honest: every action is attributable to a single, unambiguous role context. This is a deliberate architectural decision, not an oversight — flag it to the user in V1 onboarding UI copy ("Create a separate Admin login for practice settings").

---

## 1.6 Authentication overview (detail in `09-business-rules-security.md`)

- JWT-based authentication. Access token (short-lived, ~15–30 min) + refresh token (long-lived, ~7 days), refresh token stored as httpOnly cookie.
- Passwords hashed with bcrypt (via `passlib`).
- Each role logs in through the **same login endpoint**; the JWT payload carries `role` and `user_id`, and every protected endpoint checks role via a FastAPI dependency (`require_role(...)`).
- Patients additionally support a "register" self-service flow (email + password), gated by an OTP/email-verification step conceptually, though actual email delivery is a V2 feature (see `10-roadmap-v2-v3.md`) — in V1 verification can be a simple "admin-approves-new-patient-accounts" toggle or auto-approve, decided in `09-business-rules-security.md`.

## 1.7 Session management overview

- Stateless JWT on the backend (no server-side session store) to keep the architecture SaaS-ready.
- Frontend (Jinja2-rendered pages + small amount of vanilla JS) stores the access token in memory/short-lived cookie and silently refreshes via the refresh-token cookie.
- Logout clears both cookies and the client-side token.
