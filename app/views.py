import os
from datetime import date, datetime
from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.core import security
from app.core.database import get_db
from app.core.config import settings
from app.models.audit_log import AuditLog
from app.modules.auth.models import User, UserRole
from app.modules.consultations.models import Consultation
from app.modules.patients.models import Document
from app.modules.billing.models import Invoice, InvoiceStatus
from app.modules.patients import services as patients_services
from app.modules.appointments import services as appointments_services
from app.modules.consultations import services as consultations_services
from app.modules.prescriptions import services as rx_services
from app.modules.billing import services as billing_services
from app.modules.website import services as website_services
from app.modules.reports import services as reports_services
from app.modules.users import services as users_services
from app.modules.clinic import services as clinic_services

router = APIRouter(tags=["Frontend Views"])
templates = Jinja2Templates(directory="app/templates")

def get_current_user_or_none(request: Request, db: Session = Depends(get_db)) -> User | None:
    try:
        return security.get_current_user(request, db)
    except Exception:
        return None

@router.get("/", response_class=HTMLResponse)
def home_view(request: Request, db: Session = Depends(get_db), current_user: User | None = Depends(get_current_user_or_none)):
    pages = website_services.list_public_pages(db)
    return templates.TemplateResponse(
        request=request,
        name="home.html",
        context={
            "current_user": current_user,
            "pages": pages
        }
    )

@router.get("/login", response_class=HTMLResponse)
def login_view(request: Request, current_user: User | None = Depends(get_current_user_or_none)):
    if current_user:
        if current_user.role == UserRole.PATIENT:
            return RedirectResponse(url="/portal/dashboard")
        return RedirectResponse(url="/dashboard")
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={"current_user": current_user}
    )

@router.get("/register", response_class=HTMLResponse)
def register_view(request: Request, current_user: User | None = Depends(get_current_user_or_none)):
    if current_user:
        return RedirectResponse(url="/")
    return templates.TemplateResponse(
        request=request,
        name="register.html",
        context={"current_user": current_user}
    )

@router.get("/dashboard", response_class=HTMLResponse)
def dashboard_router_view(request: Request, current_user: User | None = Depends(get_current_user_or_none)):
    if not current_user:
        return RedirectResponse(url="/login")
    if current_user.role == UserRole.PATIENT:
        return RedirectResponse(url="/portal/dashboard")
    elif current_user.role == UserRole.DOCTOR:
        return RedirectResponse(url="/doctor/dashboard")
    elif current_user.role == UserRole.RECEPTIONIST:
        return RedirectResponse(url="/reception/dashboard")
    elif current_user.role == UserRole.ADMIN:
        return RedirectResponse(url="/admin/users")
    return RedirectResponse(url="/login")

@router.get("/doctor/dashboard", response_class=HTMLResponse)
def doctor_dashboard_view(request: Request, db: Session = Depends(get_db), current_user: User | None = Depends(get_current_user_or_none)):
    if not current_user or current_user.role != UserRole.DOCTOR:
        return RedirectResponse(url="/login")
        
    queue = appointments_services.get_today_queue(db)
    today = date.today()
    appts = appointments_services.list_appointments(db, acting_user=current_user, appt_date=today)
    
    return templates.TemplateResponse(
        request=request,
        name="doctor_dashboard.html",
        context={
            "current_user": current_user,
            "queue": queue,
            "today_appointments_count": len(appts)
        }
    )

@router.get("/reception/dashboard", response_class=HTMLResponse)
def reception_dashboard_view(request: Request, db: Session = Depends(get_db), current_user: User | None = Depends(get_current_user_or_none)):
    if not current_user or current_user.role != UserRole.RECEPTIONIST:
        return RedirectResponse(url="/login")
        
    today = date.today()
    appts = appointments_services.list_appointments(db, acting_user=current_user, appt_date=today)
    
    return templates.TemplateResponse(
        request=request,
        name="reception_dashboard.html",
        context={
            "current_user": current_user,
            "appointments": appts
        }
    )

@router.get("/patients", response_class=HTMLResponse)
def patients_list_view(request: Request, db: Session = Depends(get_db), current_user: User | None = Depends(get_current_user_or_none)):
    if not current_user or current_user.role not in [UserRole.DOCTOR, UserRole.RECEPTIONIST, UserRole.ADMIN]:
        return RedirectResponse(url="/login")
        
    patients_data = patients_services.list_patients(db, page_size=1000)
    patients = patients_data.get("items", [])
    return templates.TemplateResponse(
        request=request,
        name="patients.html",
        context={
            "current_user": current_user,
            "patients": patients
        }
    )

@router.get("/patients/{id}", response_class=HTMLResponse)
def patient_detail_view(id: int, request: Request, db: Session = Depends(get_db), current_user: User | None = Depends(get_current_user_or_none)):
    if not current_user or current_user.role not in [UserRole.DOCTOR, UserRole.RECEPTIONIST, UserRole.ADMIN]:
        return RedirectResponse(url="/login")
        
    patient = patients_services.get_patient_by_id(db, id)
    history = reports_services.get_patient_visit_history(db, id)
    documents = db.query(Document).filter(Document.patient_id == id).all()
    
    return templates.TemplateResponse(
        request=request,
        name="patient_profile.html",
        context={
            "current_user": current_user,
            "patient": patient,
            "visits": history.get("visits", []),
            "documents": documents
        }
    )

@router.get("/appointments", response_class=HTMLResponse)
def appointments_view(request: Request, db: Session = Depends(get_db), current_user: User | None = Depends(get_current_user_or_none)):
    if not current_user or current_user.role not in [UserRole.DOCTOR, UserRole.RECEPTIONIST, UserRole.ADMIN]:
        return RedirectResponse(url="/login")
        
    appts = appointments_services.list_appointments(db, acting_user=current_user)
    return templates.TemplateResponse(
        request=request,
        name="appointments.html",
        context={
            "current_user": current_user,
            "appointments": appts
        }
    )

@router.get("/queue", response_class=HTMLResponse)
def queue_view(request: Request, db: Session = Depends(get_db), current_user: User | None = Depends(get_current_user_or_none)):
    if not current_user or current_user.role not in [UserRole.DOCTOR, UserRole.RECEPTIONIST]:
        return RedirectResponse(url="/login")
        
    queue = appointments_services.get_today_queue(db)
    return templates.TemplateResponse(
        request=request,
        name="queue.html",
        context={
            "current_user": current_user,
            "queue": queue
        }
    )

@router.get("/consultations/{id}", response_class=HTMLResponse)
def consultation_view(id: int, request: Request, db: Session = Depends(get_db), current_user: User | None = Depends(get_current_user_or_none)):
    if not current_user or current_user.role not in [UserRole.DOCTOR, UserRole.RECEPTIONIST]:
        return RedirectResponse(url="/login")
        
    consultation = consultations_services.get_consultation_by_id(db, acting_user=current_user, consultation_id=id)
    patient = consultation.appointment.patient
    
    return templates.TemplateResponse(
        request=request,
        name="consultation.html",
        context={
            "current_user": current_user,
            "consultation": consultation,
            "patient": patient
        }
    )

@router.get("/prescriptions/{id}", response_class=HTMLResponse)
def prescription_view(id: int, request: Request, db: Session = Depends(get_db), current_user: User | None = Depends(get_current_user_or_none)):
    if not current_user or current_user.role not in [UserRole.DOCTOR, UserRole.RECEPTIONIST]:
        return RedirectResponse(url="/login")
        
    rx = rx_services.get_prescription_by_id(db, acting_user=current_user, rx_id=id)
    return templates.TemplateResponse(
        request=request,
        name="prescription.html",
        context={
            "current_user": current_user,
            "prescription": rx
        }
    )

@router.get("/billing", response_class=HTMLResponse)
def billing_list_view(request: Request, db: Session = Depends(get_db), current_user: User | None = Depends(get_current_user_or_none)):
    if not current_user or current_user.role not in [UserRole.DOCTOR, UserRole.RECEPTIONIST, UserRole.ADMIN]:
        return RedirectResponse(url="/login")
        
    invoices = billing_services.list_invoices(db, acting_user=current_user)
    return templates.TemplateResponse(
        request=request,
        name="billing.html",
        context={
            "current_user": current_user,
            "invoices": invoices
        }
    )

@router.get("/billing/{id}", response_class=HTMLResponse)
def invoice_detail_view(id: int, request: Request, db: Session = Depends(get_db), current_user: User | None = Depends(get_current_user_or_none)):
    if not current_user or current_user.role not in [UserRole.DOCTOR, UserRole.RECEPTIONIST, UserRole.ADMIN]:
        return RedirectResponse(url="/login")
        
    invoice = billing_services.get_invoice_by_id(db, acting_user=current_user, invoice_id=id)
    return templates.TemplateResponse(
        request=request,
        name="invoice_detail.html",
        context={
            "current_user": current_user,
            "invoice": invoice
        }
    )

@router.get("/reports", response_class=HTMLResponse)
def reports_view(request: Request, db: Session = Depends(get_db), current_user: User | None = Depends(get_current_user_or_none)):
    if not current_user or current_user.role not in [UserRole.DOCTOR, UserRole.RECEPTIONIST, UserRole.ADMIN]:
        return RedirectResponse(url="/login")
        
    return templates.TemplateResponse(
        request=request,
        name="reports.html",
        context={"current_user": current_user}
    )

@router.get("/portal/dashboard", response_class=HTMLResponse)
def portal_dashboard_view(request: Request, db: Session = Depends(get_db), current_user: User | None = Depends(get_current_user_or_none)):
    if not current_user or current_user.role != UserRole.PATIENT:
        return RedirectResponse(url="/login")
        
    patient = patients_services.get_patient_by_user_id(db, current_user.id)
    dash_data = reports_services.get_patient_visit_history(db, patient.id)
    
    # Retrieve own & family appointments
    appts = appointments_services.list_patient_appointments(db, current_user.id)
    upcoming = [a for a in appts if a.status.value in ["scheduled", "checked_in"]]
    
    # Fetch uploaded documents
    documents = db.query(Document).filter(Document.patient_id == patient.id).all()
    
    # Fetch unpaid/outstanding invoices
    unpaid_invoices = db.query(Invoice).filter(
        Invoice.patient_id == patient.id,
        Invoice.status != InvoiceStatus.PAID,
        Invoice.status != InvoiceStatus.CANCELLED
    ).all()
    
    # Fetch family members
    family_members = patients_services.list_family_members(db, acting_user=current_user, patient_id=patient.id)
    
    return templates.TemplateResponse(
        request=request,
        name="portal_dashboard.html",
        context={
            "current_user": current_user,
            "dash_data": dash_data,
            "upcoming": upcoming,
            "patient_id": patient.id,
            "patient": patient,
            "documents": documents,
            "unpaid_invoices": unpaid_invoices,
            "family_members": family_members
        }
    )

@router.get("/auth/logout")
def logout_view(response: Response):
    res = RedirectResponse(url="/login")
    res.delete_cookie(key="refresh_token", samesite="strict")
    res.delete_cookie(key="access_token", samesite="strict")
    return res

@router.get("/admin/users", response_class=HTMLResponse)
def admin_users_view(request: Request, db: Session = Depends(get_db), current_user: User | None = Depends(get_current_user_or_none)):
    if not current_user or current_user.role != UserRole.ADMIN:
        return RedirectResponse(url="/login")
        
    staff = users_services.list_staff_users(db)
    return templates.TemplateResponse(
        request=request,
        name="admin_users.html",
        context={
            "current_user": current_user,
            "staff": staff
        }
    )

@router.get("/admin/settings", response_class=HTMLResponse)
def admin_settings_view(request: Request, db: Session = Depends(get_db), current_user: User | None = Depends(get_current_user_or_none)):
    if not current_user or current_user.role != UserRole.ADMIN:
        return RedirectResponse(url="/login")
        
    clinic = clinic_services.get_or_create_clinic(db)
    recent_logs = db.query(AuditLog).order_by(AuditLog.performed_at.desc()).limit(20).all()
    
    # Compile backups list
    backups_dir = os.path.abspath(os.path.join(settings.UPLOAD_DIR, "..", "backups"))
    backups = []
    if os.path.exists(backups_dir):
        for f in os.listdir(backups_dir):
            if f.startswith("doctoros_backup_") and f.endswith(".db"):
                full_path = os.path.join(backups_dir, f)
                stat = os.stat(full_path)
                backups.append({
                    "filename": f,
                    "size_bytes": stat.st_size,
                    "created_at": datetime.fromtimestamp(stat.st_ctime)
                })
        backups.sort(key=lambda x: x["created_at"], reverse=True)
        
    return templates.TemplateResponse(
        request=request,
        name="admin_settings.html",
        context={
            "current_user": current_user,
            "clinic": clinic,
            "recent_logs": recent_logs,
            "backups": backups
        }
    )

@router.get("/doctor/consultations", response_class=HTMLResponse)
def doctor_consultations_view(request: Request, db: Session = Depends(get_db), current_user: User | None = Depends(get_current_user_or_none)):
    if not current_user or current_user.role != UserRole.DOCTOR:
        return RedirectResponse(url="/login")
        
    consultations = db.query(Consultation).order_by(Consultation.started_at.desc()).all()
    return templates.TemplateResponse(
        request=request,
        name="doctor_consultations.html",
        context={
            "current_user": current_user,
            "consultations": consultations
        }
    )
