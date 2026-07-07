import pytest
from app.core import security
from app.modules.auth.models import User, UserRole
from app.modules.website.models import WebsitePage

def test_get_public_pages(client, db_session):
    # Seed pages
    page1 = WebsitePage(slug="home", title="Home", content_html="Home HTML", is_published=True, sort_order=0)
    page2 = WebsitePage(slug="draft", title="Draft", content_html="Draft HTML", is_published=False, sort_order=1)
    db_session.add_all([page1, page2])
    db_session.commit()
    
    # 1. Get navbar links list (should only return published 'home')
    response = client.get("/api/v1/website/pages")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["slug"] == "home"
    
    # 2. Get published page -> success
    response = client.get("/api/v1/website/pages/home")
    assert response.status_code == 200
    assert response.json()["content_html"] == "Home HTML"
    
    # 3. Get draft page -> should fail with 404
    response = client.get("/api/v1/website/pages/draft")
    assert response.status_code == 404

def test_website_admin_crud(client, db_session):
    # Seed Doctor and Admin
    doctor = User(email="doc@test.com", hashed_password="pwd", role=UserRole.DOCTOR, full_name="Doctor", is_active=True)
    admin = User(email="admin@test.com", hashed_password="pwd", role=UserRole.ADMIN, full_name="Admin", is_active=True)
    db_session.add_all([doctor, admin])
    db_session.commit()
    
    doc_token = security.create_access_token(subject=doctor.id, role="doctor")
    admin_token = security.create_access_token(subject=admin.id, role="admin")
    
    # 1. Create page from Admin -> Should fail (403)
    payload = {
        "slug": "contact",
        "title": "Contact",
        "content_html": "Contact Info",
        "is_published": True,
        "sort_order": 3
    }
    response = client.post("/api/v1/website/pages", json=payload, headers={"Authorization": f"Bearer {admin_token}"})
    assert response.status_code == 403
    
    # 2. Create page from Doctor -> Should succeed (201)
    response = client.post("/api/v1/website/pages", json=payload, headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 201
    page_id = response.json()["id"]
    
    # 3. Get all pages (admin view) from Doctor -> Should return the page
    response = client.get("/api/v1/website/pages/admin", headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 200
    assert len(response.json()) == 1
    
    # 4. Update page from Doctor -> Should succeed
    update_payload = {"title": "Contact Us"}
    response = client.put(f"/api/v1/website/pages/{page_id}", json=update_payload, headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 200
    assert response.json()["title"] == "Contact Us"
    
    # 5. Delete page from Doctor -> Should succeed
    response = client.delete(f"/api/v1/website/pages/{page_id}", headers={"Authorization": f"Bearer {doc_token}"})
    assert response.status_code == 204
