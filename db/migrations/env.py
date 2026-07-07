import os
import sys
# Add project root directory to path to resolve imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from logging.config import fileConfig
from sqlalchemy import pool, create_engine
from alembic import context

# Import settings and metadata
from app.core.config import settings
from app.core.database import Base
# Ensure all models are imported so they register on Base.metadata
from app.modules.auth.models import User
from app.models.audit_log import AuditLog
from app.modules.patients.models import Patient, FamilyMember, Document
from app.modules.clinic.models import Clinic, DoctorProfile
from app.modules.website.models import WebsitePage
from app.modules.appointments.models import Appointment, QueueToken
from app.modules.consultations.models import Consultation, Diagnosis, LabTestRecommendation, RadiologyRecommendation, MedicalHistory, VisitTimelineEvent
from app.modules.prescriptions.models import Medicine, Prescription, PrescriptionItem
from app.modules.billing.models import Invoice, InvoiceItem, Payment

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# target_metadata = mymodel.Base.metadata
target_metadata = Base.metadata

def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = settings.DATABASE_URL
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()

def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    connectable = create_engine(
        settings.DATABASE_URL,
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection, target_metadata=target_metadata
        )

        with context.begin_transaction():
            context.run_migrations()

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
