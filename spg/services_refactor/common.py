from dataclasses import dataclass
import json
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class ServiceResult:
    ok: bool
    message: str = ""
    data: Any = None

    def __bool__(self):
        return self.ok

    @classmethod
    def success(cls, message="", *, data=None):
        return cls(True, message, data)

    @classmethod
    def failure(cls, message, *, data=None):
        return cls(False, message, data)


def format_date(date_obj):
    if isinstance(date_obj, str):
        return date_obj
    return date_obj.strftime("%Y-%m-%d")


def safe_json_loads(data, default=None):
    if data is None or data == "":
        return {} if default is None else default
    if isinstance(data, (dict, list)):
        return data
    try:
        return json.loads(data)
    except (TypeError, ValueError):
        return {} if default is None else default


def hydrate_user_record(record):
    if not record:
        return None

    user = dict(record)
    for field_name in ("physical_data", "parq_data"):
        if user.get(field_name):
            user[field_name] = safe_json_loads(user[field_name], default={})
    return user


def get_current_timestamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
