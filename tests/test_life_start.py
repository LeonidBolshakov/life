from unittest.mock import Mock

import pytest

pytest.importorskip("PyQt6")
import life_start


def test_main_starts_application_and_returns_exit_code(monkeypatch):
    # Prevent log writes and restore the process-wide hook after main.
    configure_logging = Mock()
    monkeypatch.setattr(life_start.logging, "basicConfig", configure_logging)
    monkeypatch.setattr(life_start.sys, "excepthook", life_start.sys.excepthook)
    app = Mock()
    app.exec.return_value = 7
    window = Mock()
    app_factory = Mock(return_value=app)
    window_factory = Mock(return_value=window)
    monkeypatch.setattr(life_start, "QApplication", app_factory)
    monkeypatch.setattr(life_start, "ShowLife", window_factory)
    with pytest.raises(SystemExit) as exc:
        life_start.main()
    assert exc.value.code == 7
    assert life_start.sys.excepthook is life_start.exception_hook
    configure_logging.assert_called_once_with(
        filename=life_start.LOG_FILE,
        encoding="utf-8",
        level=life_start.logging.ERROR,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )
    app_factory.assert_called_once_with(life_start.sys.argv)
    window_factory.assert_called_once_with()
    window.show.assert_called_once_with()
    app.exec.assert_called_once_with()
