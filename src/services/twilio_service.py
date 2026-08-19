#!/usr/bin/env python3
"""
Twilio SMS Service for Phase 4: Advanced Reminder System
Handles SMS notifications and patient response collection
"""

from typing import Dict, Optional
from datetime import datetime
from dataclasses import dataclass
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Twilio imports (install with: pip install twilio)
try:
    from twilio.rest import Client
    from twilio.base.exceptions import TwilioException
    TWILIO_AVAILABLE = True
except ImportError:
    TWILIO_AVAILABLE = False
    print("Twilio SDK not available. Run: pip install twilio")

from config.settings import settings

@dataclass
class SMSResult:
    """Result of SMS sending operation"""
    success: bool
    message_sid: Optional[str] = None
    error_message: Optional[str] = None
    recipient: str = ""
    message_content: str = ""

@dataclass
class SMSResponse:
    """Incoming SMS response from patient"""
    from_number: str
    message_body: str
    timestamp: datetime
    response_type: str  # 'confirmation', 'cancellation', 'form_completion', 'other'
    parsed_data: Dict = None

class TwilioService:
    """
    Twilio SMS Service for Medical Appointment Reminders
    Phase 4: Automated 3-Stage Reminder System
    """

    def __init__(self):
        self.account_sid = os.getenv('TWILIO_ACCOUNT_SID', 'your_twilio_account_sid_here')
        self.auth_token = os.getenv('TWILIO_AUTH_TOKEN', 'your_twilio_auth_token_here')
        self.from_number = os.getenv('TWILIO_FROM_NUMBER', '+1234567890')

        # Check if we have real Twilio credentials
        self.is_configured = (
            self.account_sid and self.account_sid != 'your_twilio_account_sid_here' and
            self.auth_token and self.auth_token != 'your_twilio_auth_token_here' and
            TWILIO_AVAILABLE
        )

        if self.is_configured:
            try:
                self.client = Client(self.account_sid, self.auth_token)
                print("Twilio SMS Service: Real API mode")
            except Exception as e:
                print(f"Twilio initialization failed: {e}")
                self.is_configured = False
                self.client = None
        else:
            print("Twilio SMS Service: Mock mode (configure TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN)")
            self.client = None

    def send_sms(self, to_number: str, message: str, appointment_id: Optional[int] = None) -> SMSResult:
        """Send SMS message to patient"""

        # Clean phone number (remove spaces, dashes, etc.)
        clean_number = self._clean_phone_number(to_number)

        if self.is_configured and self.client:
            return self._send_real_sms(clean_number, message, appointment_id)
        else:
            return self._send_mock_sms(clean_number, message, appointment_id)

    def send_reminder_sms(self, patient_data: Dict, appointment_data: Dict, stage: int) -> SMSResult:
        """Send stage-specific reminder SMS"""

        patient_name = f"{patient_data.get('first_name', '')} {patient_data.get('last_name', '')}"
        phone_number = patient_data.get('phone', '')

        if not phone_number:
            return SMSResult(
                success=False,
                error_message="No phone number provided for patient",
                recipient=patient_name
            )

        # Generate stage-specific SMS content
        sms_content = self._generate_reminder_sms(patient_data, appointment_data, stage)

        return self.send_sms(phone_number, sms_content, appointment_data.get('appointment_id'))

    def _generate_reminder_sms(self, patient_data: Dict, appointment_data: Dict, stage: int) -> str:
        """Generate SMS content based on reminder stage"""

        patient_name = patient_data.get('first_name', 'Patient')
        clinic_name = settings.CLINIC_NAME
        clinic_phone = settings.CLINIC_PHONE

        # Extract appointment details
        appointment_date = appointment_data.get('date', appointment_data.get('appointment_date', 'TBD'))
        appointment_time = appointment_data.get('time', appointment_data.get('appointment_time', 'TBD'))
        doctor_name = appointment_data.get('doctor', appointment_data.get('doctor_name', 'Dr. Anderson'))

        if stage == 1:
            # Stage 1: Regular reminder (7 days before) - match working format
            return f"Sent from your Twilio trial account - Hello {patient_name}. Appointment reminder: {appointment_date} at {appointment_time} with {doctor_name}. Call (555) 123-4567 for questions. Northgate Allergy Center"

        elif stage == 2:
            # Stage 2: Action required (1 day before) - match working format
            return f"Sent from your Twilio trial account - Hi {patient_name}. Appointment {appointment_date} at {appointment_time} with {doctor_name}. Have you filled the forms? Is your visit confirmed? Call (555) 123-4567. Northgate Allergy Center"

        elif stage == 3:
            # Stage 3: Day of appointment - match working format
            return f"Sent from your Twilio trial account - Final reminder {patient_name}. Appointment TODAY at {appointment_time} with {doctor_name}. Is your visit confirmed? If canceling, mention reason. Call (555) 123-4567. Northgate Allergy Center"

        else:
            # Default reminder
            return f"""Hi {patient_name}!

Appointment reminder:
{appointment_date} at {appointment_time}
{doctor_name}

Call {clinic_phone} for questions.

- {clinic_name}"""

    def _send_real_sms(self, to_number: str, message: str, appointment_id: Optional[int] = None) -> SMSResult:
        """Send actual SMS via Twilio API"""

        try:
            # Add RiskCheck=disable to bypass fraud detection (Twilio Error 30453 fix)
            twilio_message = self.client.messages.create(
                body=message,
                from_=self.from_number,
                to=to_number,
                risk_check='disable'
            )

            print(f"SMS sent successfully to {to_number}")
            print(f"   Message SID: {twilio_message.sid}")
            print(f"   Status: {twilio_message.status}")

            return SMSResult(
                success=True,
                message_sid=twilio_message.sid,
                recipient=to_number,
                message_content=message
            )

        except TwilioException as e:
            print(f"Twilio SMS error: {e}")
            return SMSResult(
                success=False,
                error_message=str(e),
                recipient=to_number,
                message_content=message
            )
        except Exception as e:
            print(f"SMS sending error: {e}")
            return SMSResult(
                success=False,
                error_message=str(e),
                recipient=to_number,
                message_content=message
            )

    def _send_mock_sms(self, to_number: str, message: str, appointment_id: Optional[int] = None) -> SMSResult:
        """Mock SMS sending for testing"""

        print(f"MOCK SMS to {to_number}:")
        print("=" * 50)
        print(message)
        print("=" * 50)

        return SMSResult(
            success=True,
            message_sid=f"mock_sms_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            recipient=to_number,
            message_content=message
        )

    def _clean_phone_number(self, phone: str) -> str:
        """Clean and format phone number for SMS - supports international numbers"""

        if not phone:
            return ""

        # If phone already starts with +, just clean it
        if phone.startswith('+'):
            # Keep only digits and +
            cleaned = '+' + ''.join(filter(str.isdigit, phone[1:]))
            return cleaned

        # Remove all non-digit characters
        digits_only = ''.join(filter(str.isdigit, phone))

        # Handle different number formats
        if len(digits_only) == 10:
            # US/Canada 10-digit number, add +1
            return f"+1{digits_only}"
        elif len(digits_only) == 11 and digits_only.startswith('1'):
            # US/Canada 11-digit with country code
            return f"+{digits_only}"
        elif len(digits_only) == 12 and digits_only.startswith('91'):
            # Indian number with country code
            return f"+{digits_only}"
        else:
            # International number, add + prefix
            return f"+{digits_only}"

    def parse_sms_reply(self, from_number: str, message_body: str) -> SMSResponse:
        """Parse incoming SMS reply from patient"""

        message_lower = message_body.lower().strip()

        # Determine response type based on content
        if any(word in message_lower for word in ['yes', 'confirm', 'coming', 'will be there', '']):
            response_type = 'confirmation'
        elif any(word in message_lower for word in ['no', 'cancel', 'cannot make', 'reschedule', '']):
            response_type = 'cancellation'
        elif any(word in message_lower for word in ['forms done', 'completed forms', 'finished forms']):
            response_type = 'form_completion'
        else:
            response_type = 'other'

        return SMSResponse(
            from_number=from_number,
            message_body=message_body,
            timestamp=datetime.now(),
            response_type=response_type,
            parsed_data={
                'response_type': response_type,
                'original_message': message_body
            }
        )

    def get_service_status(self) -> Dict:
        """Get Twilio service status"""

        return {
            "service": "Twilio SMS",
            "configured": self.is_configured,
            "mode": "Real API" if self.is_configured else "Mock",
            "from_number": self.from_number if self.is_configured else "Mock Number",
            "account_sid": self.account_sid[:8] + "..." if self.is_configured else "Not configured"
        }

# Global Twilio service instance
twilio_service = TwilioService()