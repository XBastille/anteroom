# Architecture

Why Anteroom is built the way it is, and what was traded away.

## The problem it targets

Outpatient clinics lose money to no-shows and to incomplete intake. Both are front-desk
problems, and both are mostly a matter of asking the right things at the right time and then
following up. That is a narrow enough job for an LLM to do reliably, provided it is not trusted
with the parts that must be exact.

So the split is: the model handles language, and ordinary code handles anything that must be
true. Slot arithmetic, patient matching, appointment duration and reminder timing are all
deterministic. The model reads the patient's message and fills in fields.

## Layers

| Layer | Where | What it owns |
|---|---|---|
| Interface | `app.py` | Streamlit chat, admin panel |
| Orchestration | `src/agents/agent_coordinator.py` | routes a turn to a specialist agent, holds conversation state |
| Agents | same file | greeting, patient lookup, slot finding, booking |
| Services | `src/services/` | Calendly, SendGrid, Twilio, reminders, forms, xlsx export |
| Models | `src/models/schemas.py` | Pydantic types shared across all of the above |
| Data | `src/utils/data_generator.py`, SQLite | synthetic patients, doctors, schedules |

Each agent returns an `AgentResponse`: a success flag, a message for the patient, a data payload
and a next step. The coordinator branches on those fields, never on the wording of the message.
That is the single decision that keeps the system debuggable, because a failure is always
attributable to one agent's typed output rather than to a prompt somewhere in a chain.

## Model and framework

Gemini 2.5 Flash, reached through `langchain-google-genai`. Flash is fast and cheap enough to
sit in a turn-by-turn conversation, and the work here is extraction and phrasing rather than
reasoning, so a larger model buys little. LangChain is used for the provider wrapper and message
types, which makes the model swappable without touching agent logic.

`src/services/scheduling_service.py` expresses the same flow as an explicit LangGraph
`StateGraph`: greeting, patient lookup, slot finder, appointment creator, confirmation. It is not
what the UI runs. The graph is a clean linear pipeline, and real scheduling conversations are
not linear. Patients change doctor halfway, ask what a specialty covers, or supply their date of
birth three turns after being asked. The hand-written coordinator handles that re-entry, so it
became the live path. The graph module is still in the tree and should either replace the
coordinator or be removed.

## Integration choices

**Calendly, with a fallback.** Real availability when a token is configured, a deterministic
generator otherwise. The fallback exists so the flow can be demonstrated and debugged without a
network, not to paper over an outage: it is selected by an explicit `USE_MOCK_CALENDLY` flag,
never by catching an error at runtime.

**SendGrid and Twilio separately.** Email carries the confirmation and the intake form. SMS
carries the short nudge. Keeping them independent means a blocked SMS route does not cost the
patient their confirmation, which is what happens if both go through one notifier.

**SQLite through SQLAlchemy.** The data model is small and the deployment story is a single
machine. The ORM is there so Postgres is a connection-string change rather than a rewrite.

**Reminder timing lives in one place.** `settings.REMINDER_DAYS_BEFORE` at 7, 1 and 0 days.
Both the scheduler and the standalone runner read it. Earlier these were hardcoded separately
and had drifted apart from the value in settings.

## What is deliberately not automated

The agent does not decide clinical urgency, does not choose a doctor on the patient's behalf,
and does not cancel anything. It asks and records. A cancellation captured at the third reminder
is written down with its reason and left for a human.

## Failure handling

Two rules hold across the codebase.

Do not invent data to keep going. When the doctor lookup cannot reach the database, the prompt is
built with no roster at all rather than with a plausible substitute, because a substituted
doctor is one the model will then offer to book.

Report what actually happened. The confirmation step returns the real result of the email send
rather than asserting success, so a patient is never told a confirmation went out when it did
not.

## Known gaps

Listed in the README under Known issues. The two that matter most for anyone extending this: the
duplicate orchestration path, and the absence of an automated test suite.
