import pytest
from app.core import security
from app.modules.auth.models import User, UserRole
from app.modules.patients.models import Patient, FamilyMember

def test_family_member_crud_and_isolation(client, db_session):
    # Seed 2 Patients and 1 Doctor
    u1 = User(email="pat1@test.com", hashed_password="pwd", role=UserRole.PATIENT, full_name="Patient One", is_active=True)
    u2 = User(email="pat2@test.com", hashed_password="pwd", role=UserRole.PATIENT, full_name="Patient Two", is_active=True)
    db_session.add_all([u1, u2])
    db_session.commit()
    
    p1 = Patient(user_id=u1.id, full_name="Patient One", phone="1111111111", is_active=True)
    p2 = Patient(user_id=u2.id, full_name="Patient Two", phone="2222222222", is_active=True)
    db_session.add_all([p1, p2])
    db_session.commit()
    
    t1 = security.create_access_token(subject=u1.id, role="patient")
    t2 = security.create_access_token(subject=u2.id, role="patient")
    
    # 1. Patient 1 adds a family member to their profile -> Success
    payload = {
        "full_name": "Timmy One",
        "gender": "male",
        "relationship": "Son",
        "known_allergies": "Peanuts"
    }
    response = client.post(f"/api/v1/patients/{p1.id}/family-members", json=payload, headers={"Authorization": f"Bearer {t1}"})
    assert response.status_code == 201
    fm_id = response.json()["id"]
    
    # 2. Patient 2 tries to add a family member under Patient 1 -> Forbidden (403)
    response = client.post(f"/api/v1/patients/{p1.id}/family-members", json=payload, headers={"Authorization": f"Bearer {t2}"})
    assert response.status_code == 403
    
    # 3. Patient 1 updates their family member's allergies -> Success
    update_payload = {"known_allergies": "None"}
    response = client.put(
        f"/api/v1/patients/{p1.id}/family-members/{fm_id}",
        json=update_payload,
        headers={"Authorization": f"Bearer {t1}"}
    )
    assert response.status_code == 200
    assert response.json()["known_allergies"] == "None"
    
    # 4. Patient 2 tries to update Patient 1's family member -> Forbidden (403)
    response = client.put(
        f"/api/v1/patients/{p1.id}/family-members/{fm_id}",
        json=update_payload,
        headers={"Authorization": f"Bearer {t2}"}
    )
    assert response.status_code == 403
    
    # 5. Patient 1 deletes their family member -> Success (204)
    response = client.delete(f"/api/v1/patients/{p1.id}/family-members/{fm_id}", headers={"Authorization": f"Bearer {t1}"})
    assert response.status_code == 204
