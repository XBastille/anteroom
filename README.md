# Anteroom

A conversational front-desk agent for an outpatient clinic. It owns everything that happens
before the consulting-room door: taking the patient's details, working out whether they are new
or returning, finding a slot, booking it, confirming by email and SMS, chasing the intake form,
and exporting the day's ledger.

Built on LangChain and Gemini 2.5 Flash, with a Streamlit interface for the chat and a small
admin panel.

## What it does

A patient types in plain language. The agent collects name, date of birth, doctor or specialty
and contact details, looks the person up against the patient table, and books accordingly:

| | New patient | Returning patient |
|---|---|---|
| Slot length | 60 min | 30 min |
| Intake form | emailed on confirmation | skipped |

After booking it sends a confirmation email through SendGrid and an SMS through Twilio, then
schedules three reminders at 7 days, 1 day and the morning of. The second and third ask for a
reply: has the intake form been filled in, and is the patient still coming. A cancellation is
asked for a reason. Appointments can be exported to `.xlsx` at any point.

Slots come from Calendly when credentials are present. Without them the service falls back to a
deterministic generator, so the whole flow is demonstrable offline.

## How it is put together

```
app.py                        Streamlit chat + admin panel
reminder_system.py            standalone runner for the three reminder stages
setup.py                      generates the synthetic dataset

src/agents/agent_coordinator.py    the live orchestrator
src/services/scheduling_service.py a LangGraph StateGraph over the same steps (see Known issues)
src/services/                      Calendly, SendGrid, Twilio, reminders, forms, xlsx export
src/models/schemas.py              Pydantic models shared across the agents
src/utils/data_generator.py        Faker-backed synthetic patients, doctors, schedules
config/settings.py                 pydantic-settings, everything overridable from .env
```

`AgentCoordinator` routes each turn to one of four specialists, `GreetingAgent`,
`PatientLookupAgent`, `SlotFinderAgent` and `AppointmentBookingAgent`. Each returns an
`AgentResponse` carrying success, a message, structured data and a next step, so the coordinator
decides what to do next from a typed value rather than by re-reading prose.

Booking is gated. Lookup refuses to run without a name and date of birth, and confirmation
refuses to run without an email and a phone number, which is what stops the model from
announcing a booking it never made.

## Running it

```bash
pip install -r requirements.txt
cp .env.example .env        # fill in at least GEMINI_API_KEY
python setup.py             # writes 50 synthetic patients, 5 doctors and their schedules
streamlit run app.py
```

`setup.py` overwrites the generated dataset, so do not re-run it mid-demo.

Set `USE_MOCK_CALENDLY=true` and `USE_MOCK_EMAIL=true` to run with no external calls at all.
Details of every setting are in [docs/SETUP.md](docs/SETUP.md), and the design reasoning is in
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Data

Everything in `data/` is synthetic and generated locally by `setup.py`. There is no real patient
data in this repository and the code has had no privacy or compliance review. Treat it as a
prototype, not as something to point at a clinic.

## Known issues

These are real and unfixed, listed here rather than discovered later.

- **Two orchestrators.** `agent_coordinator.py` is what the UI runs. `scheduling_service.py`
  builds a five-node LangGraph `StateGraph` over the same flow but nothing imports it. It should
  either become the live path or be deleted.
- **The admin appointment table is illustrative.** It renders a hardcoded list, not the
  `appointments` table. The panel is labelled as such in the UI.
- **Export ignores its own date range.** The date pickers render but the export writes every
  appointment.
- **No test suite.** `pytest` is in `requirements.txt` and there is nothing for it to run. The
  flow has been exercised by hand only.
- **Reminder delivery is fire-and-forget.** A failed send is logged and reported in the turn, but
  nothing retries it.
