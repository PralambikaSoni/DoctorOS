from sqlalchemy.orm import Session
from app.core.exceptions import DoctorOSException
from app.modules.website.models import WebsitePage
from app.modules.website.schemas import WebsitePageCreate, WebsitePageUpdate
from app.services import audit_service

def list_public_pages(db: Session) -> list[WebsitePage]:
    """Retrieves all published pages sorted by sort_order for the public navbar."""
    return db.query(WebsitePage).filter(WebsitePage.is_published == True).order_by(WebsitePage.sort_order.asc()).all()

def get_page_by_slug(db: Session, slug: str) -> WebsitePage:
    """Retrieves a single published page by its slug. Used for public viewing."""
    page = db.query(WebsitePage).filter(WebsitePage.slug == slug, WebsitePage.is_published == True).first()
    if not page:
        raise DoctorOSException(
            code="PAGE_NOT_FOUND",
            message=f"Page with slug '{slug}' does not exist or is not published.",
            status_code=404
        )
    return page

def list_all_pages(db: Session) -> list[WebsitePage]:
    """Retrieves all pages, including drafts, sorted by sort_order. Doctor only."""
    return db.query(WebsitePage).order_by(WebsitePage.sort_order.asc()).all()

def get_page_by_id(db: Session, page_id: int) -> WebsitePage:
    page = db.query(WebsitePage).filter(WebsitePage.id == page_id).first()
    if not page:
        raise DoctorOSException(
            code="PAGE_NOT_FOUND",
            message=f"Page with ID {page_id} does not exist.",
            status_code=404
        )
    return page

def create_page(db: Session, doctor_id: int, schema: WebsitePageCreate) -> WebsitePage:
    existing_page = db.query(WebsitePage).filter(WebsitePage.slug == schema.slug).first()
    if existing_page:
        raise DoctorOSException(
            code="SLUG_EXISTS",
            message=f"A page with slug '{schema.slug}' already exists.",
            status_code=400
        )
        
    page = WebsitePage(
        slug=schema.slug,
        title=schema.title,
        content_html=schema.content_html,
        is_published=schema.is_published,
        sort_order=schema.sort_order
    )
    db.add(page)
    db.commit()
    db.refresh(page)
    
    audit_service.log_action(
        db=db,
        user_id=doctor_id,
        action="website.page_create",
        entity_type="website_page",
        entity_id=page.id,
        details={"slug": page.slug, "title": page.title}
    )
    
    return page

def update_page(db: Session, doctor_id: int, page_id: int, schema: WebsitePageUpdate) -> WebsitePage:
    page = get_page_by_id(db, page_id)
    
    updates = {}
    if schema.slug is not None and schema.slug != page.slug:
        # Check if new slug is taken
        existing_page = db.query(WebsitePage).filter(WebsitePage.slug == schema.slug).first()
        if existing_page:
            raise DoctorOSException(
                code="SLUG_EXISTS",
                message=f"A page with slug '{schema.slug}' already exists.",
                status_code=400
            )
        updates["slug"] = (page.slug, schema.slug)
        page.slug = schema.slug
        
    if schema.title is not None:
        updates["title"] = (page.title, schema.title)
        page.title = schema.title
        
    if schema.content_html is not None:
        page.content_html = schema.content_html
        updates["content_html"] = "updated"
        
    if schema.is_published is not None:
        updates["is_published"] = (page.is_published, schema.is_published)
        page.is_published = schema.is_published
        
    if schema.sort_order is not None:
        updates["sort_order"] = (page.sort_order, schema.sort_order)
        page.sort_order = schema.sort_order
        
    db.commit()
    db.refresh(page)
    
    if updates:
        audit_service.log_action(
            db=db,
            user_id=doctor_id,
            action="website.page_update",
            entity_type="website_page",
            entity_id=page.id,
            details=updates
        )
        
    return page

def delete_page(db: Session, doctor_id: int, page_id: int) -> None:
    page = get_page_by_id(db, page_id)
    slug = page.slug
    
    db.delete(page)
    db.commit()
    
    audit_service.log_action(
        db=db,
        user_id=doctor_id,
        action="website.page_delete",
        entity_type="website_page",
        entity_id=page_id,
        details={"slug": slug}
    )
