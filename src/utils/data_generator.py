"""
Synthetic data generator for the Medical AI Scheduler
Generates realistic patient data, doctor schedules, and appointment templates
"""

import pandas as pd
import random
from datetime import datetime, time
from faker import Faker
from typing import List

from config.settings import settings
from src.models.schemas import Patient, Doctor, DoctorSchedule, PatientType, Gender

fake = Faker('en_US')

class DataGenerator:
    """Generate synthetic medical data for testing and demonstration"""

    def __init__(self):
        self.insurance_companies = [
            "Blue Cross Blue Shield", "Aetna", "Cigna", "UnitedHealthcare",
            "Humana", "Kaiser Permanente", "Anthem", "Molina Healthcare"
        ]

        self.medical_specialties = [
            "Allergy & Immunology", "Internal Medicine", "Family Medicine",
            "Pulmonology", "Dermatology"
        ]

        self.common_allergies = [
            "Pollen", "Dust mites", "Pet dander", "Shellfish", "Peanuts",
            "Tree nuts", "Milk", "Eggs", "Soy", "Wheat", "Latex"
        ]

        self.common_medications = [
            "Claritin (loratadine)", "Zyrtec (cetirizine)", "Allegra (fexofenadine)",
            "Benadryl (diphenhydramine)", "Flonase (fluticasone)", "Nasacort (triamcinolone)"
        ]

        self.medical_conditions = [
            "Asthma", "Seasonal allergies", "Food allergies", "Eczema",
            "Chronic sinusitis", "Environmental allergies"
        ]

    def generate_patients(self, count: int = 50) -> List[Patient]:
        """Generate synthetic patient data"""
        patients = []

        for i in range(count):
            # Basic demographics
            gender = random.choice(list(Gender))
            if gender == Gender.MALE:
                first_name = fake.first_name_male()
            elif gender == Gender.FEMALE:
                first_name = fake.first_name_female()
            else:
                first_name = fake.first_name()

            # Patient type distribution: 70% returning, 30% new
            patient_type = PatientType.RETURNING if random.random() < 0.7 else PatientType.NEW

            # Generate allergies (60% chance of having allergies)
            allergies = None
            if random.random() < 0.6:
                num_allergies = random.randint(1, 3)
                allergies = ", ".join(random.sample(self.common_allergies, num_allergies))

            # Generate medications (40% chance of taking medications)
            medications = None
            if random.random() < 0.4:
                num_meds = random.randint(1, 2)
                medications = ", ".join(random.sample(self.common_medications, num_meds))

            # Generate medical history (70% chance of having conditions)
            medical_history = None
            if random.random() < 0.7:
                num_conditions = random.randint(1, 2)
                medical_history = ", ".join(random.sample(self.medical_conditions, num_conditions))

            # Chief complaint
            complaints = [
                "Seasonal allergy symptoms getting worse",
                "New onset of skin rash and itching",
                "Persistent cough and shortness of breath",
                "Food allergy testing needed",
                "Environmental allergy evaluation",
                "Asthma management and medication review"
            ]

            patient = Patient(
                id=i + 1,
                first_name=first_name,
                last_name=fake.last_name(),
                middle_initial=random.choice([None, fake.random_letter().upper()]) if random.random() < 0.3 else None,
                date_of_birth=fake.date_of_birth(minimum_age=18, maximum_age=80),
                gender=gender,
                email=fake.email(),
                phone=f"({random.randint(200, 999)}) {random.randint(200, 999)}-{random.randint(1000, 9999)}",

                # Address
                street_address=fake.street_address(),
                city=fake.city(),
                state=fake.state_abbr(),
                zip_code=fake.zipcode(),

                # Emergency contact
                emergency_contact_name=fake.name(),
                emergency_contact_relationship=random.choice(["Spouse", "Parent", "Sibling", "Friend", "Adult Child"]),
                emergency_contact_phone=f"({random.randint(200, 999)}) {random.randint(200, 999)}-{random.randint(1000, 9999)}",

                # Insurance (80% have primary insurance)
                primary_insurance_company=random.choice(self.insurance_companies) if random.random() < 0.8 else None,
                primary_member_id=fake.bothify(text='???######') if random.random() < 0.8 else None,
                primary_group_number=fake.bothify(text='##########') if random.random() < 0.8 else None,

                # Secondary insurance (20% have secondary)
                secondary_insurance_company=random.choice(self.insurance_companies) if random.random() < 0.2 else None,
                secondary_member_id=fake.bothify(text='???######') if random.random() < 0.2 else None,
                secondary_group_number=fake.bothify(text='##########') if random.random() < 0.2 else None,

                # Medical information
                chief_complaint=random.choice(complaints),
                allergies=allergies,
                current_medications=medications,
                medical_history=medical_history,
                patient_type=patient_type,

                created_at=fake.date_time_between(start_date='-2y', end_date='now'),
                updated_at=datetime.utcnow()
            )
            patients.append(patient)

        return patients

    def generate_doctors(self) -> List[Doctor]:
        """Generate synthetic doctor data"""
        doctors_data = [
            {
                "first_name": "Sarah", "last_name": "Johnson",
                "specialty": "Allergy & Immunology", "location": "Main Building"
            },
            {
                "first_name": "Michael", "last_name": "Chen",
                "specialty": "Pulmonology", "location": "Main Building"
            },
            {
                "first_name": "Emily", "last_name": "Williams",
                "specialty": "Internal Medicine", "location": "East Wing"
            },
            {
                "first_name": "David", "last_name": "Martinez",
                "specialty": "Allergy & Immunology", "location": "West Wing"
            },
            {
                "first_name": "Lisa", "last_name": "Anderson",
                "specialty": "Dermatology", "location": "Main Building"
            }
        ]

        doctors = []
        for i, doc_data in enumerate(doctors_data):
            doctor = Doctor(
                id=i + 1,
                first_name=doc_data["first_name"],
                last_name=doc_data["last_name"],
                specialty=doc_data["specialty"],
                email=f"{doc_data['first_name'].lower()}.{doc_data['last_name'].lower()}@northgateallergy.example",
                phone=f"(555) 123-{4567 + i}",
                location=doc_data["location"]
            )
            doctors.append(doctor)

        return doctors

    def generate_doctor_schedules(self, doctors: List[Doctor]) -> List[DoctorSchedule]:
        """Generate doctor availability schedules"""
        schedules = []
        schedule_id = 1

        for doctor in doctors:
            # Most doctors work Mon-Fri, some work partial weekends
            work_days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
            if random.random() < 0.3:
                work_days.append("Saturday")

            for day in work_days:
                # Standard hours with some variation
                if day == "Saturday":
                    start_time = time(9, 0)
                    end_time = time(13, 0)
                else:
                    start_hour = random.choice([8, 9])
                    end_hour = random.choice([16, 17])
                    start_time = time(start_hour, 0)
                    end_time = time(end_hour, 0)

                schedule = DoctorSchedule(
                    id=schedule_id,
                    doctor_id=doctor.id,
                    day_of_week=day,
                    start_time=start_time,
                    end_time=end_time,
                    is_available=True
                )
                schedules.append(schedule)
                schedule_id += 1

        return schedules

    def save_to_csv(self, patients: List[Patient], filename: str = "patients.csv"):
        """Save patient data to CSV file"""
        data = []
        for patient in patients:
            data.append({
                'id': patient.id,
                'first_name': patient.first_name,
                'last_name': patient.last_name,
                'middle_initial': patient.middle_initial or '',
                'date_of_birth': patient.date_of_birth.isoformat(),
                'gender': patient.gender.value,
                'email': patient.email,
                'phone': patient.phone,
                'street_address': patient.street_address,
                'city': patient.city,
                'state': patient.state,
                'zip_code': patient.zip_code,
                'emergency_contact_name': patient.emergency_contact_name,
                'emergency_contact_relationship': patient.emergency_contact_relationship,
                'emergency_contact_phone': patient.emergency_contact_phone,
                'primary_insurance_company': patient.primary_insurance_company or '',
                'primary_member_id': patient.primary_member_id or '',
                'primary_group_number': patient.primary_group_number or '',
                'secondary_insurance_company': patient.secondary_insurance_company or '',
                'secondary_member_id': patient.secondary_member_id or '',
                'secondary_group_number': patient.secondary_group_number or '',
                'chief_complaint': patient.chief_complaint or '',
                'allergies': patient.allergies or '',
                'current_medications': patient.current_medications or '',
                'medical_history': patient.medical_history or '',
                'patient_type': patient.patient_type.value,
                'created_at': patient.created_at.isoformat(),
                'updated_at': patient.updated_at.isoformat()
            })

        df = pd.DataFrame(data)
        filepath = settings.DATA_DIR / filename
        df.to_csv(filepath, index=False)
        return filepath

    def save_doctors_to_excel(self, doctors: List[Doctor], schedules: List[DoctorSchedule],
                            filename: str = "doctor_schedules.xlsx"):
        """Save doctor and schedule data to Excel file"""
        doctor_schedule_data = []

        # Group schedules by doctor
        doctor_schedules = {}
        for schedule in schedules:
            if schedule.doctor_id not in doctor_schedules:
                doctor_schedules[schedule.doctor_id] = []
            doctor_schedules[schedule.doctor_id].append(schedule)

        for doctor in doctors:
            doctor_name = f"Dr. {doctor.first_name} {doctor.last_name}"
            if doctor.id in doctor_schedules:
                for schedule in doctor_schedules[doctor.id]:
                    doctor_schedule_data.append({
                        'doctor_id': doctor.id,
                        'doctor_name': doctor_name,
                        'first_name': doctor.first_name,
                        'last_name': doctor.last_name,
                        'specialty': doctor.specialty,
                        'location': doctor.location,
                        'email': doctor.email,
                        'phone': doctor.phone,
                        'day_of_week': schedule.day_of_week,
                        'start_time': schedule.start_time.strftime('%H:%M'),
                        'end_time': schedule.end_time.strftime('%H:%M'),
                        'working_hours': f"{schedule.start_time.strftime('%H:%M')} - {schedule.end_time.strftime('%H:%M')}",
                        'is_available': schedule.is_available,
                        'appointment_duration': '30min (returning) / 60min (new patients)'
                    })

        # Also create a summary sheet
        doctors_summary = []
        for doctor in doctors:
            doctor_name = f"Dr. {doctor.first_name} {doctor.last_name}"
            working_days = []
            if doctor.id in doctor_schedules:
                working_days = [schedule.day_of_week for schedule in doctor_schedules[doctor.id]]

            doctors_summary.append({
                'id': doctor.id,
                'doctor_name': doctor_name,
                'first_name': doctor.first_name,
                'last_name': doctor.last_name,
                'specialty': doctor.specialty,
                'location': doctor.location,
                'email': doctor.email,
                'phone': doctor.phone,
                'working_days': ', '.join(working_days),
                'status': 'Available for Booking'
            })

        filepath = settings.DATA_DIR / filename
        with pd.ExcelWriter(filepath) as writer:
            pd.DataFrame(doctors_summary).to_excel(writer, sheet_name='Doctors_Summary', index=False)
            pd.DataFrame(doctor_schedule_data).to_excel(writer, sheet_name='Detailed_Schedules', index=False)

        print(f"Doctor schedules saved to {filepath}")
        print(f"Created {len(doctors_summary)} doctor profiles with {len(doctor_schedule_data)} schedule slots")
        return filepath

def generate_all_data():
    """Generate all synthetic data and save to files"""
    generator = DataGenerator()

    # Ensure data directory exists
    settings.DATA_DIR.mkdir(exist_ok=True)

    print("Generating synthetic patient data...")
    patients = generator.generate_patients(50)
    patients_file = generator.save_to_csv(patients)
    print(f"Generated {len(patients)} patients -> {patients_file}")

    print("Generating doctor data and schedules...")
    doctors = generator.generate_doctors()
    schedules = generator.generate_doctor_schedules(doctors)
    doctors_file = generator.save_doctors_to_excel(doctors, schedules)
    print(f"Generated {len(doctors)} doctors with schedules -> {doctors_file}")

    return patients_file, doctors_file

if __name__ == "__main__":
    generate_all_data()