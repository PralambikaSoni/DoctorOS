import pytest
import os
from decimal import Decimal
from datetime import date
from app.core import security
from app.modules.auth.models import User, UserRole
from app.modules.patients.models import Patient
from app.modules.billing.models import Invoice, InvoiceItem, Payment, InvoiceStatus

def test_invoice_lifecycle_locks_and_payments(client, db_session):
    # Seed Receptionist, Patient A, Patient B
    recep = User(email="recep@test.com", hashed_password="pwd", role=UserRole.RECEPTIONIST, full_name="Alice Recep", is_active=True)
    pat_a_user = User(email="pata@test.com", hashed_password="pwd", role=UserRole.PATIENT, full_name="Alice Smith", is_active=True)
    pat_b_user = User(email="patb@test.com", hashed_password="pwd", role=UserRole.PATIENT, full_name="Bob Jones", is_active=True)
    db_session.add_all([recep, pat_a_user, pat_b_user])
    db_session.commit()
    
    p_a = Patient(user_id=pat_a_user.id, full_name="Alice Smith", phone="1234567890", is_active=True)
    p_b = Patient(user_id=pat_b_user.id, full_name="Bob Jones", phone="0987654321", is_active=True)
    db_session.add_all([p_a, p_b])
    db_session.commit()
    
    recep_token = security.create_access_token(subject=recep.id, role="receptionist")
    pat_a_token = security.create_access_token(subject=pat_a_user.id, role="patient")
    pat_b_token = security.create_access_token(subject=pat_b_user.id, role="patient")
    
    # 1. Receptionist creates a draft invoice for Patient A
    inv_payload = {
        "patient_id": p_a.id,
        "discount": "100.00",
        "tax": "50.00",
        "items": [
            {
                "description": "Consultation Fee",
                "quantity": 1,
                "unit_price": "500.00"
            },
            {
                "description": "Lab Tests",
                "quantity": 2,
                "unit_price": "300.00"
            }
        ]
    }
    response = client.post("/api/v1/billing/invoices", json=inv_payload, headers={"Authorization": f"Bearer {recep_token}"})
    assert response.status_code == 201
    data = response.json()
    inv_id = data["id"]
    
    # Verify calculations: subtotal = 500 + 600 = 1100. total = 1100 - 100 + 50 = 1050
    assert float(data["subtotal"]) == 1100.0
    assert float(data["total"]) == 1050.0
    assert data["status"] == "draft"
    assert f"INV-{date.today().year}-" in data["invoice_number"]
    
    # 2. Sequential check: create second invoice and verify number increments sequential suffix
    response2 = client.post("/api/v1/billing/invoices", json=inv_payload, headers={"Authorization": f"Bearer {recep_token}"})
    assert response2.status_code == 201
    assert response2.json()["invoice_number"] != data["invoice_number"]
    
    # 3. Update line items during draft status -> Success
    update_payload = {
        "discount": "50.00",
        "items": [
            {
                "description": "Consultation Fee Only",
                "quantity": 1,
                "unit_price": "600.00"
            }
        ]
    }
    response = client.put(f"/api/v1/billing/invoices/{inv_id}", json=update_payload, headers={"Authorization": f"Bearer {recep_token}"})
    assert response.status_code == 200
    updated_data = response.json()
    assert float(updated_data["subtotal"]) == 600.0
    assert float(updated_data["total"]) == 600.0 # 600 - 50 (discount) + 50 (tax remains from before) = 600
    
    # 4. Patient B tries to view Alice's draft invoice (R-SEC-01 Patient Isolation) -> Fails with 403
    response = client.get(f"/api/v1/billing/invoices/{inv_id}", headers={"Authorization": f"Bearer {pat_b_token}"})
    assert response.status_code == 403
    
    # 5. Issue draft invoice -> Locks items and generates PDF (R-BILL-03)
    response = client.put(f"/api/v1/billing/invoices/{inv_id}/issue", headers={"Authorization": f"Bearer {recep_token}"})
    assert response.status_code == 200
    assert response.json()["status"] == "issued"
    assert response.json()["pdf_path"] is not None
    
    # 6. Try to update issued invoice -> Fails with 400 INVOICE_LOCKED (R-BILL-01)
    response = client.put(f"/api/v1/billing/invoices/{inv_id}", json=update_payload, headers={"Authorization": f"Bearer {recep_token}"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVOICE_LOCKED"
    
    # 7. Record payment exceeding total balance -> Fails with 400 OVERPAYMENT_LIMIT
    pay_payload = {
        "amount": "800.00",
        "payment_method": "upi",
        "reference_note": "TXN12345"
    }
    response = client.post(f"/api/v1/billing/invoices/{inv_id}/payments", json=pay_payload, headers={"Authorization": f"Bearer {recep_token}"})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "OVERPAYMENT_LIMIT"
    
    # 8. Record partial payment -> Moves status to partially_paid
    partial_pay = {
        "amount": "400.00",
        "payment_method": "cash"
    }
    response = client.post(f"/api/v1/billing/invoices/{inv_id}/payments", json=partial_pay, headers={"Authorization": f"Bearer {recep_token}"})
    assert response.status_code == 201
    
    # Check invoice status is partially paid
    response = client.get(f"/api/v1/billing/invoices/{inv_id}", headers={"Authorization": f"Bearer {recep_token}"})
    assert response.json()["status"] == "partially_paid"
    assert float(response.json()["amount_paid"]) == 400.0
    
    # 9. Record remaining payment -> Moves status to paid
    final_pay = {
        "amount": "200.00",
        "payment_method": "upi"
    }
    response = client.post(f"/api/v1/billing/invoices/{inv_id}/payments", json=final_pay, headers={"Authorization": f"Bearer {recep_token}"})
    assert response.status_code == 201
    
    response = client.get(f"/api/v1/billing/invoices/{inv_id}", headers={"Authorization": f"Bearer {recep_token}"})
    assert response.json()["status"] == "paid"
    assert float(response.json()["amount_paid"]) == 600.0
    
    # Clean up generated PDF file
    inv_obj = db_session.query(Invoice).filter(Invoice.id == inv_id).first()
    if inv_obj and inv_obj.pdf_path:
        from app.services import file_service
        abs_path = file_service.get_upload_path(inv_obj.pdf_path)
        if os.path.exists(abs_path):
            os.remove(abs_path)
