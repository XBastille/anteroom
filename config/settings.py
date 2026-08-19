"""
Configuration settings for the Medical AI Scheduler
"""

from pathlib import Path
from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    """Application settings with environment variable support"""

    # API Keys
    GEMINI_API_KEY: Optional[str] = None
    SENDGRID_API_KEY: Optional[str] = None
    CALENDLY_API_KEY: Optional[str] = None
    TWILIO_ACCOUNT_SID: Optional[str] = None
    TWILIO_AUTH_TOKEN: Optional[str] = None
    TWILIO_FROM_NUMBER: Optional[str] = None

    # Email Configuration
    FROM_EMAIL: str = "noreply@northgateallergy.example"
    FROM_NAME: str = "Northgate Allergy & Wellness"

    # Calendly Configuration
    CALENDLY_USER_UUID: Optional[str] = None
    CALENDLY_USER_URI: Optional[str] = None

    # Calendly Event Type URLs
    CALENDLY_NEW_PATIENT_URL: Optional[str] = None
    CALENDLY_FOLLOWUP_URL: Optional[str] = None
    CALENDLY_ALLERGY_URL: Optional[str] = None
    CALENDLY_DERMATOLOGY_URL: Optional[str] = None
    CALENDLY_PULMONOLOGY_URL: Optional[str] = None

    # Service Configuration
    USE_MOCK_CALENDLY: bool = False
    USE_MOCK_EMAIL: bool = False
    ENABLE_FORM_GENERATION: bool = True

    # Database
    DATABASE_URL: str = "sqlite:///./data/medical_scheduler.db"

    # File Paths
    PROJECT_ROOT: Path = Path(__file__).parent.parent
    DATA_DIR: Path = PROJECT_ROOT / "data"
    TEMPLATES_DIR: Path = PROJECT_ROOT / "templates"

    # Business Logic
    NEW_PATIENT_DURATION: int = 60  # minutes
    RETURNING_PATIENT_DURATION: int = 30  # minutes

    # Clinic Settings
    CLINIC_NAME: str = "Northgate Allergy & Wellness"
    CLINIC_ADDRESS: str = "456 Healthcare Boulevard, Suite 300"
    CLINIC_PHONE: str = "(555) 123-4567"
    CLINIC_EMAIL: str = "appointments@northgateallergy.example"

    # Working Hours
    CLINIC_START_TIME: str = "08:00"
    CLINIC_END_TIME: str = "17:00"
    CLINIC_DAYS: list = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]

    # Reminder Settings
    REMINDER_DAYS_BEFORE: list = [7, 1, 0]  # stage 1, 2, 3: days before appointment

    # Development Settings
    DEBUG: bool = True
    LOG_LEVEL: str = "INFO"

    class Config:
        env_file = ".env"
        case_sensitive = True

# Global settings instance
settings = Settings()