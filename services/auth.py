import re
import uuid

import jwt
from flask import g, request, session
from sqlalchemy import func
from werkzeug.security import generate_password_hash

from models import User
from services.config import (
    SUPABASE_JWKS_URL,
    SUPABASE_JWT_AUDIENCE,
    SUPABASE_JWT_CONFIGURED,
    SUPABASE_JWT_SECRET,
)
from services.extensions import db


def normalize_uuid(value):
    if value is None:
        return None
    try:
        return str(uuid.UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        return None


def get_user_by_id(user_id):
    normalized_id = normalize_uuid(user_id)
    if not normalized_id:
        return None
    return db.session.get(User, normalized_id)


def build_unique_username(base_username):
    candidate = re.sub(r"[^a-zA-Z0-9_]", "", (base_username or "").strip()) or "user"
    candidate = candidate[:80]

    while User.query.filter(func.lower(User.username) == candidate.lower()).first():
        candidate = f"{candidate[:72]}_{uuid.uuid4().hex[:7]}"

    return candidate


def sync_user_from_supabase_claims(claims):
    user_id = normalize_uuid(claims.get("sub"))
    if not user_id:
        return None

    email = (claims.get("email") or "").strip().lower()
    metadata = claims.get("user_metadata") or {}
    role = (claims.get("app_metadata") or {}).get("role") or "user"
    user = get_user_by_id(user_id)

    if user:
        if email and user.email != email:
            user.email = email
        if metadata.get("name") and user.name != metadata["name"]:
            user.name = metadata["name"]
        if user.role != role:
            user.role = role
        db.session.commit()
        return user

    if not email:
        return None

    username_seed = metadata.get("username") or email.split("@")[0]

    user = User(
        id=user_id,
        name=metadata.get("name") or username_seed,
        username=build_unique_username(username_seed),
        email=email,
        password_hash=generate_password_hash(uuid.uuid4().hex),
        role=role,
    )
    db.session.add(user)
    db.session.commit()
    return user


def verify_supabase_jwt(token):
    if not token or not SUPABASE_JWT_CONFIGURED:
        return None

    decode_kwargs = {
        "algorithms": ["HS256"] if SUPABASE_JWT_SECRET else ["RS256"],
        "options": {"verify_aud": bool(SUPABASE_JWT_AUDIENCE)},
    }
    if SUPABASE_JWT_AUDIENCE:
        decode_kwargs["audience"] = SUPABASE_JWT_AUDIENCE

    try:
        if SUPABASE_JWT_SECRET:
            return jwt.decode(token, SUPABASE_JWT_SECRET, **decode_kwargs)

        if not SUPABASE_JWKS_URL:
            return None

        signing_key = jwt.PyJWKClient(SUPABASE_JWKS_URL).get_signing_key_from_jwt(token)
        return jwt.decode(token, signing_key.key, **decode_kwargs)
    except (jwt.InvalidTokenError, ValueError):
        return None


def get_supabase_bearer_token():
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header.split(" ", 1)[1].strip()

    return request.cookies.get("sb-access-token") or session.get("supabase_access_token")


def establish_session(user, access_token=None):
    session["username"] = user.username
    session["user_id"] = user.id
    session["role"] = user.role
    if access_token:
        session["supabase_access_token"] = access_token
    else:
        session.pop("supabase_access_token", None)


def load_current_user():
    g.current_user = None

    session_user = get_user_by_id(session.get("user_id"))
    if session_user:
        g.current_user = session_user
        establish_session(session_user, session.get("supabase_access_token"))
        return

    token = get_supabase_bearer_token()
    claims = verify_supabase_jwt(token)
    if not claims:
        return

    user = sync_user_from_supabase_claims(claims)
    if user:
        g.current_user = user
        establish_session(user, token)


def current_user():
    return getattr(g, "current_user", None)


def register_auth_hooks(app):
    app.before_request(load_current_user)
