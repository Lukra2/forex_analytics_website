"""Weekly XAUUSD schedule in the timezone configured for the dashboard."""
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

MARKET_TIMEZONE = ZoneInfo("America/Sao_Paulo")


def market_schedule(now=None):
    """Close Friday at 19:00 and reopen Sunday at 19:00, in São Paulo."""
    now = now if now is not None else datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("O horário informado deve incluir fuso horário")
    local_now = now.astimezone(MARKET_TIMEZONE)
    weekday = local_now.weekday()
    closed = weekday == 5 or (weekday == 4 and local_now.hour >= 19) or (weekday == 6 and local_now.hour < 19)
    target_day = 6 if closed else 4
    days_until = (target_day - weekday) % 7
    transition_date = local_now.date() + timedelta(days=days_until)
    transition = datetime.combine(transition_date, time(19), tzinfo=MARKET_TIMEZONE)
    return {"is_open": not closed, "timezone": MARKET_TIMEZONE.key,
            "next_transition": transition.isoformat(),
            "seconds_until_transition": max(0.0, (transition.astimezone(timezone.utc) - now.astimezone(timezone.utc)).total_seconds())}
