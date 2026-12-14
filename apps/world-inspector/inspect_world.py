"""Launch the inspector with its own optional, isolated dependency directory."""

import sys
from pathlib import Path

local_lib = Path(__file__).parent / "lib"
if local_lib.is_dir():
    sys.path.insert(0, str(local_lib))

from world_inspector.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
