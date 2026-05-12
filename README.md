# BenchNewz

BenchNewz is a Flask-based campus news and posting platform. It supports user signup/login, OTP verification, post submission, feed/search views, profiles, likes, comments, reports, following, and an admin review panel.

## Project Structure

```text
BenchNewz
|
├── app.py                        # Flask app factory and server entry point
├── mparser.py                    # Backward-compatible media parser import
├── Procfile
├── requirements.txt
│
├── models/
│   ├── __init__.py
│   └── entities.py               # SQLAlchemy models
│
├── routes/
│   ├── __init__.py
│   └── web.py                    # Route registration and view functions
│
├── services/
│   ├── auth.py                   # Session and authentication helpers
│   ├── config.py                 # Environment-based configuration
│   ├── content.py                # Markdown rendering and time formatting
│   ├── email.py                  # Brevo OTP email sender
│   ├── extensions.py             # Shared Flask extensions
│   ├── media.py                  # Media embed parser
│   └── validation.py             # Email and password validation
│
├── static/
│   ├── css/
│   ├── js/
│   └── images/
│
└── templates/                    # Jinja2 templates
```

## Setup

Create and activate a virtual environment:

```bash
python -m venv .venv
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create a `.env` file with the values needed by your deployment:

```env
SECRET_KEY=change-this

DB_USER=postgres.your-project-ref
DB_PASSWORD=your-database-password
DB_HOST=aws-1-your-region.pooler.supabase.com
DB_PORT=6543
DB_NAME=postgres

# Optional fallback when DB_* values are not set
DATABASE_URL=postgresql://user:password@host:5432/database

BREVO_API_KEY=your-brevo-api-key
OTP_EXPIRY_SECONDS=300

# Optional Supabase auth
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_JWT_SECRET=
SUPABASE_JWT_AUDIENCE=
SUPABASE_JWKS_URL=
```

## Run Locally

```bash
python app.py
```

The app starts on:

```text
http://localhost:5000
```

## Notes

- The root `app.py` still exports `app`, so existing Gunicorn/Procfile usage remains compatible.
- Templates and static files were left in their original locations to preserve visuals.
- Database configuration uses `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, and `DB_NAME` first. `DATABASE_URL` is only used as a fallback.
- Database tables are created through `db.create_all()` when running `python app.py`.
