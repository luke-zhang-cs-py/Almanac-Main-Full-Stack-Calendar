from flask import Blueprint, g, jsonify

from core import database as db
from notify import notifications
from accounts.auth import create_token, hash_password, token_required, verify_password
from routes import EMAIL_RE, json_object, not_text

bp = Blueprint("auth_routes", __name__, url_prefix="/api/auth")

ALLOWED_SELF_SIGNUP_ROLES = ("client", "provider")

DUPLICATE_EMAIL = "An account with that email already exists"

# Long enough to be worth hashing. Not a policy about symbols and capitals --
# those push people towards one memorable bad password rather than a long one.
MIN_PASSWORD_LENGTH = 8


def _registration_problem(name, email, password, role):
    """The first thing wrong with a signup, in a sentence, or None.

    Pulled out of the handler, which was a stack of four validate-and-return
    pairs wrapped around the part that actually registers somebody. Separating
    "is this allowed" from "do it" means each reads as one idea.

    Admin is missing from ALLOWED_SELF_SIGNUP_ROLES on purpose: it is the one
    role that can change everybody else's, so it is granted, never claimed.
    """
    if not name or not email or not password:
        return "Name, email, and password are all required"
    if not EMAIL_RE.match(email):
        return "That email address doesn't look valid"
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"Password needs to be at least {MIN_PASSWORD_LENGTH} characters"
    if role not in ALLOWED_SELF_SIGNUP_ROLES:
        return "Role must be 'client' or 'provider'"
    return None


@bp.post("/register")
def register():
    data = json_object()
    wrong = not_text(data, "name", "email", "password", "specialty")
    if wrong:
        return jsonify({"error": wrong}), 400
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    role = data.get("role", "client")
    specialty = (data.get("specialty") or "").strip() or None

    problem = _registration_problem(name, email, password, role)
    if problem:
        return jsonify({"error": problem}), 400

    existing = db.query("SELECT id FROM users WHERE email = ?", (email,), one=True)
    if existing:
        return jsonify({"error": DUPLICATE_EMAIL}), 409

    try:
        user_id = db.insert(
            "INSERT INTO users (name, email, password_hash, role, specialty) "
            "VALUES (?, ?, ?, ?, ?)",
            (name, email, hash_password(password), role, specialty),
        )
    except db.INTEGRITY_ERRORS:
        # The check above and this insert are two statements, so two signups
        # for one address can both pass it. The UNIQUE constraint on
        # users.email is what decides; the loser hears what the check says.
        db.rollback()
        return jsonify({"error": DUPLICATE_EMAIL}), 409
    user = db.query("SELECT * FROM users WHERE id = ?", (user_id,), one=True)
    notifications.send_welcome(user)
    token = create_token(user)
    return jsonify({"token": token, "user": _public(user)}), 201


@bp.post("/login")
def login():
    data = json_object()
    wrong = not_text(data, "email", "password")
    if wrong:
        return jsonify({"error": wrong}), 400
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    user = db.query("SELECT * FROM users WHERE email = ?", (email,), one=True)
    if not user or not verify_password(password, user["password_hash"]):
        return jsonify({"error": "Incorrect email or password"}), 401
    if not user.get("is_active", 1):
        return jsonify({"error": "This account has been deactivated"}), 403

    token = create_token(user)
    return jsonify({"token": token, "user": _public(user)})


@bp.get("/me")
@token_required
def me():
    return jsonify({"user": _public(g.current_user)})


def _public(user: dict) -> dict:
    return {
        "id": user["id"],
        "name": user["name"],
        "email": user["email"],
        "role": user["role"],
        "specialty": user.get("specialty"),
    }
