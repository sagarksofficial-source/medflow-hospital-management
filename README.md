# MedFlow Hospital Management System

A local university project using Python, SQLite, HTML, CSS, JavaScript, and the OpenAI Responses API. No Python packages are required.

![Illustrative dashboard preview](frontend-preview.png)

## Run on Windows

Install Python 3.10 or newer. Extract the ZIP and open PowerShell in the extracted project folder. On first run, create the initial administrator. Choose a password at least 12 characters long.

    $env:MEDFLOW_ADMIN_USERNAME = "admin"
    $env:MEDFLOW_ADMIN_PASSWORD = "choose-a-long-password"
    python app.py

Open http://127.0.0.1:8000 and sign in with those details. Keep the same database file for later runs. The first administrator is created once. Stop the server with Ctrl+C.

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
- Medication catalog, prescriptions, and role-restricted dispensing that deducts pharmacy stock
- Appointment demand estimates, notification center, and dark mode
- Staff sign-in and role-based access for administrators, receptionists, clinicians, billing staff, and inventory staff
- Administrator activity log for sign-ins and record changes

Administrators can create staff accounts, edit names and roles, reset other staff passwords, and activate or deactivate accounts in **Staff accounts**. Every staff member can change their own password from the **Password** button in the top bar. The **Activity log** shows the latest 500 successful sign-ins and changes without copying patient or billing details. Each role sees its assigned screens. Assign a department to each doctor to include their visits in department analytics. Record stock usage to reduce on-hand quantity. Record payments against bills to update balances. A booked ambulance requires an identifier.

Clinicians can write and update prescriptions. Inventory staff can review prescriptions and dispense active ones. Dispensing checks medication availability, deducts the prescribed quantity, and creates a patient bill using the catalog price in the same database transaction. Dispensed prescriptions are locked to preserve the record. This demo does not calculate doses or provide clinical advice.

Passwords are stored as salted scrypt hashes. Sign-in sessions expire after 12 hours and use an HttpOnly, SameSite cookie. For HTTPS hosting, set MEDFLOW_COOKIE_SECURE=true. This demo does not include MFA or password recovery.

Forecasts use recent historical averages and show insufficient history when data is sparse. They are planning estimates. AI responses can explain the supplied figures and should be checked by the user.

## Database lab

    python run_queries.py

The examples cover JOIN, GROUP BY, subqueries, a view, and bill amount triggers. Schema creation is repeatable.

## Checks

    python -m unittest discover -s tests
    node tests/test_frontend.js

The Python checks use a temporary database and a test administrator account. The frontend check uses a lightweight DOM stub and does not need a browser.

## Configuration and limits

The app reads process environment variables. .env.example documents them and is not loaded automatically. Set MEDFLOW_DATABASE_PATH to use a different SQLite file in an existing directory.

This is a local student demonstration and does not include clinical compliance features. Use fictional data only. PDF invoices use a basic Latin font, so some characters may be replaced. Ambulance conflicts are checked by start time, and the demo does not track trip duration.
