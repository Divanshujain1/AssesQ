"""Typed aliases for the local persistence records.

The application stores JSON-compatible dictionaries locally; SQL migrations
provide the durable production shape.
"""

from typing import Any

Record = dict[str, Any]
