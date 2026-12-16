#!/usr/bin/env python3
"""Compatibility CLI for rendering DyEO day pages with the shared engine."""

import sys
from pathlib import Path

_SHARED_PYTHON = Path(__file__).resolve().parents[2] / "shared" / "python"
sys.path.insert(0, str(_SHARED_PYTHON))

from gyangem_education.dyeo_v2 import main, render_day


if __name__ == "__main__":
    main(script_path=Path(__file__))
