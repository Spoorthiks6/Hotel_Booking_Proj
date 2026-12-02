from datetime import date, datetime, time, timedelta, timezone

from fastapi import HTTPException


def utc_midnight(value: str | date | datetime, field_name: str = "date") -> datetime:
    try:
        if isinstance(value, datetime):
            parsed = value
        elif isinstance(value, date):
            parsed = datetime.combine(value, time.min, tzinfo=timezone.utc)
        else:
            raw = value.strip()
            if not raw:
                raise ValueError("empty date")
            parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=f"{field_name} must be a valid ISO date") from exc

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)


def stay_nights(check_in: datetime, check_out: datetime) -> list[datetime]:
    if check_out <= check_in:
        raise HTTPException(status_code=400, detail="checkOut must be after checkIn")
    days = (check_out.date() - check_in.date()).days
    return [check_in + timedelta(days=offset) for offset in range(days)]


def today_utc() -> datetime:
    now = datetime.now(timezone.utc)
    return now.replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)


def parse_range(
    from_value: str | None,
    to_value: str | None,
) -> tuple[datetime, datetime]:
    end = utc_midnight(to_value, "to") if to_value else today_utc()
    start = utc_midnight(from_value, "from") if from_value else end - timedelta(days=29)
    if start > end:
        raise HTTPException(status_code=400, detail="from must be on or before to")
    return start, end
