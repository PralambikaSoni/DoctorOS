from datetime import date, datetime
from decimal import Decimal
from pydantic import BaseModel, Field
from app.modules.billing.models import InvoiceStatus, PaymentMethod

# InvoiceItem schemas
class InvoiceItemCreate(BaseModel):
    description: str = Field(..., min_length=1, max_length=255)
    quantity: int = Field(1, ge=1)
    unit_price: Decimal = Field(..., ge=0)

class InvoiceItemResponse(InvoiceItemCreate):
    id: int
    invoice_id: int
    total_price: Decimal
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }

# Payment schemas
class PaymentCreate(BaseModel):
    amount: Decimal = Field(..., gt=0)
    payment_method: PaymentMethod = PaymentMethod.CASH
    reference_note: str | None = Field(None, max_length=255)

class PaymentResponse(PaymentCreate):
    id: int
    invoice_id: int
    recorded_by_user_id: int | None = None
    recorded_at: datetime

    model_config = {
        "from_attributes": True
    }

# Invoice schemas
class InvoiceCreate(BaseModel):
    patient_id: int
    consultation_id: int | None = None
    discount: Decimal = Field(Decimal("0.00"), ge=0)
    tax: Decimal = Field(Decimal("0.00"), ge=0)
    items: list[InvoiceItemCreate] = []

class InvoiceUpdate(BaseModel):
    discount: Decimal | None = Field(None, ge=0)
    tax: Decimal | None = Field(None, ge=0)
    items: list[InvoiceItemCreate] | None = None

class InvoiceResponse(BaseModel):
    id: int
    consultation_id: int | None = None
    patient_id: int
    invoice_number: str
    invoice_date: date
    subtotal: Decimal
    discount: Decimal
    tax: Decimal
    total: Decimal
    amount_paid: Decimal
    status: InvoiceStatus
    pdf_path: str | None = None
    items: list[InvoiceItemResponse] = []
    payments: list[PaymentResponse] = []
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }
