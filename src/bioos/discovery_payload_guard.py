from __future__ import annotations

import re
from typing import Any, Dict

_DEVICE_LEAK_RE = re.compile(
    r"\b(510\(?k\)?|maude|cdrh|udi|device[_\s-]?class|implant|catheter|pacemaker|stent)\b",
    re.IGNORECASE,
)


def validate_pharma_payload(payload: Dict[str, Any]) -> None:
    flattened = repr(payload)
    if _DEVICE_LEAK_RE.search(flattened):
        raise ValueError("Medical-device metadata is excluded from v135 discovery payload")
