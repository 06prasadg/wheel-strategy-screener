import sys
from pathlib import Path

# Required, not redundant: the plan's documented test-running command is
# `./venv/bin/pytest tests/test_x.py`, and under pytest's default import mode
# with no config file, only the tests/ directory goes on sys.path, not the
# project root — so imports like `from black_scholes import ...` would fail
# without this. Add the project root to sys.path so that imports work correctly.
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))
