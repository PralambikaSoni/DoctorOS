# DoctorOS

DoctorOS is a feature-rich, **single-clinic practice management system** designed for individual doctors and their team (administrators, receptionists, and patients). Built with a modular monolithic architecture using **FastAPI, SQLAlchemy, SQLite, and Jinja2**, it acts as a digital front door and operating system for modern clinics.

---

## 🚀 Key Features

*   **Public Clinic Website & Branding**: Professional clinic landing page showing doctor biographies, operating hours, active services, and contact info.
*   **Patient Registration & Portal**: Self-service portal where patients can book appointments, download prescription PDFs, track clinical timelines, and view outstanding bills.
*   **Administrative User Controls**: Admin panel for creating/modifying staff operator accounts, system auditing, and database backup management.
*   **Appointments & Live Queue Management**: Real-time queue check-in and token progression dashboard for front-desk receptionists.
*   **Doctor's Clinical Workspace**: Integrated consultation editor with diagnosis fields, medicine reference selectors, and digital prescription pads.
*   **Billing & Receipts Registry**: Integrated invoice ledger supporting discount codes, sales tax calculations, offline payments, and receipt generation.
*   **PDF Document Services**: Automated PDF generation for prescriptions and invoice sheets powered by `reportlab`.

---

## 🛠️ Tech Stack

*   **Backend**: Python 3.14+, FastAPI
*   **Database**: SQLite (local schema storage) with SQLAlchemy ORM
*   **Templates**: Jinja2 HTML Pages styled with Vanilla CSS
*   **Testing**: Pytest for unit and integration tests
*   **PDF Generation**: ReportLab
*   **File Uploads**: Multipart Forms with local directory storage

---

## 🏁 Quick Start Setup

### 1. Initialize Virtual Environment
Create and activate a Python virtual environment:
```bash
python -m venv .venv
# On Windows (PowerShell):
.venv\Scripts\Activate.ps1
# On Linux/macOS:
source .venv/bin/activate
```

### 2. Install Project Dependencies
```bash
pip install -r requirements.txt
```

### 3. Environment Variables Setup
Copy the configuration template and customize details:
```bash
cp .env.example .env
```
*(By default, `.env` includes preset administrator and doctor email/password configurations for developer seeds).*

### 4. Database Initialization & Seeding
Populate the database with reference medicines, clinic details, and default accounts:
```bash
python scripts/seed_data.py
```

### 5. Launch the Server
Start the local development server:
```bash
python -m uvicorn app.main:app --reload
```
The application will be accessible at: **`http://127.0.0.1:8000`**

---

## 🧪 Running Tests

Ensure all automated tests pass before committing:
```bash
pytest
```
*(Runs 32 unit and integration tests covering authentication, database locks, invoices, portal access control, and reports).*

---

## 📂 Project Architecture

```text
├── app/
│   ├── core/           # Database config, auth handlers, config settings
│   ├── models/         # Core system models (e.g. Audit logs)
│   ├── modules/        # Domain modular monolith packages
│   │   ├── auth/       # Authentication service
│   │   ├── appointments/# Queue & booking logic
│   │   ├── billing/    # Invoicing & payment collection
│   │   ├── clinic/     # Clinic settings & hours
│   │   ├── consultations/ # Doctor consult workspaces
│   │   ├── patients/   # Demographic registry & documents
│   │   ├── prescriptions/ # Prescription & medicines
│   │   ├── portal/     # Scoped patient portal routes
│   │   └── reports/    # Longitudinal summaries & metrics
│   ├── static/         # Public CSS styles, JS assets, branding images
│   ├── templates/      # Jinja2 views (HTML pages)
│   ├── views.py        # View router mapping paths to Jinja2 responses
│   └── main.py         # Application entry point
├── db/                 # SQLite database storage directory
├── doc/                # System documentation
├── scripts/            # Seed data and installer scripts
└── tests/              # Pytest verification suites
```
