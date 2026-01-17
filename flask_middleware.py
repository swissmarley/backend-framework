# flask_middleware.py
# Flask equivalent of middleware:
# - request_id generation
# - add headers on every response
# - consistent JSON error responses

import uuid
from flask import g, request, jsonify
from werkzeug.exceptions import HTTPException


def register_middleware(app):
    @app.before_request
    def add_request_id():
        g.request_id = request.headers.get("X-Request-Id") or str(uuid.uuid4())

    @app.after_request
    def add_common_headers(response):
        response.headers["X-Request-Id"] = getattr(g, "request_id", "")
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    # --- Standardize Flask HTTP errors (404, 400, etc.) ---
    @app.errorhandler(HTTPException)
    def handle_http_exception(e: HTTPException):
        return jsonify({
            "error": {
                "code": e.name.upper().replace(" ", "_"),
                "message": e.description,
                "request_id": getattr(g, "request_id", None),
            }
        }), e.code

    # --- Standardize unexpected errors ---
    @app.errorhandler(Exception)
    def handle_unexpected_error(e: Exception):
        return jsonify({
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "Unexpected server error",
                "request_id": getattr(g, "request_id", None),
            }
        }), 500
