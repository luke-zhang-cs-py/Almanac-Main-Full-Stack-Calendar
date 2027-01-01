"""
routes/__init__.py
-------------------
Shared helpers for the HTTP layer.

One language on the wire
------------------------
The API used to speak two, decided by which handler you happened to hit.
Guest and catalogue endpoints returned camelCase from hand-built dicts;
appointments, availability, users and the email log returned `dict(row)`
straight out of SQLite, so the same client received `guestEmail` from one
endpoint and `start_time` from the next.

`domain.coffee_chats.host_view` and `domain.offerings.owner_view` fixed
hand-writing a serialiser per shape. That does not scale to rows with a
dozen columns whose only transformation is the naming, so the rest goes
through `camel_keys`, which converts at the boundary and leaves snake_case
where it belongs: in the database, and in the SQL that talks to it.
"""


import datetime as _dt
import re

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
YYYY_MM_DD = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def fail(exc, code=400):
    """An error response carrying the exception's sentence."""
    from flask import jsonify
    return jsonify({"error": str(exc)}), code


def json_object():
    """The request's JSON body if it is an object, otherwise an empty one.

    Every handler reads its fields with .get(), and a body that parses to a
    list, a string or a number has no .get() -- that was a 500. Read as
    empty, it fails the same "is required" check a missing field does.
    """
    from flask import request
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


def not_text(body, *names):
    """The problem with the first of `names` the body carries as something
    other than a string, in a sentence, or None.

    JSON can put a number, a list or an object where a name or a note
    belongs, and the handlers read those fields as text: .strip() raised
    AttributeError, or sqlite3 refused to bind a list, and either way the
    caller got a 500. Absent or null is not a problem here -- whether a
    field is required is each handler's own rule.
    """
    for name in names:
        value = body.get(name)
        if value is not None and not isinstance(value, str):
            return f"{name} must be text"
    return None


def is_hhmm(value):
    """A real 24-hour HH:MM, as the slot engine compares them."""
    return isinstance(value, str) and bool(HHMM.match(value))


def is_date(value):
    """A real calendar date in YYYY-MM-DD, not just the right shape."""
    if not isinstance(value, str) or not YYYY_MM_DD.match(value):
        return False
    try:
        _dt.date.fromisoformat(value)
    except ValueError:
        return False
    return True


def camel(name):
    """`start_time` -> `startTime`. Anything already camel is left alone."""
    head, *rest = name.split("_")
    return head + "".join(word[:1].upper() + word[1:] for word in rest)


def camel_keys(value):
    """Recursively rename dict keys for the wire.

    Only keys. Values are untouched -- a `status` of "confirmed" is data, not
    a name, and rewriting data because it happens to look like an identifier
    is how you get a bug that only appears for the one user whose surname is
    `first_name`.
    """
    if isinstance(value, dict):
        return {camel(k): camel_keys(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [camel_keys(v) for v in value]
    return value
