"""Compatibility entry point for source checkouts."""
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
    from akshar.cli import main

    sys.exit(main())
