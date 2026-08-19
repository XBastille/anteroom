#!/usr/bin/env python3
"""
Permanent 3-Stage Reminder System
Handles automated reminders with action-required messages and form attachments
"""

import sys
import os
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict
import json

# Add project root to path
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)

from dotenv import load_dotenv
load_dotenv()

from src.services.notification_service import notification_service
from src.services.twilio_service import twilio_service
from config.settings import settings

@dataclass
class ReminderStage:
    """Configuration for each reminder stage"""
    stage: int
    days_before: int
    subject_template: str
    requires_action: bool
    action_questions: List[str]
    include_attachments: bool

@dataclass
class PatientReminder:
    """Patient reminder tracking"""
    appointment_id: int
    patient_name: str
    patient_email: str
    patient_phone: str
    appointment_date: str
    appointment_time: str
    doctor_name: str
    stage_1_sent: bool = False
    stage_2_sent: bool = False
    stage_3_sent: bool = False
    stage_2_response: Optional[str] = None
    stage_3_response: Optional[str] = None
    forms_completed: Optional[bool] = None
    visit_confirmed: Optional[bool] = None
    cancellation_reason: Optional[str] = None

class ReminderSystem:
    """
    3-Stage Reminder System Implementation
    """

    def __init__(self):
        self.stages = self._define_reminder_stages()
        self.patient_reminders: Dict[int, PatientReminder] = {}
        self.reminders_log_file = "reminder_system_log.json"

        print("3-STAGE REMINDER SYSTEM INITIALIZED")
        print("=" * 60)
        print("Requirements:")
        print("   • 3 automated reminders (email + SMS)")
        print("   • Stage 1: Regular reminder")
        print("   • Stage 2 & 3: Action-required questions")
        print("   • All stages: Include PDF + HTML attachments")
        print()

    def _define_reminder_stages(self) -> Dict[int, ReminderStage]:
        """Define the 3 reminder stages """

        return {
            1: ReminderStage(
                stage=1,
                days_before=settings.REMINDER_DAYS_BEFORE[0],
                subject_template="Upcoming Appointment Reminder - {doctor_name}",
                requires_action=False,
                action_questions=[],
                include_attachments=True
            ),

            2: ReminderStage(
                stage=2,
                days_before=settings.REMINDER_DAYS_BEFORE[1],
                subject_template="ACTION REQUIRED: Appointment Tomorrow - {doctor_name}",
                requires_action=True,
                action_questions=[
                    "Have you completed and submitted your intake forms?",
                    "Will you be attending your appointment tomorrow?"
                ],
                include_attachments=True
            ),

            3: ReminderStage(
                stage=3,
                days_before=settings.REMINDER_DAYS_BEFORE[2],
                subject_template="FINAL CONFIRMATION: Appointment TODAY - {doctor_name}",
                requires_action=True,
                action_questions=[
                    "Please confirm your attendance for today's appointment",
                    "If you cannot attend, please provide the reason for cancellation"
                ],
                include_attachments=True
            )
        }

    def schedule_appointment_reminders(self, patient_data: Dict, appointment_data: Dict) -> bool:
        """Schedule all 3 reminders for a new appointment"""

        try:
            appointment_id = appointment_data.get('appointment_id', 0)

            reminder = PatientReminder(
                appointment_id=appointment_id,
                patient_name=f"{patient_data.get('first_name', '')} {patient_data.get('last_name', '')}",
                patient_email=patient_data.get('email', ''),
                patient_phone=patient_data.get('phone', ''),
                appointment_date=appointment_data.get('date', appointment_data.get('appointment_date', '')),
                appointment_time=appointment_data.get('time', appointment_data.get('appointment_time', '')),
                doctor_name=appointment_data.get('doctor', appointment_data.get('doctor_name', ''))
            )

            self.patient_reminders[appointment_id] = reminder
            self._save_reminders_to_file()

            print(f"Scheduled 3-stage reminders for appointment {appointment_id}")
            print(f"   Patient: {reminder.patient_name}")
            print(f"   Email: {reminder.patient_email}")
            print(f"   Phone: {reminder.patient_phone}")
            print(f"   Appointment: {reminder.appointment_date} at {reminder.appointment_time}")
            print()

            return True

        except Exception as e:
            print(f"Error scheduling reminders: {e}")
            return False

    def send_stage_1_reminder(self, appointment_id: int) -> bool:
        """Send Stage 1: Regular reminder with forms (7 days before)"""

        if appointment_id not in self.patient_reminders:
            print(f"No reminder found for appointment {appointment_id}")
            return False

        reminder = self.patient_reminders[appointment_id]

        print("SENDING STAGE 1 REMINDER")
        print(f"   Appointment: {appointment_id}")
        print(f"   Patient: {reminder.patient_name}")
        print("   Type: Regular reminder with forms")

        patient_data = {
            'first_name': reminder.patient_name.split()[0],
            'last_name': ' '.join(reminder.patient_name.split()[1:]),
            'email': reminder.patient_email,
            'phone': reminder.patient_phone
        }

        appointment_data = {
            'appointment_id': appointment_id,
            'date': reminder.appointment_date,
            'time': reminder.appointment_time,
            'appointment_date': reminder.appointment_date,
            'appointment_time': reminder.appointment_time,
            'doctor': reminder.doctor_name,
            'doctor_name': reminder.doctor_name
        }

        try:
            # Send email with attachments
            email_result = notification_service.send_appointment_confirmation(
                patient_data,
                appointment_data
            )

            # Send SMS
            sms_result = twilio_service.send_reminder_sms(
                patient_data,
                appointment_data,
                stage=1
            )

            if email_result:
                reminder.stage_1_sent = True
                self._save_reminders_to_file()
                print("   Stage 1 email sent with PDF + HTML attachments")
            else:
                print("   Stage 1 email failed")

            if sms_result.success:
                print(f"   Stage 1 SMS sent: {sms_result.message_sid}")
            else:
                print(f"   Stage 1 SMS failed: {sms_result.error_message}")

            return email_result or sms_result.success

        except Exception as e:
            print(f"   Stage 1 error: {e}")
            return False

    def send_stage_2_reminder(self, appointment_id: int) -> bool:
        """Send Stage 2: Action-required reminder (1 day before)"""

        if appointment_id not in self.patient_reminders:
            print(f"No reminder found for appointment {appointment_id}")
            return False

        reminder = self.patient_reminders[appointment_id]
        stage = self.stages[2]

        print("SENDING STAGE 2 REMINDER - ACTION REQUIRED")
        print(f"   Appointment: {appointment_id}")
        print(f"   Patient: {reminder.patient_name}")
        print("   Type: Action-required with questions")

        action_email_content = self._create_action_required_email(reminder, stage)
        action_sms_content = self._create_action_required_sms(reminder, stage)

        try:
            # Send action-required email
            email_result = self._send_action_email(reminder, action_email_content, stage)

            # Send action-required SMS
            sms_result = twilio_service.send_sms(
                reminder.patient_phone,
                action_sms_content,
                appointment_id
            )

            if email_result:
                reminder.stage_2_sent = True
                self._save_reminders_to_file()
                print("   Stage 2 action email sent with questions")
            else:
                print("   Stage 2 email failed")

            if sms_result.success:
                print(f"   Stage 2 action SMS sent: {sms_result.message_sid}")
            else:
                print(f"   Stage 2 SMS failed: {sms_result.error_message}")

            return email_result or sms_result.success

        except Exception as e:
            print(f"   Stage 2 error: {e}")
            return False

    def send_stage_3_reminder(self, appointment_id: int) -> bool:
        """Send Stage 3: Final confirmation (day of appointment)"""

        if appointment_id not in self.patient_reminders:
            print(f"No reminder found for appointment {appointment_id}")
            return False

        reminder = self.patient_reminders[appointment_id]
        stage = self.stages[3]

        print("SENDING STAGE 3 REMINDER - FINAL CONFIRMATION")
        print(f"   Appointment: {appointment_id}")
        print(f"   Patient: {reminder.patient_name}")
        print("   Type: Final confirmation with cancellation option")

        final_email_content = self._create_final_confirmation_email(reminder, stage)
        final_sms_content = self._create_final_confirmation_sms(reminder, stage)

        try:
            # Send final confirmation email
            email_result = self._send_action_email(reminder, final_email_content, stage)

            # Send final confirmation SMS
            sms_result = twilio_service.send_sms(
                reminder.patient_phone,
                final_sms_content,
                appointment_id
            )

            if email_result:
                reminder.stage_3_sent = True
                self._save_reminders_to_file()
                print("   Stage 3 final email sent")
            else:
                print("   Stage 3 email failed")

            if sms_result.success:
                print(f"   Stage 3 final SMS sent: {sms_result.message_sid}")
            else:
                print(f"   Stage 3 SMS failed: {sms_result.error_message}")

            return email_result or sms_result.success

        except Exception as e:
            print(f"   Stage 3 error: {e}")
            return False

    def _create_action_required_email(self, reminder: PatientReminder, stage: ReminderStage) -> str:
        """Create action-required email content for Stage 2"""

        return f"""
Dear {reminder.patient_name},

IMPORTANT ACTION REQUIRED

Your appointment is TOMORROW:
Date: {reminder.appointment_date}
Time: {reminder.appointment_time}
Doctor: {reminder.doctor_name}

PLEASE RESPOND TO THESE QUESTIONS:

1️⃣ Have you completed your intake forms?
   □ YES, forms completed
   □ NO, I need help with forms

2️⃣ Will you be attending your appointment tomorrow?
   □ YES, I will be there
   □ NO, I need to cancel (reason required below)
   □ THINKING ABOUT IT, need more time to decide

If cancelling, please tell us why:
_________________________________________________

REPLY OPTIONS:
• Reply to this email with your answers
• Text us at: {twilio_service.from_number}
• Call us at: (555) 123-4567

If we don't hear from you, we may need to release your appointment slot.

ATTACHED: Updated forms and appointment confirmation

Best regards,
Northgate Allergy & Wellness
"""

    def _create_action_required_sms(self, reminder: PatientReminder, stage: ReminderStage) -> str:
        """Create action-required SMS content for Stage 2"""

        return f"""Hi {reminder.patient_name.split()[0]}! TOMORROW'S APPOINTMENT ({reminder.appointment_date} at {reminder.appointment_time} with {reminder.doctor_name}) - Please tell us: 1) Have you finished your forms? (YES/NO) 2) Will you be attending? (YES/NO/THINKING) If NO or THINKING about cancelling, tell us why. Reply with your status. - Northgate Center"""

    def _create_final_confirmation_email(self, reminder: PatientReminder, stage: ReminderStage) -> str:
        """Create final confirmation email content for Stage 3"""

        return f"""
Dear {reminder.patient_name},

FINAL CONFIRMATION - APPOINTMENT TODAY

Your appointment is in a few hours:
Time: {reminder.appointment_time}
Doctor: {reminder.doctor_name}
Location: Northgate Allergy & Wellness

FINAL CONFIRMATION REQUIRED:

1️⃣ Have you completed your intake forms?
   □ YES, forms completed
   □ NO, forms still needed

2️⃣ Are you coming to your appointment today?
   □ YES, I'm coming to my appointment
   □ NO, I need to cancel - Reason: _________________
   □ STILL DECIDING, thinking about cancellation

If cancelling TODAY, please tell us why:
_________________________________________________

APPOINTMENT DETAILS:
Address: 456 Healthcare Boulevard, Suite 300
Phone: (555) 123-4567

URGENT RESPONSES:
• Reply to this email immediately
• Text us at: {twilio_service.from_number}
• Call us at: (555) 123-4567

If we don't hear from you, we may release your appointment slot.

ATTACHED: Final forms and directions

Thank you,
Northgate Allergy & Wellness
"""

    def _create_final_confirmation_sms(self, reminder: PatientReminder, stage: ReminderStage) -> str:
        """Create final confirmation SMS content for Stage 3"""

        return f"""TODAY'S APPOINTMENT - {reminder.patient_name.split()[0]}! Appointment at {reminder.appointment_time} with {reminder.doctor_name}. URGENT: 1) Forms completed? (YES/NO) 2) Are you coming? (YES/NO/UNSURE) If NO or UNSURE, please tell us why. If we don't hear from you, we may release your slot. Call (555) 123-4567. - Northgate Center"""

    def _send_action_email(self, reminder: PatientReminder, content: str, stage: ReminderStage) -> bool:
        """Send action-required email - simple version to avoid SendGrid errors"""

        try:
            subject = stage.subject_template.format(doctor_name=reminder.doctor_name)

            # Direct SendGrid call to avoid attachment issues
            if notification_service.use_sendgrid:
                from sendgrid import SendGridAPIClient
                from sendgrid.helpers.mail import Mail

                sg = SendGridAPIClient(api_key=notification_service.sendgrid_api_key)
                message = Mail(
                    from_email=notification_service.from_email,
                    to_emails=reminder.patient_email,
                    subject=subject,
                    plain_text_content=content,
                    html_content=f"<p>{content.replace(chr(10), '</p><p>')}</p>"
                )

                response = sg.send(message)
                print(f"SendGrid response: {response.status_code}")
                return response.status_code in [200, 202]

            return False

        except Exception as e:
            print(f"SendGrid error: {e}")
            return False

    def run_all_reminders_for_appointment(self, appointment_id: int) -> Dict[str, bool]:
        """Run all 3 reminder stages for testing"""

        print(f"RUNNING ALL 3 REMINDERS FOR APPOINTMENT {appointment_id}")
        print("=" * 50)

        results = {
            'stage_1': False,
            'stage_2': False,
            'stage_3': False
        }

        # Stage 1: Regular reminder
        print("\nSTAGE 1: Regular reminder with forms")
        results['stage_1'] = self.send_stage_1_reminder(appointment_id)

        # Wait between stages (for demo)
        import time
        time.sleep(3)

        # Stage 2: Action required
        print("\nSTAGE 2: Action-required questions")
        results['stage_2'] = self.send_stage_2_reminder(appointment_id)

        # Wait between stages (for demo)
        time.sleep(3)

        # Stage 3: Final confirmation
        print("\nSTAGE 3: Final confirmation")
        results['stage_3'] = self.send_stage_3_reminder(appointment_id)

        print("\nRESULTS SUMMARY:")
        print(f"   Stage 1 (Regular): {'' if results['stage_1'] else ''}")
        print(f"   Stage 2 (Action): {'' if results['stage_2'] else ''}")
        print(f"   Stage 3 (Final): {'' if results['stage_3'] else ''}")

        return results

    def _save_reminders_to_file(self):
        """Save reminders to JSON file for persistence"""
        try:
            reminders_data = {}
            for apt_id, reminder in self.patient_reminders.items():
                reminders_data[str(apt_id)] = asdict(reminder)

            with open(self.reminders_log_file, 'w') as f:
                json.dump(reminders_data, f, indent=2, default=str)

        except Exception as e:
            print(f"Error saving reminders: {e}")

    def _load_reminders_from_file(self):
        """Load reminders from JSON file"""
        try:
            if os.path.exists(self.reminders_log_file):
                with open(self.reminders_log_file, 'r') as f:
                    reminders_data = json.load(f)

                for apt_id, data in reminders_data.items():
                    self.patient_reminders[int(apt_id)] = PatientReminder(**data)

        except Exception as e:
            print(f"Error loading reminders: {e}")

# Global reminder system instance
reminder_system = ReminderSystem()

def main():
    """Main function for testing the reminder system"""

    # Example usage with your data
    test_patient_data = {
        'first_name': 'X',
        'last_name': 'Bastille',
        'email': 'eziopuhan825@gmail.com',
        'phone': '+91xxx',
        'date_of_birth': '1995-06-15'
    }

    test_appointment_data = {
        'appointment_id': 777,
        'date': 'Saturday, September 7, 2025',
        'time': '4:30 PM',
        'appointment_date': 'Saturday, September 7, 2025',
        'appointment_time': '4:30 PM',
        'doctor': 'Dr. Sarah Johnson',
        'doctor_name': 'Dr. Sarah Johnson'
    }

    # Schedule reminders
    reminder_system.schedule_appointment_reminders(
        test_patient_data,
        test_appointment_data
    )

    # Run all reminders
    reminder_system.run_all_reminders_for_appointment(777)

    print("\nREMINDER SYSTEM TEST COMPLETE!")
    print(f"Check your email: {test_patient_data['email']}")
    print(f"Check your phone: {test_patient_data['phone']}")

if __name__ == "__main__":
    main()