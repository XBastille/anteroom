"""
Calendly API Integration Service
Implements Calendar & Integration Systems for Phase 3
"""

from typing import Dict, List, Optional
from datetime import datetime, date, time, timedelta
import requests
from dataclasses import dataclass
from urllib.parse import urlencode

from config.settings import settings
from src.models.schemas import PatientType

@dataclass
class CalendlySlot:
    """Represents a Calendly available slot"""
    start_time: datetime
    end_time: datetime
    booking_url: str
    invitees_count: int
    event_type: str
    status: str = "available"

@dataclass
class CalendlyBooking:
    """Represents a booked Calendly appointment"""
    event_uuid: str
    booking_url: str
    start_time: datetime
    end_time: datetime
    invitee_email: str
    invitee_name: str
    event_type: str
    status: str
    created_at: datetime

class CalendlyService:
    """
    Calendly API Integration Service for Medical Scheduling
    Implements Phase 3 Calendar & Integration Systems
    """

    def __init__(self):
        # Use mock mode if no API token provided (for demo/testing)
        self.api_token = settings.CALENDLY_API_KEY
        self.user_uri = settings.CALENDLY_USER_URI
        self.base_url = "https://api.calendly.com"
        self.mock_mode = settings.USE_MOCK_CALENDLY or not bool(self.api_token)

        # Headers for API requests
        self.headers = {
            "Authorization": f"Bearer {self.api_token}" if self.api_token else "",
            "Content-Type": "application/json"
        }

        self.event_types = {}
        self.real_event_types_loaded = False

        if not self.mock_mode:
            print("Calendly Service: Real API mode")
            print(f"   API Token: {'Available' if self.api_token else 'Missing'}")
            print(f"   User URI: {self.user_uri}")
            self._load_real_event_types()
        else:
            print("Calendly Service: Using mock mode")
            self._setup_mock_event_types()

    def _load_real_event_types(self):
        """Load real event types from Calendly API"""
        try:
            url = f"{self.base_url}/event_types"
            params = {"user": self.user_uri}

            response = requests.get(url, headers=self.headers, params=params)
            print(f"Calendly Event Types API call: {response.status_code}")

            if response.status_code == 200:
                data = response.json()
                event_types = data.get("collection", [])

                print(f"Found {len(event_types)} event types:")

                # Map event types by duration and name
                for et in event_types:
                    duration = et.get("duration", 30)
                    name = et.get("name", "").lower()
                    uri = et.get("uri", "")
                    scheduling_url = et.get("scheduling_url", "")

                    print(f"   • {et.get('name')} - {duration}min - {uri}")

                    # Map by duration and type
                    if "60" in str(duration) or "new" in name or "consultation" in name:
                        self.event_types["new_patient"] = {
                            "uri": uri,
                            "uuid": uri.split("/")[-1] if "/" in uri else uri,
                            "name": et.get("name"),
                            "duration": duration,
                            "booking_url": scheduling_url
                        }
                    elif "30" in str(duration) or "follow" in name or "appointment" in name:
                        self.event_types["returning_patient"] = {
                            "uri": uri,
                            "uuid": uri.split("/")[-1] if "/" in uri else uri,
                            "name": et.get("name"),
                            "duration": duration,
                            "booking_url": scheduling_url
                        }

                self.real_event_types_loaded = True
                print("Calendly event types loaded successfully")

            else:
                print(f"Failed to load event types: {response.status_code} - {response.text}")
                print("Falling back to mock mode")
                self.mock_mode = True
                self._setup_mock_event_types()

        except Exception as e:
            print(f"Error loading Calendly event types: {str(e)}")
            print("Falling back to mock mode")
            self.mock_mode = True
            self._setup_mock_event_types()

    def _setup_mock_event_types(self):
        """Setup mock event types for testing"""
        self.event_types = {
            "new_patient": {
                "uri": "mock_new_patient_uri",
                "uuid": "new_patient_60min",
                "name": "New Patient Consultation",
                "duration": 60,
                "booking_url": "https://calendly.com/medical-clinic/new-patient-60min"
            },
            "returning_patient": {
                "uri": "mock_returning_patient_uri",
                "uuid": "returning_patient_30min",
                "name": "Follow-up Appointment",
                "duration": 30,
                "booking_url": "https://calendly.com/medical-clinic/follow-up-30min"
            }
        }

    def get_available_slots(self,
                          patient_type: PatientType,
                          start_date: date,
                          end_date: Optional[date] = None,
                          doctor_preference: Optional[str] = None) -> List[CalendlySlot]:
        """
        Get available appointment slots from Calendly

        Args:
            patient_type: Type of patient (affects appointment duration)
            start_date: Start date for availability search
            end_date: End date for availability search (defaults to start_date + 14 days)
            doctor_preference: Specific doctor preference (if applicable)

        Returns:
            List of available CalendlySlot objects
        """
        if end_date is None:
            end_date = start_date + timedelta(days=6)

        # Ensure we don't exceed Calendly's 7-day limit
        max_end_date = start_date + timedelta(days=6)
        if end_date > max_end_date:
            print(f"Calendly Limit: Adjusting end_date from {end_date} to {max_end_date} (7-day max)")
            end_date = max_end_date

        try:
            print(f"Calendly Search: {patient_type.value} patient from {start_date} to {end_date}")

            if self.mock_mode:
                return self._get_mock_available_slots(patient_type, start_date, end_date)
            else:
                return self._get_real_available_slots(patient_type, start_date, end_date)

        except Exception as e:
            print(f"Error getting Calendly slots: {e}")
            # Fallback to mock data
            return self._get_mock_available_slots(patient_type, start_date, end_date)

    def _get_real_available_slots(self,
                                patient_type: PatientType,
                                start_date: date,
                                end_date: date) -> List[CalendlySlot]:
        """Get real available slots from Calendly API v2"""

        # Determine event type based on patient type
        event_key = "new_patient" if patient_type == PatientType.NEW else "returning_patient"

        if event_key not in self.event_types:
            print(f"Event type '{event_key}' not found in loaded event types")
            print(f"   Available: {list(self.event_types.keys())}")
            return []

        event_type = self.event_types[event_key]
        event_type_uri = event_type.get("uri", "")

        if not event_type_uri or event_type_uri.startswith("mock_"):
            print(f"No valid event type URI for {event_key}")
            return []

        # Format dates for API
        start_time = datetime.combine(start_date, time(8, 0)).isoformat()
        end_time = datetime.combine(end_date, time(17, 0)).isoformat()

        # API endpoint for event type availability
        url = f"{self.base_url}/event_type_available_times"

        params = {
            "event_type": event_type_uri,
            "start_time": start_time,
            "end_time": end_time
        }

        print("Calendly API Request:")
        print(f"   URL: {url}")
        print(f"   Event Type URI: {event_type_uri}")
        print(f"   Date Range: {start_time} to {end_time}")

        try:
            response = requests.get(
                url,
                headers=self.headers,
                params=params,
                timeout=30
            )

            print(f"Calendly API Response: {response.status_code}")

            if response.status_code == 200:
                data = response.json()
                available_times = data.get("collection", [])
                slots = []

                print(f"Retrieved {len(available_times)} available times from Calendly")

                for available_time in available_times:
                    try:
                        # Parse UTC time from Calendly
                        slot_start_utc = datetime.fromisoformat(available_time["start_time"].replace("Z", "+00:00"))


                        slot_start_local = slot_start_utc.replace(tzinfo=None) + timedelta(hours=5, minutes=30)

                        # Calculate end time based on event type duration
                        duration_minutes = event_type.get("duration", 30)  # Default to 30 minutes
                        slot_end_local = slot_start_local + timedelta(minutes=duration_minutes)

                        print(f"   Slot: {slot_start_utc} UTC -> {slot_start_local.strftime('%A %B %d at %I:%M %p')} Local")

                        slot = CalendlySlot(
                            start_time=slot_start_local,
                            end_time=slot_end_local,
                            booking_url=available_time.get("scheduling_url", event_type["booking_url"]),
                            invitees_count=available_time.get("invitees_count", 0),
                            event_type=event_type["name"]
                        )
                        slots.append(slot)
                    except Exception as e:
                        print(f"Error parsing slot: {e} - Available time: {available_time}")
                        continue

                return slots
            else:
                print(f"Calendly API error: {response.status_code} - {response.text}")
                return []

        except requests.exceptions.RequestException as e:
            print(f"Network error accessing Calendly API: {e}")
            return []

    def _get_mock_available_slots(self,
                                patient_type: PatientType,
                                start_date: date,
                                end_date: date) -> List[CalendlySlot]:
        """Generate mock available slots for testing/demo purposes"""

        slots = []
        event_key = "new_patient" if patient_type == PatientType.NEW else "returning_patient"
        event_type = self.event_types[event_key]
        duration = event_type["duration"]

        print(f"Generating mock Calendly slots: {patient_type.value} patient = {duration}min slots")

        # Generate slots for each day in the range
        current_date = start_date
        while current_date <= end_date:
            # Skip weekends
            if current_date.weekday() < 5:

                # Generate morning slots (9 AM - 12 PM)
                for hour in [9, 10, 11]:
                    slot_start = datetime.combine(current_date, time(hour, 0))
                    slot_end = slot_start + timedelta(minutes=duration)

                    # Only include future slots
                    if slot_start > datetime.now():
                        slot = CalendlySlot(
                            start_time=slot_start,
                            end_time=slot_end,
                            booking_url=f"{event_type['booking_url']}?date={current_date}&time={hour:02d}:00",
                            invitees_count=0,
                            event_type=event_type["name"]
                        )
                        slots.append(slot)

                # Generate afternoon slots (2 PM - 5 PM)
                for hour in [14, 15, 16]:
                    slot_start = datetime.combine(current_date, time(hour, 0))
                    slot_end = slot_start + timedelta(minutes=duration)

                    # Only include future slots
                    if slot_start > datetime.now():
                        slot = CalendlySlot(
                            start_time=slot_start,
                            end_time=slot_end,
                            booking_url=f"{event_type['booking_url']}?date={current_date}&time={hour:02d}:00",
                            invitees_count=0,
                            event_type=event_type["name"]
                        )
                        slots.append(slot)

            current_date += timedelta(days=1)

        return slots[:20]  # Limit to 20 slots for demo

    def create_booking(self,
                      slot: CalendlySlot,
                      patient_name: str,
                      patient_email: str,
                      patient_phone: str,
                      additional_info: Optional[Dict] = None) -> Optional[CalendlyBooking]:
        """
        Create a booking for a specific slot

        Note: Calendly doesn't have a direct booking API, but provides booking URLs
        This function simulates the booking process and returns booking information
        """

        try:
            if self.mock_mode:
                return self._create_mock_booking(slot, patient_name, patient_email, patient_phone, additional_info)
            else:
                # In real implementation, redirect user to booking URL
                # and handle webhooks for booking confirmation
                return self._handle_real_booking(slot, patient_name, patient_email, patient_phone, additional_info)

        except Exception as e:
            print(f"Error creating Calendly booking: {e}")
            return None

    def _create_mock_booking(self,
                           slot: CalendlySlot,
                           patient_name: str,
                           patient_email: str,
                           patient_phone: str,
                           additional_info: Optional[Dict] = None) -> CalendlyBooking:
        """Create a mock booking for testing/demo"""

        booking = CalendlyBooking(
            event_uuid=f"mock_event_{datetime.now().timestamp()}",
            booking_url=slot.booking_url,
            start_time=slot.start_time,
            end_time=slot.end_time,
            invitee_email=patient_email,
            invitee_name=patient_name,
            event_type=slot.event_type,
            status="scheduled",
            created_at=datetime.now()
        )

        print(f"Mock Calendly booking created: {patient_name} at {slot.start_time}")
        return booking

    def _handle_real_booking(self,
                           slot: CalendlySlot,
                           patient_name: str,
                           patient_email: str,
                           patient_phone: str,
                           additional_info: Optional[Dict] = None) -> CalendlyBooking:
        """Handle real booking via Calendly booking URL"""

        # Pre-fill booking URL with patient information
        booking_params = {
            "name": patient_name,
            "email": patient_email,
            "phone": patient_phone
        }

        if additional_info:
            booking_params.update(additional_info)

        prefilled_url = f"{slot.booking_url}?{urlencode(booking_params)}"

        # In a real implementation, you would:
        # 1. Redirect user to prefilled_url
        # 2. Set up webhook to capture booking confirmation
        # 3. Return booking object when webhook confirms

        booking = CalendlyBooking(
            event_uuid=f"pending_event_{datetime.now().timestamp()}",
            booking_url=prefilled_url,
            start_time=slot.start_time,
            end_time=slot.end_time,
            invitee_email=patient_email,
            invitee_name=patient_name,
            event_type=slot.event_type,
            status="pending",
            created_at=datetime.now()
        )

        print(f"Calendly booking initiated: {patient_name} at {slot.start_time}")
        print(f"Booking URL: {prefilled_url}")

        return booking

    def get_booking_status(self, event_uuid: str) -> Optional[str]:
        """Get the status of a booking"""

        if self.mock_mode:
            return "scheduled"

        try:
            # Real implementation would query Calendly API for event status
            url = f"{self.base_url}/scheduled_events/{event_uuid}"

            response = requests.get(
                url,
                headers=self.headers,
                timeout=30
            )

            if response.status_code == 200:
                data = response.json()
                return data.get("resource", {}).get("status", "unknown")
            else:
                return None

        except Exception as e:
            print(f"Error getting booking status: {e}")
            return None

    def cancel_booking(self, event_uuid: str, reason: str = "") -> bool:
        """Cancel a Calendly booking"""

        if self.mock_mode:
            print(f"Mock booking cancelled: {event_uuid}")
            return True

        try:
            # Real implementation would use Calendly cancellation API
            url = f"{self.base_url}/scheduled_events/{event_uuid}/cancellation"

            payload = {
                "reason": reason or "Patient requested cancellation"
            }

            response = requests.post(
                url,
                headers=self.headers,
                json=payload,
                timeout=30
            )

            return response.status_code in [200, 201, 204]

        except Exception as e:
            print(f"Error cancelling booking: {e}")
            return False

    def setup_webhooks(self, webhook_url: str) -> bool:
        """Set up Calendly webhooks for booking notifications"""

        if self.mock_mode:
            print(f"Mock webhook setup: {webhook_url}")
            return True

        try:
            url = f"{self.base_url}/webhook_subscriptions"

            payload = {
                "url": webhook_url,
                "events": [
                    "invitee.created",
                    "invitee.canceled"
                ],
                "scope": "user"
            }

            response = requests.post(
                url,
                headers=self.headers,
                json=payload,
                timeout=30
            )

            if response.status_code in [200, 201]:
                webhook_data = response.json()
                print(f"Calendly webhook created: {webhook_data.get('resource', {}).get('uri', '')}")
                return True
            else:
                print(f"Failed to create webhook: {response.status_code} - {response.text}")
                return False

        except Exception as e:
            print(f"Error setting up webhook: {e}")
            return False

    def get_integration_status(self) -> Dict:
        """Get the status of Calendly integration"""

        status = {
            "mode": "mock" if self.mock_mode else "live",
            "api_connected": not self.mock_mode and self.api_token is not None,
            "event_types_configured": len(self.event_types),
            "last_check": datetime.now().isoformat()
        }

        if not self.mock_mode:
            try:
                # Test API connection
                response = requests.get(
                    f"{self.base_url}/users/me",
                    headers=self.headers,
                    timeout=10
                )
                status["api_status"] = "connected" if response.status_code == 200 else "error"
            except requests.RequestException:
                status["api_status"] = "error"
        else:
            status["api_status"] = "mock_mode"

        return status

# Global service instance
calendly_service = CalendlyService()