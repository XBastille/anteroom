"""
Database service for the Medical AI Scheduler
Handles SQLAlchemy database operations and data management
"""

from sqlalchemy import create_engine, Column, Integer, String, Boolean, DateTime, Date, Time, Text, Enum as SQLEnum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.sql import func
from datetime import date
from typing import List, Optional
import pandas as pd

from config.settings import settings
from src.models.schemas import PatientType, Gender, AppointmentStatus

# SQLAlchemy setup
Base = declarative_base()

class PatientDB(Base):
    """SQLAlchemy Patient model"""
    __tablename__ = "patients"

    id = Column(Integer, primary_key=True, index=True)
    first_name = Column(String(50), nullable=False)
    last_name = Column(String(50), nullable=False)
    middle_initial = Column(String(1), nullable=True)
    date_of_birth = Column(Date, nullable=False)
    gender = Column(SQLEnum(Gender), nullable=False)
    email = Column(String(255), nullable=False, unique=True)
    phone = Column(String(20), nullable=False)

    # Address
    street_address = Column(String(100), nullable=False)
    city = Column(String(50), nullable=False)
    state = Column(String(2), nullable=False)
    zip_code = Column(String(10), nullable=False)

    # Emergency Contact
    emergency_contact_name = Column(String(100), nullable=False)
    emergency_contact_relationship = Column(String(50), nullable=False)
    emergency_contact_phone = Column(String(20), nullable=False)

    # Insurance
    primary_insurance_company = Column(String(100), nullable=True)
    primary_member_id = Column(String(50), nullable=True)
    primary_group_number = Column(String(50), nullable=True)
    secondary_insurance_company = Column(String(100), nullable=True)
    secondary_member_id = Column(String(50), nullable=True)
    secondary_group_number = Column(String(50), nullable=True)

    # Medical Info
    chief_complaint = Column(Text, nullable=True)
    allergies = Column(Text, nullable=True)
    current_medications = Column(Text, nullable=True)
    medical_history = Column(Text, nullable=True)

    # System
    patient_type = Column(SQLEnum(PatientType), nullable=False, default=PatientType.NEW)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

class DoctorDB(Base):
    """SQLAlchemy Doctor model"""
    __tablename__ = "doctors"

    id = Column(Integer, primary_key=True, index=True)
    first_name = Column(String(50), nullable=False)
    last_name = Column(String(50), nullable=False)
    specialty = Column(String(100), nullable=False)
    email = Column(String(255), nullable=False, unique=True)
    phone = Column(String(20), nullable=False)
    location = Column(String(100), nullable=False)

class DoctorScheduleDB(Base):
    """SQLAlchemy Doctor Schedule model"""
    __tablename__ = "doctor_schedules"

    id = Column(Integer, primary_key=True, index=True)
    doctor_id = Column(Integer, nullable=False)
    day_of_week = Column(String(10), nullable=False)
    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)
    is_available = Column(Boolean, default=True)

class AppointmentDB(Base):
    """SQLAlchemy Appointment model"""
    __tablename__ = "appointments"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(Integer, nullable=False)
    doctor_id = Column(Integer, nullable=False)
    appointment_date = Column(Date, nullable=False)
    appointment_time = Column(Time, nullable=False)
    duration_minutes = Column(Integer, nullable=False)
    appointment_type = Column(SQLEnum(PatientType), nullable=False)
    status = Column(SQLEnum(AppointmentStatus), default=AppointmentStatus.SCHEDULED)

    # Form tracking
    form_sent = Column(Boolean, default=False)
    form_completed = Column(Boolean, default=False)
    form_sent_at = Column(DateTime, nullable=True)
    form_completed_at = Column(DateTime, nullable=True)

    # Reminders
    reminder_1_sent = Column(Boolean, default=False)
    reminder_2_sent = Column(Boolean, default=False)
    reminder_3_sent = Column(Boolean, default=False)
    reminder_1_sent_at = Column(DateTime, nullable=True)
    reminder_2_sent_at = Column(DateTime, nullable=True)
    reminder_3_sent_at = Column(DateTime, nullable=True)

    # Confirmation
    confirmed = Column(Boolean, default=False)
    confirmed_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

class DatabaseService:
    """Database service for managing medical scheduling data"""

    def __init__(self):
        self.engine = create_engine(settings.DATABASE_URL, echo=False)
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        self.create_tables()

    def create_tables(self):
        """Create all database tables"""
        Base.metadata.create_all(bind=self.engine)

    def get_db(self) -> Session:
        """Get database session"""
        db = self.SessionLocal()
        try:
            return db
        finally:
            pass

    def load_patients_from_csv(self, csv_path: str) -> int:
        """Load patient data from CSV file into database"""
        df = pd.read_csv(csv_path)
        db = self.get_db()

        try:
            # Clear existing patients
            db.query(PatientDB).delete()

            count = 0
            for _, row in df.iterrows():
                patient = PatientDB(
                    id=row['id'],
                    first_name=row['first_name'],
                    last_name=row['last_name'],
                    middle_initial=row['middle_initial'] if pd.notna(row['middle_initial']) else None,
                    date_of_birth=pd.to_datetime(row['date_of_birth']).date(),
                    gender=Gender(row['gender']),
                    email=row['email'],
                    phone=row['phone'],
                    street_address=row['street_address'],
                    city=row['city'],
                    state=row['state'],
                    zip_code=row['zip_code'],
                    emergency_contact_name=row['emergency_contact_name'],
                    emergency_contact_relationship=row['emergency_contact_relationship'],
                    emergency_contact_phone=row['emergency_contact_phone'],
                    primary_insurance_company=row['primary_insurance_company'] if pd.notna(row['primary_insurance_company']) else None,
                    primary_member_id=row['primary_member_id'] if pd.notna(row['primary_member_id']) else None,
                    primary_group_number=row['primary_group_number'] if pd.notna(row['primary_group_number']) else None,
                    secondary_insurance_company=row['secondary_insurance_company'] if pd.notna(row['secondary_insurance_company']) else None,
                    secondary_member_id=row['secondary_member_id'] if pd.notna(row['secondary_member_id']) else None,
                    secondary_group_number=row['secondary_group_number'] if pd.notna(row['secondary_group_number']) else None,
                    chief_complaint=row['chief_complaint'] if pd.notna(row['chief_complaint']) else None,
                    allergies=row['allergies'] if pd.notna(row['allergies']) else None,
                    current_medications=row['current_medications'] if pd.notna(row['current_medications']) else None,
                    medical_history=row['medical_history'] if pd.notna(row['medical_history']) else None,
                    patient_type=PatientType(row['patient_type']),
                    created_at=pd.to_datetime(row['created_at']),
                    updated_at=pd.to_datetime(row['updated_at'])
                )
                db.add(patient)
                count += 1

            db.commit()
            return count

        except Exception as e:
            db.rollback()
            raise e
        finally:
            db.close()

    def load_doctors_from_excel(self, excel_path: str) -> int:
        """Load doctor and schedule data from Excel file into database"""
        # Read doctors sheet
        doctors_df = pd.read_excel(excel_path, sheet_name='Doctors')
        schedules_df = pd.read_excel(excel_path, sheet_name='Schedules')

        db = self.get_db()

        try:
            # Clear existing data
            db.query(DoctorScheduleDB).delete()
            db.query(DoctorDB).delete()

            # Load doctors
            doctor_count = 0
            for _, row in doctors_df.iterrows():
                doctor = DoctorDB(
                    id=row['id'],
                    first_name=row['first_name'],
                    last_name=row['last_name'],
                    specialty=row['specialty'],
                    email=row['email'],
                    phone=row['phone'],
                    location=row['location']
                )
                db.add(doctor)
                doctor_count += 1

            # Load schedules
            schedule_count = 0
            for _, row in schedules_df.iterrows():
                schedule = DoctorScheduleDB(
                    doctor_id=row['doctor_id'],
                    day_of_week=row['day_of_week'],
                    start_time=pd.to_datetime(row['start_time']).time(),
                    end_time=pd.to_datetime(row['end_time']).time(),
                    is_available=row['is_available']
                )
                db.add(schedule)
                schedule_count += 1

            db.commit()
            return doctor_count + schedule_count

        except Exception as e:
            db.rollback()
            raise e
        finally:
            db.close()

    def search_patient(self, first_name: str, last_name: str, date_of_birth: Optional[date] = None) -> Optional[PatientDB]:
        """Search for patient by name and optional DOB"""
        db = self.get_db()

        try:
            query = db.query(PatientDB).filter(
                PatientDB.first_name.ilike(f"%{first_name}%"),
                PatientDB.last_name.ilike(f"%{last_name}%")
            )

            if date_of_birth:
                query = query.filter(PatientDB.date_of_birth == date_of_birth)

            return query.first()

        finally:
            db.close()

    def get_all_doctors(self) -> List[DoctorDB]:
        """Get all doctors"""
        db = self.get_db()

        try:
            return db.query(DoctorDB).all()
        finally:
            db.close()

    def get_doctor_schedule(self, doctor_id: int) -> List[DoctorScheduleDB]:
        """Get schedule for a specific doctor"""
        db = self.get_db()

        try:
            return db.query(DoctorScheduleDB).filter(
                DoctorScheduleDB.doctor_id == doctor_id,
                DoctorScheduleDB.is_available == True
            ).all()
        finally:
            db.close()

    def create_appointment(self, appointment_data: dict) -> AppointmentDB:
        """Create a new appointment"""
        db = self.get_db()

        try:
            appointment = AppointmentDB(**appointment_data)
            db.add(appointment)
            db.commit()
            db.refresh(appointment)
            return appointment

        except Exception as e:
            db.rollback()
            raise e
        finally:
            db.close()

    def get_appointments_for_date(self, doctor_id: int, appointment_date: date) -> List[AppointmentDB]:
        """Get all appointments for a doctor on a specific date"""
        db = self.get_db()

        try:
            return db.query(AppointmentDB).filter(
                AppointmentDB.doctor_id == doctor_id,
                AppointmentDB.appointment_date == appointment_date,
                AppointmentDB.status != AppointmentStatus.CANCELLED
            ).all()
        finally:
            db.close()

    def init_database(self):
        """Initialize database with sample data"""
        try:
            self.create_tables()

            # Load sample data if not already loaded
            db = self.get_db()
            try:
                patient_count = db.query(PatientDB).count()
                doctor_count = db.query(DoctorDB).count()

                if patient_count == 0:
                    # Load patients from CSV
                    csv_path = settings.DATA_DIR / "patients.csv"
                    if csv_path.exists():
                        count = self.load_patients_from_csv(str(csv_path))
                        print(f"Loaded {count} patients from CSV")

                if doctor_count == 0:
                    # Load doctors from Excel
                    excel_path = settings.DATA_DIR / "doctor_schedules.xlsx"
                    if excel_path.exists():
                        count = self.load_doctors_from_excel(str(excel_path))
                        print(f"Loaded {count} doctors from Excel")

            finally:
                db.close()

        except Exception as e:
            print(f"Database initialization error: {e}")

    def get_all_patients(self) -> List[PatientDB]:
        """Get all patients"""
        db = self.get_db()

        try:
            return db.query(PatientDB).all()
        finally:
            db.close()

# Global database service instance
db_service = DatabaseService()