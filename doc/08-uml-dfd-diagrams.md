# 08 — UML & DFD Diagrams (Version 1)

## 8.1 Use Case Diagram

```mermaid
flowchart LR
    Doctor((Doctor))
    Reception((Receptionist))
    Patient((Patient))
    Admin((Admin))

    Doctor --> UC1[Manage Patients]
    Doctor --> UC2[Conduct Consultation]
    Doctor --> UC3[Create Prescription]
    Doctor --> UC4[Recommend Lab/Radiology]
    Doctor --> UC5[Manage Appointments]
    Doctor --> UC6[View/Create Invoice]
    Doctor --> UC7[Edit Doctor Profile]
    Doctor --> UC8[Edit Clinic Website]
    Doctor --> UC9[View Reports]

    Reception --> UC1
    Reception --> UC5
    Reception --> UC10[Manage Queue/Check-in]
    Reception --> UC6
    Reception --> UC11[View Operational Reports]

    Patient --> UC12[Register / Login]
    Patient --> UC13[Book Appointment]
    Patient --> UC14[View Own Prescriptions]
    Patient --> UC15[View Own Invoices]
    Patient --> UC16[Manage Family Members]

    Admin --> UC17[Manage Users]
    Admin --> UC18[View Audit Logs]
    Admin --> UC19[Configure Settings]
    Admin --> UC20[Edit Clinic Profile]
```

**Explanation:** The four actors map exactly to the four roles in `01-overview-vision.md`. Notably, "Manage Patients" and "Manage Appointments" are shared by Doctor and Receptionist (both need front-of-house access), while clinical use cases (consultation, prescription, diagnostics) are Doctor-exclusive, and system-configuration use cases are Admin-exclusive — mirroring the permission matrix.

---

## 8.2 Class Diagram (core domain model — simplified to key attributes/relations; full field list in `03-database-schema.md`)

```mermaid
classDiagram
    class User {
        +int id
        +string email
        +string role
        +authenticate()
    }
    class Patient {
        +int id
        +string full_name
        +string phone
        +addFamilyMember()
    }
    class FamilyMember {
        +int id
        +string full_name
        +string relationship
    }
    class Appointment {
        +int id
        +date appointment_date
        +time appointment_time
        +string status
        +checkIn()
        +cancel()
    }
    class QueueToken {
        +int token_number
        +string status
    }
    class Consultation {
        +int id
        +string status
        +addDiagnosis()
        +complete()
    }
    class Diagnosis {
        +string diagnosis_text
        +bool is_primary
    }
    class Prescription {
        +bool is_locked
        +generatePdf()
    }
    class PrescriptionItem {
        +string dosage
        +int duration_days
    }
    class Medicine {
        +string name
        +string form
    }
    class Invoice {
        +string invoice_number
        +decimal total
        +string status
        +issue()
    }
    class Payment {
        +decimal amount
        +string method
    }
    class Receipt {
        +string receipt_number
    }

    User "1" --> "0..1" Patient : linked account
    Patient "1" --> "0..*" FamilyMember
    Patient "1" --> "0..*" Appointment
    FamilyMember "1" --> "0..*" Appointment : as subject
    Appointment "1" --> "0..1" QueueToken
    Appointment "1" --> "0..1" Consultation
    Consultation "1" --> "0..*" Diagnosis
    Consultation "1" --> "0..1" Prescription
    Prescription "1" --> "0..*" PrescriptionItem
    PrescriptionItem "0..*" --> "1" Medicine
    Consultation "1" --> "0..1" Invoice
    Invoice "1" --> "0..*" Payment
    Payment "1" --> "0..1" Receipt
```

---

## 8.3 Component Diagram

```mermaid
flowchart TB
    subgraph Presentation
        Jinja[Jinja2 Templates + Vanilla JS]
    end
    subgraph API_Layer["API Layer (FastAPI Routers)"]
        R1[auth.router]
        R2[patients.router]
        R3[appointments.router]
        R4[consultations.router]
        R5[prescriptions.router]
        R6[billing.router]
        R7[reports.router]
        R8[portal.router]
    end
    subgraph Service_Layer["Service Layer (business logic)"]
        S1[auth.services]
        S2[patients.services]
        S3[appointments.services]
        S4[consultations.services]
        S5[prescriptions.services]
        S6[billing.services]
        S7[reports.services]
        S8[portal.services]
        SPDF[pdf_service]
        SAUD[audit_service]
        SFILE[file_service]
    end
    subgraph Data_Layer["Data Layer (SQLAlchemy Models)"]
        DB[(SQLite/Postgres)]
    end

    Jinja --> R1 & R2 & R3 & R4 & R5 & R6 & R7 & R8
    R1 --> S1
    R2 --> S2
    R3 --> S3
    R4 --> S4
    R5 --> S5
    R6 --> S6
    R7 --> S7
    R8 --> S8
    S3 --> S2
    S4 --> S3
    S5 --> S4
    S5 --> SPDF
    S6 --> S4
    S6 --> SPDF
    S7 --> S2
    S7 --> S3
    S7 --> S6
    S8 --> S2
    S8 --> S3
    S8 --> S5
    S8 --> S6
    S1 & S2 & S3 & S4 & S5 & S6 & S8 --> SAUD
    S2 --> SFILE
    S1 & S2 & S3 & S4 & S5 & S6 & S7 & S8 & SPDF & SAUD & SFILE --> DB
```

**Explanation:** This is the same "no cross-module model imports" rule from `02-architecture-tech-stack.md` drawn as a diagram — arrows only ever point from a router to its own service, and between services (never a router calling a foreign service, never a service touching a foreign model).

---

## 8.4 Deployment Diagram

```mermaid
flowchart TB
    subgraph ClinicPC["Clinic Server / PC (V1 single-machine deployment)"]
        subgraph AppServer["Uvicorn/Gunicorn process"]
            FastAPI[FastAPI App]
        end
        SQLiteFile[(doctoros.db — SQLite file)]
        UploadsDir[/app/uploads — local disk/]
        FastAPI --> SQLiteFile
        FastAPI --> UploadsDir
    end

    subgraph Browsers["Client Devices"]
        DoctorPC[Doctor's PC/Tablet]
        ReceptionPC[Reception Desk PC]
        PatientPhone[Patient's Phone/Laptop]
        PublicVisitor[Public Website Visitor]
    end

    DoctorPC -- HTTPS (LAN or internet) --> FastAPI
    ReceptionPC -- HTTPS (LAN) --> FastAPI
    PatientPhone -- HTTPS (internet) --> FastAPI
    PublicVisitor -- HTTPS (internet) --> FastAPI
```

**Explanation:** V1 is a single-server deployment (could be an on-premise clinic PC or a small cloud VM). No load balancer, no separate DB server, no CDN — deliberately minimal since it's one clinic. `10-roadmap-v2-v3.md` describes how this evolves for SaaS scale (Postgres on its own instance, object storage for uploads, multiple app instances behind a load balancer).

---

## 8.5 Package Diagram

```mermaid
flowchart TB
    App[app] --> Core[core]
    App --> Modules[modules]
    App --> Services[services]
    App --> Templates[templates]
    App --> Static[static]
    Modules --> M_auth[auth]
    Modules --> M_users[users]
    Modules --> M_clinic[clinic]
    Modules --> M_website[website]
    Modules --> M_patients[patients]
    Modules --> M_appt[appointments]
    Modules --> M_cons[consultations]
    Modules --> M_rx[prescriptions]
    Modules --> M_bill[billing]
    Modules --> M_rep[reports]
    Modules --> M_portal[portal]
    M_auth -.depends on.-> Core
    M_patients -.depends on.-> Core
    M_appt -.depends on.-> M_patients
    M_cons -.depends on.-> M_appt
    M_rx -.depends on.-> M_cons
    M_bill -.depends on.-> M_cons
    M_portal -.depends on.-> M_patients & M_appt & M_rx & M_bill
```

---

## 8.6 Activity Diagram — Appointment Booking to Checked-In

```mermaid
flowchart TD
    Start([Start]) --> A[Patient/Receptionist selects date]
    A --> B[System fetches available slots]
    B --> C{Slot chosen?}
    C -- No --> B
    C -- Yes --> D[Submit booking]
    D --> E{Slot still free?}
    E -- No --> F[Show conflict error]
    F --> B
    E -- Yes --> G[Create appointment: status=scheduled]
    G --> H{Appointment date = today AND patient present?}
    H -- No --> I[Wait until appointment day]
    H -- Yes --> J[Receptionist clicks Check-In]
    J --> K[Generate queue token]
    K --> L[Appointment status = checked_in]
    L --> End([End])
    I --> J
```

## 8.7 Activity Diagram — Prescription Generation

```mermaid
flowchart TD
    Start([Consultation completed]) --> A[Doctor opens Prescription form]
    A --> B[Search & add medicine]
    B --> C{Medicine found in reference list?}
    C -- No --> D[Add new medicine to reference list]
    D --> E[Set dosage/frequency/duration]
    C -- Yes --> E
    E --> F{More medicines?}
    F -- Yes --> B
    F -- No --> G[Enter advice/instructions]
    G --> H[Click Generate PDF]
    H --> I[System locks prescription]
    I --> J[System renders PDF via ReportLab]
    J --> K[Visit timeline event created]
    K --> End([Doctor downloads/prints PDF])
```

---

## 8.8 State Diagram — Appointment Lifecycle

```mermaid
stateDiagram-v2
    [*] --> scheduled
    scheduled --> checked_in : check-in
    scheduled --> cancelled : cancel
    scheduled --> no_show : missed
    checked_in --> in_consultation : doctor starts consultation
    in_consultation --> completed : consultation completed
    checked_in --> cancelled : cancel (rare, e.g. patient leaves)
    completed --> [*]
    cancelled --> [*]
    no_show --> [*]
```

## 8.9 State Diagram — Invoice Lifecycle

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> issued : issue invoice (locks items)
    issued --> partially_paid : payment recorded, sum < total
    issued --> paid : payment recorded, sum >= total
    partially_paid --> paid : further payment recorded, sum >= total
    issued --> cancelled : cancel (reason required)
    draft --> cancelled : cancel
    paid --> [*]
    cancelled --> [*]
```

## 8.10 State Diagram — Prescription

```mermaid
stateDiagram-v2
    [*] --> unlocked
    unlocked --> unlocked : add/edit/remove item
    unlocked --> locked : generate PDF
    locked --> [*]
```

---

## 8.11 Data Flow Diagrams

### Context Diagram (Level 0)

```mermaid
flowchart LR
    Doctor((Doctor))
    Reception((Receptionist))
    Patient((Patient))
    Admin((Admin))
    System[[DoctorOS]]

    Doctor -- Consultation data, Rx, Diagnoses --> System
    System -- Patient records, Queue, Reports --> Doctor
    Reception -- Patient intake, Appointments, Payments --> System
    System -- Confirmations, Queue status --> Reception
    Patient -- Registration, Bookings --> System
    System -- Prescriptions, Invoices, Confirmations --> Patient
    Admin -- User/Settings config --> System
    System -- Audit logs, Reports --> Admin
```

### Level 1 — Major Processes

```mermaid
flowchart TB
    Doctor((Doctor)); Reception((Receptionist)); Patient((Patient)); Admin((Admin))

    P1[1.0 Manage Patients]
    P2[2.0 Manage Appointments & Queue]
    P3[3.0 Conduct Consultation]
    P4[4.0 Generate Prescription]
    P5[5.0 Manage Billing]
    P6[6.0 Generate Reports]
    P7[7.0 Manage Users & Settings]

    D1[(Patient DB)]
    D2[(Appointment/Queue DB)]
    D3[(Consultation/Diagnosis DB)]
    D4[(Prescription/Medicine DB)]
    D5[(Billing DB)]
    D6[(Audit Log DB)]

    Patient --> P1
    Reception --> P1
    P1 <--> D1

    Patient --> P2
    Reception --> P2
    Doctor --> P2
    P2 <--> D2
    P2 --> D1

    Doctor --> P3
    P3 <--> D3
    P3 --> D2
    P3 --> D1

    Doctor --> P4
    P4 <--> D4
    P4 --> D3

    Reception --> P5
    Doctor --> P5
    Patient --> P5
    P5 <--> D5
    P5 --> D3

    Doctor --> P6
    Reception --> P6
    Admin --> P6
    P6 --> D1 & D2 & D5

    Admin --> P7
    P7 --> D6
    P1 & P2 & P3 & P4 & P5 --> D6
```

### Level 2 — Expansion of Process 4.0 (Generate Prescription)

```mermaid
flowchart TB
    Doctor((Doctor))
    P4_1[4.1 Search/Add Medicine]
    P4_2[4.2 Enter Dosage Instructions]
    P4_3[4.3 Enter Advice]
    P4_4[4.4 Lock & Generate PDF]
    D4a[(Medicine Reference DB)]
    D4b[(Prescription DB)]
    D3[(Consultation DB)]
    D6[(Audit Log DB)]

    Doctor --> P4_1
    P4_1 <--> D4a
    P4_1 --> P4_2
    P4_2 --> D4b
    P4_2 --> P4_3
    P4_3 --> D4b
    P4_3 --> P4_4
    P4_4 --> D4b
    P4_4 --> D3
    P4_4 --> D6
```

**Explanation of DFD conventions used:** circles/actors = external entities, rectangles = processes, open-ended rectangles = data stores (drawn as cylinders here for clarity), arrows = data flows. Every process at Level 1 corresponds directly to a module in `05-modules.md`, and every data store corresponds to a table group in `03-database-schema.md`.
