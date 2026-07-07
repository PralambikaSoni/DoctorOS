from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core import security
from app.core.database import get_db
from app.modules.auth.models import User
from app.modules.prescriptions import services
from app.modules.prescriptions.schemas import (
    MedicineCreate, MedicineResponse,
    PrescriptionCreate, PrescriptionUpdate, PrescriptionResponse,
    PrescriptionItemCreate, PrescriptionItemResponse
)

router = APIRouter(tags=["Prescriptions & Medicines"])

# ----------------- Medicine References -----------------

@router.get("/medicines", response_model=list[MedicineResponse])
def get_medicines_list(
    q: str | None = Query(None, description="Search medicines by name or generic name"),
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor"))
):
    """Retrieves list of active medicines. Doctor only."""
    return services.search_medicines(db, query=q)

@router.post("/medicines", response_model=MedicineResponse, status_code=status.HTTP_201_CREATED)
def register_new_medicine(
    payload: MedicineCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor"))
):
    """Registers a new medicine into the master clinical reference database. Doctor only."""
    return services.create_medicine(db, doctor_id=current_user.id, schema=payload)

# ----------------- Prescription Endpoints -----------------

@router.post("/prescriptions", response_model=PrescriptionResponse, status_code=status.HTTP_201_CREATED)
def create_consultation_prescription(
    payload: PrescriptionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor"))
):
    """Creates a new prescription record for a consultation. Doctor only."""
    return services.create_prescription(db, doctor_id=current_user.id, schema=payload)

@router.get("/prescriptions/{id}", response_model=PrescriptionResponse)
def get_prescription(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user)
):
    """Retrieves prescription details. Patient isolation checks applied."""
    return services.get_prescription_by_id(db, acting_user=current_user, rx_id=id)

@router.put("/prescriptions/{id}", response_model=PrescriptionResponse)
def update_prescription_advice(
    id: int,
    payload: PrescriptionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor"))
):
    """Updates general instructions or advice (blocked if R-RX-01 locked). Doctor only."""
    return services.update_prescription(db, doctor_id=current_user.id, rx_id=id, schema=payload)

@router.post("/prescriptions/{id}/items", response_model=PrescriptionItemResponse, status_code=status.HTTP_201_CREATED)
def add_item_to_prescription(
    id: int,
    payload: PrescriptionItemCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor"))
):
    """Adds a medicine item to the prescription (blocked if locked). Doctor only."""
    return services.add_prescription_item(db, doctor_id=current_user.id, rx_id=id, schema=payload)

@router.delete("/prescriptions/{id}/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_item_from_prescription(
    id: int,
    item_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor"))
):
    """Deletes a medicine item from the prescription (blocked if locked). Doctor only."""
    services.delete_prescription_item(db, doctor_id=current_user.id, rx_id=id, item_id=item_id)
    return

# ----------------- PDF Generation & Downloads -----------------

@router.post("/prescriptions/{id}/generate-pdf", response_model=PrescriptionResponse)
def compile_prescription_pdf(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor"))
):
    """Generates the printable PDF and locks the prescription permanently (R-RX-01). Doctor only."""
    return services.generate_prescription_pdf_file(db, doctor_id=current_user.id, rx_id=id)

@router.get("/prescriptions/{id}/pdf")
def download_prescription_pdf(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.get_current_user)
):
    """Downloads/streams the generated PDF prescription securely. Patient data isolation applies."""
    abs_path = services.get_prescription_pdf_stream_path(db, acting_user=current_user, rx_id=id)
    return FileResponse(
        path=abs_path,
        filename=f"prescription_{id}.pdf",
        media_type="application/pdf"
    )
