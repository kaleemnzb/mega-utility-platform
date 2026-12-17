"""Compatibility entry points for the original DyEO script and imports."""

import json
from pathlib import Path

from .day_v2 import main as day_main, render_day as render_configured_day, validate_day_publication

_CONFIG = Path(__file__).resolve().parents[3] / "dyeo/config.json"


def render_day(data, root_url):
    return render_configured_day(data, json.loads(_CONFIG.read_text(encoding="utf-8")), root_url)


def main(script_path=None):
    day_main(default_config=_CONFIG)
