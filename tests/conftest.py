"""Real Qt session; do not silently skip missing GUI dependencies or slot errors."""
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pytest
from PyQt6.QtWidgets import QApplication


def pytest_configure(config):
    # Set before test modules import life_start (which creates its log folder).
    config._life_data = tempfile.TemporaryDirectory(prefix="life-tests-")
    config._life_environment = pytest.MonkeyPatch()
    config._life_environment.setenv("LOCALAPPDATA", config._life_data.name)


def pytest_unconfigure(config):
    if hasattr(config, "_life_environment"):
        config._life_environment.undo()
        config._life_data.cleanup()


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    app.setQuitOnLastWindowClosed(False)
    yield app


@pytest.fixture(autouse=True)
def capture_slot_exceptions():
    previous = sys.excepthook
    errors = []
    sys.excepthook = lambda *args: errors.append(args)
    yield
    sys.excepthook = previous
    if errors:
        pytest.fail("Unhandled Qt/Python exception(s): " + repr([(t.__name__, str(e)) for t, e, _ in errors]))
