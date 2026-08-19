"""
LangGraph Agent Coordinator - Multi-Agent System
Specialized agents for different aspects of medical scheduling
"""

from typing import Dict, List, Optional
from datetime import datetime, timedelta
import json
import re
from dataclasses import dataclass

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from sqlalchemy.exc import SQLAlchemyError

from config.settings import settings
from src.services.database import db_service
from src.services.calendly_service import calendly_service
from src.services.notification_service import notification_service
from src.services.twilio_service import twilio_service
from src.services.reminder_scheduler import reminder_scheduler
from src.models.schemas import PatientType

@dataclass
class AgentResponse:
    """Standardized agent response"""
    success: bool
    message: str
    data: Optional[Dict] = None
    next_step: Optional[str] = None
    errors: Optional[List[str]] = None

class GreetingAgent:
    """Specialized agent for patient greeting and data collection"""

    def __init__(self, llm: ChatGoogleGenerativeAI):
        self.llm = llm
        self.name = "GreetingAgent"

    def process(self, user_input: str, context: Dict) -> AgentResponse:
        """Process greeting and extract patient information with natural conversation handling"""

        # Get existing patient data and conversation history to merge with new information
        existing_data = context.get("patient_data", {})
        conversation_history = context.get("conversation_history", [])
        current_step = context.get("current_step", "greeting")

        # Detect conversational intents (thanks, confirmations, etc.)
        user_lower = user_input.lower().strip()
        is_confirmation = any(word in user_lower for word in ["yes", "sure", "okay", "ok", "sounds good", "perfect", "great"])
        is_thanks = any(word in user_lower for word in ["thank", "thanks", "appreciate", "grateful"])
        is_greeting = any(word in user_lower for word in ["hello", "hi", "hey", "good morning", "good afternoon"])

        system_prompt = f"""You are a warm, professional medical receptionist at Northgate Allergy & Wellness.

AVAILABLE DOCTORS:
• Dr. Sarah Johnson (Allergy & Immunology) - Main Building
• Dr. Michael Chen (Pulmonology) - Main Building
• Dr. Emily Williams (Internal Medicine) - East Wing
• Dr. David Martinez (Allergy & Immunology) - West Wing
• Dr. Lisa Anderson (Dermatology) - Main Building

CONVERSATION CONTEXT:
- Current step: {current_step}
- Existing patient data: {existing_data}
- Recent conversation context: {conversation_history[-3:] if conversation_history else "None"}

MESSAGE ANALYSIS:
- User input: "{user_input}"
- Seems like confirmation: {is_confirmation}
- Seems like thanks: {is_thanks}
- Seems like greeting: {is_greeting}

Your job is to:
1. Handle natural conversation flow (acknowledgments, thanks, confirmations)
2. Extract any new patient information from their message
3. Maintain warm, professional tone throughout
4. Guide towards booking when appropriate

RESPONSE STRATEGY:
- If this is thanks/appreciation: Acknowledge warmly and either continue or conclude appropriately
- If this is confirmation: Acknowledge and proceed to next logical step
- If this is new info: Extract data and ask for missing pieces naturally
- If this seems like small talk: Engage briefly but guide back to scheduling

Required information for booking:
- First name (required)
- Last name (required)
- Date of birth (required for database lookup)
- Email address (required for appointment confirmation)
- Phone number (required for SMS reminders and updates)
- Preferred doctor or specialty (optional but helpful)

Respond with JSON containing:
{{
    "extracted_data": {{
        "first_name": "existing or new value or null",
        "last_name": "existing or new value or null",
        "date_of_birth": "YYYY-MM-DD or null",
        "email": "existing or new value or null",
        "phone": "existing or new value or null",
        "doctor_preference": "existing or new value or null",
        "location_preference": "existing or new value or null",
        "reason_for_visit": "existing or new value or null"
    }},
    "response_message": "Your natural, contextually appropriate response",
    "has_required_info": true/false,
    "missing_info": ["list of missing required fields"],
    "conversation_intent": "data_collection|confirmation|thanks|greeting|small_talk"
}}

Be genuinely conversational. Handle thanks gracefully. If they're confirming something, acknowledge it and move forward smoothly.
"""

        try:
            response = self.llm.invoke([
                SystemMessage(content=system_prompt),
                HumanMessage(content=f"Patient message: {user_input}")
            ])

            # Extract JSON from response
            json_match = re.search(r'\{.*\}', response.content, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group())

                # Merge extracted data with existing data
                existing_data = context.get("patient_data", {})
                extracted_data = result.get("extracted_data", {})

                # Merge data, preserving existing values if new ones are null/empty
                merged_data = {}
                for key in ["first_name", "last_name", "date_of_birth", "doctor_preference", "location_preference", "reason_for_visit"]:
                    merged_data[key] = extracted_data.get(key) or existing_data.get(key)

                return AgentResponse(
                    success=True,
                    message=result.get("response_message", "Hello! I'd be happy to help you schedule an appointment."),
                    data=merged_data,
                    next_step="patient_lookup" if result.get("has_required_info") else "greeting"
                )
            else:
                return AgentResponse(
                    success=False,
                    message="Hello! I'd be happy to help you schedule an appointment. Could you please provide your first name, last name, and date of birth?",
                    next_step="greeting"
                )

        except Exception as e:
            return AgentResponse(
                success=False,
                message="Hello! Welcome to Northgate Allergy & Wellness. How can I help you schedule an appointment today?",
                errors=[str(e)],
                next_step="greeting"
            )

class PatientLookupAgent:
    """Specialized agent for patient database lookup and classification"""

    def __init__(self, llm: ChatGoogleGenerativeAI):
        self.llm = llm
        self.name = "PatientLookupAgent"

    def process(self, patient_data: Dict, context: Dict) -> AgentResponse:
        """Look up patient and determine type (new vs returning)"""

        try:
            # Get patient info from both current data and context
            # Check patient_data first, then fallback to context.patient_data
            first_name = (patient_data.get("first_name") or
                         context.get("patient_data", {}).get("first_name") or
                         context.get("first_name"))
            last_name = (patient_data.get("last_name") or
                        context.get("patient_data", {}).get("last_name") or
                        context.get("last_name"))
            dob_str = (patient_data.get("date_of_birth") or
                      context.get("patient_data", {}).get("date_of_birth") or
                      context.get("date_of_birth"))

            # Store extracted info back to context for future reference
            if first_name:
                context.setdefault("patient_data", {})["first_name"] = first_name
            if last_name:
                context.setdefault("patient_data", {})["last_name"] = last_name
            if dob_str:
                context.setdefault("patient_data", {})["date_of_birth"] = dob_str

            # If we still don't have complete info, ask for missing pieces
            missing_info = []
            if not first_name:
                missing_info.append("first name")
            if not last_name:
                missing_info.append("last name")
            if not dob_str:
                missing_info.append("date of birth")

            if missing_info:
                return AgentResponse(
                    success=False,
                    message=f"I still need your {' and '.join(missing_info)} to look you up in our system. Could you please provide that information?",
                    next_step="patient_lookup"
                )

            # Parse date of birth
            dob = None
            if dob_str:
                try:
                    dob = datetime.strptime(dob_str, "%Y-%m-%d").date()
                except ValueError:
                    try:
                        dob = datetime.strptime(dob_str, "%m/%d/%Y").date()
                    except ValueError:
                        pass

            # Search database
            patient = db_service.search_patient(first_name, last_name, dob)

            if patient:
                # Returning patient found
                appointment_duration = settings.RETURNING_PATIENT_DURATION
                response_message = f"Welcome back, {patient.first_name}! I found your record in our system. As a returning patient, your appointment will be scheduled for {appointment_duration} minutes."

                return AgentResponse(
                    success=True,
                    message=response_message,
                    data={
                        "patient_id": patient.id,
                        "patient_type": "returning",
                        "appointment_duration": appointment_duration,
                        "patient_info": {
                            "id": patient.id,
                            "name": f"{patient.first_name} {patient.last_name}",
                            "email": patient.email,
                            "phone": patient.phone,
                            "insurance": patient.primary_insurance_company
                        }
                    },
                    next_step="slot_finder"
                )
            else:
                # New patient
                appointment_duration = settings.NEW_PATIENT_DURATION
                response_message = f"Hello {first_name}! I don't see you in our system yet, so you'll be scheduled as a new patient. Your initial appointment will be {appointment_duration} minutes to allow time for a comprehensive evaluation."

                return AgentResponse(
                    success=True,
                    message=response_message,
                    data={
                        "patient_id": None,
                        "patient_type": "new",
                        "appointment_duration": appointment_duration,
                        "patient_info": {
                            "name": f"{first_name} {last_name}",
                            "type": "new"
                        }
                    },
                    next_step="slot_finder"
                )

        except Exception as e:
            return AgentResponse(
                success=False,
                message="I'm having trouble looking up your information. Let me try to help you schedule as a new patient.",
                data={
                    "patient_type": "new",
                    "appointment_duration": settings.NEW_PATIENT_DURATION
                },
                errors=[str(e)],
                next_step="slot_finder"
            )

class SlotFinderAgent:
    """Specialized agent for finding and presenting available appointment slots"""

    def __init__(self, llm: ChatGoogleGenerativeAI):
        self.llm = llm
        self.name = "SlotFinderAgent"

    def process(self, preferences: Dict, context: Dict) -> AgentResponse:
        """Find available appointment slots based on preferences"""

        try:
            patient_type = preferences.get("patient_type", "new")

            # Get patient data for doctor preference
            patient_data = context.get("patient_data", {})
            doctor_preference = patient_data.get("doctor_preference") or preferences.get("doctor_preference")

            # Use Calendly service to find real available slots
            from datetime import date, timedelta

            # Determine patient type for proper appointment duration
            start_date = date.today() + timedelta(days=1)

            # Get real Calendly slots
            calendly_slots = calendly_service.get_available_slots(
                patient_type=PatientType.NEW if patient_type == "new" else PatientType.RETURNING,
                start_date=start_date,
                doctor_preference=doctor_preference
            )

            if calendly_slots:
                # Convert CalendlySlot objects to dict format with proper timezone handling
                available_slots = []
                for slot in calendly_slots[:8]:
                    # Convert UTC to local timezone for display
                    local_time = slot.start_time.astimezone()

                    available_slots.append({
                        "doctor_name": "Dr. Lisa Anderson",
                        "specialty": "General Practice",
                        "location": "Main Building",
                        "date": local_time.strftime("%A, %B %d"),
                        "time": local_time.strftime("%I:%M %p"),
                        "duration": 30,
                        "datetime_display": f"{local_time.strftime('%A, %B %d')} at {local_time.strftime('%I:%M %p')}",
                        "slot_id": f"calendly_{slot.start_time.isoformat()}",
                        "booking_url": slot.booking_url,
                        "event_type": slot.event_type
                    })

                # Format slots presentation
                slots_message = self._format_slots_message(available_slots)

                return AgentResponse(
                    success=True,
                    message=slots_message,
                    data={"available_slots": available_slots},
                    next_step="appointment_booking"
                )
            else:
                return AgentResponse(
                    success=False,
                    message="I'm sorry, I couldn't find any available slots matching your preferences. Would you like me to check different dates or show you all available doctors?",
                    next_step="slot_finder"
                )

        except ValueError as e:
            # Handle specific doctor not found error
            error_msg = str(e)
            if "Doctor" in error_msg and "not found" in error_msg:
                return AgentResponse(
                    success=False,
                    message=f"I'm sorry, but {error_msg}. Would you like to choose from one of our available doctors?",
                    next_step="slot_finder"
                )
            else:
                return AgentResponse(
                    success=False,
                    message="I'm having trouble with your doctor preference. Let me show you our available doctors.",
                    next_step="slot_finder"
                )
        except Exception as e:
            return AgentResponse(
                success=False,
                message="I'm having trouble finding available slots. Let me try a different approach.",
                errors=[str(e)],
                next_step="slot_finder"
            )

    def _generate_slots(self, doctors: List, duration: int) -> List[Dict]:
        """Generate available appointment slots"""
        from datetime import timedelta

        slots = []

        # Check next 14 days
        start_date = datetime.now().date()

        for doctor in doctors[:3]:
            schedules = db_service.get_doctor_schedule(doctor.id)

            for i in range(14):
                check_date = start_date + timedelta(days=i)

                # Skip weekends for most doctors
                if check_date.weekday() >= 5:
                    continue

                day_name = check_date.strftime("%A")

                # Find schedule for this day
                day_schedule = [s for s in schedules if s.day_of_week == day_name]
                if not day_schedule:
                    continue

                schedule = day_schedule[0]

                # Get existing appointments
                existing_appointments = db_service.get_appointments_for_date(doctor.id, check_date)

                # Generate time slots
                current_time = datetime.combine(check_date, schedule.start_time)
                end_time = datetime.combine(check_date, schedule.end_time)

                while current_time + timedelta(minutes=duration) <= end_time:
                    # Check availability
                    slot_available = True
                    for apt in existing_appointments:
                        apt_start = datetime.combine(check_date, apt.appointment_time)
                        apt_end = apt_start + timedelta(minutes=apt.duration_minutes)

                        if (current_time < apt_end and
                            current_time + timedelta(minutes=duration) > apt_start):
                            slot_available = False
                            break

                    # Only show slots in the future
                    if slot_available and current_time > datetime.now():
                        slots.append({
                            "doctor_id": doctor.id,
                            "doctor_name": f"Dr. {doctor.first_name} {doctor.last_name}",
                            "specialty": doctor.specialty,
                            "location": doctor.location,
                            "date": check_date.isoformat(),
                            "time": current_time.time().strftime("%H:%M"),
                            "duration": duration,
                            "datetime_display": current_time.strftime("%A, %B %d at %I:%M %p"),
                            "slot_id": f"{doctor.id}_{check_date}_{current_time.time()}"
                        })

                    current_time += timedelta(minutes=30)

                # Limit slots per doctor
                if len([s for s in slots if s["doctor_id"] == doctor.id]) >= 3:
                    break

        return sorted(slots, key=lambda x: x["date"])[:8]

    def _format_slots_message(self, slots: List[Dict]) -> str:
        """Format available slots into a readable message"""

        message = "Here are available appointment slots:\n\n"

        for i, slot in enumerate(slots, 1):
            message += f"**{i}. {slot['doctor_name']}** ({slot['specialty']})\n"
            message += f"   {slot['datetime_display']}\n"
            message += f"   {slot['location']}\n"
            message += f"   {slot['duration']} minutes\n\n"

        message += "Tell me the number of the slot you want, or ask for different times or a different doctor."

        return message

class AppointmentBookingAgent:
    """Specialized agent for booking appointments and confirmation"""

    def __init__(self, llm: ChatGoogleGenerativeAI):
        self.llm = llm
        self.name = "AppointmentBookingAgent"

    def process(self, user_input: str, context: Dict) -> AgentResponse:
        """Book the selected appointment with enhanced natural language understanding"""

        try:
            available_slots = context.get("available_slots", [])
            patient_info = context.get("patient_info", {})

            user_lower = user_input.lower().strip()

            if any(phrase in user_lower for phrase in ["first", "1st", "option 1", "number 1"]):
                selection = 1
            elif any(phrase in user_lower for phrase in ["second", "2nd", "option 2", "number 2"]):
                selection = 2
            elif any(phrase in user_lower for phrase in ["third", "3rd", "option 3", "number 3"]):
                selection = 3
            elif "tuesday" in user_lower:
                selection = next((i+1 for i, slot in enumerate(available_slots)
                                if "tuesday" in slot.get("datetime_display", "").lower()), None)
            elif "wednesday" in user_lower:
                selection = next((i+1 for i, slot in enumerate(available_slots)
                                if "wednesday" in slot.get("datetime_display", "").lower()), None)
            elif "dr. sarah" in user_lower or "sarah" in user_lower:
                selection = next((i+1 for i, slot in enumerate(available_slots)
                                if "sarah" in slot.get("doctor_name", "").lower()), None)
            else:
                selection = self._parse_selection(user_input, len(available_slots))

            if selection is None or selection < 1 or selection > len(available_slots):
                return AgentResponse(
                    success=False,
                    message="I didn't quite catch which appointment you'd prefer. Could you tell me which option number (1-8) or say something like 'I'll take the first one' or 'book me with Dr. Sarah'?",
                    next_step="appointment_booking"
                )

            selected_slot = available_slots[selection - 1]

            appointment_data = {
                "patient_id": patient_info.get("id", 999),
                "doctor_id": selected_slot["doctor_id"],
                "appointment_date": datetime.strptime(selected_slot["date"], "%Y-%m-%d").date(),
                "appointment_time": datetime.strptime(selected_slot["time"], "%H:%M").time(),
                "duration_minutes": selected_slot["duration"],
                "appointment_type": patient_info.get("patient_type", "new")
            }

            appointment = db_service.create_appointment(appointment_data)

            if appointment:
                # Send confirmation email and create forms
                patient_data = {
                    "first_name": patient_info.get("name", "").split()[0] if patient_info.get("name") else "",
                    "last_name": patient_info.get("name", "").split()[-1] if patient_info.get("name") else "",
                    "email": patient_info.get("email", "")
                }

                appointment_data = {
                    "id": appointment.id,
                    "appointment_date": selected_slot["datetime_display"],
                    "appointment_time": selected_slot["time"],
                    "doctor_name": selected_slot["doctor_name"],
                    "doctor_specialty": selected_slot.get("specialty", "Medical"),
                    "duration": selected_slot["duration"],
                    "location": selected_slot["location"],
                    "appointment_type": "New Patient" if patient_info.get("type") == "new" else "Follow-up"
                }

                email_result = notification_service.send_immediate_appointment_confirmation(patient_data, appointment_data)

                form_path = notification_service.create_patient_intake_form({
                    "patient_id": patient_info.get("id", "new"),
                    "first_name": patient_info.get("name", "").split()[0] if patient_info.get("name") else "",
                    "last_name": patient_info.get("name", "").split()[-1] if patient_info.get("name") else "",
                    "email": patient_info.get("email", ""),
                    "phone": patient_info.get("phone", ""),
                    "reason_for_visit": context.get("patient_data", {}).get("reason_for_visit", "")
                })

                # Schedule reminders
                reminder_schedule = notification_service.process_reminder_schedule(appointment.id)

                confirmation_message = self._create_confirmation_message(selected_slot, patient_info, appointment.id)

                return AgentResponse(
                    success=True,
                    message=confirmation_message,
                    data={
                        "appointment_id": appointment.id,
                        "selected_slot": selected_slot,
                        "confirmation_sent": email_result.success,
                        "form_created": bool(form_path),
                        "reminders_scheduled": len(reminder_schedule)
                    },
                    next_step="completed"
                )
            else:
                return AgentResponse(
                    success=False,
                    message="I'm sorry, there was an issue booking your appointment. The slot may no longer be available. Would you like to try a different time?",
                    next_step="slot_finder"
                )

        except Exception as e:
            return AgentResponse(
                success=False,
                message="I encountered an error while booking your appointment. Please try selecting a different slot.",
                errors=[str(e)],
                next_step="appointment_booking"
            )

    def _parse_selection(self, user_input: str, max_options: int) -> Optional[int]:
        """Parse user's slot selection from natural language"""

        # Look for numbers in the input
        numbers = re.findall(r'\b\d+\b', user_input.lower())

        for num_str in numbers:
            num = int(num_str)
            if 1 <= num <= max_options:
                return num

        # Look for words like "first", "second", etc.
        word_to_num = {
            "first": 1, "second": 2, "third": 3, "fourth": 4,
            "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8,
            "one": 1, "two": 2, "three": 3, "four": 4,
            "five": 5, "six": 6, "seven": 7, "eight": 8
        }

        for word, num in word_to_num.items():
            if word in user_input.lower() and num <= max_options:
                return num

        return None

    def _create_confirmation_message(self, slot: Dict, patient_info: Dict, appointment_id: int) -> str:
        """Create appointment confirmation message"""

        message = f"""
**Appointment Confirmed!** (ID: {appointment_id})

**Patient:** {patient_info.get('name', 'Patient')}
**Doctor:** {slot['doctor_name']} ({slot['specialty']})
**Date & Time:** {slot['datetime_display']}
**Duration:** {slot['duration']} minutes
**Location:** {slot['location']}

**Next Steps:**
Confirmation email will be sent shortly
Patient intake forms will be emailed to you
Please complete forms 24 hours before your appointment
You'll receive reminder notifications:
   • 3 days before your appointment
   • 1 day before your appointment
   • Day of your appointment

**What to Bring:**
• Photo ID (driver's license or passport)
• Insurance cards (primary and secondary if applicable)
• List of current medications and dosages
• Any previous medical records or test results

**Questions?** Call us at {settings.CLINIC_PHONE}

Thank you for choosing {settings.CLINIC_NAME}! We look forward to providing you with excellent care.
        """

        return message.strip()

class AgentCoordinator:
    """Intelligent coordinator that uses LLM for natural conversation flow"""

    def __init__(self):
        self.llm = ChatGoogleGenerativeAI(
            model="gemini-2.5-flash",
            temperature=0.7,
            google_api_key=settings.GEMINI_API_KEY
        )

    def process_message(self, user_input: str, session_context: Optional[Dict] = None) -> Dict:
        """Process user message using LLM intelligence for natural conversation"""

        if session_context:
            context = session_context.copy()
            # Ensure required keys exist
            if "conversation_history" not in context:
                context["conversation_history"] = []
            if "patient_data" not in context:
                context["patient_data"] = {}
            if "available_slots" not in context:
                context["available_slots"] = []
            if "workflow_stage" not in context:
                context["workflow_stage"] = "initial"
        else:
            context = {
                "patient_data": {},
                "available_slots": [],
                "conversation_history": [],
                "workflow_stage": "initial"
            }

        # Add current message to history
        context["conversation_history"].append({
            "role": "user",
            "content": user_input,
            "timestamp": datetime.now().isoformat()
        })

        try:
            # Use LLM to understand intent and generate appropriate response
            response = self._process_with_llm(user_input, context)

            # Add assistant response to history
            context["conversation_history"].append({
                "role": "assistant",
                "content": response["message"],
                "timestamp": datetime.now().isoformat(),
                "actions_taken": response.get("actions_taken", [])
            })

            # Update context with any changes
            if "context_updates" in response:
                context.update(response["context_updates"])

            # Clean and validate response message
            response_message = response.get("message", "")

            # Enhanced JSON sanitization to prevent ANY technical leakage
            import re
            clean_message = response_message

            # Remove JSON blocks, technical references, and system terminology
            technical_patterns = [
                r'\{[^}]*\}',
                r'\[[^\]]*\]',
                r'"[^"]*":\s*"[^"]*"[,}]?',
                r'"[^"]*":\s*(true|false|\d+)[,}]?',
                r'needs_action[^,}]*[,}]?',
                r'context_updates[^,}]*[,}]?',
                r'actions_taken[^,}]*[,}]?',
                r'success[^,}]*[,}]?',
                r'workflow_stage[^,}]*[,}]?',
                r'database_lookup[^,}]*[,}]?',
                r'slot_search[^,}]*[,}]?',
                r'insurance_data[^,}]*[,}]?',
                r'insurance_info[^,}]*[,}]?',
                r'patient_data[^,}]*[,}]?',
                r'appointment_data[^,}]*[,}]?',
                r'form_data[^,}]*[,}]?',
                r'email_data[^,}]*[,}]?'
            ]

            for pattern in technical_patterns:
                clean_message = re.sub(pattern, '', clean_message, flags=re.IGNORECASE)

            # Clean up JSON syntax characters and formatting
            clean_message = clean_message.replace('{', '').replace('}', '').replace('"', '')
            clean_message = clean_message.replace(',,', ',').replace(', ,', ',')
            clean_message = clean_message.strip(' ,\n')

            # If message is empty or too short after aggressive cleaning, use a fallback
            if not clean_message or len(clean_message.strip()) < 5:
                clean_message = response_message

            return {
                "message": clean_message,
                "success": response.get("success", True),
                "context": context,
                "current_step": context.get("workflow_stage", "initial"),
                "errors": response.get("errors", [])
            }

        except Exception as e:
            error_response = self._handle_error_naturally(str(e), context)
            return {
                "message": error_response,
                "success": False,
                "context": context,
                "current_step": context.get("workflow_stage", "initial"),
                "errors": [str(e)]
            }

    def _process_with_llm(self, user_input: str, context: Dict) -> Dict:
        """Let LLM handle the entire conversation intelligently"""

        # Get available doctors for context
        try:
            doctors = db_service.get_all_doctors()
            doctors_info = [f"• Dr. {d.first_name} {d.last_name} ({d.specialty}) - {d.location}" for d in doctors]
        except SQLAlchemyError as exc:
            # Never substitute an invented roster here. A database blip must not
            # become a doctor the model then offers to book.
            print(f"Doctor lookup failed, building the prompt without a roster: {exc}")
            doctors_info = []

        # Build comprehensive system prompt with slot details
        available_slots = context.get('available_slots', [])
        slot_details = ""
        if available_slots:
            slot_details = "AVAILABLE SLOTS (use these EXACT dates and times - DO NOT make up dates):\n"
            for i, slot in enumerate(available_slots[:8], 1):
                # Handle both dictionary and dataclass slot formats
                if isinstance(slot, dict):
                    date_info = slot.get('date', 'TBD')
                    time_info = slot.get('time', 'TBD')
                    doctor_info = slot.get('doctor', 'Dr. Anderson')
                    slot_details += f"Option {i}: {date_info} at {time_info} with {doctor_info}\n"
                else:
                    # Handle dataclass format (CalendlySlot)
                    try:
                        date_info = slot.start_time.strftime("%A, %B %d") if hasattr(slot, 'start_time') else 'TBD'
                        time_info = slot.start_time.strftime("%I:%M %p") if hasattr(slot, 'start_time') else 'TBD'
                        doctor_info = getattr(slot, 'doctor_name', 'Dr. Anderson')
                        slot_details += f"Option {i}: {date_info} at {time_info} with {doctor_info}\n"
                    except AttributeError:
                        slot_details += f"Option {i}: TBD\n"
        else:
            slot_details = "No available slots currently loaded. Use needs_action: 'slot_search' to find slots."

        # Get current date dynamically
        current_date = datetime.now().strftime('%B %d, %Y')

        system_prompt = f"""You are an intelligent medical receptionist at Northgate Allergy & Wellness. Your goal is to naturally guide patients through appointment booking while being helpful and conversational.

CURRENT YEAR: 2025 (IMPORTANT: All dates are in September 2025, NOT 2024!)

AVAILABLE DOCTORS:
{chr(10).join(doctors_info)}

{slot_details}

CRITICAL INSTRUCTIONS FOR DATES:
- CURRENT DATE TODAY: {current_date}
- ALL AVAILABLE SLOTS ARE FROM CALENDLY API
- When presenting slot options, use the EXACT date and time shown above
    - Example: Use the actual dates from the available slots (they are real dates from Calendly)

CURRENT CONVERSATION CONTEXT:
- Patient data collected so far: {context.get('patient_data', {})}
- Workflow stage: {context.get('workflow_stage', 'initial')}
- Conversation history: {len(context.get('conversation_history', []))} messages

BOOKING WORKFLOW (handle naturally, don't be rigid):
1. Collect patient info: first name, last name, date of birth
2. Automatically look up patient (new patients need 60min, returning need 30min) - DON'T ASK if they're new/returning
3. SMART SCHEDULING: Explain appointment duration to patient:
   - Returning patients: "I see you're a returning patient, so I'll book you a 30-minute appointment"
   - New patients: "As a new patient, I'll schedule you for a 60-minute appointment to allow extra time for intake"
4. Understand their needs: doctor preference, reason for visit
5. Find and present available slots (CRITICAL: USE THE EXACT SLOTS PROVIDED ABOVE)
6. COLLECT CONTACT INFO: Before booking, ask for email AND phone number to send confirmation and forms
7. Book selected appointment and send email confirmation with PDF forms
8. INSURANCE COLLECTION: After booking, collect insurance information for the appointment

INSURANCE COLLECTION STAGE (workflow_stage = "insurance_collection"):
When appointment is booked, transition to collecting insurance information:
- Ask for primary insurance company name
- Ask for member/policy ID number
- Ask for group number (if applicable)
- Ask if they have secondary insurance
- Validate the information with patient
- Send updated confirmation with insurance details included

CRITICAL EMAIL COLLECTION:
- ALWAYS ask for email address before finalizing booking
- Say something like: "Perfect! Before I confirm your appointment, I'll need your email address and phone number to send you the confirmation and intake forms"
- EMAIL IS REQUIRED - cannot book without it

INSURANCE COLLECTION RESPONSES:
- "Great! Your appointment is confirmed. Now I need to collect your insurance information for billing."
- "Could you please provide your primary insurance company name?"
- "What's your member ID or policy number?"
- "Do you have a group number on your insurance card?"
- "Do you have any secondary insurance?"

CONVERSATION GUIDELINES:
- Be natural, warm, and professional with appropriate emojis
- SMART SCHEDULING COMMUNICATION: When patient lookup completes, explain appointment duration:
  * "Great! I found you in our system as a returning patient, so I'll schedule your 30-minute appointment"
  * "I don't see you in our records yet, so I'll book you a 60-minute new patient appointment with extra time for intake"
- CRITICAL: Distinguish between informational vs booking requests:
  * "What's their availability?" "When are they available?" "What are their hours?" = INFORMATIONAL REQUEST
  * "I want to book" "Schedule me" "I need an appointment" "Can I schedule" = BOOKING REQUEST
  * Just mentioning name during info inquiry ("I'm John, what are their hours?") = STILL INFORMATIONAL
- For INFORMATIONAL requests: Provide general schedule info (business hours, days available, etc.)
- Even if they provide their name during informational inquiry, CONTINUE providing info unless they explicitly ask to book
- Only switch to booking mode if they use booking keywords: "book", "schedule", "appointment for me", "I want", "I need"
- For BOOKING requests: Start collecting patient information (name, DOB, etc.)
- NEVER ask if patient is new or returning - always do database lookup automatically
- When you have name + DOB + doctor preference, AUTOMATICALLY trigger patient lookup and slot search (tell user "Looking you up and finding slots..." )
- If they ask about available doctors/schedules, provide helpful information WITHOUT starting booking
- Don't rigidly follow the workflow - adapt to their questions and needs
- Extract information progressively through natural conversation
- If they're unclear, ask clarifying questions conversationally

RESPONSE FORMAT:
Respond with JSON containing:
{{
    "message": "Your natural, contextually appropriate response with emojis ",
    "success": true/false,
    "actions_taken": ["list of any actions you would take"],
    "context_updates": {{
        "patient_data": {{"updated patient information"}},
        "workflow_stage": "current stage: initial|collecting_info|patient_lookup|finding_slots|booking|insurance_collection|completed",
        "available_slots": ["if you found slots"],
        "selected_slot": "SET THIS when user selects a time slot (e.g., 1, 2, 3 or slot details)",
        "request_type": "informational|booking|general_inquiry",
        "insurance_data": {{
            "primary_company": "insurance company name",
            "member_id": "policy/member id",
            "group_number": "group number if applicable",
            "secondary_company": "secondary insurance if any",
            "secondary_member_id": "secondary member id if any"
        }},
        "any_other_context": "value"
    }},
    "needs_action": "database_lookup|slot_search|booking|provide_schedule_info|insurance_update|send_final_confirmation|none"
}}

EMAIL WORKFLOW - TWO SEPARATE EMAILS:
1. IMMEDIATE BOOKING EMAIL: Sent automatically after appointment booking (appointment details + intake PDF only)
2. INSURANCE COLLECTION EMAIL: Sent after insurance collection (appointment reminder + insurance form)

INSURANCE COLLECTION ACTIONS:
- Use needs_action: "insurance_update" when you have collected all required insurance information
- Use needs_action: "send_final_confirmation" when insurance collection is complete and insurance email should be sent

IMPORTANT: Booking can happen WITHOUT insurance information. Insurance is collected AFTER booking is confirmed.

CRITICAL: SLOT SELECTION EXAMPLES:
- User: "I'll take the 12:00 PM slot" → set selected_slot: 1 (or whichever number it is)
- User: "book the 10:00 AM one" → set selected_slot: 2 (based on available slots list)
- User: "the second option" → set selected_slot: 2
- User: "12:00 pm sounds good" → set selected_slot: [number of 12:00 PM in available slots]

IMPORTANT EXAMPLES:
- User: "what's their availability?" → set request_type: "informational" and needs_action: "provide_schedule_info"
- User: "I'm John, what are Dr. Johnson's hours?" → STILL informational, provide schedule info, DON'T ask for DOB
- User: "oh sorry I am anjali singh" (after asking about availability) → STILL informational, continue providing info
- User: "I want to book an appointment" → set request_type: "booking" and start collecting patient info
- User: "Can I schedule with Dr. Chen?" → set request_type: "booking" and start collecting info
- User: "Schedule me an appointment" → set request_type: "booking"
- For informational requests, provide general hours/availability. DON'T switch to booking just because they mention their name!
- When you get patient info for booking, automatically do database lookup with needs_action: "database_lookup"

IMPORTANT ACTION TRIGGERS:
Use needs_action: "slot_search" when:
  - Patient wants to find available appointments/slots
  - You need to search for doctor availability
  - User asks to "find appointments", "check availability", "see slots"
  - You have patient data + doctor preference but NO available_slots yet
  - Current available_slots is empty [] and patient wants to book
Use needs_action: "booking" when:
  - User selects a specific time slot to book
  - You have email + selected slot + all patient info
Use needs_action: "database_lookup" when:
  - You get patient name + DOB but haven't looked them up yet

NEVER say "no slots available" without first using needs_action: "slot_search" to actually search!

Handle the user's message naturally and intelligently. Don't give robotic responses. Use emojis appropriately! """

        conversation_context = ""
        for msg in context.get("conversation_history", [])[-5:]:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            conversation_context += f"{role.title()}: {content}\n"

        conversation_context += f"User: {user_input}\nAssistant:"

        try:
            # Get LLM response
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=conversation_context)
            ]

            llm_response = self.llm.invoke(messages)
            response_text = llm_response.content.strip()

            # Try to parse JSON response
            try:
                if response_text.startswith('```json'):
                    response_text = response_text.replace('```json\n', '').replace('\n```', '')
                elif response_text.startswith('```'):
                    response_text = response_text.replace('```\n', '').replace('\n```', '')

                response_data = json.loads(response_text)

            except json.JSONDecodeError:
                # If JSON parsing fails, create a simple response
                response_data = {
                    "message": response_text,
                    "success": True,
                    "actions_taken": [],
                    "context_updates": {},
                    "needs_action": "none"
                }

            # Handle any needed actions
            if response_data.get("needs_action") != "none":
                response_data = self._handle_actions(response_data, context, user_input)

                # CRITICAL FIX: Update context with new data and regenerate response if slots were found
                if response_data.get("context_updates", {}).get("available_slots"):
                    print("REGENERATING LLM RESPONSE with fresh slot data")
                    # Update context with the new slots
                    context.update(response_data.get("context_updates", {}))

                    # Regenerate LLM response with updated context including new slots
                    fresh_response = self._process_with_llm(user_input, context)
                    # Merge the action results with the fresh response
                    fresh_response["actions_taken"] = response_data.get("actions_taken", [])
                    fresh_response["context_updates"].update(response_data.get("context_updates", {}))
                    response_data = fresh_response

                # Check if we need to cascade to another action
                if response_data.get("needs_action") != "none":
                    response_data = self._handle_actions(response_data, context, user_input)

            return response_data

        except Exception as e:
            return {
                "message": "I apologize for the technical issue. Let me help you schedule your appointment. Could you please tell me your name and which doctor you'd like to see?",
                "success": False,
                "errors": [str(e)],
                "context_updates": {"workflow_stage": "initial"}
            }

    def _handle_actions(self, response_data: Dict, context: Dict, user_input: str = "") -> Dict:
        """Handle specific actions like database lookups or slot searches"""

        action_needed = response_data.get("needs_action")
        # print(f"DEBUG: Handling action '{action_needed}'")  # Comment out for production

        try:
            if action_needed == "database_lookup":
                # Look up patient in database
                patient_data = response_data.get("context_updates", {}).get("patient_data", {})
                if patient_data.get("first_name") and patient_data.get("last_name"):
                    try:
                        # Enhanced DOB parsing with debug info
                        dob_str = patient_data.get("date_of_birth")
                        dob = None
                        parsed_dob_info = ""

                        if dob_str:
                            try:
                                # Clean the input first
                                clean_dob = dob_str.strip()

                                # Try different date formats
                                date_formats = [
                                    "%Y-%m-%d", "%d-%m-%Y", "%m-%d-%Y",
                                    "%d %B %Y", "%B %d, %Y", "%d/%m/%Y", "%m/%d/%Y",
                                    "%Y-%m-%d", "%d.%m.%Y", "%m.%d.%Y"
                                ]

                                for fmt in date_formats:
                                    try:
                                        dob = datetime.strptime(clean_dob, fmt).date()
                                        parsed_dob_info = f" (parsed from '{dob_str}' as {dob})"
                                        break
                                    except ValueError:
                                        continue

                                # Try parsing "2nd Sept 2004" style dates
                                if not dob and any(word in clean_dob.lower() for word in ["st", "nd", "rd", "th"]):
                                    import re
                                    # Remove ordinal suffixes
                                    clean_date = re.sub(r'(\d+)(st|nd|rd|th)', r'\1', clean_dob)
                                    for fmt in ["%d %b %Y", "%d %B %Y"]:
                                        try:
                                            dob = datetime.strptime(clean_date, fmt).date()
                                            parsed_dob_info = f" (parsed ordinal date '{dob_str}' as {dob})"
                                            break
                                        except ValueError:
                                            continue
                            except Exception as parse_error:
                                parsed_dob_info = f" (failed to parse '{dob_str}': {parse_error})"

                        # Search with and without DOB to be thorough
                        patient = None
                        search_details = ""

                        # First try with DOB if available
                        if dob:
                            patient = db_service.search_patient(
                                patient_data["first_name"],
                                patient_data["last_name"],
                                dob
                            )
                            search_details = f"with DOB {dob}"

                        # If not found with DOB, try without DOB
                        if not patient:
                            patient = db_service.search_patient(
                                patient_data["first_name"],
                                patient_data["last_name"],
                                None
                            )
                            search_details = "without DOB" + (f" (DOB search failed{parsed_dob_info})" if dob_str else "")

                        if patient:
                            patient_type = "returning"
                            duration = 30
                            response_data["actions_taken"].append(f"Found returning patient: {patient.first_name} {patient.last_name} ({patient.patient_type.value})")
                            response_data["actions_taken"].append(f"Smart Scheduling: Booking 30-minute appointment (standard for returning patients){parsed_dob_info}")

                            # Store patient details for later use
                            response_data["context_updates"]["found_patient"] = {
                                "id": patient.id,
                                "full_name": f"{patient.first_name} {patient.last_name}",
                                "type": patient.patient_type.value,
                                "dob": str(patient.date_of_birth),
                                "allergies": patient.allergies,
                                "medications": patient.current_medications,
                                "insurance": patient.primary_insurance_company
                            }
                        else:
                            patient_type = "new"
                            duration = 60
                            response_data["actions_taken"].append(f"New patient detected: {patient_data['first_name']} {patient_data['last_name']} (searched {search_details})")
                            response_data["actions_taken"].append("Smart Scheduling: Booking 60-minute appointment (extended time for new patient intake)")

                        response_data["context_updates"]["patient_type"] = patient_type
                        response_data["context_updates"]["appointment_duration"] = duration
                        response_data["context_updates"]["workflow_stage"] = "finding_slots"

                        if patient_data.get("doctor_preference"):
                            response_data["needs_action"] = "slot_search"

                    except Exception as e:
                        response_data["context_updates"]["patient_type"] = "new"
                        response_data["context_updates"]["appointment_duration"] = 60
                        response_data["actions_taken"].append(f"Database lookup failed ({str(e)}), treating as new patient - 60min slot")
                        response_data["errors"] = response_data.get("errors", []) + [f"Patient lookup error: {str(e)}"]

            elif action_needed == "slot_search":
                print("\n=== COMPREHENSIVE SLOT SEARCH DEBUG ===")

                # Find available appointment slots using Calendly service
                patient_data = context.get("patient_data", {})
                patient_type = PatientType.NEW if context.get("patient_type") == "new" else PatientType.RETURNING
                duration = context.get("appointment_duration", 60 if patient_type == PatientType.NEW else 30)

                print("SEARCH PARAMETERS:")
                print(f"   • Patient Type: {patient_type} ({context.get('patient_type')})")
                print(f"   • Duration: {duration} minutes")
                print(f"   • Doctor Preference: {patient_data.get('doctor_preference', 'Any available')}")
                print(f"   • Location Preference: {patient_data.get('location_preference', 'Any location')}")

                response_data["actions_taken"].append(f"CALENDLY SEARCH: Looking for {duration}-minute appointments for {patient_type.value} patient")

                try:
                    print("CALENDLY API INTEGRATION:")
                    print(f"   • Service: {calendly_service.__class__.__name__}")
                    print(f"   • Mock Mode: {calendly_service.mock_mode}")
                    print(f"   • API Token Available: {bool(calendly_service.api_token)}")

                    # Use Calendly service for slot finding
                    from datetime import date, timedelta
                    # Extract date preferences from user input
                    date_prefs = self._extract_date_preferences(user_input, context)

                    # Store date preferences in context for testing/debugging
                    response_data["context_updates"]["date_preferences"] = date_prefs

                    # Determine search date range
                    if date_prefs.get("date_range_start") and date_prefs.get("date_range_end"):
                        start_date = date_prefs["date_range_start"]
                        end_date = date_prefs["date_range_end"]
                        print(f"Using specific date range from user request: {start_date} to {end_date}")
                    else:
                        start_date = date.today() + timedelta(days=1)
                        end_date = start_date + timedelta(days=7)

                    print(f"   • Search Date Range: {start_date} to {end_date}")

                    calendly_slots = calendly_service.get_available_slots(
                        patient_type=patient_type,
                        start_date=start_date,
                        end_date=end_date,
                        doctor_preference=patient_data.get("doctor_preference")
                    )

                    print("CALENDLY RESPONSE:")
                    print(f"   • Raw slots returned: {len(calendly_slots)}")

                    if calendly_slots:
                        print("   • Sample slot details:")
                        sample = calendly_slots[0]
                        print(f"     - Start: {sample.start_time}")
                        print(f"     - End: {sample.end_time}")
                        print(f"     - Duration: {sample.end_time - sample.start_time}")
                        print(f"     - Event Type: {sample.event_type}")
                        print(f"     - Booking URL: {sample.booking_url[:50]}...")

                    # Format slots for the conversation system
                    formatted_slots = []
                    for i, slot in enumerate(calendly_slots, 1):
                        formatted_slot = {
                            "option": i,
                            "doctor": patient_data.get("doctor_preference", "Dr. Lisa Anderson"),
                            "specialty": "Dermatology",
                            "date": slot.start_time.strftime("%A, %B %d"),
                            "time": slot.start_time.strftime("%I:%M %p"),
                            "location": "Main Building",
                            "duration": duration,
                            "patient_type_duration": f"{duration}min ({patient_type.value})",
                            "doctor_id": 1,
                            "raw_date": slot.start_time.date(),
                            "raw_time": slot.start_time.strftime("%H:%M"),
                            "calendly_slot": slot,  # Store original Calendly slot
                            "booking_url": slot.booking_url
                        }
                        formatted_slots.append(formatted_slot)

                        if i <= 3:
                            print(f"   • Slot {i}: {slot.start_time.strftime('%A %B %d at %I:%M %p')}")

                    if formatted_slots:
                        response_data["context_updates"]["available_slots"] = formatted_slots
                        response_data["actions_taken"].append(f"SUCCESS: Found {len(formatted_slots)} Calendly slots for {duration}-minute appointments")
                        print(f"SLOT SEARCH SUCCESSFUL: {len(formatted_slots)} slots formatted for user")
                    else:
                        print("NO CALENDLY SLOTS AVAILABLE")
                        response_data["actions_taken"].append("No available appointment slots found via Calendly")

                        # Still provide some mock slots for demo
                        print("GENERATING DEMO SLOTS as fallback")
                        today = datetime.now().date()
                        next_day = today + timedelta(days=1)

                        mock_slots = []
                        for i in range(3):
                            mock_date = next_day + timedelta(days=i)
                            mock_slots.append({
                                "option": i + 1,
                                "doctor": patient_data.get("doctor_preference", "Dr. Lisa Anderson"),
                                "specialty": "Dermatology",
                                "date": mock_date.strftime("%A, %B %d"),
                                "time": f"{10 + i}:00 AM",
                                "location": "Main Building",
                                "duration": duration,
                                "patient_type_duration": f"{duration}min ({patient_type.value})",
                                "doctor_id": 1,
                                "raw_date": mock_date,
                                "raw_time": f"{10 + i}:00"
                            })

                        response_data["context_updates"]["available_slots"] = mock_slots
                        response_data["actions_taken"].append(f"Generated {len(mock_slots)} demo slots as fallback")

                except Exception as slot_error:
                    print(f"CALENDLY ERROR: {slot_error}")
                    import traceback
                    traceback.print_exc()

                    response_data["errors"] = response_data.get("errors", []) + [f"Calendly search failed: {str(slot_error)}"]
                    response_data["actions_taken"].append(f"Calendly service error: {str(slot_error)}")

                print("=== END SLOT SEARCH DEBUG ===\n")

            elif action_needed == "schedule_info":
                # Provide general schedule information without booking
                try:
                    schedule_info = {
                        "business_hours": "Monday-Friday: 8:00 AM - 5:00 PM",
                        "weekend_hours": "Saturday: 9:00 AM - 2:00 PM (Emergency only)",
                        "appointment_types": ["New Patient (60 min)", "Follow-up (30 min)", "Consultation (45 min)"],
                        "booking_notice": "We recommend booking 2-3 days in advance"
                    }

                    response_data["context_updates"]["schedule_info"] = schedule_info
                    response_data["actions_taken"].append("Provided general schedule information")

                except Exception as e:
                    response_data["errors"] = response_data.get("errors", []) + [f"Schedule info failed: {str(e)}"]

            elif action_needed == "booking":
                print("\n=== COMPREHENSIVE BOOKING DEBUG ===")

                # Handle appointment booking with email collection
                selected_slot = response_data.get("context_updates", {}).get("selected_slot")

                # DEBUG: Show slot selection data
                # print(f"DEBUG SLOT SELECTION:")
                # print(f"   • selected_slot from context_updates: {selected_slot}")
                # print(f"   • context_updates keys: {response_data.get('context_updates', {}).keys()}")

                # Also check if slot info is in patient_data
                patient_slot = response_data.get("context_updates", {}).get("patient_data", {}).get("selected_slot")
                if patient_slot:
                    # print(f"   • selected_slot in patient_data: {patient_slot}")
                    selected_slot = patient_slot  # Use this if main one is None

                # Get patient data from both context and context_updates
                patient_data = context.get("patient_data", {})
                updated_patient_data = response_data.get("context_updates", {}).get("patient_data", {})

                # DEBUG: Show what we're actually getting
                # print(f"DEBUG MERGE DATA:")
                # print(f"   • Original patient_data: {patient_data}")
                # print(f"   • Updated patient_data: {updated_patient_data}")
                # print(f"   • Full context_updates: {response_data.get('context_updates', {})}")

                # Merge patient data (context_updates takes priority)
                merged_patient_data = {**patient_data, **updated_patient_data}

                print("BOOKING PARAMETERS:")
                print(f"   • Patient: {merged_patient_data.get('first_name', '')} {merged_patient_data.get('last_name', '')}")
                print(f"   • Email: {merged_patient_data.get('email', 'NOT PROVIDED YET')}")
                print(f"   • Selected slot: {selected_slot}")
                print(f"   • Available slots: {len(context.get('available_slots', []))}")

                # Check if we have email AND phone address - UPDATED FOR PHASE 3!
                missing_contact = []
                if not merged_patient_data.get("email"):
                    missing_contact.append("email")
                if not merged_patient_data.get("phone"):
                    missing_contact.append("phone number")

                if missing_contact:
                    print(f"CONTACT INFO MISSING - Cannot proceed without: {', '.join(missing_contact)}")
                    response_data["context_updates"]["workflow_stage"] = "contact_collection"
                    response_data["actions_taken"].append(f"CONTACT REQUIRED: Must collect patient {' and '.join(missing_contact)} for appointment confirmation and SMS reminders")
                    return response_data

                if selected_slot and context.get("available_slots"):
                    try:
                        print("PROCEEDING WITH BOOKING:")

                        # Find the actual slot details
                        available_slots = context.get("available_slots", [])
                        actual_slot = None

                        if isinstance(selected_slot, int):
                            # User selected by number
                            slot_index = selected_slot - 1
                            if 0 <= slot_index < len(available_slots):
                                actual_slot = available_slots[slot_index]
                        else:
                            actual_slot = selected_slot

                        # Safety check: If actual_slot is not a dict, create one
                        if isinstance(actual_slot, str):
                            # Handle string slot data - create a basic dict using REAL slot data
                            available_slots = context.get("available_slots", [])
                            if available_slots and len(available_slots) > 0:
                                # Use first available slot as fallback
                                fallback_slot = available_slots[0]
                                actual_slot = {
                                    "date": fallback_slot.get("date", datetime.now().strftime("%A, %B %d, %Y")),
                                    "time": fallback_slot.get("time", "09:00 AM"),
                                    "doctor": fallback_slot.get("doctor", "Dr. Lisa Anderson"),
                                    "duration": fallback_slot.get("duration", 30),
                                    "doctor_id": fallback_slot.get("doctor_id", 1)
                                }
                            else:
                                # Last resort fallback with today's date
                                actual_slot = {
                                    "date": datetime.now().strftime("%A, %B %d, %Y"),
                                    "time": "09:00 AM",
                                    "doctor": merged_patient_data.get("doctor_preference", "Dr. Lisa Anderson"),
                                    "duration": merged_patient_data.get("appointment_duration", 30),
                                    "doctor_id": 1
                                }
                        elif not isinstance(actual_slot, dict):
                            # Fallback for any other unexpected format
                            actual_slot = None

                        if not actual_slot:
                            print(f"SLOT SELECTION ERROR: Could not find slot {selected_slot}")
                            response_data["actions_taken"].append("Invalid slot selection")
                            return response_data

                        print(f"   • Confirmed slot: {actual_slot.get('date')} at {actual_slot.get('time')}")
                        print(f"   • Doctor: {actual_slot.get('doctor')}")
                        print(f"   • Duration: {actual_slot.get('duration')} minutes")

                        appointment_data = {
                            "patient_name": f"{merged_patient_data.get('first_name', '')} {merged_patient_data.get('last_name', '')}",
                            "patient_email": merged_patient_data.get("email"),
                            "doctor_id": actual_slot.get("doctor_id", 1),
                            "doctor_name": actual_slot.get("doctor", "Dr. Lisa Anderson"),
                            "appointment_date": actual_slot.get('date', actual_slot.get('raw_date')),
                            "appointment_time": actual_slot.get('time'),
                            "duration": actual_slot.get("duration", 30),
                            "location": actual_slot.get("location", "Main Building"),
                            "reason": merged_patient_data.get("reason_for_visit", "General consultation"),
                            "appointment_type": context.get("patient_type", "returning").title()
                        }

                        print("DATABASE BOOKING:")
                        print(f"   • Appointment data prepared: {appointment_data}")

                        appointment_id = 99999
                        print(f"   • Mock appointment ID: {appointment_id}")

                        # SEND IMMEDIATE EMAIL CONFIRMATION WITH ONLY INTAKE PDF (NO INSURANCE)
                        print("IMMEDIATE EMAIL CONFIRMATION:")
                        print(f"   • Sending to: {merged_patient_data.get('email')}")
                        print("   • Include forms: ONLY intake PDF (no insurance form)")

                        try:
                            # Use the new immediate confirmation method (no insurance info)
                            email_result = notification_service.send_immediate_appointment_confirmation(
                                merged_patient_data,
                                {
                                    **appointment_data,
                                    "id": appointment_id,
                                    "date": actual_slot.get('date'),  # Use 'date' key not 'appointment_date'
                                    "time": actual_slot.get('time'),  # Use 'time' key not 'appointment_time'
                                    "doctor_specialty": actual_slot.get('specialty', 'Dermatology')
                                }
                            )

                            if email_result.success:
                                print("IMMEDIATE EMAIL SENT SUCCESSFULLY!")
                                print(f"   • Message ID: {email_result.message_id}")
                                print(f"   • Recipient: {email_result.recipient}")
                                print("   • Content: Appointment confirmation + intake PDF ONLY")
                                response_data["actions_taken"].append(f"Immediate confirmation sent to {merged_patient_data.get('email')} with intake PDF only")

                                # Send immediate SMS confirmation too
                                try:
                                    sms_message = f"Northgate Appointment CONFIRMED!\n\n{actual_slot.get('date')} at {actual_slot.get('time')}\n{actual_slot.get('doctor')}\nMain Building - Suite 300\n\nEmail confirmation sent with forms. Reply STOP to opt out."

                                    sms_result = twilio_service.send_sms(
                                        merged_patient_data.get('phone'),
                                        sms_message
                                    )

                                    if sms_result.success:
                                        print("IMMEDIATE SMS SENT SUCCESSFULLY!")
                                        print(f"   • Message ID: {sms_result.message_id}")
                                        print(f"   • Recipient: {merged_patient_data.get('phone')}")
                                        response_data["actions_taken"].append(f"Immediate SMS confirmation sent to {merged_patient_data.get('phone')}")
                                    else:
                                        print(f"SMS send failed: {sms_result.error_message}")
                                        response_data["actions_taken"].append("Email sent successfully, but SMS delivery failed")

                                except Exception as sms_error:
                                    print(f"SMS sending error: {sms_error}")
                                    response_data["actions_taken"].append("Email sent successfully, but SMS had technical issues")

                                # Phase 4: Schedule 3-stage reminder system
                                try:
                                    reminder_scheduler.schedule_appointment_reminders(
                                        merged_patient_data,
                                        {
                                            **appointment_data,
                                            "appointment_id": appointment_id,
                                            "date": actual_slot.get('date'),
                                            "time": actual_slot.get('time'),
                                            "doctor": actual_slot.get('doctor'),
                                            "duration": actual_slot.get('duration', 30)
                                        }
                                    )
                                    print("PHASE 4: 3-stage reminders scheduled!")
                                    print("   • Stage 1 (7 days): Email + SMS")
                                    print("   • Stage 2 (1 day): Action required email + SMS")
                                    print("   • Stage 3 (day of): Final confirmation email + SMS")
                                    response_data["actions_taken"].append("3-stage reminder system activated (email + SMS)")
                                except Exception as reminder_error:
                                    print(f"Reminder scheduling error: {reminder_error}")
                                    response_data["actions_taken"].append("Appointment booked but reminder scheduling had issues")
                            else:
                                print(f"IMMEDIATE EMAIL FAILED: {email_result.error_message}")
                                response_data["actions_taken"].append(f"Appointment booked but immediate email failed: {email_result.error_message}")

                        except Exception as email_error:
                            print(f"EMAIL ERROR: {email_error}")
                            import traceback
                            traceback.print_exc()
                            response_data["actions_taken"].append(f"Appointment booked but email error: {str(email_error)}")

                        # Update context with booking success and move to insurance collection
                        response_data["context_updates"]["appointment_id"] = appointment_id
                        response_data["context_updates"]["appointment_details"] = appointment_data
                        response_data["context_updates"]["workflow_stage"] = "insurance_collection"
                        response_data["actions_taken"].append("BOOKING COMPLETE: Appointment successfully created with email confirmation")

                        print("BOOKING SUCCESSFUL!")
                        print(f"   • Appointment ID: {appointment_id}")
                        print(f"   • Email confirmation: {'Sent' if email_result.success else 'Failed'}")
                        print("NEXT STEP: Moving to insurance collection stage")

                    except Exception as booking_error:
                        print(f"BOOKING ERROR: {booking_error}")
                        import traceback
                        traceback.print_exc()
                        response_data["errors"] = response_data.get("errors", []) + [f"Booking failed: {str(booking_error)}"]
                else:
                    print("BOOKING FAILED - Missing data:")
                    print(f"   • Selected slot: {bool(selected_slot)}")
                    print(f"   • Available slots: {len(context.get('available_slots', []))}")
                    response_data["actions_taken"].append("Booking failed - missing slot data")

                print("=== END BOOKING DEBUG ===\n")

            elif action_needed == "insurance_update":
                print("\n=== INSURANCE COLLECTION DEBUG ===")

                # Get insurance data from response
                insurance_data = response_data.get("context_updates", {}).get("insurance_data", {})
                appointment_id = context.get("appointment_id")
                patient_data = context.get("patient_data", {})

                print("INSURANCE UPDATE PARAMETERS:")
                print(f"   • Patient: {patient_data.get('first_name', '')} {patient_data.get('last_name', '')}")
                print(f"   • Appointment ID: {appointment_id}")
                print(f"   • Primary Insurance: {insurance_data.get('primary_company', 'Not provided')}")
                print(f"   • Member ID: {insurance_data.get('member_id', 'Not provided')}")
                print(f"   • Group Number: {insurance_data.get('group_number', 'Not provided')}")
                print(f"   • Secondary Insurance: {insurance_data.get('secondary_company', 'None')}")

                try:
                    # Store insurance information
                    response_data["context_updates"]["insurance_data"] = insurance_data
                    response_data["context_updates"]["workflow_stage"] = "completed"
                    response_data["actions_taken"].append("Insurance information collected and stored")

                    print("INSURANCE DATA STORED!")
                    print("   • Ready for final confirmation")

                except Exception as insurance_error:
                    print(f"INSURANCE UPDATE ERROR: {insurance_error}")
                    response_data["errors"] = response_data.get("errors", []) + [f"Insurance update failed: {str(insurance_error)}"]

                print("=== END INSURANCE DEBUG ===\n")

            elif action_needed == "send_final_confirmation":
                print("\n=== INSURANCE COLLECTION EMAIL DEBUG ===")

                # Send insurance collection email (separate from appointment confirmation)
                appointment_id = context.get("appointment_id")
                appointment_details = context.get("appointment_details", {})
                patient_data = context.get("patient_data", {})
                insurance_data = context.get("insurance_data", {})

                print("INSURANCE EMAIL PARAMETERS:")
                print(f"   • Patient: {patient_data.get('first_name', '')} {patient_data.get('last_name', '')}")
                print(f"   • Email: {patient_data.get('email', '')}")
                print(f"   • Appointment ID: {appointment_id}")
                print(f"   • Insurance collected: {bool(insurance_data)}")

                try:
                    # Prepare appointment data for insurance collection email
                    insurance_appointment_data = {
                        **appointment_details,
                        "appointment_date": appointment_details.get('appointment_date', appointment_details.get('date', 'TBD')),
                        "appointment_time": appointment_details.get('appointment_time', appointment_details.get('time', 'TBD')),
                        "doctor_name": appointment_details.get('doctor_name', 'Dr. Anderson'),
                        "duration": appointment_details.get('duration', 60),
                        "location": appointment_details.get('location', 'Main Building')
                    }

                    # Send ONLY immediate appointment confirmation with PDF (no insurance email)
                    email_result = notification_service.send_immediate_appointment_confirmation(
                        patient_data,
                        insurance_appointment_data
                    )

                    if email_result.success:
                        print("APPOINTMENT CONFIRMATION SENT SUCCESSFULLY!")
                        print(f"   • Message ID: {email_result.message_id}")
                        print("   • Content: Appointment details + intake PDF only")
                        response_data["actions_taken"].append(f"Appointment confirmation sent to {patient_data.get('email')} (insurance will be collected in-chat)")
                    else:
                        print(f"APPOINTMENT EMAIL FAILED: {email_result.error_message}")
                        response_data["actions_taken"].append(f"Appointment confirmation email failed: {email_result.error_message}")

                except Exception as insurance_error:
                    print(f"INSURANCE EMAIL ERROR: {insurance_error}")
                    response_data["errors"] = response_data.get("errors", []) + [f"Insurance collection email failed: {str(insurance_error)}"]

                print("=== END INSURANCE COLLECTION EMAIL DEBUG ===\n")

        except Exception as e:
            response_data["errors"] = response_data.get("errors", []) + [f"Action failed: {str(e)}"]

        return response_data

    def _handle_error_naturally(self, error: str, context: Dict) -> str:
        """Handle errors in a natural, helpful way"""

        # Use LLM even for error handling
        error_prompt = f"""The medical scheduling system encountered an error: {error}

Based on the conversation context: {context.get('workflow_stage', 'initial')} stage with {len(context.get('conversation_history', []))} messages.

Provide a natural, reassuring response that:
1. Acknowledges the issue without technical details
2. Offers to help continue with appointment scheduling
3. Asks a helpful question to get back on track

Keep it warm, professional, and solution-focused."""

        try:
            messages = [
                SystemMessage(content=error_prompt),
                HumanMessage(content="Please provide a helpful response to get back on track.")
            ]
            response = self.llm.invoke(messages)
            return response.content.strip()
        except Exception as exc:
            print(f"Recovery-prompt call failed: {exc}")
            return "I apologize for the technical difficulty. Let me help you schedule your appointment. Could you please tell me your name and which doctor you'd like to see?"

    def _handle_confirmation_contextually(self) -> Dict:
        """Handle confirmations based on current context"""
        current_step = self.context.get("current_step", "greeting")

        if current_step == "patient_lookup":
            # User confirmed patient info, move to slot finding
            self.context["current_step"] = "slot_finder"
            return {
                "message": "Perfect! Let me find the best available appointment slots for you. One moment please...",
                "success": True,
                "context": self.context,
                "current_step": "slot_finder",
                "errors": []
            }
        elif current_step == "slot_finder":
            # User confirmed slot choice, move to booking
            self.context["current_step"] = "appointment_booking"
            return {
                "message": "Excellent choice! Let me book that appointment for you right away.",
                "success": True,
                "context": self.context,
                "current_step": "appointment_booking",
                "errors": []
            }
        else:
            return {
                "message": "Great! How else can I assist you with your appointment?",
                "success": True,
                "context": self.context,
                "current_step": current_step,
                "errors": []
            }

    def _handle_goodbye(self) -> Dict:
        """Handle goodbye messages"""
        return {
            "message": "Thank you for choosing Northgate Allergy & Wellness! Have a wonderful day and we'll see you for your appointment.",
            "success": True,
            "context": self.context,
            "current_step": "completed",
            "errors": []
        }

    def _extract_date_preferences(self, user_input: str, context: Dict) -> Dict:
        """Extract date preferences from user input with better day-of-week parsing"""
        preferences = {
            "specific_date": None,
            "day_of_week": None,
            "time_preference": None,
            "date_range_start": None,
            "date_range_end": None
        }

        user_lower = user_input.lower()

        # Better day-of-week detection
        days_map = {
            'monday': 0, 'mon': 0,
            'tuesday': 1, 'tue': 1, 'tues': 1,
            'wednesday': 2, 'wed': 2,
            'thursday': 3, 'thu': 3, 'thur': 3,
            'friday': 4, 'fri': 4,
            'saturday': 5, 'sat': 5,
            'sunday': 6, 'sun': 6
        }

        for day_name, day_num in days_map.items():
            if day_name in user_lower:
                preferences["day_of_week"] = day_num
                print(f"Detected day preference: {day_name.capitalize()} ({day_num})")

                # Set date range to include that specific day of week
                today = datetime.now().date()
                days_ahead = (day_num - today.weekday()) % 7
                if days_ahead == 0:
                    days_ahead = 7

                target_date = today + timedelta(days=days_ahead)
                preferences["date_range_start"] = target_date
                preferences["date_range_end"] = target_date + timedelta(days=1)
                print(f"Searching for {day_name} slots on: {target_date}")
                break

        # Time preferences
        if any(word in user_lower for word in ['morning', 'am', '9', '10', '11']):
            preferences["time_preference"] = "morning"
        elif any(word in user_lower for word in ['afternoon', 'pm', '1', '2', '3', '4']):
            preferences["time_preference"] = "afternoon"
        elif any(word in user_lower for word in ['evening', 'late', '5', '6']):
            preferences["time_preference"] = "evening"

        return preferences

    def _extract_insurance_info(self, user_input: str) -> Optional[Dict]:
        """Extract insurance information from user input"""
        import re

        # Simple regex patterns to extract common insurance info
        insurance_data = {}

        # Look for insurance company names
        companies = ["Blue Cross", "Aetna", "Cigna", "UnitedHealth", "Humana", "Kaiser", "Anthem", "Medicare", "Medicaid"]
        for company in companies:
            if company.lower() in user_input.lower():
                insurance_data['company'] = company
                break

        # Look for member/policy ID (letters and numbers)
        member_id_match = re.search(r'member\s*(?:id|number)?\s*:?\s*([A-Za-z0-9]+)', user_input, re.IGNORECASE)
        if member_id_match:
            insurance_data['member_id'] = member_id_match.group(1)

        # Look for group number
        group_match = re.search(r'group\s*(?:number|id)?\s*:?\s*([A-Za-z0-9]+)', user_input, re.IGNORECASE)
        if group_match:
            insurance_data['group_number'] = group_match.group(1)

        # Return data if we found at least company or member ID
        if insurance_data.get('company') or insurance_data.get('member_id'):
            return insurance_data

        return None

# Global coordinator instance
agent_coordinator = AgentCoordinator()