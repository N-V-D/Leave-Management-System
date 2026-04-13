from dataclasses import dataclass
from datetime import date

@dataclass
class User:
    id: int
    username: str
    full_name: str
    role: str

@dataclass
class Leave:
    id: int
    user_id: int
    name: str
    leave_type: str
    start_date: str
    end_date: str
    reason: str
    status: str
    admin_comment: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    duration: int | None = None
