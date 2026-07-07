from datetime import datetime
from pydantic import BaseModel, Field

class WebsitePageBase(BaseModel):
    slug: str = Field(..., min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")
    title: str = Field(..., min_length=1, max_length=200)
    content_html: str | None = None
    is_published: bool = True
    sort_order: int = 0

class WebsitePageCreate(WebsitePageBase):
    pass

class WebsitePageUpdate(BaseModel):
    slug: str | None = Field(None, min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")
    title: str | None = Field(None, min_length=1, max_length=200)
    content_html: str | None = None
    is_published: bool | None = None
    sort_order: int | None = None

class WebsitePageResponse(WebsitePageBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = {
        "from_attributes": True
    }
