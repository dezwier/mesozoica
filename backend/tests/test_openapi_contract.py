"""Guard the public HTTP contract during internal feature moves."""

import hashlib
import json

from app.main import app

OPENAPI_SHA256 = "978f34ffea60424a633aeeb4458cea20b1db91e6f4180cd8659ef9383811d783"


def test_openapi_contract_is_unchanged() -> None:
    encoded = json.dumps(
        app.openapi(), sort_keys=True, separators=(",", ":")
    ).encode()
    assert hashlib.sha256(encoded).hexdigest() == OPENAPI_SHA256
