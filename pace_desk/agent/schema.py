"""Input and output contract for reply generation."""
from pace_desk.primitives import Failure, is_number, loads, nonblank


TYPES = ("POLICY_QUERY", "PREMIUM_BILLING", "ADDRESS_CHANGE", "CLAIM", "COMPLAINT", "OTHER")
PRIORITIES = ("URGENT", "NORMAL", "LOW")
FIELDS = {"case_type", "priority", "summary", "draft_reply", "confidence", "confidence_rationale"}


def check_input(subject, email):
    if not isinstance(subject, str) or len(subject) > 300 or not nonblank(email) or len(email) > 10000:
        raise Failure("invalid_input")
    try:
        (subject + email).encode("utf-8")
    except UnicodeError:
        raise Failure("invalid_input") from None


def validate(raw):
    try:
        obj = loads(raw)
        if type(obj) is not dict or set(obj) != FIELDS:
            raise ValueError
        if obj["case_type"] not in TYPES or obj["priority"] not in PRIORITIES:
            raise ValueError
        if not is_number(obj["confidence"]) or not 0 <= obj["confidence"] <= 1:
            raise ValueError
        for field in ("summary", "draft_reply", "confidence_rationale"):
            if not nonblank(obj[field]):
                raise ValueError
            obj[field].encode("utf-8")
        return obj
    except (ValueError, TypeError, RecursionError):
        raise Failure("malformed_output") from None
