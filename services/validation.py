import re


EMAIL_REGEX = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"


def is_valid_email(email):
    return re.fullmatch(EMAIL_REGEX, email) is not None


def validate_password(password):
    if len(password) < 8:
        return "Password must be at least 8 characters long"
    if not re.search(r"[A-Z]", password):
        return "Must include an uppercase letter"
    if not re.search(r"[a-z]", password):
        return "Must include a lowercase letter"
    if not re.search(r"\d", password):
        return "Must include a number"
    if not re.search(r"[@$!%*?&]", password):
        return "Must include a special character"
    return None
