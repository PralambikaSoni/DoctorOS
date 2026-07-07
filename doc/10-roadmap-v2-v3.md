# 10 — Roadmap: Version 2 & Version 3 (Concise)

> These are **not** to be built now. They exist so V1 architecture decisions don't accidentally block them. Detail level here is intentionally lighter than the V1 docs.

## 10.1 Version 2 — Business Features

**Goal:** Turn the functional MVP into a revenue-and-retention-ready product.

| Feature | What it adds on top of V1 |
|---|---|
| Analytics | Dashboards with charts (revenue trend, appointment volume, no-show rate) built on top of the existing `reports` module's aggregation queries — likely pre-aggregated summary tables if data volume warrants it |
| Notifications (Email) | Appointment confirmations/reminders, prescription-ready alerts — new `notifications` module, triggered from existing service-layer events (e.g., hook into `appointments.services.create_appointment`) |
| Notifications (SMS) | Same triggers, SMS gateway (e.g., Twilio/MSG91) provider abstraction so WhatsApp can be added later without changing call sites |
| Stripe Payments | Live checkout/payment-intent flow replacing V1's manual payment recording; `payment.payment_method` gains a `stripe` value and a `stripe_payment_intent_id` field is added — additive, non-breaking migration |
| Advanced Reports | Exportable PDF/Excel reports, custom date comparisons |
| Calendar & Holiday Management | Clinic-wide holiday/closure dates that block booking; doctor leave days |
| Reminder Engine | Scheduled job (e.g., APScheduler or Celery) that scans upcoming appointments and medicine refill due-dates, triggers notifications |
| Document Uploads (expanded) | Patient-side upload from the portal, not just staff-side |
| Global Search | Cross-entity search (patient, appointment, invoice) — likely backed by a simple indexed search initially, not a separate search engine, given single-clinic data volume |
| Performance Improvements | Query optimization, caching for read-heavy dashboard queries, connection pooling tuning for Postgres |

**How V2 extends V1 without breaking it:** every V2 item above is additive — new tables (`notification`, `holiday`, `reminder`) or new nullable columns on existing tables (`payment.stripe_payment_intent_id`) — never a redefinition of a V1 table's meaning. The modular-monolith rule (modules only call each other's services) means new modules like `notifications` can hook into V1 modules' existing service functions via simple call additions, not rewrites.

## 10.2 Version 3 — Intelligent Platform

**Goal:** AI-assisted clinical workflows, expanded clinical scope, and the architectural pivot to multi-tenant SaaS.

| Feature | Notes |
|---|---|
| AI Prescription Assistant | Suggests medicines/dosages based on diagnosis + history, doctor always confirms before locking (keeps R-RX-01 intact) |
| AI Analytics / Forecasting | Patient volume forecasting, revenue forecasting, built on the V2 analytics data pipeline |
| Voice-to-Prescription | Speech-to-text feeding into the existing prescription item structure — no schema change needed, just a new input method |
| Teleconsultation | New `consultation.mode` field (in_person/tele), video integration (e.g., via a WebRTC provider) |
| Inventory | New `inventory` module tracking medicine stock, decrementing on prescription (only relevant if the clinic also dispenses) |
| Pharmacy | Builds on Inventory; adds dispensing workflow tied to `prescription_item` |
| Lab Integration | Replaces manual `lab_test_recommendation.status` toggling with real result ingestion via lab partner APIs |
| Multi-language | i18n for both staff UI and patient-facing/prescription PDF content |
| Multi-tenant SaaS migration | See §10.3 below |

## 10.3 Migration path: single-clinic → multi-tenant SaaS

This is the most architecturally significant V3 change, so it gets more detail than the rest of this file.

1. **Add `clinic_id` to every clinic-scoped table** (`patient`, `appointment`, `consultation`, `prescription`, `invoice`, `medicine` if per-clinic, etc.) — see `03-database-schema.md` §3.4. Since V1 has exactly one implicit clinic, this is `ALTER TABLE ... ADD COLUMN clinic_id INTEGER NOT NULL DEFAULT 1`, a non-breaking migration.
2. **Extend `clinic` to a real multi-row table** with its own signup/provisioning flow (new `tenants`/`clinic_signup` module), replacing the V1 `get_or_create_clinic()` single-row assumption with normal multi-row CRUD.
3. **Scope every service-layer query by `clinic_id`**, derived from the authenticated user's clinic membership — this is the same pattern as R-SEC-01 (patient data isolation) applied one level up, so the team will already have the muscle memory for it from V1.
4. **JWT payload gains `clinic_id`** alongside `user_id`/`role`.
5. **Move from SQLite to PostgreSQL** (already designed for, since SQLAlchemy models are DB-agnostic) to support concurrent multi-tenant write load.
6. **Move file storage from local disk to object storage** (S3-compatible) since a single-server local disk no longer makes sense across many clinic instances.
7. **Per-clinic subdomains/custom domains** for the Clinic Website module — the `website_page` model already supports arbitrary content per "site"; add a `clinic_id` scope and a domain-routing layer in front of FastAPI.
8. **Per-tenant billing** (DoctorOS charging clinics, distinct from clinics billing their patients) — an entirely new module, does not touch existing `billing` (which stays patient-facing).

**Why this is feasible without a rewrite:** the modular monolith rule from `02-architecture-tech-stack.md` — no module reaches into another's models directly — means tenant-scoping can be added centrally (e.g., a shared `require_clinic_scope()` dependency + a base query filter) rather than needing every module's business logic to be re-derived.
