# MedFlow Hospital Management System

A local university project using Python, SQLite, HTML, CSS, JavaScript, and the OpenAI Responses API. No Python packages are required.

![Illustrative dashboard preview](frontend-preview.png)

## Run on Windows

Install Python 3.10 or newer. Extract the ZIP, open PowerShell in the extracted project folder, and run

    python app.py

Open http://127.0.0.1:8000. Stop the server with Ctrl+C.

For the built frontend copy, run

    python build_frontend.py
    python app.py --built

The first run creates medflow.sqlite3. Existing databases are extended on startup. The demo adds fictional historical appointments, payments, and stock usage once to populate charts and forecasts. Existing records are retained.

## Enable AI

Create an OpenAI API key and set it in the same PowerShell session before starting the app

    $env:OPENAI_API_KEY = "your_api_key"
    python app.py

Use AI assistant for hospital information, billing summaries, and operational questions. Choose English, Hindi, or Kannada for responses. Use More modules → Slot suggestions to find open times and request an AI suggestion. The app works without a key, with live AI features disabled. API usage may incur charges. Set OPENAI_MODEL to a Responses API model available to your account if needed.

The assistant sends the question and operational summaries to OpenAI. Slot suggestions send the date and available times. Do not enter personal or medical information in questions.

## Modules

- Overview, patients, doctors, appointments, billing, rooms, and inventory
- Monthly appointment calendar and date filters
- Departments, staff, attendance, and duty rosters
- Doctor schedules and staff shifts with weekly repetition
- Available-slot lookup and AI suggestions
- Beds, admissions, and discharge dates
- Waiting queue with daily ticket numbers
- Ambulance bookings with vehicle identifiers
- PDF invoices, payment history, and partial payments
- Insurance claim tracking and expenses
- Monthly revenue and department charts, CSV and Excel downloads
- Stock usage, low-stock alerts, and inventory forecasts
- Appointment demand estimates, notification center, and dark mode

Open More modules in the sidebar for the additional screens. Assign a department to each doctor to include their visits in department analytics. Record stock usage to reduce on-hand quantity. Record payments against bills to update balances. A booked ambulance requires an identifier.

Forecasts use recent historical averages and show insufficient history when data is sparse. They are planning estimates. AI responses can explain the supplied figures and should be checked by the user.

## Database lab

    python run_queries.py

The examples cover JOIN, GROUP BY, subqueries, a view, and bill amount triggers. Schema creation is repeatable.

## Tests

    python -m unittest discover -s tests
    node tests/test_frontend.js

Node.js is only needed for the optional frontend render test. The Python tests exercise the local API, exports, payment balances, scheduling, and simulated AI responses.

## Configuration and limits

The app reads process environment variables. .env.example documents them and is not loaded automatically. Set MEDFLOW_DATABASE_PATH to use a different SQLite file in an existing directory.

This is a local student demonstration. It has no user accounts, access controls, or clinical compliance features. Use fictional data only. PDF invoices use a basic Latin font, so some characters may be replaced. Ambulance conflicts are checked by start time, and the demo does not track trip duration.
