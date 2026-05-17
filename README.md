\# Student Wellness Tracker



A Flask web application for tracking student wellness, appointments, and counselling sessions.



\## Tech Stack

\- Python 3 / Flask

\- SQLAlchemy (SQLite database)

\- Flask-Login (authentication)

\- Flask-WTF (forms)

\- Bcrypt (password hashing)

\- Jinja2 (templates)



\## User Roles

\- Admin

\- Counsellor

\- Student



\## Getting Started



\### Prerequisites

\- Python 3.10+

\- pip



\### Setup Steps

1\. Clone the repo

2\. Create a virtual environment:

&#x20;  python -m venv venv

3\. Activate it:

&#x20;  venv\\Scripts\\activate  (Windows)

&#x20;  source venv/bin/activate  (Mac/Linux)

4\. Install dependencies:

&#x20;  pip install -r requirements.txt

5\. Copy config example:

&#x20;  copy .env.example .env

6\. Fill in your secret key in .env

7\. Run the app:

&#x20;  python app.py

8\. Open browser at http://localhost:5000



\## Features

\- Student wellness check-ins

\- Appointment booking with counsellors

\- Risk assessment and notifications

\- Consent management

\- Audit logging

\- Admin dashboard

