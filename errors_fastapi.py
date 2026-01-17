# errors_fastapi.py
from fastapi import HTTPException, Request


def api_error(request: Request, status: int, code: str, message: str):
    """
    Raise a consistent JSON error for FastAPI.
    """
    request_id = getattr(request.state, "request_id", None)
    raise HTTPException(
        status_code=status,
        detail={
            "error": {
                "code": code,
                "message": message,
                "request_id": request_id,
            }
        },
    )
