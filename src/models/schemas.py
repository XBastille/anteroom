"""
Pydantic models for the Medical AI Scheduler
"""

from datetime import datetime, date, time
from typing import Optional, List, Literal
from pydantic import BaseModel, Field, EmailStr
from enum import Enum

class PatientType(str, Enum):
    """Patient type enumeration"""
    NEW = "new"
    RETURNING = "returning"

class AppointmentStatus(str, Enum):
    """Appointment status enumeration"""
    SCHEDULED = "scheduled"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    NO_SHOW = "no_show"

class Gender(str, Enum):
    """Gender enumeration"""
    MALE = "male"
    FEMALE = "female"
    OTHER = "other"

class Patient(BaseModel):
    """Patient data model"""
    id: Optional[int] = None
    first_name: str = Field(..., min_length=1, max_length=50)
    last_name: str = Field(..., min_length=1, max_length=50)
    middle_initial: Optional[str] = Field(None, max_length=1)
    date_of_birth: date
    gender: Gender
    email: EmailStr
    phone: str = Field(..., pattern=r'^\(\d{3}\) \d{3}-\d{4}$')

    # Address
    street_address: str = Field(..., min_length=1, max_length=100)
    city: str = Field(..., min_length=1, max_length=50)
    state: str = Field(..., min_length=2, max_length=2)
    zip_code: str = Field(..., pattern=r'^\d{5}(-\d{4})?$')

    # Emergency Contact
    emergency_contact_name: str = Field(..., min_length=1, max_length=100)
    emergency_contact_relationship: str = Field(..., min_length=1, max_length=50)
    emergency_contact_phone: str = Field(..., pattern=r'^\(\d{3}\) \d{3}-\d{4}$')

    # Insurance
    primary_insurance_company: Optional[str] = None
    primary_member_id: Optional[str] = None
    primary_group_number: Optional[str] = None
    secondary_insurance_company: Optional[str] = None
    secondary_member_id: Optional[str] = None
    secondary_group_number: Optional[str] = None

    # Medical Info
    chief_complaint: Optional[str] = None
    allergies: Optional[str] = None
    current_medications: Optional[str] = None
    medical_history: Optional[str] = None

    # System
    patient_type: PatientType = PatientType.NEW
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class Doctor(BaseModel):
    """Doctor data model"""
    id: Optional[int] = None
    first_name: str = Field(..., min_length=1, max_length=50)
    last_name: str = Field(..., min_length=1, max_length=50)
    specialty: str = Field(..., min_length=1, max_length=100)
    email: EmailStr
    phone: str = Field(..., pattern=r'^\(\d{3}\) \d{3}-\d{4}$')
    location: str = Field(..., min_length=1, max_length=100)

class DoctorSchedule(BaseModel):
    """Doctor schedule data model"""
    id: Optional[int] = None
    doctor_id: int
    day_of_week: Literal["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    start_time: time
    end_time: time
    is_available: bool = True

class Appointment(BaseModel):
    """Appointment data model"""
    id: Optional[int] = None
    patient_id: int
    doctor_id: int
    appointment_date: date
    appointment_time: time
    duration_minutes: int
    appointment_type: PatientType
    status: AppointmentStatus = AppointmentStatus.SCHEDULED

    # Form tracking
    form_sent: bool = False
    form_completed: bool = False
    form_sent_at: Optional[datetime] = None
    form_completed_at: Optional[datetime] = None

    # Reminders
    reminder_1_sent: bool = False
    reminder_2_sent: bool = False
    reminder_3_sent: bool = False
    reminder_1_sent_at: Optional[datetime] = None
    reminder_2_sent_at: Optional[datetime] = None
    reminder_3_sent_at: Optional[datetime] = None

    # Confirmation
    confirmed: bool = False
    confirmed_at: Optional[datetime] = None

    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class ConversationState(BaseModel):
    """LangGraph conversation state"""
    patient_info: Optional[dict] = None
    current_step: str = "greeting"
    collected_data: dict = Field(default_factory=dict)
    appointment_slots: List[dict] = Field(default_factory=list)
    selected_appointment: Optional[dict] = None
    errors: List[str] = Field(default_factory=list)
    conversation_history: List[dict] = Field(default_factory=list)

class InsuranceInfo(BaseModel):
    """Insurance information model"""
    provider_name: str = Field(..., min_length=1, max_length=100)
    policy_number: str = Field(..., min_length=1, max_length=50)
    group_number: Optional[str] = Field(None, max_length=50)
    subscriber_name: str = Field(..., min_length=1, max_length=100)
    subscriber_dob: date
    relationship: str = Field(..., min_length=1, max_length=50)  # self, spouse, child, etc.

class AppointmentRequest(BaseModel):
    """Appointment booking request"""
    patient_name: str
    date_of_birth: Optional[str] = None
    doctor_preference: Optional[str] = None
    location_preference: Optional[str] = None
    preferred_date: Optional[str] = None
    preferred_time: Optional[str] = None
    reason_for_visit: Optional[str] = None