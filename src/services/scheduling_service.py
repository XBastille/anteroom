"""
LangGraph-based scheduling service using Gemini 2.5 Pro
Multi-agent orchestration for medical appointment scheduling
"""

from typing import TypedDict, Annotated, List, Dict, Optional
from datetime import datetime, timedelta
import json
from langgraph.graph import StateGraph, END
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.tools import Tool
from pydantic import BaseModel, Field

from config.settings import settings
from src.services.database import db_service
from src.models.schemas import PatientType

class SchedulingState(TypedDict):
    """State for the LangGraph scheduling workflow"""
    messages: Annotated[List, "Messages in the conversation"]
    patient_info: Optional[Dict]
    current_step: str
    collected_data: Dict
    available_slots: List[Dict]
    selected_appointment: Optional[Dict]
    errors: List[str]
    next_action: str

class PatientLookupTool(BaseModel):
    """Tool for patient database lookup"""
    first_name: str = Field(description="Patient's first name")
    last_name: str = Field(description="Patient's last name")
    date_of_birth: Optional[str] = Field(description="Patient's date of birth (YYYY-MM-DD format)")

class AppointmentSlotTool(BaseModel):
    """Tool for finding available appointment slots"""
    doctor_preference: Optional[str] = Field(description="Preferred doctor name or specialty")
    location_preference: Optional[str] = Field(description="Preferred location")
    preferred_date: Optional[str] = Field(description="Preferred date (YYYY-MM-DD format)")
    appointment_duration: int = Field(description="Required appointment duration in minutes")

class SchedulingService:
    """Main scheduling service using LangGraph multi-agent architecture"""

    def __init__(self):
        self.llm = ChatGoogleGenerativeAI(
            model="gemini-2.5-flash",
            temperature=0.3,
            google_api_key=settings.GEMINI_API_KEY
        )

        self.tools = self._create_tools()

        self.workflow = self._create_workflow()

    def _create_tools(self) -> List[Tool]:
        """Create LangChain tools for agent operations"""

        def patient_lookup(first_name: str, last_name: str, date_of_birth: str = None) -> str:
            """Look up patient in database"""
            try:
                dob = None
                if date_of_birth:
                    dob = datetime.strptime(date_of_birth, "%Y-%m-%d").date()

                patient = db_service.search_patient(first_name, last_name, dob)

                if patient:
                    return json.dumps({
                        "found": True,
                        "patient_type": patient.patient_type.value,
                        "id": patient.id,
                        "full_name": f"{patient.first_name} {patient.last_name}",
                        "email": patient.email,
                        "phone": patient.phone,
                        "insurance": {
                            "primary": patient.primary_insurance_company,
                            "member_id": patient.primary_member_id
                        }
                    })
                else:
                    return json.dumps({
                        "found": False,
                        "patient_type": "new",
                        "message": "Patient not found in database. Will be treated as new patient."
                    })

            except Exception as e:
                return json.dumps({
                    "found": False,
                    "error": str(e),
                    "patient_type": "new"
                })

        def find_available_slots(doctor_preference: str = None, location_preference: str = None,
                               preferred_date: str = None, appointment_duration: int = 60) -> str:
            """Find available appointment slots"""
            try:
                doctors = db_service.get_all_doctors()

                # Filter doctors by preference
                if doctor_preference:
                    doctors = [d for d in doctors if
                             doctor_preference.lower() in f"{d.first_name} {d.last_name}".lower() or
                             doctor_preference.lower() in d.specialty.lower()]

                if location_preference:
                    doctors = [d for d in doctors if
                             location_preference.lower() in d.location.lower()]

                available_slots = []

                # Generate next 7 days of slots
                start_date = datetime.now().date()
                if preferred_date:
                    try:
                        start_date = datetime.strptime(preferred_date, "%Y-%m-%d").date()
                    except ValueError:
                        pass

                for doctor in doctors[:3]:  # Limit to top 3 matching doctors
                    schedules = db_service.get_doctor_schedule(doctor.id)

                    for i in range(7):  # Next 7 days
                        check_date = start_date + timedelta(days=i)
                        day_name = check_date.strftime("%A")

                        # Find schedule for this day
                        day_schedule = [s for s in schedules if s.day_of_week == day_name]

                        if day_schedule:
                            schedule = day_schedule[0]

                            # Get existing appointments for this date
                            existing_appointments = db_service.get_appointments_for_date(doctor.id, check_date)

                            # Generate time slots
                            current_time = datetime.combine(check_date, schedule.start_time)
                            end_time = datetime.combine(check_date, schedule.end_time)

                            while current_time + timedelta(minutes=appointment_duration) <= end_time:
                                # Check if slot is available
                                slot_available = True
                                for apt in existing_appointments:
                                    apt_start = datetime.combine(check_date, apt.appointment_time)
                                    apt_end = apt_start + timedelta(minutes=apt.duration_minutes)

                                    if (current_time < apt_end and
                                        current_time + timedelta(minutes=appointment_duration) > apt_start):
                                        slot_available = False
                                        break

                                if slot_available and current_time > datetime.now():
                                    available_slots.append({
                                        "doctor_id": doctor.id,
                                        "doctor_name": f"Dr. {doctor.first_name} {doctor.last_name}",
                                        "specialty": doctor.specialty,
                                        "location": doctor.location,
                                        "date": check_date.isoformat(),
                                        "time": current_time.time().strftime("%H:%M"),
                                        "duration": appointment_duration,
                                        "datetime_display": current_time.strftime("%A, %B %d at %I:%M %p")
                                    })

                                current_time += timedelta(minutes=30)

                return json.dumps({
                    "available_slots": available_slots[:10],
                    "total_found": len(available_slots)
                })

            except Exception as e:
                return json.dumps({
                    "available_slots": [],
                    "error": str(e)
                })

        def create_appointment(appointment_data: str) -> str:
            """Create a new appointment"""
            try:
                data = json.loads(appointment_data)

                appointment = db_service.create_appointment({
                    "patient_id": data.get("patient_id"),
                    "doctor_id": data.get("doctor_id"),
                    "appointment_date": datetime.strptime(data.get("date"), "%Y-%m-%d").date(),
                    "appointment_time": datetime.strptime(data.get("time"), "%H:%M").time(),
                    "duration_minutes": data.get("duration", 60),
                    "appointment_type": PatientType(data.get("patient_type", "new"))
                })

                return json.dumps({
                    "success": True,
                    "appointment_id": appointment.id,
                    "message": "Appointment successfully created!"
                })

            except Exception as e:
                return json.dumps({
                    "success": False,
                    "error": str(e)
                })

        return [
            Tool(
                name="patient_lookup",
                description="Search for patient in database by name and optional date of birth",
                func=patient_lookup
            ),
            Tool(
                name="find_available_slots",
                description="Find available appointment slots based on preferences",
                func=find_available_slots
            ),
            Tool(
                name="create_appointment",
                description="Create a new appointment with the provided details",
                func=create_appointment
            )
        ]

    def _create_workflow(self) -> StateGraph:
        """Create LangGraph workflow for scheduling"""

        workflow = StateGraph(SchedulingState)

        # Add nodes for each step
        workflow.add_node("greeting", self._greeting_agent)
        workflow.add_node("patient_lookup", self._patient_lookup_agent)
        workflow.add_node("slot_finder", self._slot_finder_agent)
        workflow.add_node("appointment_creator", self._appointment_creator_agent)
        workflow.add_node("confirmation", self._confirmation_agent)

        workflow.set_entry_point("greeting")

        workflow.add_edge("greeting", "patient_lookup")
        workflow.add_edge("patient_lookup", "slot_finder")
        workflow.add_edge("slot_finder", "appointment_creator")
        workflow.add_edge("appointment_creator", "confirmation")
        workflow.add_edge("confirmation", END)

        return workflow.compile()

    def _greeting_agent(self, state: SchedulingState) -> SchedulingState:
        """Greeting agent - collects initial patient information"""

        last_message = state["messages"][-1] if state["messages"] else None

        if not last_message or isinstance(last_message, HumanMessage):
            # Extract patient information from the message
            user_input = last_message.content if last_message else ""

            system_prompt = """You are a medical appointment scheduling assistant. Your job is to collect patient information.

            Extract the following information from the user's message:
            - Patient's first name
            - Patient's last name
            - Date of birth (if provided)
            - Doctor preference (if mentioned)
            - Location preference (if mentioned)
            - Reason for visit (if mentioned)

            If information is missing, politely ask for it. Be warm and professional.

            Respond in JSON format with extracted information and your response message.
            """

            response = self._call_llm_with_system(system_prompt, user_input)

            try:
                # Parse the LLM response
                import re
                json_match = re.search(r'\{.*\}', response.content, re.DOTALL)
                if json_match:
                    extracted_data = json.loads(json_match.group())
                else:
                    extracted_data = {"message": response.content}

                state["collected_data"].update(extracted_data)
                state["messages"].append(AIMessage(content=extracted_data.get("message", response.content)))
                state["current_step"] = "patient_lookup"
                state["next_action"] = "lookup_patient"

            except Exception as e:
                state["messages"].append(AIMessage(content="Hello! I'd be happy to help you schedule an appointment. Could you please provide your first name, last name, and date of birth?"))
                state["current_step"] = "greeting"
                state["errors"].append(f"Greeting parsing error: {str(e)}")

        return state

    def _patient_lookup_agent(self, state: SchedulingState) -> SchedulingState:
        """Patient lookup agent - searches database and determines patient type"""

        collected_data = state["collected_data"]

        if "first_name" in collected_data and "last_name" in collected_data:
            # Perform patient lookup
            first_name = collected_data["first_name"]
            last_name = collected_data["last_name"]
            dob = collected_data.get("date_of_birth")

            lookup_result = self.tools[0].func(first_name, last_name, dob)
            lookup_data = json.loads(lookup_result)

            state["patient_info"] = lookup_data

            # Determine appointment duration based on patient type
            if lookup_data["patient_type"] == "new":
                duration = settings.NEW_PATIENT_DURATION
                message = f"I found that you're a new patient. Your appointment will be scheduled for {duration} minutes."
            else:
                duration = settings.RETURNING_PATIENT_DURATION
                message = f"Welcome back! As a returning patient, your appointment will be {duration} minutes."

            state["collected_data"]["appointment_duration"] = duration
            state["messages"].append(AIMessage(content=message))
            state["current_step"] = "slot_finder"
            state["next_action"] = "find_slots"
        else:
            state["messages"].append(AIMessage(content="I still need your first name, last name, and date of birth to proceed. Could you please provide this information?"))
            state["current_step"] = "greeting"

        return state

    def _slot_finder_agent(self, state: SchedulingState) -> SchedulingState:
        """Slot finder agent - finds available appointment times"""

        collected_data = state["collected_data"]

        # Find available slots
        duration = collected_data.get("appointment_duration", 60)
        doctor_pref = collected_data.get("doctor_preference")
        location_pref = collected_data.get("location_preference")
        preferred_date = collected_data.get("preferred_date")

        slots_result = self.tools[1].func(doctor_pref, location_pref, preferred_date, duration)
        slots_data = json.loads(slots_result)

        state["available_slots"] = slots_data.get("available_slots", [])

        if state["available_slots"]:
            # Present available slots
            slots_text = "Here are available appointment slots:\n\n"
            for i, slot in enumerate(state["available_slots"][:5], 1):
                slots_text += f"{i}. {slot['doctor_name']} ({slot['specialty']})\n"
                slots_text += f"   {slot['datetime_display']}\n"
                slots_text += f"   {slot['location']}\n\n"

            slots_text += "Tell me the number of the slot you want, or ask for different times."

            state["messages"].append(AIMessage(content=slots_text))
            state["current_step"] = "appointment_creator"
        else:
            state["messages"].append(AIMessage(content="I'm sorry, I couldn't find any available slots matching your preferences. Would you like me to check different dates or doctors?"))
            state["current_step"] = "slot_finder"

        return state

    def _appointment_creator_agent(self, state: SchedulingState) -> SchedulingState:
        """Appointment creator agent - books the selected appointment"""

        last_message = state["messages"][-1]
        if isinstance(last_message, HumanMessage):
            user_choice = last_message.content.strip()

            try:
                # Parse user's slot selection
                if user_choice.isdigit():
                    choice_index = int(user_choice) - 1
                    if 0 <= choice_index < len(state["available_slots"]):
                        selected_slot = state["available_slots"][choice_index]
                        state["selected_appointment"] = selected_slot

                        appointment_data = {
                            "patient_id": state["patient_info"].get("id", 999),
                            "doctor_id": selected_slot["doctor_id"],
                            "date": selected_slot["date"],
                            "time": selected_slot["time"],
                            "duration": selected_slot["duration"],
                            "patient_type": state["patient_info"]["patient_type"]
                        }

                        create_result = self.tools[2].func(json.dumps(appointment_data))
                        create_data = json.loads(create_result)

                        if create_data["success"]:
                            state["messages"].append(AIMessage(content="Perfect! I've successfully booked your appointment. Let me provide you with the confirmation details."))
                            state["current_step"] = "confirmation"
                        else:
                            state["messages"].append(AIMessage(content=f"I'm sorry, there was an issue booking your appointment: {create_data.get('error', 'Unknown error')}. Would you like to try a different time slot?"))
                            state["current_step"] = "slot_finder"
                    else:
                        state["messages"].append(AIMessage(content="Please select a valid option number (1-5) from the available slots."))
                else:
                    state["messages"].append(AIMessage(content="Please select a number (1-5) for your preferred appointment slot."))

            except Exception as e:
                state["errors"].append(f"Appointment creation error: {str(e)}")
                state["messages"].append(AIMessage(content="I'm sorry, there was an error processing your selection. Please try again."))

        return state

    def _confirmation_agent(self, state: SchedulingState) -> SchedulingState:
        """Confirmation agent - provides final appointment details"""

        if state["selected_appointment"]:
            slot = state["selected_appointment"]

            confirmation_message = f"""
**Appointment Confirmed!**

**Patient:** {state['collected_data'].get('first_name', '')} {state['collected_data'].get('last_name', '')}
**Doctor:** {slot['doctor_name']} ({slot['specialty']})
**Date & Time:** {slot['datetime_display']}
**Duration:** {slot['duration']} minutes
**Location:** {slot['location']}

**Next Steps:**
1. You will receive a confirmation email shortly
2. Patient intake forms will be sent to your email
3. Please complete the forms before your appointment
4. You'll receive reminder notifications 3 days, 1 day, and on the day of your appointment

**What to Bring:**
- Photo ID
- Insurance cards
- List of current medications
- Any previous medical records

Thank you for choosing {settings.CLINIC_NAME}! We look forward to seeing you.
            """

            state["messages"].append(AIMessage(content=confirmation_message.strip()))

        state["current_step"] = "completed"
        return state

    def _call_llm_with_system(self, system_prompt: str, user_input: str) -> AIMessage:
        """Helper method to call LLM with system prompt"""
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_input)
        ]
        return self.llm.invoke(messages)

    def process_message(self, user_input: str, conversation_state: Optional[Dict] = None) -> Dict:
        """Process user message through the LangGraph workflow"""

        if conversation_state is None:
            state = {
                "messages": [HumanMessage(content=user_input)],
                "patient_info": None,
                "current_step": "greeting",
                "collected_data": {},
                "available_slots": [],
                "selected_appointment": None,
                "errors": [],
                "next_action": "greet"
            }
        else:
            state = conversation_state.copy()
            state["messages"].append(HumanMessage(content=user_input))

        # Run the workflow
        try:
            result = self.workflow.invoke(state)
            return result
        except Exception as e:
            state["errors"].append(f"Workflow error: {str(e)}")
            state["messages"].append(AIMessage(content="I'm sorry, I encountered an error. Please try again or contact support."))
            return state

# Global instance
scheduling_service = SchedulingService()