# errors_flask.py
from flask import jsonify, g


def api_error(status: int, code: str, message: str):
    """
    Return a consistent JSON error for Flask.
    """
    return jsonify({
        "error": {
            "code": code,
            "message": message,
            "request_id": getattr(g, "request_id", None),
        }
    }), status
