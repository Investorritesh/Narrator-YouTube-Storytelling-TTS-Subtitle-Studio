"""Top-level deployment entry point for KathaVox Studio (By DevRitesh).

Used by Hugging Face Spaces, Render, Railway, Docker, and standard PaaS platforms.
"""

import sys
from pathlib import Path

# Ensure package directory is on sys.path
_current_dir = Path(__file__).resolve().parent
if str(_current_dir) not in sys.path:
    sys.path.insert(0, str(_current_dir))

from narrator.app_gradio import build_app, launch

app = build_app()

if __name__ == "__main__":
    launch(app_instance=app)
