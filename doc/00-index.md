# DoctorOS — Software Blueprint (Documentation Index)

> This `/docs` folder is the complete pre-development documentation set for **DoctorOS**, a single-clinic management platform. It is written for an AI coding agent (Antigravity) to read and use as the source of truth while implementing the product. Read files in order — later files assume the decisions made in earlier ones.

## How to use this documentation set

- Treat **Version 1 (MVP)** as the only thing you are building right now. Every file marked "V1" is meant to be implemented in full. Version 2 and Version 3 content is a roadmap only — do not build it yet, but do not architect V1 in a way that blocks it either.
- All database, API, and folder-structure decisions are final for V1 unless explicitly noted as "open decision."
- Where a diagram is needed, it is written in [Mermaid](https://mermaid.js.org/) syntax inside fenced code blocks so it renders directly in most markdown viewers and can be parsed as structured text by an agent.

## File map

| # | File | Contents |
|---|------|----------|
| 00 | `00-index.md` | This file — navigation and reading order |
| 01 | `01-overview-vision.md` | Project context, vision, primary goals, user roles & permissions |
| 02 | `02-architecture-tech-stack.md` | Tech stack, modular monolith architecture, full folder structure |
| 03 | `03-database-schema.md` | Complete ER diagram + every table/field for V1 |
| 04 | `04-api-design.md` | Full REST API contract for V1 (endpoints, request/response, auth) |
| 05 | `05-modules.md` | Every V1 module explained (purpose, features, business logic, dependencies) |
| 06 | `06-pages-ui-ux.md` | Every V1 page, its components, actions, and role access |
| 07 | `07-workflows.md` | End-to-end workflows with sequence diagrams |
| 08 | `08-uml-dfd-diagrams.md` | Use case, class, component, deployment, package, activity, state diagrams + DFD |
| 09 | `09-business-rules-security.md` | Business rules and security architecture |
| 10 | `10-roadmap-v2-v3.md` | Concise Version 2 and Version 3 roadmaps + SaaS migration path |
| 11 | `11-implementation-guide.md` | Chronological build order — what to build first and why |

## One-paragraph product summary

DoctorOS is a **single-clinic** practice management system (not a hospital system, not multi-tenant in V1) built with **FastAPI + SQLAlchemy + SQLite + Jinja2**, using a **modular monolithic architecture**. It gives one doctor and their staff a digital front door (clinic website), patient records, appointment/queue management, consultations, digital prescriptions, billing, and a patient portal — architected so it can later evolve into a multi-tenant SaaS without a rewrite.

## Four roles (see `01-overview-vision.md` for full detail)

1. **Doctor** — full clinical + administrative control
2. **Receptionist** — front-desk operations (patients, appointments, billing)
3. **Patient** — self-service portal (their own data only)
4. **Admin** — system configuration and user management

## Version boundary (critical)

**Build only this in V1:** Authentication, Dashboard, Doctor Profile, Clinic Profile, Clinic Website, Patient Management, Family Members, Appointments, Queue/Token, Consultation, Diagnosis, Prescription, Medicine reference data, Lab/Radiology recommendations, Medical History, Visit Timeline, Billing/Invoices/Payments/Receipts, Patient Portal, basic Reports, PDF generation, File Uploads.

**Do not build in V1:** Stripe payment gateway integration (manual/offline payment recording only), Analytics dashboards, Notifications (Email/SMS/WhatsApp), Calendar/Holiday management, Reminder engine, global Search, AI features, multi-clinic/multi-tenant support, teleconsultation, inventory, pharmacy, lab integrations. These are all in `10-roadmap-v2-v3.md`.
