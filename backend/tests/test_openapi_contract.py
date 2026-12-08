"""Guard the public HTTP contract during internal feature moves."""

import hashlib
import json

from app.main import app

OPENAPI_SHA256 = "07465f88fa645e9d95cfc10111b7a41ebecb6e5ec0efb54f394ab347b7e1f3ba"


def test_openapi_contract_is_unchanged() -> None:
    encoded = json.dumps(
        app.openapi(), sort_keys=True, separators=(",", ":")
    ).encode()
    assert hashlib.sha256(encoded).hexdigest() == OPENAPI_SHA256
