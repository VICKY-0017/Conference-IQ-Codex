"""Standard API envelope: {success, data, error: {code, message, details}}."""
from __future__ import annotations

from typing import Any, Optional


class ApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str, details: Any = None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details


def ok(data: Any = None) -> dict:
    return {"success": True, "data": data, "error": None}


def err(code: str, message: str, details: Any = None) -> dict:
    return {"success": False, "data": None, "error": {"code": code, "message": message, "details": details}}


def not_found(entity: str, id_: Any) -> ApiError:
    return ApiError(404, "NOT_FOUND", f"{entity} {id_} not found")


def conflict(message: str, details: Optional[Any] = None) -> ApiError:
    return ApiError(409, "CONFLICT", message, details)


def bad_request(message: str, details: Optional[Any] = None, code: str = "BAD_REQUEST") -> ApiError:
    return ApiError(400, code, message, details)
