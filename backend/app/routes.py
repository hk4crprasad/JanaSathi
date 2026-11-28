"""Verified official submission routes (app/data/routes.json). Every entry has a source_url."""
import json
from functools import cache
from pathlib import Path


@cache
def _all() -> list[dict]:
    path = Path(__file__).parent / "data" / "routes.json"
    return json.loads(path.read_text(encoding="utf-8"))["routes"]


def routes_for(category: str | None) -> list[dict]:
    """Routes that accept every category ("all") or this one."""
    return [r for r in _all() if "all" in r["categories"] or category in r["categories"]]
