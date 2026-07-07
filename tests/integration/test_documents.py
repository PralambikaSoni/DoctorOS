import io
import pytest
from app.core import security
from app.modules.auth.models import User, UserRole
from app.modules.patients.models import Patient

def test_document_upload_download_and_deletion(client, db_session):
    # Seed 2 Patients and 1 Doctor
    u1 = User(email="pat1@test.com", hashed_password="pwd", role=UserRole.PATIENT, full_name="Patient One", is_active=True)
    u2 = User(email="pat2@test.com", hashed_password="pwd", role=UserRole.PATIENT, full_name="Patient Two", is_active=True)
    doc_user = User(email="doc@test.com", hashed_password="pwd", role=UserRole.DOCTOR, full_name="Doc", is_active=True)
    db_session.add_all([u1, u2, doc_user])
    db_session.commit()
    
    p1 = Patient(user_id=u1.id, full_name="Patient One", phone="1111111111", is_active=True)
    p2 = Patient(user_id=u2.id, full_name="Patient Two", phone="2222222222", is_active=True)
    db_session.add_all([p1, p2])
    db_session.commit()
    
    t1 = security.create_access_token(subject=u1.id, role="patient")
    t2 = security.create_access_token(subject=u2.id, role="patient")
    doc_token = security.create_access_token(subject=doc_user.id, role="doctor")
    
    # 1. Patient 1 uploads a document to their profile -> Success (201)
    file_content = b"sample medical report pdf content"
    file = ("report.pdf", io.BytesIO(file_content), "application/pdf")
    
    response = client.post(
        f"/api/v1/patients/{p1.id}/documents?category=lab_report",
        files={"file": file},
        headers={"Authorization": f"Bearer {t1}"}
    )
    assert response.status_code == 201
    doc_id = response.json()["id"]
    
    # 2. Patient 2 tries to upload a document to Patient 1's profile -> Forbidden (403)
    file = ("report.pdf", io.BytesIO(file_content), "application/pdf")
    response = client.post(
        f"/api/v1/patients/{p1.id}/documents?category=lab_report",
        files={"file": file},
        headers={"Authorization": f"Bearer {t2}"}
    )
    assert response.status_code == 403
    
    # 3. Patient 1 streams/downloads their own file -> Success (200)
    response = client.get(f"/api/v1/files/{doc_id}", headers={"Authorization": f"Bearer {t1}"})
    assert response.status_code == 200
    assert response.content == file_content
    
    # 4. Patient 2 tries to download Patient 1's file -> Forbidden (403)
    response = client.get(f"/api/v1/files/{doc_id}", headers={"Authorization": f"Bearer {t2}"})
    assert response.status_code == 403
    
    # 5. Doctor streams Patient 1's file -> Success (200)
    response = client.get(f"/api/v1/files/{doc_id}", headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 200
    assert response.content == file_content
    
    # 6. Patient 1 tries to delete their document (not allowed for patients in V1 - staff only) -> Forbidden (403)
    response = client.delete(f"/api/v1/patients/{p1.id}/documents/{doc_id}", headers={"Authorization": f"Bearer {t1}"})
    assert response.status_code == 403
    
    # 7. Doctor deletes the document -> Success (204)
    response = client.delete(f"/api/v1/patients/{p1.id}/documents/{doc_id}", headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 204
    
    # 8. Download deleted file -> File Not Found (404)
    response = client.get(f"/api/v1/files/{doc_id}", headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 404
