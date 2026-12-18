from datetime import datetime, timezone


def utcnow():
    """Current UTC time as a naive datetime (the DB columns store naive UTC values)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
