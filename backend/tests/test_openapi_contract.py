"""Guard the public HTTP contract during internal feature moves."""

import hashlib
import json

from app.main import app

OPENAPI_SHA256 = "ef3a3cb5cf95f4cc55126dedb7a2ef9ae385002ea7cbc4330675b18028c81158"


def test_openapi_contract_is_unchanged() -> None:
    encoded = json.dumps(
        app.openapi(), sort_keys=True, separators=(",", ":")
    ).encode()
    assert hashlib.sha256(encoded).hexdigest() == OPENAPI_SHA256
