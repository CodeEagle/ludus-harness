"""Allow `python3 -m ludus <subcommand>` execution without installation."""
from __future__ import annotations

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
