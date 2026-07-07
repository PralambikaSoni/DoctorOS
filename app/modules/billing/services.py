import os
from datetime import date, datetime
from decimal import Decimal
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import DoctorOSException
from app.modules.auth.models import User, UserRole
from app.modules.clinic.services import get_or_create_clinic
from app.modules.patients.services import get_patient_by_id, get_patient_by_user_id
from app.modules.consultations.models import VisitTimelineEvent, VisitTimelineEventType
from app.modules.billing.models import Invoice, InvoiceItem, Payment, InvoiceStatus, PaymentMethod
from app.modules.billing.schemas import InvoiceCreate, InvoiceUpdate, PaymentCreate
from app.modules.billing import pdf_service
from app.services import audit_service, file_service

def list_invoices(db: Session, acting_user: User, status: InvoiceStatus | None = None, patient_id: int | None = None) -> list[Invoice]:
    db_query = db.query(Invoice)
    
    # R-SEC-01 Patient Data Isolation
    if acting_user.role == UserRole.PATIENT:
        patient = get_patient_by_user_id(db, acting_user.id)
        db_query = db_query.filter(Invoice.patient_id == patient.id)
    else:
        if patient_id:
            db_query = db_query.filter(Invoice.patient_id == patient_id)
            
    if status:
        db_query = db_query.filter(Invoice.status == status)
        
    return db_query.order_by(Invoice.invoice_date.desc()).all()

def get_invoice_by_id(db: Session, acting_user: User, invoice_id: int) -> Invoice:
    invoice = db.query(Invoice).filter(Invoice.id == invoice_id).first()
    if not invoice:
        raise DoctorOSException(
            code="INVOICE_NOT_FOUND",
            message=f"Invoice with ID {invoice_id} not found.",
            status_code=404
        )
        
    # Check isolation
    if acting_user.role == UserRole.PATIENT:
        patient = get_patient_by_user_id(db, acting_user.id)
        if invoice.patient_id != patient.id:
            raise DoctorOSException(
                code="FORBIDDEN",
                message="Access denied: patient data isolation check failed.",
                status_code=403
            )
            
    return invoice

def create_invoice(db: Session, staff_id: int, schema: InvoiceCreate) -> Invoice:
    # 1. Verify Patient exists
    get_patient_by_id(db, schema.patient_id)
    
    # 2. Sequential Invoice Number (R-BILL-02)
    current_year = date.today().year
    prefix = f"INV-{current_year}-"
    
    # Count invoices starting with prefix
    count = db.query(Invoice).filter(Invoice.invoice_number.like(f"{prefix}%")).count()
    next_num = count + 1
    invoice_number = f"{prefix}{next_num:06d}"
    
    # 3. Compute Totals
    subtotal = Decimal("0.00")
    for item in schema.items:
        subtotal += Decimal(str(item.unit_price)) * item.quantity
        
    total = subtotal - Decimal(str(schema.discount)) + Decimal(str(schema.tax))
    if total < 0:
        total = Decimal("0.00")
        
    # 4. Instantiate Invoice
    invoice = Invoice(
        consultation_id=schema.consultation_id,
        patient_id=schema.patient_id,
        invoice_number=invoice_number,
        invoice_date=date.today(),
        subtotal=subtotal,
        discount=schema.discount,
        tax=schema.tax,
        total=total,
        amount_paid=Decimal("0.00"),
        status=InvoiceStatus.DRAFT
    )
    db.add(invoice)
    db.commit()
    db.refresh(invoice)
    
    # 5. Save Items
    for item in schema.items:
        item_price = Decimal(str(item.unit_price)) * item.quantity
        inv_item = InvoiceItem(
            invoice_id=invoice.id,
            description=item.description,
            quantity=item.quantity,
            unit_price=item.unit_price,
            total_price=item_price
        )
        db.add(inv_item)
        
    db.commit()
    db.refresh(invoice)
    
    audit_service.log_action(
        db=db,
        user_id=staff_id,
        action="invoice.create",
        entity_type="invoice",
        entity_id=invoice.id,
        details={"invoice_number": invoice.invoice_number}
    )
    
    return invoice

def update_invoice(db: Session, staff_id: int, invoice_id: int, schema: InvoiceUpdate) -> Invoice:
    dummy_staff = User(id=staff_id, role=UserRole.RECEPTIONIST)
    invoice = get_invoice_by_id(db, dummy_staff, invoice_id)
    
    # 1. Enforce item edits lock (R-BILL-01)
    if invoice.status != InvoiceStatus.DRAFT:
        raise DoctorOSException(
            code="INVOICE_LOCKED",
            message="Cannot modify invoice: item edits are locked once issued.",
            status_code=400
        )
        
    # 2. Modify discount & tax
    if schema.discount is not None:
        invoice.discount = schema.discount
    if schema.tax is not None:
        invoice.tax = schema.tax
        
    # 3. Modify items if provided
    if schema.items is not None:
        # Delete existing lines
        db.query(InvoiceItem).filter(InvoiceItem.invoice_id == invoice_id).delete()
        
        subtotal = Decimal("0.00")
        for item in schema.items:
            item_price = Decimal(str(item.unit_price)) * item.quantity
            subtotal += item_price
            inv_item = InvoiceItem(
                invoice_id=invoice.id,
                description=item.description,
                quantity=item.quantity,
                unit_price=item.unit_price,
                total_price=item_price
            )
            db.add(inv_item)
        invoice.subtotal = subtotal
        
    # Recalculate total
    invoice.total = invoice.subtotal - invoice.discount + invoice.tax
    if invoice.total < 0:
        invoice.total = Decimal("0.00")
        
    db.commit()
    db.refresh(invoice)
    
    audit_service.log_action(
        db=db,
        user_id=staff_id,
        action="invoice.update",
        entity_type="invoice",
        entity_id=invoice_id,
        details={"total": str(invoice.total)}
    )
    
    return invoice

def issue_invoice(db: Session, staff_id: int, invoice_id: int) -> Invoice:
    dummy_staff = User(id=staff_id, role=UserRole.RECEPTIONIST)
    invoice = get_invoice_by_id(db, dummy_staff, invoice_id)
    
    if invoice.status != InvoiceStatus.DRAFT:
        return invoice
        
    # 1. Set issued status
    invoice.status = InvoiceStatus.ISSUED
    
    # 2. Trigger ReportLab PDF Generation
    clinic = get_or_create_clinic(db)
    patient = invoice.patient
    filename = f"invoice_{invoice_id}.pdf"
    rel_path = f"invoices/{filename}"
    abs_pdf_path = os.path.abspath(os.path.join(settings.UPLOAD_DIR, rel_path))
    
    pdf_service.generate_invoice_pdf(
        pdf_path=abs_pdf_path,
        clinic=clinic,
        invoice=invoice,
        patient=patient,
        items=invoice.items,
        payments=invoice.payments
    )
    
    invoice.pdf_path = rel_path
    
    # 3. Emit VisitTimelineEvent log
    timeline_event = VisitTimelineEvent(
        patient_id=invoice.patient_id,
        event_type=VisitTimelineEventType.INVOICE,
        reference_id=invoice_id,
        event_date=datetime.utcnow(),
        summary=f"Invoice {invoice.invoice_number} issued for Rs. {invoice.total:.2f}."
    )
    db.add(timeline_event)
    db.commit()
    db.refresh(invoice)
    
    audit_service.log_action(
        db=db,
        user_id=staff_id,
        action="invoice.issue",
        entity_type="invoice",
        entity_id=invoice_id,
        details={"invoice_number": invoice.invoice_number}
    )
    
    return invoice

def record_payment(db: Session, staff_id: int, invoice_id: int, schema: PaymentCreate) -> Payment:
    dummy_staff = User(id=staff_id, role=UserRole.RECEPTIONIST)
    invoice = get_invoice_by_id(db, dummy_staff, invoice_id)
    
    # 1. Prevent payments on draft or cancelled invoices
    if invoice.status in (InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED):
        raise DoctorOSException(
            code="INVALID_STATE",
            message=f"Cannot record payment for a {invoice.status.value} invoice. Issue it first.",
            status_code=400
        )
        
    # 2. Overpayment protection (R-BILL-04)
    expected_paid = invoice.amount_paid + Decimal(str(schema.amount))
    if expected_paid > invoice.total:
        raise DoctorOSException(
            code="OVERPAYMENT_LIMIT",
            message=f"Payment of Rs. {schema.amount:.2f} exceeds outstanding balance of Rs. {(invoice.total - invoice.amount_paid):.2f}.",
            status_code=400
        )
        
    # 3. Create Payment record
    payment = Payment(
        invoice_id=invoice_id,
        amount=schema.amount,
        payment_method=schema.payment_method,
        reference_note=schema.reference_note,
        recorded_by_user_id=staff_id,
        recorded_at=datetime.utcnow()
    )
    db.add(payment)
    
    # 4. Advance payment details
    invoice.amount_paid = expected_paid
    if invoice.amount_paid == invoice.total:
        invoice.status = InvoiceStatus.PAID
    else:
        invoice.status = InvoiceStatus.PARTIALLY_PAID
        
    # 5. Emit Patient timeline event
    timeline_event = VisitTimelineEvent(
        patient_id=invoice.patient_id,
        event_type=VisitTimelineEventType.INVOICE,
        reference_id=invoice_id,
        event_date=datetime.utcnow(),
        summary=f"Payment of Rs. {schema.amount:.2f} received via {schema.payment_method.value.upper()}."
    )
    db.add(timeline_event)
    
    db.commit()
    db.refresh(invoice)
    db.refresh(payment)
    
    # 6. Regenerate PDF to capture payment details
    clinic = get_or_create_clinic(db)
    abs_pdf_path = os.path.abspath(os.path.join(settings.UPLOAD_DIR, invoice.pdf_path))
    pdf_service.generate_invoice_pdf(
        pdf_path=abs_pdf_path,
        clinic=clinic,
        invoice=invoice,
        patient=invoice.patient,
        items=invoice.items,
        payments=invoice.payments
    )
    
    audit_service.log_action(
        db=db,
        user_id=staff_id,
        action="payment.record",
        entity_type="payment",
        entity_id=payment.id,
        details={"amount": str(payment.amount), "invoice_id": invoice_id}
    )
    
    return payment

def cancel_invoice(db: Session, staff_id: int, invoice_id: int) -> Invoice:
    dummy_staff = User(id=staff_id, role=UserRole.RECEPTIONIST)
    invoice = get_invoice_by_id(db, dummy_staff, invoice_id)
    
    if invoice.status == InvoiceStatus.PAID:
        raise DoctorOSException(
            code="INVALID_STATE",
            message="Cannot cancel a fully paid invoice.",
            status_code=400
        )
        
    invoice.status = InvoiceStatus.CANCELLED
    db.commit()
    db.refresh(invoice)
    
    audit_service.log_action(
        db=db,
        user_id=staff_id,
        action="invoice.cancel",
        entity_type="invoice",
        entity_id=invoice_id,
        details={"status": "cancelled"}
    )
    
    return invoice

def get_invoice_pdf_stream_path(db: Session, acting_user: User, invoice_id: int) -> str:
    invoice = get_invoice_by_id(db, acting_user, invoice_id)
    if not invoice.pdf_path:
        if acting_user.role in (UserRole.DOCTOR, UserRole.RECEPTIONIST):
            invoice = issue_invoice(db, staff_id=acting_user.id, invoice_id=invoice_id)
        else:
            raise DoctorOSException(
                code="PDF_NOT_FOUND",
                message="Invoice PDF has not been generated yet.",
                status_code=404
            )
            
    return file_service.get_upload_path(invoice.pdf_path)
