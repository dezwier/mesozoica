"""Verify Firebase ID tokens via Firebase Admin SDK."""

from __future__ import annotations

import json
import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

_firebase_app = None


def _get_firebase_credentials():
    json_str = os.environ.get("FIREBASE_SERVICE_ACCOUNT_JSON", "").strip()
    if json_str:
        try:
            from firebase_admin import credentials

            return credentials.Certificate(json.loads(json_str))
        except Exception as exc:
            logger.warning("Invalid FIREBASE_SERVICE_ACCOUNT_JSON: %s", exc)
    return None


def _get_firebase_app():
    global _firebase_app
    if _firebase_app is None:
        try:
            import firebase_admin

            if not firebase_admin._apps:
                cred = _get_firebase_credentials()
                _firebase_app = (
                    firebase_admin.initialize_app(cred)
                    if cred
                    else firebase_admin.initialize_app()
                )
            else:
                _firebase_app = firebase_admin.get_app()
        except Exception as exc:
            logger.exception("Firebase Admin init failed: %s", exc)
            raise ValueError("Firebase is not configured") from exc
    return _firebase_app


def verify_firebase_id_token(id_token: str) -> dict[str, Any]:
    from firebase_admin import auth

    _get_firebase_app()
    try:
        decoded = auth.verify_id_token(id_token)
    except auth.ExpiredIdTokenError as exc:
        raise ValueError("Firebase token has expired") from exc
    except auth.InvalidIdTokenError as exc:
        logger.warning("Firebase InvalidIdTokenError: %s", exc)
        raise ValueError("Invalid Firebase token") from exc
    except Exception as exc:
        logger.warning("Firebase token verification failed: %s", exc)
        raise ValueError("Invalid Firebase token") from exc

    uid = decoded.get("uid")
    if not uid:
        raise ValueError("Firebase token missing uid")

    firebase_claims = decoded.get("firebase") or {}
    sign_in_provider = firebase_claims.get("sign_in_provider") or ""
    provider_map = {"google.com": "google", "apple.com": "apple", "password": "password"}
    return {
        "uid": uid,
        "email": (decoded.get("email") or "").strip().lower() or None,
        "name": decoded.get("name"),
        "picture": decoded.get("picture"),
        "email_verified": bool(decoded.get("email_verified")),
        "sign_in_provider": provider_map.get(sign_in_provider),
    }


def delete_firebase_user(uid: str) -> None:
    if not uid or not str(uid).strip():
        return
    uid = str(uid).strip()
    try:
        from firebase_admin import auth

        _get_firebase_app()
        auth.delete_user(uid)
    except Exception as exc:
        if type(exc).__name__ == "UserNotFoundError":
            return
        logger.warning("Firebase delete_user failed for uid=%s: %s", uid, exc)
