# auth.py
# Bearer token + optional "strong auth" (PFX certificate + password)
# for higher security endpoints (e.g., POST/DELETE).

import os
import json
import base64
import secrets
import hashlib
from pathlib import Path
from functools import wraps
from typing import Optional

# FastAPI
from fastapi import Depends, HTTPException, Request, Header, File, Form, UploadFile
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

# Flask
from flask import request as flask_request, jsonify

# Cryptography for PFX
from cryptography.hazmat.primitives.serialization.pkcs12 import load_key_and_certificates
from cryptography.hazmat.primitives import hashes


# -------------------------
# Bearer token auth (multi token from env)
# -------------------------

bearer_scheme = HTTPBearer(auto_error=False)

def get_api_tokens() -> set[str]:
    tokens: set[str] = set()

    raw_list = os.getenv("API_TOKENS", "")
    if raw_list.strip():
        for t in raw_list.split(","):
            t = t.strip()
            if t:
                tokens.add(t)

    single = os.getenv("API_TOKEN", "").strip()
    if single:
        tokens.add(single)

    # Dev fallback (remove in production if you want strict env-only)
    if not tokens:
        tokens.add("dev-secret-token")

    return tokens


def require_bearer_fastapi(methods: Optional[set[str]] = None):
    async def _dep(
        request: Request,
        creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    ):
        if methods is not None and request.method.upper() not in methods:
            return

        if creds is None:
            raise HTTPException(status_code=401, detail="Missing Bearer token")

        if (creds.scheme or "").lower() != "bearer":
            raise HTTPException(status_code=401, detail="Authorization scheme must be Bearer")

        token = (creds.credentials or "").strip()
        if not token:
            raise HTTPException(status_code=401, detail="Missing Bearer token")

        if token not in get_api_tokens():
            raise HTTPException(status_code=403, detail="Invalid token")

    return _dep


def require_bearer_flask(methods: Optional[set[str]] = None):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if methods is not None and flask_request.method.upper() not in methods:
                return fn(*args, **kwargs)

            auth = flask_request.headers.get("Authorization", "")
            if not auth.startswith("Bearer "):
                return jsonify({"error": "Missing Bearer token"}), 401

            token = auth.split(" ", 1)[1].strip()
            if not token:
                return jsonify({"error": "Missing Bearer token"}), 401

            if token not in get_api_tokens():
                return jsonify({"error": "Invalid token"}), 403

            return fn(*args, **kwargs)
        return wrapper
    return decorator


# -------------------------
# Strong auth: PFX + password + allowlist
# -------------------------

CERT_STORE_DIR = Path(os.getenv("CERT_STORE_DIR", "./cert_store"))
ALLOWLIST_PATH = CERT_STORE_DIR / "allowed_certs.json"

# For demo: accept PFX either via multipart form OR via base64 header.
# Headers option (small demos only):
#   X-Client-Pfx: base64(pfx bytes)
#   X-Client-Pfx-Password: password
#
# Multipart option:
#   form field "pfx_password"
#   file field "pfx_file"


def _pbkdf2_hash(password: str, salt: bytes, iterations: int = 200_000) -> str:
    """
    PBKDF2-HMAC-SHA256 password hashing.
    Returns hex string.
    """
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return dk.hex()


def _load_allowlist() -> dict:
    """
    Loads allowlist JSON.
    Expected format:
    {
      "fingerprints": {
         "<sha256hex>": { "salt": "<hex>", "hash": "<hex>", "iterations": 200000, "label": "client1" }
      }
    }
    """
    if not ALLOWLIST_PATH.exists():
        return {"fingerprints": {}}

    with ALLOWLIST_PATH.open("r", encoding="utf-8") as f:
        data = json.load(f)

    if "fingerprints" not in data or not isinstance(data["fingerprints"], dict):
        return {"fingerprints": {}}

    return data


def _extract_pfx_from_request_fastapi(request: Request) -> tuple[bytes, str]:
    """
    Reads PFX bytes + password either from headers or multipart form.
    """
    # 1) Headers (base64)
    b64pfx = request.headers.get("X-Client-Pfx")
    pwd = request.headers.get("X-Client-Pfx-Password")
    if b64pfx and pwd:
        try:
            return base64.b64decode(b64pfx), pwd
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid base64 PFX in X-Client-Pfx")

    # 2) Multipart form
    # NOTE: This requires the client to send multipart/form-data.
    # If endpoint expects JSON body, you should use headers mode or redesign to accept multipart.
    # Here we support multipart for "important endpoints".
    # (FastAPI lets you mix form+files, but it changes the request body format.)
    return None, None  # handled in async dependency


def _verify_pfx_and_password(pfx_bytes: bytes, password: str) -> str:
    """
    Attempts to decrypt PFX with password, extracts certificate fingerprint.
    Returns fingerprint hex (SHA-256).
    """
    try:
        key, cert, _chain = load_key_and_certificates(pfx_bytes, password.encode("utf-8"))
    except Exception:
        # Wrong password or invalid PFX
        raise ValueError("Invalid PFX or password")

    if cert is None:
        raise ValueError("PFX does not contain a certificate")

    # fingerprint as lowercase hex
    fp = cert.fingerprint(hashes.SHA256()).hex()
    return fp


def _check_allowlist(fp_hex: str, password: str) -> None:
    """
    Check certificate fingerprint exists AND password hash matches stored hash.
    Server stores only salted hash (not plaintext).
    """
    allow = _load_allowlist()
    entry = allow["fingerprints"].get(fp_hex)
    if not entry:
        raise PermissionError("Certificate not allowed")

    salt = bytes.fromhex(entry["salt"])
    iterations = int(entry.get("iterations", 200_000))
    expected = entry["hash"]

    got = _pbkdf2_hash(password, salt=salt, iterations=iterations)
    if got != expected:
        raise PermissionError("Certificate password does not match server record")


def require_strong_auth_fastapi(methods: Optional[set[str]] = None):
    """
    FastAPI dependency that ALSO appears in Swagger UI:
    - Header mode: X-Client-Pfx (base64) + X-Client-Pfx-Password
    - Multipart mode: pfx_file + pfx_password
    """

    async def _dep(
        request: Request,
        _bearer_ok: None = Depends(require_bearer_fastapi()),

        # --- These become visible in Swagger UI ---
        x_client_pfx: str | None = Header(
            default=None,
            alias="X-Client-Pfx",
            description="Base64-encoded .pfx file bytes (use headers mode especially for DELETE).",
        ),
        x_client_pfx_password: str | None = Header(
            default=None,
            alias="X-Client-Pfx-Password",
            description="Password for the provided PFX (headers mode).",
        ),

        # Multipart form fields (Swagger will show file picker)
        pfx_file: UploadFile | None = File(
            default=None,
            description="Upload the .pfx file (multipart/form-data).",
        ),
        pfx_password: str | None = Form(
            default=None,
            description="Password for the uploaded PFX (multipart/form-data).",
        ),
    ):
        if methods is not None and request.method.upper() not in methods:
            return

        # Prefer headers mode if provided
        pfx_bytes: bytes | None = None
        password: str | None = None

        if x_client_pfx and x_client_pfx_password:
            try:
                pfx_bytes = base64.b64decode(x_client_pfx)
                password = x_client_pfx_password
            except Exception:
                raise HTTPException(status_code=400, detail="Invalid base64 in X-Client-Pfx")

        # Else try multipart mode
        elif pfx_file is not None and (pfx_password or "").strip():
            pfx_bytes = await pfx_file.read()
            password = pfx_password.strip()

        else:
            raise HTTPException(
                status_code=400,
                detail="Missing certificate. Provide headers (X-Client-Pfx + X-Client-Pfx-Password) or multipart (pfx_file + pfx_password).",
            )

        # Verify PFX
        try:
            fingerprint = _verify_pfx_and_password(pfx_bytes, password)
        except ValueError:
            raise HTTPException(status_code=403, detail="Invalid PFX certificate or password")

        # Check allowlist (use your existing allowlist function)
        try:
            _check_allowlist(fingerprint, password)  # you already have this
        except PermissionError as e:
            raise HTTPException(status_code=403, detail=str(e))

    return _dep


def require_strong_auth_flask(methods: Optional[set[str]] = None):
    """
    Flask decorator:
    Requires Bearer token + (PFX + password) for chosen methods.
    Supports headers OR multipart form (pfx_file + pfx_password).
    """

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if methods is not None and flask_request.method.upper() not in methods:
                return fn(*args, **kwargs)

            # First enforce Bearer token
            auth = flask_request.headers.get("Authorization", "")
            if not auth.startswith("Bearer "):
                return jsonify({"error": "Missing Bearer token"}), 401
            token = auth.split(" ", 1)[1].strip()
            if token not in get_api_tokens():
                return jsonify({"error": "Invalid token"}), 403

            # Try headers mode
            b64pfx = flask_request.headers.get("X-Client-Pfx")
            pwd = flask_request.headers.get("X-Client-Pfx-Password")
            pfx_bytes = None

            if b64pfx and pwd:
                try:
                    pfx_bytes = base64.b64decode(b64pfx)
                except Exception:
                    return jsonify({"error": "Invalid base64 PFX in X-Client-Pfx"}), 400
            else:
                # Multipart mode
                pwd = (flask_request.form.get("pfx_password") or "").strip()
                f = flask_request.files.get("pfx_file")
                if not f or not pwd:
                    return jsonify({"error": "Missing certificate (pfx_file + pfx_password) or headers"}), 401
                pfx_bytes = f.read()

            # Verify PFX + allowlist
            try:
                fp = _verify_pfx_and_password(pfx_bytes, pwd)
                _check_allowlist(fp, pwd)
            except ValueError:
                return jsonify({"error": "Invalid PFX certificate or password"}), 403
            except PermissionError as e:
                return jsonify({"error": str(e)}), 403

            return fn(*args, **kwargs)

        return wrapper

    return decorator
