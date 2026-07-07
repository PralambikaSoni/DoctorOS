import os
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import EmailStr

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    DATABASE_URL: str = "sqlite:///./db/doctoros.db"
    JWT_SECRET: str = "e7c95a2cf75e81d77a82746c1a84f3e69f8c6eb8cf4b1fde97cf5ef861c8a14b"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    UPLOAD_DIR: str = "./app/uploads"

    # Default Seed accounts
    SEED_ADMIN_EMAIL: EmailStr = "admin@doctoros.com"
    SEED_ADMIN_PASSWORD: str = "AdminPassword123!"
    SEED_DOCTOR_EMAIL: EmailStr = "dr.sharma@doctoros.com"
    SEED_DOCTOR_PASSWORD: str = "DoctorPassword123!"

settings = Settings()
