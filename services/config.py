import os
from datetime import timezone, timedelta
from urllib.parse import quote_plus

from dotenv import load_dotenv


load_dotenv(override=True)

IST = timezone(timedelta(hours=5, minutes=30))

ALLOWED_DOMAINS = {
    "gmail.com",
    "yahoo.com",
    "outlook.com",
    "hotmail.com",
    "icloud.com",
    "proton.me",
    "protonmail.com",
    "aol.com",
    "live.com",
    "yahoo.in",
    "rediffmail.com",
    "indiatimes.com",
    "edu.in",
    "ac.in",
    "edu",
    "sspubhilai.com",
    "sstc.com",
    "sstc.ac.in",
}

OTPEXPIRYSECONDS = int(os.getenv("OTP_EXPIRY_SECONDS", 300))

SUPABASE_URL = (os.getenv("SUPABASE_URL") or os.getenv("JWT_URL") or "").strip().rstrip("/")
SUPABASE_JWT_SECRET = os.getenv("SUPABASE_JWT_SECRET")
SUPABASE_JWT_AUDIENCE = os.getenv("SUPABASE_JWT_AUDIENCE")
SUPABASE_JWKS_URL = os.getenv("SUPABASE_JWKS_URL") or (
    f"{SUPABASE_URL}/auth/v1/.well-known/jwks.json" if SUPABASE_URL else None
)
SUPABASE_JWT_CONFIGURED = bool(SUPABASE_JWT_SECRET or SUPABASE_JWKS_URL)


def database_url():
    value = os.getenv("DATABASE_URL")
    if value and value.startswith("postgresql://"):
        return value.replace("postgresql://", "postgresql+psycopg2://", 1)
    return value


def init_app_config(app):
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "default-secret")
    app.config["SESSION_COOKIE_SECURE"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SQLALCHEMY_DATABASE_URI"] = database_url()
    app.config["UPLOAD_FOLDER"] = os.environ.get("UPLOAD_FOLDER")

    if os.getenv("JWT_KEY") and not SUPABASE_JWT_SECRET:
        print("JWT_KEY is set in .env, but app.py expects SUPABASE_JWT_SECRET for HS256 verification.")
        print("If your Supabase project uses asymmetric JWT signing, SUPABASE_URL/JWT_URL is enough for JWKS verification.")

    if not SUPABASE_JWT_CONFIGURED:
        print("Supabase JWT verification is not configured. Set SUPABASE_URL for JWKS verification or SUPABASE_JWT_SECRET for legacy HS256.")
