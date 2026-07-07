from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core import security
from app.core.database import get_db
from app.modules.auth.models import User
from app.modules.website import services
from app.modules.website.schemas import WebsitePageCreate, WebsitePageUpdate, WebsitePageResponse

router = APIRouter(prefix="/website", tags=["Clinic Website CMS"])

@router.get("/pages", response_model=list[WebsitePageResponse])
def get_public_pages(db: Session = Depends(get_db)):
    """Retrieves all published website pages for the public clinic website navbar."""
    return services.list_public_pages(db)

@router.get("/pages/admin", response_model=list[WebsitePageResponse])
def get_admin_pages(
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor"))
):
    """Retrieves all pages, including unpublished drafts. Doctor only."""
    return services.list_all_pages(db)

@router.get("/pages/{slug}", response_model=WebsitePageResponse)
def get_page_content(slug: str, db: Session = Depends(get_db)):
    """Retrieves the details of a single published page. Public endpoint."""
    return services.get_page_by_slug(db, slug=slug)

@router.post("/pages", response_model=WebsitePageResponse, status_code=status.HTTP_201_CREATED)
def create_new_page(
    payload: WebsitePageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor"))
):
    """Creates a new CMS page for the clinic website. Doctor only."""
    return services.create_page(db, doctor_id=current_user.id, schema=payload)

@router.put("/pages/{id}", response_model=WebsitePageResponse)
def update_page_content(
    id: int,
    payload: WebsitePageUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor"))
):
    """Updates an existing CMS page. Doctor only."""
    return services.update_page(db, doctor_id=current_user.id, page_id=id, schema=payload)

@router.delete("/pages/{id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_page(
    id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(security.require_role("doctor"))
):
    """Deletes a CMS page. Doctor only."""
    services.delete_page(db, doctor_id=current_user.id, page_id=id)
    return
