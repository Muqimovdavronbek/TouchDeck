"""CLI entrypoint for `python3 -m touchdeck`."""

from __future__ import annotations

import sys
from touchdeck.app import main

if __name__ == "__main__":
    sys.exit(main())
