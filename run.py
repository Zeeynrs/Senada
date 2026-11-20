#!/usr/bin/env python3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
if getattr(sys, "frozen", False):  # Windows installer build: start a newer app update, if any
    from senada import overlay
    overlay.activate()
from senada.main import main  # noqa: E402

main()
