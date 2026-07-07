import os
import sys
from decimal import Decimal
from sqlalchemy.orm import Session

# Add project root directory to path to resolve imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.config import settings
from app.core.database import SessionLocal, Base, engine
from app.core import security
from app.modules.auth.models import User, UserRole
from app.models.audit_log import AuditLog
from app.modules.patients.models import Patient
from app.modules.clinic.models import Clinic, DoctorProfile
from app.modules.website.models import WebsitePage

def seed_database():
    print("Initializing database tables...")
    # Import app to trigger loading of all domain models into Base.metadata
    from app.main import app
    # Generate tables on database directly
    Base.metadata.create_all(bind=engine)
    
    db: Session = SessionLocal()
    try:
        # 1. Seed Admin User
        print("Checking for admin seed account...")
        admin_email = settings.SEED_ADMIN_EMAIL
        admin_user = db.query(User).filter(User.email == admin_email).first()
        if not admin_user:
            print(f"Creating Admin user: {admin_email}...")
            admin_user = User(
                email=admin_email,
                hashed_password=security.get_password_hash(settings.SEED_ADMIN_PASSWORD),
                role=UserRole.ADMIN,
                full_name="System Administrator",
                is_active=True
            )
            db.add(admin_user)
            db.commit()
            print("Admin user created successfully.")
        else:
            print("Admin user already exists.")

        # 2. Seed Doctor User
        print("Checking for doctor seed account...")
        doctor_email = settings.SEED_DOCTOR_EMAIL
        doctor_user = db.query(User).filter(User.email == doctor_email).first()
        if not doctor_user:
            print(f"Creating Doctor user: {doctor_email}...")
            doctor_user = User(
                email=doctor_email,
                hashed_password=security.get_password_hash(settings.SEED_DOCTOR_PASSWORD),
                role=UserRole.DOCTOR,
                full_name="Dr. Anoop Sharma",
                phone="+91 9423680792",
                is_active=True
            )
            db.add(doctor_user)
            db.commit()
            print("Doctor user created successfully.")
        else:
            print("Doctor user already exists.")

        # 3. Seed Clinic Profile (Canva Template details)
        print("Checking for clinic profile...")
        clinic = db.query(Clinic).filter(Clinic.id == 1).first()
        if not clinic:
            print("Creating default Clinic Profile (Dr. Anoop Sharma Clinic)...")
            clinic = Clinic(
                id=1,
                name="Dr. Anoop Sharma Clinic",
                address="Swastik Apartment, Wardhaman Nagar, Nagpur",
                phone="+91 9423680792",
                email="dranoop06@gmail.com",
                consultation_fee_default=Decimal("500.00"),
                timezone="Asia/Kolkata"
            )
            db.add(clinic)
            db.commit()
            print("Clinic profile created successfully.")
        else:
            print("Clinic profile already exists.")

        # 4. Seed Doctor Profile (Canva Template details)
        print("Checking for doctor profile...")
        doc_profile = db.query(DoctorProfile).filter(DoctorProfile.user_id == doctor_user.id).first()
        if not doc_profile:
            print("Creating default Doctor Profile...")
            doc_profile = DoctorProfile(
                user_id=doctor_user.id,
                qualification="BHMS, CCMP",
                specialization="General Physician",
                registration_number="25166",
                bio="Consultant Doctor | Skin, Heart & Diabetes Specialist",
                years_of_experience=25
            )
            db.add(doc_profile)
            db.commit()
            print("Doctor profile created successfully.")
        else:
            print("Doctor profile already exists.")

        # 5. Seed Website Pages
        print("Checking for default website pages...")
        pages = [
            {
                "slug": "home",
                "title": "Welcome to Dr. Anoop Sharma Clinic",
                "content_html": """
                <div class='hero-section'>
                    <h1>Dedicated to Your Health & Well-being</h1>
                    <p>Providing premium general medical care since 1998 in Nagpur. Specializing in Skin, Heart, and Diabetes management.</p>
                    <a href='/auth/login' class='btn btn-primary'>Book Appointment Now</a>
                </div>
                """,
                "sort_order": 0
            },
            {
                "slug": "about",
                "title": "About Dr. Anoop Sharma",
                "content_html": """
                <div class='about-section'>
                    <h2>Over 25 Years of Experience</h2>
                    <p>Dr. Anoop Sharma is a highly experienced General Physician holding BHMS and CCMP credentials. For over two decades, the clinic has been a trusted primary care partner for families in Nagpur.</p>
                </div>
                """,
                "sort_order": 1
            },
            {
                "slug": "services",
                "title": "Clinical Services Offered",
                "content_html": """
                <div class='services-section'>
                    <h2>Specialized Care & Consultations</h2>
                    <ul>
                        <li><strong>Homeopathy & Allopathy</strong> integrated general healthcare.</li>
                        <li><strong>Skin Consultations</strong>: expert treatment for Lukederma, eczema, and skin allergies.</li>
                        <li><strong>Diabetes Management</strong>: screening, diet mapping, and insulin therapy management.</li>
                        <li><strong>Hypertension & Heart Health</strong>: monitoring, medication titration, and lifestyle advice.</li>
                    </ul>
                </div>
                """,
                "sort_order": 2
            }
        ]
        for p in pages:
            existing_page = db.query(WebsitePage).filter(WebsitePage.slug == p["slug"]).first()
            if not existing_page:
                print(f"Creating Website Page: {p['slug']}...")
                page = WebsitePage(
                    slug=p["slug"],
                    title=p["title"],
                    content_html=p["content_html"],
                    is_published=True,
                    sort_order=p["sort_order"]
                )
                db.add(page)
                db.commit()
        print("Website pages seeding completed.")
        
        print("Database seeding completed.")
    except Exception as e:
        print(f"Error seeding database: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    seed_database()
