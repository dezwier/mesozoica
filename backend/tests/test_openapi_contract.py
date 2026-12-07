"""Guard the public HTTP contract during internal feature moves."""

import hashlib
import json

from app.main import app

OPENAPI_SHA256 = "248889a1a9eedb78f306eccb737ca3797ed87a0b05694926dd45d94e0291a18e"


def test_openapi_contract_is_unchanged() -> None:
    encoded = json.dumps(
        app.openapi(), sort_keys=True, separators=(",", ":")
    ).encode()
    assert hashlib.sha256(encoded).hexdigest() == OPENAPI_SHA256
