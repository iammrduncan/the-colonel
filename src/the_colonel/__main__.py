"""Module entrypoint for ``python3 -m the_colonel``."""

from __future__ import annotations

from the_colonel.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
