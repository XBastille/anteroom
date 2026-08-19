# Setup

Install, generate the dataset, wire up the external services, run it.

## Prerequisites

Python 3.10 or newer, and a virtual environment.

```bash
python -m venv .venv
.venv\Scripts\activate        # source .venv/bin/activate on macOS and Linux
pip install -r requirements.txt
```

## Configuration

Copy `.env.example` to `.env` and fill it in. Nothing is committed: `.env` is in `.gitignore`
and `config/settings.py` reads every value from the environment with a safe default.

The only key you cannot run without is `GEMINI_API_KEY`. Everything else has a mock.

| Variable | Needed for | Without it |
|---|---|---|
| `GEMINI_API_KEY` | the agent | nothing works |
| `SENDGRID_API_KEY`, `FROM_EMAIL`, `FROM_NAME` | confirmation and reminder email | set `USE_MOCK_EMAIL=true` to log instead of send |
| `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER` | SMS | SMS steps log and report failure |
| `CALENDLY_API_KEY`, `CALENDLY_USER_UUID`, `CALENDLY_USER_URI` | real availability | set `USE_MOCK_CALENDLY=true` for generated slots |

To run fully offline, set both `USE_MOCK_CALENDLY=true` and `USE_MOCK_EMAIL=true` and leave the
Twilio keys blank.

## Generate the dataset

```bash
python setup.py
```

This writes 50 synthetic patients, five doctors across four specialties, and their weekly
availability into `data/`. None of it is in version control, so a fresh clone has to run this
once.

It overwrites what is already there. Re-running it mid-demo will invalidate the patients you
just booked, so do not.

## Run

```bash
streamlit run app.py
```

Three panels: the scheduling chat, a patient browser, and an admin view with the xlsx export.
Exports land in `exports/` as `appointments_<timestamp>.xlsx`.

## Exercising the reminders

Reminders normally fire on schedule at 7 days, 1 day and the morning of the appointment. To see
all three immediately:

```bash
python reminder_system.py
```

Before running it, edit the `test_patient_data` block near the bottom of that file and put in an
address and phone number you can actually receive on. The phone number must be E.164 formatted
(`+91...`, `+1...`) and, on a Twilio trial account, verified.

## Service setup notes

**Gemini.** An API key from Google AI Studio is enough. No Vertex project required.

**SendGrid.** Create an API key with mail-send permission and verify a sender address or domain,
then set `FROM_EMAIL` to that verified address. An unverified sender is the usual cause of mail
that never arrives.

**Twilio.** Get the account SID and auth token, buy or verify a sending number. On a trial
account you can only send to verified numbers, and international destinations need geo
permissions enabled. To test the transport on its own:

```bash
python -c "from src.services.twilio_service import twilio_service; print(twilio_service.send_sms('+1YOURNUMBER', 'test'))"
```

**Calendly.** Generate a personal access token, find your user UUID from the API or dashboard,
and paste the scheduling links for your new-patient and follow-up event types into `.env`.

## When something does not work

- **No SMS.** Check the number format and read the error code in the Twilio console. The service
  reports the failure rather than swallowing it, so the code will be in the app output.
- **No slots.** Set `USE_MOCK_CALENDLY=true`. If slots appear, the problem is the Calendly
  credentials, not the scheduling logic.
- **No email.** Check the sender is verified, then check spam. Failing that, `USE_MOCK_EMAIL=true`
  prints what would have been sent.
- **Empty export.** Nothing has been booked yet in this run.

## Before showing this to anyone

Rotate any key that has been in a shared terminal or a screen share, and keep separate keys for
local work.
