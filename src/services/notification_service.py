"""
Enhanced Notification and Reminder Service for Medical AI Scheduler
Phase 3: Email automation, insurance collection, and form distribution
"""

from datetime import datetime, date, timedelta
from typing import List, Dict, Optional, Union
from dataclasses import dataclass, asdict
import smtplib
import ssl
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import os
import base64

# Third-party email services
try:
    from sendgrid import SendGridAPIClient
    from sendgrid.helpers.mail import Mail, From, To, Subject, PlainTextContent, HtmlContent, Attachment, FileContent, FileName, FileType, Disposition
    SENDGRID_AVAILABLE = True
except ImportError:
    SENDGRID_AVAILABLE = False
    print("SendGrid not available, using SMTP fallback")

from config.settings import settings
from src.services.form_service import form_service

@dataclass
class NotificationTemplate:
    """Template for notifications"""
    subject: str
    message: str
    html_message: Optional[str] = None
    notification_type: str = "email"
    reminder_stage: int = 0
    requires_action: bool = False

@dataclass
class ReminderSchedule:
    """Schedule for appointment reminders"""
    appointment_id: int
    patient_email: str
    patient_phone: str
    patient_name: str
    appointment_date: date
    appointment_time: str
    doctor_name: str
    location: str
    duration: int
    reminders_sent: List[int]
    forms_sent: bool = False
    insurance_collected: bool = False
    confirmation_received: bool = False

@dataclass
class InsuranceInfo:
    """Insurance information structure"""
    primary_company: str
    primary_member_id: str
    primary_group_number: str
    secondary_company: Optional[str] = None
    secondary_member_id: Optional[str] = None
    secondary_group_number: Optional[str] = None
    verified: bool = False
    verification_date: Optional[datetime] = None

@dataclass
class EmailResult:
    """Result of email sending operation"""
    success: bool
    message_id: Optional[str] = None
    error_message: Optional[str] = None
    recipient: Optional[str] = None

class NotificationService:
    """
    Enhanced Service for handling all appointment notifications and reminders
    Phase 3: SMTP automation, insurance collection, form distribution
    """

    def __init__(self):
        # Email configuration using settings
        self.smtp_server = os.getenv('SMTP_SERVER', 'smtp.gmail.com')
        self.smtp_port = int(os.getenv('SMTP_PORT', '587'))
        self.smtp_username = os.getenv('SMTP_USERNAME', '')
        self.smtp_password = os.getenv('SMTP_PASSWORD', '')
        self.sendgrid_api_key = settings.SENDGRID_API_KEY or ''
        self.from_email = settings.FROM_EMAIL
        self.from_name = settings.FROM_NAME

        # Service configuration
        self.mock_mode = settings.USE_MOCK_EMAIL or not (self.smtp_username or self.sendgrid_api_key)
        self.use_sendgrid = SENDGRID_AVAILABLE and bool(self.sendgrid_api_key)

        # Templates and schedules
        self.templates = self._load_templates()
        self.reminder_schedules: Dict[int, ReminderSchedule] = {}
        self.insurance_requests: Dict[int, InsuranceInfo] = {}

        print("Notification Service initialized:")
        print(f"   Mode: {'SendGrid' if self.use_sendgrid else 'SMTP' if not self.mock_mode else 'MOCK'}")
        print(f"   From: {self.from_email}")

    def _load_templates(self) -> Dict[str, NotificationTemplate]:
        """Load enhanced notification templates with HTML support"""

        return {
            "confirmation_email": NotificationTemplate(
                subject=f"Appointment Confirmed - {settings.CLINIC_NAME}",
                message="""Dear {patient_name},

Your appointment has been confirmed!

APPOINTMENT DETAILS:
• Date: {appointment_date}
• Time: {appointment_time}
• Doctor: {doctor_name}
• Duration: {duration} minutes
• Location: {location}

INSURANCE INFORMATION:
{insurance_info}

IMPORTANT NEXT STEPS:
1. Complete the attached patient intake forms
2. Return forms 24 hours before your appointment
3. Bring photo ID and insurance cards
4. Arrive 15 minutes early for check-in

Questions? Call us at {clinic_phone}

Thank you for choosing {clinic_name}!

Best regards,
{clinic_name} Team""",
                notification_type="email",
                reminder_stage=0
            ),

            "reminder_1": NotificationTemplate(
                subject=f"Appointment Reminder - {settings.CLINIC_NAME} (3 days)",
                message="""Dear {patient_name},

This is a friendly reminder about your upcoming appointment:

APPOINTMENT (in 3 days):
• Date: {appointment_date}
• Time: {appointment_time}
• Doctor: {doctor_name}
• Location: {location}

PREPARATION CHECKLIST:
Complete patient intake forms (if not done already)
Gather insurance cards and photo ID
Prepare list of current medications
Review any pre-visit instructions

Need to reschedule? Call us at {clinic_phone}

We look forward to seeing you!

Best regards,
{clinic_name} Team""",
                notification_type="email",
                reminder_stage=1
            ),

            "reminder_2": NotificationTemplate(
                subject="URGENT: Appointment Tomorrow - Forms Required",
                message="""Dear {patient_name},

URGENT REMINDER: Your appointment is TOMORROW!

APPOINTMENT DETAILS:
• Date: {appointment_date} (TOMORROW)
• Time: {appointment_time}
• Doctor: {doctor_name}
• Location: {location}

ACTION REQUIRED:
1. Have you completed your intake forms?
   Reply: YES or NO

2. Is your visit still confirmed?
   Reply: CONFIRMED or CANCEL with reason

LAST CHANCE to complete forms!
If forms aren't submitted by tonight, you may need to arrive 30 minutes early.

Call us immediately: {clinic_phone}

Best regards,
{clinic_name} Team""",
                notification_type="email",
                reminder_stage=2,
                requires_action=True
            ),

            "reminder_3": NotificationTemplate(
                subject="FINAL REMINDER: Appointment Today",
                message="""Dear {patient_name},

FINAL REMINDER: Your appointment is TODAY!

APPOINTMENT DETAILS:
• Date: {appointment_date} (TODAY)
• Time: {appointment_time}
• Doctor: {doctor_name}
• Location: {location}

IMMEDIATE ACTION REQUIRED:
1. Confirm your attendance: Reply CONFIRMED or CANCEL
2. Reason if cancelling: _________________

If we don't hear from you, we may release your slot to other patients.

Call NOW: {clinic_phone}

Best regards,
{clinic_name} Team""",
                notification_type="email",
                reminder_stage=3,
                requires_action=True
            ),

            "insurance_collection": NotificationTemplate(
                subject=f"Insurance Information Required - {settings.CLINIC_NAME}",
                message="""Dear {patient_name},

We need to collect your insurance information for your upcoming appointment:

APPOINTMENT: {appointment_date} at {appointment_time}
DOCTOR: {doctor_name}

REQUIRED INSURANCE INFORMATION:

PRIMARY INSURANCE:
• Insurance Company: _________________
• Member ID: _________________
• Group Number: _________________

SECONDARY INSURANCE (if applicable):
• Insurance Company: _________________
• Member ID: _________________
• Group Number: _________________

Please provide this information by:
1. Replying to this email with the details above
2. Calling us at {clinic_phone}
3. Uploading photos of your insurance cards to our patient portal

Important: Without insurance information, you may be responsible for full payment at time of service.

Thank you,
{clinic_name} Team""",
                notification_type="email",
                reminder_stage=0,
                requires_action=True
            )
        }

    def send_immediate_appointment_confirmation(self, patient_data: Dict, appointment_data: Dict) -> EmailResult:
        """Send immediate appointment confirmation email with ONLY intake forms (no insurance)"""

        try:
            immediate_template = NotificationTemplate(
                subject=f"Appointment Confirmed - {settings.CLINIC_NAME}",
                message="""Dear {patient_name},

Your appointment has been confirmed!

APPOINTMENT DETAILS:
• Date: {appointment_date}
• Time: {appointment_time}
• Doctor: {doctor_name}
• Duration: {duration} minutes
• Location: {location}

IMPORTANT NEXT STEPS:
1. Complete the attached patient intake forms
2. Return forms 24 hours before your appointment
3. Bring photo ID for check-in
4. Arrive 15 minutes early for check-in

Questions? Call us at {clinic_phone}

Note: Insurance information will be collected separately for billing purposes.

Thank you for choosing {clinic_name}!

Best regards,
{clinic_name} Team""",
                notification_type="email"
            )

            # Prepare email data - Use correct keys from slot data
            email_data = {
                "patient_name": f"{patient_data.get('first_name', '')} {patient_data.get('last_name', '')}",
                "appointment_date": appointment_data.get('date', appointment_data.get('appointment_date', 'TBD')),
                "appointment_time": appointment_data.get('time', appointment_data.get('appointment_time', 'TBD')),
                "doctor_name": appointment_data.get('doctor', appointment_data.get('doctor_name', 'Dr. Anderson')),
                "duration": appointment_data.get('duration', 60),
                "location": appointment_data.get('location', settings.CLINIC_ADDRESS),
                "clinic_name": settings.CLINIC_NAME,
                "clinic_phone": settings.CLINIC_PHONE
            }

            # Format message
            subject = immediate_template.subject.format(**email_data)
            plain_message = immediate_template.message.format(**email_data)

            # Prepare attachments - ONLY intake PDF and appointment confirmation HTML (no insurance form)
            patient_with_appointment = patient_data.copy()
            patient_with_appointment['appointment_data'] = appointment_data
            attachments = self._prepare_patient_forms(patient_with_appointment, form_types=["intake_form_pdf", "appointment_confirmation_html"])

            # Send email
            result = self._send_email(
                to_email=patient_data.get('email', ''),
                to_name=email_data["patient_name"],
                subject=subject,
                plain_content=plain_message,
                attachments=attachments
            )

            if result.success:
                self._schedule_reminders(patient_data, appointment_data)
                print(f"Immediate confirmation sent to {patient_data.get('email', '')}")

            return result

        except Exception as e:
            print(f"Error sending immediate confirmation: {e}")
            return EmailResult(
                success=False,
                error_message=str(e),
                recipient=patient_data.get('email', '')
            )

    def send_insurance_collection_email(self, patient_data: Dict, appointment_data: Dict, insurance_info: Optional[Dict] = None) -> EmailResult:
        """DISABLED: Insurance collection now handled in-chat, not via separate email"""

        patient_name = f"{patient_data.get('first_name', '')} {patient_data.get('last_name', '')}"
        print(f"Insurance collection email DISABLED - insurance now collected in-chat for {patient_name}")

        # Return success but don't actually send anything
        return EmailResult(
            success=True,
            message_id="disabled",
            recipient=patient_data.get('email', '')
        )

    def send_appointment_confirmation(self, patient_data: Dict, appointment_data: Dict, include_forms: bool = True, insurance_info: Optional[Dict] = None) -> EmailResult:
        """Legacy method - maintained for backward compatibility. Use send_immediate_appointment_confirmation + send_insurance_collection_email instead"""

        try:
            template = self.templates["confirmation_email"]

            # Prepare insurance information display
            insurance_display = ""
            if insurance_info:
                insurance_display = f"• Primary Insurance: {insurance_info.get('company', 'N/A')}\n"
                if insurance_info.get('member_id'):
                    insurance_display += f"• Member ID: {insurance_info.get('member_id', 'N/A')}\n"
                if insurance_info.get('group_number'):
                    insurance_display += f"• Group Number: {insurance_info.get('group_number', 'N/A')}\n"
            elif appointment_data.get('has_insurance') and appointment_data.get('insurance_company'):
                insurance_display = f"• Primary Insurance: {appointment_data.get('insurance_company', 'N/A')}\n"
                if appointment_data.get('member_id'):
                    insurance_display += f"• Member ID: {appointment_data.get('member_id', 'N/A')}\n"
                if appointment_data.get('group_number'):
                    insurance_display += f"• Group Number: {appointment_data.get('group_number', 'N/A')}\n"
                if appointment_data.get('secondary_insurance'):
                    insurance_display += f"• Secondary Insurance: {appointment_data.get('secondary_insurance')}\n"
            else:
                insurance_display = "• Insurance information will be collected at your appointment"

            # Prepare email data with proper field mapping
            email_data = {
                "patient_name": f"{patient_data.get('first_name', '')} {patient_data.get('last_name', '')}",
                "appointment_date": appointment_data.get('appointment_date') or appointment_data.get('date', 'TBD'),
                "appointment_time": appointment_data.get('appointment_time') or appointment_data.get('time', 'TBD'),
                "doctor_name": appointment_data.get('doctor_name', 'Dr. Anderson'),
                "duration": appointment_data.get('duration', 60),
                "location": appointment_data.get('location', settings.CLINIC_ADDRESS),
                "clinic_name": settings.CLINIC_NAME,
                "clinic_phone": settings.CLINIC_PHONE,
                "clinic_email": self.from_email,
                "insurance_info": insurance_display
            }

            # Format message
            subject = template.subject.format(**email_data)
            plain_message = template.message.format(**email_data)

            # Prepare attachments
            attachments = []
            if include_forms:
                forms = self._prepare_patient_forms(patient_data)
                attachments.extend(forms)

            # Send email
            result = self._send_email(
                to_email=patient_data.get('email', ''),
                to_name=email_data["patient_name"],
                subject=subject,
                plain_content=plain_message,
                attachments=attachments
            )

            if result.success:
                self._schedule_reminders(patient_data, appointment_data)
                print(f"Confirmation sent to {patient_data.get('email', '')}")

            return result

        except Exception as e:
            print(f"Error sending confirmation: {e}")
            return EmailResult(
                success=False,
                error_message=str(e),
                recipient=patient_data.get('email', '')
            )

    def collect_insurance_information(self, patient_data: Dict, appointment_data: Dict) -> EmailResult:
        """Send email to collect insurance information"""

        try:
            template = self.templates["insurance_collection"]

            # Prepare email data
            email_data = {
                "patient_name": f"{patient_data.get('first_name', '')} {patient_data.get('last_name', '')}",
                "appointment_date": appointment_data.get('date', ''),
                "appointment_time": appointment_data.get('time', ''),
                "doctor_name": appointment_data.get('doctor_name', ''),
                "clinic_name": settings.CLINIC_NAME,
                "clinic_phone": settings.CLINIC_PHONE,
                "clinic_email": self.from_email
            }

            # Format message
            subject = template.subject.format(**email_data)
            message = template.message.format(**email_data)

            # Send email
            result = self._send_email(
                to_email=patient_data.get('email', ''),
                to_name=email_data["patient_name"],
                subject=subject,
                plain_content=message
            )

            if result.success:
                # Track insurance collection request
                appointment_id = appointment_data.get('id', 0)
                self.insurance_requests[appointment_id] = InsuranceInfo(
                    primary_company="",
                    primary_member_id="",
                    primary_group_number="",
                    verified=False
                )
                print(f"Insurance collection request sent to {patient_data.get('email', '')}")

            return result

        except Exception as e:
            print(f"Error sending insurance collection: {e}")
            return EmailResult(
                success=False,
                error_message=str(e),
                recipient=patient_data.get('email', '')
            )

    def distribute_forms(self, patient_data: Dict, appointment_data: Dict, form_types: Optional[List[str]] = None) -> EmailResult:
        """Distribute patient intake forms via email"""

        try:
            # Prepare forms
            forms = self._prepare_patient_forms(patient_data, form_types)

            # Send email with forms
            result = self._send_email(
                to_email=patient_data.get('email', ''),
                to_name=f"{patient_data.get('first_name', '')} {patient_data.get('last_name', '')}",
                subject=f"Patient Intake Forms - {settings.CLINIC_NAME}",
                plain_content="Please find your patient intake forms attached.",
                attachments=forms
            )

            return result

        except Exception as e:
            print(f"Error distributing forms: {e}")
            return EmailResult(
                success=False,
                error_message=str(e),
                recipient=patient_data.get('email', '')
            )

    def _schedule_reminders(self, patient_data: Dict, appointment_data: Dict):
        """Schedule 3-stage reminder system"""

        appointment_id = appointment_data.get('id', 0)

        reminder_schedule = ReminderSchedule(
            appointment_id=appointment_id,
            patient_email=patient_data.get('email', ''),
            patient_phone=patient_data.get('phone', ''),
            patient_name=f"{patient_data.get('first_name', '')} {patient_data.get('last_name', '')}",
            appointment_date=appointment_data.get('date', date.today()),
            appointment_time=appointment_data.get('time', ''),
            doctor_name=appointment_data.get('doctor_name', ''),
            location=appointment_data.get('location', settings.CLINIC_ADDRESS),
            duration=appointment_data.get('duration', 60),
            reminders_sent=[],
            forms_sent=True,
            insurance_collected=False,
            confirmation_received=False
        )

        self.reminder_schedules[appointment_id] = reminder_schedule
        print(f"Reminder schedule created for appointment {appointment_id}")

    def process_reminder_batch(self, check_date: date = None) -> Dict[str, int]:
        """Process scheduled reminders for a given date"""

        if check_date is None:
            check_date = date.today()

        results = {"reminder_1": 0, "reminder_2": 0, "reminder_3": 0, "errors": 0}

        for appointment_id, schedule in self.reminder_schedules.items():
            try:
                # Calculate days until appointment
                days_until = (schedule.appointment_date - check_date).days

                # Determine which reminder to send
                reminder_stage = None
                if days_until == 3 and 1 not in schedule.reminders_sent:
                    reminder_stage = 1
                elif days_until == 1 and 2 not in schedule.reminders_sent:
                    reminder_stage = 2
                elif days_until == 0 and 3 not in schedule.reminders_sent:
                    reminder_stage = 3

                if reminder_stage:
                    success = self._send_reminder(schedule, reminder_stage)
                    if success:
                        schedule.reminders_sent.append(reminder_stage)
                        results[f"reminder_{reminder_stage}"] += 1
                    else:
                        results["errors"] += 1

            except Exception as e:
                print(f"Error processing reminder for appointment {appointment_id}: {e}")
                results["errors"] += 1

        return results

    def _send_reminder(self, schedule: ReminderSchedule, stage: int) -> bool:
        """Send specific reminder stage"""

        try:
            template_key = f"reminder_{stage}"
            template = self.templates[template_key]

            # Prepare email data
            email_data = {
                "patient_name": schedule.patient_name,
                "appointment_date": schedule.appointment_date.strftime("%A, %B %d, %Y"),
                "appointment_time": schedule.appointment_time,
                "doctor_name": schedule.doctor_name,
                "location": schedule.location,
                "clinic_name": settings.CLINIC_NAME,
                "clinic_phone": settings.CLINIC_PHONE
            }

            # Format message
            subject = template.subject.format(**email_data)
            message = template.message.format(**email_data)

            # Send reminder
            result = self._send_email(
                to_email=schedule.patient_email,
                to_name=schedule.patient_name,
                subject=subject,
                plain_content=message
            )

            if result.success:
                print(f"Reminder {stage} sent to {schedule.patient_email}")
                return True
            else:
                print(f"Failed to send reminder {stage} to {schedule.patient_email}")
                return False

        except Exception as e:
            print(f"Error sending reminder: {e}")
            return False

    def _send_email(self, to_email: str, to_name: str, subject: str, plain_content: str,
                   html_content: Optional[str] = None, attachments: Optional[List[Dict]] = None) -> EmailResult:
        """Send email using available service (SendGrid or SMTP)"""

        if self.mock_mode:
            return self._send_mock_email(to_email, to_name, subject, plain_content)

        if self.use_sendgrid:
            return self._send_sendgrid_email(to_email, to_name, subject, plain_content, html_content, attachments)
        else:
            return self._send_smtp_email(to_email, to_name, subject, plain_content, html_content, attachments)

    def _send_mock_email(self, to_email: str, to_name: str, subject: str, content: str) -> EmailResult:
        """Send mock email for testing/demo"""

        print("MOCK EMAIL SENT:")
        print(f"   To: {to_name} <{to_email}>")
        print(f"   Subject: {subject}")
        print(f"   Content preview: {content[:100]}...")

        return EmailResult(
            success=True,
            message_id=f"mock_{datetime.now().timestamp()}",
            recipient=to_email
        )

    def _send_sendgrid_email(self, to_email: str, to_name: str, subject: str, plain_content: str,
                           html_content: Optional[str] = None, attachments: Optional[List[Dict]] = None) -> EmailResult:
        """Send email using SendGrid API with proper multiple attachment support"""

        try:
            mail = Mail(
                from_email=From(self.from_email, self.from_name),
                to_emails=To(to_email, to_name),
                subject=Subject(subject),
                plain_text_content=PlainTextContent(plain_content)
            )

            # Add HTML content if provided
            if html_content:
                mail.content.append(HtmlContent(html_content))

            # Add attachments if provided - SendGrid requires all attachments at once
            if attachments:
                sendgrid_attachments = []
                for attachment_data in attachments:
                    try:
                        attachment = Attachment(
                            FileContent(attachment_data['content']),
                            FileName(attachment_data['filename']),
                            FileType(attachment_data['type']),
                            Disposition('attachment')
                        )
                        sendgrid_attachments.append(attachment)
                        print(f"Prepared attachment: {attachment_data['filename']} ({attachment_data['type']})")

                    except Exception as e:
                        print(f"Failed to prepare attachment {attachment_data.get('filename', 'unknown')}: {e}")

                # Set all attachments at once using the attachments property
                if sendgrid_attachments:
                    mail.attachment = sendgrid_attachments
                    print(f"Added {len(sendgrid_attachments)} attachments to email")

            # Send email
            sg = SendGridAPIClient(api_key=self.sendgrid_api_key)
            response = sg.send(mail)

            print(f"SendGrid response: {response.status_code}")

            return EmailResult(
                success=True,
                message_id=response.headers.get('X-Message-Id'),
                recipient=to_email
            )

        except Exception as e:
            print(f"SendGrid error: {e}")
            return EmailResult(success=False, error_message=str(e), recipient=to_email)

    def _send_smtp_email(self, to_email: str, to_name: str, subject: str, plain_content: str,
                        html_content: Optional[str] = None, attachments: Optional[List[Dict]] = None) -> EmailResult:
        """Send email using SMTP"""

        try:
            msg = MIMEMultipart('alternative')
            msg['Subject'] = subject
            msg['From'] = f"{self.from_name} <{self.from_email}>"
            msg['To'] = f"{to_name} <{to_email}>"

            # Add text content
            msg.attach(MIMEText(plain_content, 'plain'))

            # Add HTML content if provided
            if html_content:
                msg.attach(MIMEText(html_content, 'html'))

            # Send email
            context = ssl.create_default_context()
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls(context=context)
                server.login(self.smtp_username, self.smtp_password)
                server.sendmail(self.from_email, to_email, msg.as_string())

            return EmailResult(
                success=True,
                message_id=f"smtp_{datetime.now().timestamp()}",
                recipient=to_email
            )

        except Exception as e:
            return EmailResult(success=False, error_message=str(e), recipient=to_email)

    def _prepare_patient_forms(self, patient_data: Dict, form_types: Optional[List[str]] = None) -> List[Dict]:
        """Prepare patient intake forms for email attachment including actual PDF form"""

        attachments = []

        try:
            # Default form types
            if form_types is None:
                form_types = ["intake_form_pdf", "appointment_confirmation_html"]

            for form_type in form_types:
                if form_type == "intake_form_pdf":
                    pdf_path = form_service.prepare_intake_form(patient_data)
                    if pdf_path and os.path.exists(pdf_path):
                        with open(pdf_path, 'rb') as pdf_file:
                            pdf_content = pdf_file.read()

                        attachments.append({
                            'filename': "New_Patient_Intake_Form.pdf",
                            'content': base64.b64encode(pdf_content).decode(),
                            'type': 'application/pdf'
                        })
                        print(f"Added PDF intake form: {pdf_path}")

                elif form_type == "appointment_confirmation_html":
                    appointment_data = patient_data.get('appointment_data') if 'appointment_data' in patient_data else {}
                    confirmation_html = form_service.create_appointment_confirmation_html(patient_data, appointment_data)

                    attachments.append({
                        'filename': "Appointment_Confirmation.html",
                        'content': base64.b64encode(confirmation_html.encode()).decode(),
                        'type': 'text/html'
                    })
                    print("Added appointment confirmation HTML")

                # Insurance form handling removed - insurance collected separately

            print(f"Prepared {len(attachments)} forms for {patient_data.get('email', 'patient')}")
            return attachments

        except Exception as e:
            print(f"Error preparing patient forms: {e}")
            return []

    def _create_insurance_form(self, patient_data: Dict) -> str:
        """DISABLED: Insurance now collected in-chat, not via form"""
        return "Insurance collection disabled - handled in-chat conversation"

    def create_patient_intake_form(self, patient_data: Dict) -> str:
        """Create pre-filled patient intake form"""

        return f"""<!DOCTYPE html>
<html><head><title>New Patient Intake Form</title></head>
<body>
<h1>New Patient Intake Form</h1>
<p><strong>{settings.CLINIC_NAME}</strong></p>
<p>Patient: {patient_data.get('first_name', '')} {patient_data.get('last_name', '')}</p>
<p>Email: {patient_data.get('email', '')}</p>
<p>Please complete all sections and return 24 hours before your appointment.</p>
</body></html>"""

    def validate_insurance_info(self, insurance_data: Dict) -> Dict[str, Union[bool, List[str]]]:
        """Validate insurance information"""

        errors = []
        warnings = []

        # Required fields
        required_fields = ['primary_company', 'primary_member_id']

        for field in required_fields:
            if not insurance_data.get(field, '').strip():
                errors.append(f"Missing required field: {field.replace('_', ' ').title()}")

        return {'valid': len(errors) == 0, 'errors': errors, 'warnings': warnings}

    def process_insurance_response(self, appointment_id: int, insurance_data: Dict) -> bool:
        """Process insurance information response"""

        try:
            validation_result = self.validate_insurance_info(insurance_data)

            if validation_result['valid']:
                insurance_info = InsuranceInfo(
                    primary_company=insurance_data.get('primary_company', ''),
                    primary_member_id=insurance_data.get('primary_member_id', ''),
                    primary_group_number=insurance_data.get('primary_group_number', ''),
                    verified=True,
                    verification_date=datetime.now()
                )

                self.insurance_requests[appointment_id] = insurance_info

                if appointment_id in self.reminder_schedules:
                    self.reminder_schedules[appointment_id].insurance_collected = True

                print(f"Insurance information processed for appointment {appointment_id}")
                return True
            else:
                print(f"Insurance validation failed: {validation_result['errors']}")
                return False

        except Exception as e:
            print(f"Error processing insurance response: {e}")
            return False

    def get_notification_status(self, appointment_id: int) -> Dict:
        """Get complete notification status for an appointment"""

        schedule = self.reminder_schedules.get(appointment_id)
        insurance = self.insurance_requests.get(appointment_id)

        if not schedule:
            return {"error": "No notification schedule found"}

        return {
            "appointment_id": appointment_id,
            "patient_email": schedule.patient_email,
            "appointment_date": schedule.appointment_date.strftime("%Y-%m-%d"),
            "reminders_sent": schedule.reminders_sent,
            "forms_sent": schedule.forms_sent,
            "insurance_collected": schedule.insurance_collected,
            "insurance_info": asdict(insurance) if insurance else None,
            "confirmation_received": schedule.confirmation_received,
            "days_until_appointment": (schedule.appointment_date - date.today()).days
        }

    def send_test_email(self) -> EmailResult:
        """Send test email to verify configuration"""

        test_patient = {
            "first_name": "Test",
            "last_name": "Patient",
            "email": self.from_email
        }

        test_appointment = {
            "date": (date.today() + timedelta(days=7)).strftime("%A, %B %d, %Y"),
            "time": "2:00 PM",
            "doctor_name": "Dr. Test",
            "duration": 30,
            "location": settings.CLINIC_ADDRESS
        }

        return self.send_appointment_confirmation(
            test_patient,
            test_appointment,
            include_forms=False
        )

# Global notification service instance
notification_service = NotificationService()