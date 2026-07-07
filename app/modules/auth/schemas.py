from pydantic import BaseModel, EmailStr, Field

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    role: str
    user_id: int

class RegisterPatientRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    phone: str = Field(..., pattern=r"^\+?[0-9\s-]{10,20}$", description="Digits, spaces, or dashes, 10 to 20 characters, optional '+' prefix")
    password: str = Field(..., min_length=6, description="Password must be at least 6 characters")

class UserMe(BaseModel):
    id: int
    email: EmailStr
    role: str
    full_name: str

    model_config = {
        "from_attributes": True
    }
