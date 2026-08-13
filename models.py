from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional


def to_iso(timestamp: Optional[float]) -> Optional[str]:
    if timestamp is None:
        return None

    return (
        datetime.fromtimestamp(timestamp, tz=timezone.utc)
        .isoformat()
        .replace("+00:00", "Z")
    )


@dataclass
class KeyRecord:
    key_id: str
    created_at: float
    expires_at: float

    is_blocked: bool = False
    blocked_at: Optional[float] = None
    unblock_at: Optional[float] = None

    def to_api_dict(self) -> dict:
        return {
            "isBlocked": self.is_blocked,
            "blockedAt": to_iso(self.blocked_at),
            "createdAt": to_iso(self.created_at),
        }