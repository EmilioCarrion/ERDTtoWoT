"""
WoT Thing Model validator.

Validates against the JSON Schema for Thing Models published by the W3C WoT working group
(schemas/tm-json-schema-validation.json, retrieved unmodified from
https://github.com/w3c/wot-thing-description/tree/REC1.1/validation,
the tag of the WoT Thing Description 1.1 Recommendation).
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

from jsonschema.validators import validator_for

_SCHEMA = json.loads(
    (Path(__file__).parent / "schemas" / "tm-json-schema-validation.json").read_text(encoding="utf-8")
)
_VALIDATOR = validator_for(_SCHEMA)(_SCHEMA)


def validate_wot_thing_model(thing_model: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """Return (is_valid, errors) for a Thing Model."""
    errors = [
        f"{'/'.join(map(str, e.absolute_path)) or '<root>'}: {e.message}"
        for e in _VALIDATOR.iter_errors(thing_model)
    ]
    return not errors, errors
