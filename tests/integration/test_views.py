import pytest
from app.core import security
from app.modules.auth.models import User, UserRole

def test_public_views_render(client):
    # Test Home Page
    response = client.get("/")
    assert response.status_code == 200
    assert "Meet Dr. Anoop Sharma" in response.text
    
    # Test Login Page
    response = client.get("/login")
    assert response.status_code == 200
    assert "Welcome Back" in response.text
    
    # Test Register Page
    response = client.get("/register")
    assert response.status_code == 200
    assert "Patient Registration" in response.text

def test_protected_dashboard_redirects_and_renders(client, db_session):
    # 1. Access dashboard without cookies -> Redirects to /login (FastAPI response status 307 or 302)
    response = client.get("/dashboard", follow_redirects=False)
    assert response.status_code in [302, 307]
    assert response.headers.get("location") == "/login"
    
    # 2. Seed a Doctor user
    doc = User(email="doc_view@test.com", hashed_password="pwd", role=UserRole.DOCTOR, full_name="Dr. Anoop", is_active=True)
    db_session.add(doc)
    db_session.commit()
    
    # Generate token
    token = security.create_access_token(subject=doc.id, role="doctor")
    
    # Set access_token cookie in client
    client.cookies.set("access_token", token)
    
    # 3. Access dashboard with cookie -> Renders dashboard successfully (200 OK)
    response = client.get("/doctor/dashboard")
    assert response.status_code == 200
    assert "Doctor Workspace" in response.text
    assert "Waiting Queue" in response.text
