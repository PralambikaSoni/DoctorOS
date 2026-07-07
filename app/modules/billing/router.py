from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core import security
from app.core.database import get_db
from app.modules.auth.models import User
from app.modules.billing import services
from app.modules.billing.schemas import (
    InvoiceCreate, InvoiceUpdate, InvoiceResponse,
    PaymentCreate, PaymentResponse
)

router = APIRouter(tags=["Billing & Invoicing"])

@router.post("/billing/invoices", response_model=InvoiceResponse, status_code=status.HTTP_201_CREATED)
def create_new_invoice(
    payload: InvoiceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor", "receptionist"))
):
    """Creates a draft invoice for patient consultation or procedures. Staff only."""
    return services.create_invoice(db, staff_id=current_user.id, schema=payload)

@router.get("/billing/invoices", response_model=list[InvoiceResponse])
def get_invoices(
    patient_id: int | None = Query(None, description="Filter invoices by patient ID"),
    status: str | None = Query(None, description="Filter invoices by status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user)
):
    """Retrieves list of invoices. Patients are restricted to their own entries."""
    return services.list_invoices(db, acting_user=current_user, status=status, patient_id=patient_id)

@router.get("/billing/invoices/{id}", response_model=InvoiceResponse)
def get_invoice_details(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user)
):
    """Retrieves full details of a specific invoice. Owner checks apply."""
    return services.get_invoice_by_id(db, acting_user=current_user, invoice_id=id)

@router.put("/billing/invoices/{id}", response_model=InvoiceResponse)
def update_draft_invoice(
    id: int,
    payload: InvoiceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor", "receptionist"))
):
    """Updates line items, discount, or tax for draft invoices (blocked once issued, R-BILL-01). Staff only."""
    return services.update_invoice(db, staff_id=current_user.id, invoice_id=id, schema=payload)

@router.put("/billing/invoices/{id}/issue", response_model=InvoiceResponse)
def issue_draft_invoice(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor", "receptionist"))
):
    """Issues the invoice, locking edits and generating the Canva-styled PDF (R-BILL-03). Staff only."""
    return services.issue_invoice(db, staff_id=current_user.id, invoice_id=id)

@router.put("/billing/invoices/{id}/cancel", response_model=InvoiceResponse)
def cancel_active_invoice(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor", "receptionist"))
):
    """Cancels the invoice (allowed only if not fully paid). Staff only."""
    return services.cancel_invoice(db, staff_id=current_user.id, invoice_id=id)

@router.post("/billing/invoices/{id}/payments", response_model=PaymentResponse, status_code=status.HTTP_201_CREATED)
def record_invoice_payment(
    id: int,
    payload: PaymentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor", "receptionist"))
):
    """Records payment details and updates status (verifies overpayment limits R-BILL-04). Staff only."""
    return services.record_payment(db, staff_id=current_user.id, invoice_id=id, schema=payload)

@router.get("/billing/invoices/{id}/pdf")
def download_invoice_pdf(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user)
):
    """Streams/downloads the compiled Invoice PDF securely. Patient data isolation applies."""
    abs_path = services.get_invoice_pdf_stream_path(db, acting_user=current_user, invoice_id=id)
    return FileResponse(
        path=abs_path,
        filename=f"invoice_{id}.pdf",
        media_type="application/pdf"
    )
