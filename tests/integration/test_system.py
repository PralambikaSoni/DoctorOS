import os
import pytest
from datetime import date
from app.core import security
from app.modules.auth.models import User, UserRole
from app.modules.patients.models import Patient
from app.modules.patients.services import create_patient
from app.modules.patients.schemas import PatientCreate

def test_audit_logs_query_and_role_locks(client, db_session):
    # Seed Admin, Doctor, Receptionist
    admin = User(email="admin@test.com", hashed_password="pwd", role=UserRole.ADMIN, full_name="Admin", is_active=True)
    doc = User(email="doc@test.com", hashed_password="pwd", role=UserRole.DOCTOR, full_name="Doctor", is_active=True)
    recep = User(email="recep@test.com", hashed_password="pwd", role=UserRole.RECEPTIONIST, full_name="Recep", is_active=True)
    db_session.add_all([admin, doc, recep])
    db_session.commit()
    
    admin_token = security.create_access_token(subject=admin.id, role="admin")
    doc_token = security.create_access_token(subject=doc.id, role="doctor")
    recep_token = security.create_access_token(subject=recep.id, role="receptionist")
    
    # 1. Trigger an action that creates an audit log entry (create patient)
    p_schema = PatientCreate(
        full_name="Audit Patient",
        date_of_birth=date(1990, 1, 1),
        phone="1234567890"
    )
    create_patient(db_session, staff_id=recep.id, schema=p_schema)
    
    # 2. Receptionist tries to read audit logs -> Fails with 403
    response = client.get("/api/v1/audit-logs", headers={"Authorization": f"Bearer {recep_token}"})
    assert response.status_code == 403
    
    # 3. Admin reads audit logs -> Succeeds, lists the patient.create log entry
    response = client.get("/api/v1/audit-logs", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 1
    actions = [item["action"] for item in data["items"]]
    assert "patient.create" in actions

def test_database_backup_and_recovery(client, db_session):
    admin = User(email="admin@test.com", hashed_password="pwd", role=UserRole.ADMIN, full_name="Admin", is_active=True)
    recep = User(email="recep@test.com", hashed_password="pwd", role=UserRole.RECEPTIONIST, full_name="Recep", is_active=True)
    db_session.add_all([admin, recep])
    db_session.commit()
    
    admin_token = security.create_access_token(subject=admin.id, role="admin")
    recep_token = security.create_access_token(subject=recep.id, role="receptionist")
    
    # 1. Receptionist tries to trigger backup -> Fails with 403
    response = client.post("/api/v1/system/backup", headers={"Authorization": f"Bearer {recep_token}"})
    assert response.status_code == 403
    
    # 2. Admin triggers manual database backup -> Succeeds
    response = client.post("/api/v1/system/backup", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 201
    backup_data = response.json()
    assert backup_data["status"] == "success"
    filename = backup_data["filename"]
    assert filename.startswith("doctoros_backup_")
    
    # 3. Admin lists backups -> The new backup appears
    response = client.get("/api/v1/system/backups", headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 200
    backups_list = response.json()["backups"]
    filenames = [b["filename"] for b in backups_list]
    assert filename in filenames
    
    # Clean up generated backup file
    backups_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "backups"))
    target_file = os.path.join(backups_dir, filename)
    if os.path.exists(target_file):
        os.remove(target_file)
