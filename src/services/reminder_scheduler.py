#!/usr/bin/env python3
"""
Enhanced Reminder Scheduler for Phase 4: Advanced Reminder System
Handles 3-stage reminder system with email and SMS integration
"""

from typing import Dict, List, Optional
from datetime import datetime, date, timedelta
from dataclasses import dataclass

from src.services.twilio_service import twilio_service, SMSResult
from src.services.notification_service import notification_service, EmailResult
from src.models.schemas import PatientType
from config.settings import settings

@dataclass
class ReminderSchedule:
    """Enhanced reminder schedule for appointment tracking"""
    appointment_id: int
    patient_id: int
    patient_name: str
    patient_email: str
    patient_phone: str
    appointment_date: date
    appointment_time: str
    doctor_name: str
    location: str
    duration: int
    patient_type: PatientType

    # Reminder tracking
    reminders_sent: List[int] = None
    forms_completed: bool = False
    patient_confirmed: bool = False
    cancellation_reason: Optional[str] = None

    # Response tracking
    email_responses: List[Dict] = None
    sms_responses: List[Dict] = None

    # Status
    status: str = "scheduled"
    created_at: datetime = None
    updated_at: datetime = None

    def __post_init__(self):
        if self.reminders_sent is None:
            self.reminders_sent = []
        if self.email_responses is None:
            self.email_responses = []
        if self.sms_responses is None:
            self.sms_responses = []
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = datetime.now()

@dataclass
class FormTracker:
    """Track form completion status"""
    patient_id: int
    patient_email: str
    forms_sent: List[str] = None
    forms_completed: List[str] = None
    last_reminder_sent: Optional[datetime] = None
    completion_rate: float = 0.0

    def __post_init__(self):
        if self.forms_sent is None:
            self.forms_sent = []
        if self.forms_completed is None:
            self.forms_completed = []

class ReminderScheduler:
    """
    Enhanced Reminder Scheduler for Phase 4
    Handles 3-stage reminder system with email and SMS notifications
    """

    def __init__(self):
        self.reminder_schedules: Dict[int, ReminderSchedule] = {}
        self.form_trackers: Dict[str, FormTracker] = {}

        # Reminder timing (days before appointment)
        self.reminder_stages = dict(enumerate(settings.REMINDER_DAYS_BEFORE, start=1))

        print("Enhanced Reminder Scheduler initialized")
        print(f"   Stage 1: {self.reminder_stages[1]} days before")
        print(f"   Stage 2: {self.reminder_stages[2]} days before")
        print(f"   Stage 3: {self.reminder_stages[3]} days before (day of)")

    def schedule_appointment_reminders(self, patient_data: Dict, appointment_data: Dict) -> ReminderSchedule:
        """Schedule 3-stage reminders for new appointment"""

        appointment_id = appointment_data.get('appointment_id') or appointment_data.get('id', len(self.reminder_schedules) + 1)

        schedule = ReminderSchedule(
            appointment_id=appointment_id,
            patient_id=patient_data.get('patient_id', 0),
            patient_name=f"{patient_data.get('first_name', '')} {patient_data.get('last_name', '')}",
            patient_email=patient_data.get('email', ''),
            patient_phone=patient_data.get('phone', ''),
            appointment_date=self._parse_appointment_date(appointment_data),
            appointment_time=appointment_data.get('time', appointment_data.get('appointment_time', 'TBD')),
            doctor_name=appointment_data.get('doctor', appointment_data.get('doctor_name', 'Dr. Anderson')),
            location=appointment_data.get('location', settings.CLINIC_ADDRESS),
            duration=appointment_data.get('duration', 60),
            patient_type=PatientType.NEW if patient_data.get('patient_type') == 'new' else PatientType.RETURNING
        )

        # Store schedule
        self.reminder_schedules[appointment_id] = schedule

        self.form_trackers[schedule.patient_email] = FormTracker(
            patient_id=schedule.patient_id,
            patient_email=schedule.patient_email,
            forms_sent=['intake_form_pdf', 'appointment_confirmation_html']
        )

        print(f"Scheduled 3-stage reminders for appointment {appointment_id}")
        print(f"   Patient: {schedule.patient_name}")
        print(f"   Email: {schedule.patient_email}")
        print(f"   Phone: {schedule.patient_phone}")
        print(f"   Date: {schedule.appointment_date}")
        print(f"   Time: {schedule.appointment_time}")

        return schedule

    def process_daily_reminders(self, target_date: Optional[date] = None) -> Dict[str, int]:
        """Process reminders for specific date (used for testing and daily automation)"""

        if target_date is None:
            target_date = date.today()

        print(f"Processing reminders for {target_date}")

        results = {
            'stage_1_sent': 0,
            'stage_2_sent': 0,
            'stage_3_sent': 0,
            'emails_sent': 0,
            'sms_sent': 0,
            'errors': 0
        }

        for appointment_id, schedule in self.reminder_schedules.items():
            if schedule.status in ['cancelled', 'completed']:
                continue

            days_until_appointment = (schedule.appointment_date - target_date).days

            # Check which reminder stage should be sent
            for stage, days_before in self.reminder_stages.items():
                if days_until_appointment == days_before and stage not in schedule.reminders_sent:

                    print(f"Sending Stage {stage} reminder for appointment {appointment_id}")

                    # Send email and SMS reminders
                    email_result = self._send_stage_email_reminder(schedule, stage)
                    sms_result = self._send_stage_sms_reminder(schedule, stage)

                    # Update tracking
                    if email_result.success:
                        results['emails_sent'] += 1
                    if sms_result.success:
                        results['sms_sent'] += 1

                    if email_result.success or sms_result.success:
                        schedule.reminders_sent.append(stage)
                        schedule.updated_at = datetime.now()
                        results[f'stage_{stage}_sent'] += 1

                        print(f"Stage {stage} reminder sent successfully")
                    else:
                        results['errors'] += 1
                        print(f"Stage {stage} reminder failed")

        print("Daily reminder processing complete:")
        for key, value in results.items():
            print(f"   {key}: {value}")

        return results

    def _send_stage_email_reminder(self, schedule: ReminderSchedule, stage: int) -> EmailResult:
        """Send stage-specific email reminder"""

        patient_data = {
            'first_name': schedule.patient_name.split()[0] if schedule.patient_name else 'Patient',
            'last_name': ' '.join(schedule.patient_name.split()[1:]) if len(schedule.patient_name.split()) > 1 else '',
            'email': schedule.patient_email,
            'phone': schedule.patient_phone
        }

        appointment_data = {
            'appointment_id': schedule.appointment_id,
            'date': schedule.appointment_date.strftime('%A, %B %d, %Y'),
            'time': schedule.appointment_time,
            'doctor': schedule.doctor_name,
            'duration': schedule.duration,
            'location': schedule.location
        }

        if stage == 1:
            # Stage 1: Regular confirmation email (already implemented)
            return notification_service.send_immediate_appointment_confirmation(patient_data, appointment_data)
        elif stage == 2:
            # Stage 2: Action required email
            return self._send_action_required_email(patient_data, appointment_data)
        elif stage == 3:
            # Stage 3: Day-of confirmation email
            return self._send_day_of_confirmation_email(patient_data, appointment_data)
        else:
            # Fallback
            return notification_service.send_immediate_appointment_confirmation(patient_data, appointment_data)

    def _send_stage_sms_reminder(self, schedule: ReminderSchedule, stage: int) -> SMSResult:
        """Send stage-specific SMS reminder"""

        patient_data = {
            'first_name': schedule.patient_name.split()[0] if schedule.patient_name else 'Patient',
            'last_name': ' '.join(schedule.patient_name.split()[1:]) if len(schedule.patient_name.split()) > 1 else '',
            'email': schedule.patient_email,
            'phone': schedule.patient_phone
        }

        appointment_data = {
            'appointment_id': schedule.appointment_id,
            'date': schedule.appointment_date.strftime('%A, %B %d, %Y'),
            'time': schedule.appointment_time,
            'doctor': schedule.doctor_name,
            'duration': schedule.duration,
            'location': schedule.location
        }

        return twilio_service.send_reminder_sms(patient_data, appointment_data, stage)

    def _send_action_required_email(self, patient_data: Dict, appointment_data: Dict) -> EmailResult:
        """Send Stage 2: Action required email"""

        subject = f"ACTION REQUIRED - Appointment Tomorrow - {settings.CLINIC_NAME}"

        message = f"""Dear {patient_data.get('first_name', 'Patient')},

Your appointment is TOMORROW! We need to confirm a few things:

APPOINTMENT DETAILS:
• Date: {appointment_data.get('date')}
• Time: {appointment_data.get('time')}
• Doctor: {appointment_data.get('doctor')}
• Duration: {appointment_data.get('duration')} minutes
• Location: {appointment_data.get('location')}

PLEASE REPLY TO THIS EMAIL WITH:
1️⃣ Have you completed your intake forms? (YES/NO)
2️⃣ Will you be attending your appointment? (YES/NO)

If NO to question #2, please tell us the reason for cancellation so we can help reschedule or assist other patients.

Questions? Call us at {settings.CLINIC_PHONE}

Thank you for choosing {settings.CLINIC_NAME}!

Best regards,
{settings.CLINIC_NAME} Team"""

        return notification_service._send_email(
            to_email=patient_data.get('email'),
            to_name=f"{patient_data.get('first_name', '')} {patient_data.get('last_name', '')}",
            subject=subject,
            plain_content=message
        )

    def _send_day_of_confirmation_email(self, patient_data: Dict, appointment_data: Dict) -> EmailResult:
        """Send Stage 3: Day-of confirmation email"""

        subject = f"APPOINTMENT TODAY - Final Confirmation - {settings.CLINIC_NAME}"

        message = f"""Dear {patient_data.get('first_name', 'Patient')},

YOUR APPOINTMENT IS TODAY!

APPOINTMENT DETAILS:
• Time: {appointment_data.get('time')}
• Doctor: {appointment_data.get('doctor')}
• Location: {appointment_data.get('location')}

FINAL CONFIRMATION NEEDED:
Please reply to this email to confirm you're coming:
• Reply "YES" to confirm your attendance
• Reply "CANCEL" with reason if you cannot make it

IMPORTANT REMINDERS:
• Arrive 15 minutes early for check-in
• Bring photo ID and insurance cards
• Complete forms if not already done

Address: {settings.CLINIC_ADDRESS}
Call {settings.CLINIC_PHONE} if running late

Thank you for choosing {settings.CLINIC_NAME}!

Best regards,
{settings.CLINIC_NAME} Team"""

        return notification_service._send_email(
            to_email=patient_data.get('email'),
            to_name=f"{patient_data.get('first_name', '')} {patient_data.get('last_name', '')}",
            subject=subject,
            plain_content=message
        )

    def _parse_appointment_date(self, appointment_data: Dict) -> date:
        """Parse appointment date from various formats"""

        date_str = appointment_data.get('date') or appointment_data.get('appointment_date', '')

        if not date_str:
            return date.today() + timedelta(days=7)

        # Try different date formats
        date_formats = [
            '%A, %B %d, %Y',
            '%Y-%m-%d',
            '%m/%d/%Y',
            '%B %d, %Y'
        ]

        for fmt in date_formats:
            try:
                return datetime.strptime(date_str, fmt).date()
            except ValueError:
                continue

        # If no format works, return a week from now
        print(f"Could not parse date: {date_str}, using default")
        return date.today() + timedelta(days=7)

    def update_form_completion(self, patient_email: str, form_type: str) -> bool:
        """Update form completion status"""

        if patient_email in self.form_trackers:
            tracker = self.form_trackers[patient_email]
            if form_type not in tracker.forms_completed:
                tracker.forms_completed.append(form_type)
                tracker.completion_rate = len(tracker.forms_completed) / len(tracker.forms_sent)

                print(f"Form completion updated: {patient_email}")
                print(f"   Form: {form_type}")
                print(f"   Completion rate: {tracker.completion_rate:.1%}")

                return True
        return False

    def record_patient_response(self, appointment_id: int, response_type: str, response_data: Dict) -> bool:
        """Record patient response from email or SMS"""

        if appointment_id in self.reminder_schedules:
            schedule = self.reminder_schedules[appointment_id]

            if response_type == 'email':
                schedule.email_responses.append({
                    'timestamp': datetime.now().isoformat(),
                    'data': response_data
                })
            elif response_type == 'sms':
                schedule.sms_responses.append({
                    'timestamp': datetime.now().isoformat(),
                    'data': response_data
                })

            # Update confirmation status
            if response_data.get('confirmed', False):
                schedule.patient_confirmed = True
                schedule.status = 'confirmed'
            elif response_data.get('cancelled', False):
                schedule.status = 'cancelled'
                schedule.cancellation_reason = response_data.get('reason', 'No reason provided')

            schedule.updated_at = datetime.now()

            print(f"Recorded {response_type} response for appointment {appointment_id}")
            return True

        return False

    def get_reminder_status(self, appointment_id: int) -> Dict:
        """Get reminder status for appointment"""

        if appointment_id in self.reminder_schedules:
            schedule = self.reminder_schedules[appointment_id]

            return {
                'appointment_id': appointment_id,
                'patient_name': schedule.patient_name,
                'appointment_date': schedule.appointment_date.isoformat(),
                'appointment_time': schedule.appointment_time,
                'reminders_sent': schedule.reminders_sent,
                'forms_completed': schedule.forms_completed,
                'patient_confirmed': schedule.patient_confirmed,
                'status': schedule.status,
                'email_responses': len(schedule.email_responses),
                'sms_responses': len(schedule.sms_responses),
                'cancellation_reason': schedule.cancellation_reason
            }

        return {'error': 'Appointment not found'}

    def get_all_schedules(self) -> List[Dict]:
        """Get all reminder schedules for admin review"""

        return [self.get_reminder_status(aid) for aid in self.reminder_schedules.keys()]

# Global reminder scheduler instance
reminder_scheduler = ReminderScheduler()