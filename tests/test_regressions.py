import importlib
import logging
import runpy
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest
from PyQt6 import uic
from PyQt6.QtCore import QPointF, QEvent, Qt
from PyQt6.QtGui import QMouseEvent
from PyQt6.QtTest import QTest

import life_start
from life_model import Cell, Cells, LifeModel
from life_widget import LifeWidget
from show_life import ShowLife, START_ENABLED, START_DISABLED


@pytest.fixture
def view(qapp):
    widget = LifeWidget(LifeModel())
    widget.resize(200, 160)
    yield widget
    widget.close()


@pytest.fixture
def main(qapp):
    window = ShowLife()
    window.show()
    qapp.processEvents()
    yield window
    window.movement_timer.stop()
    window.close()


@pytest.mark.parametrize("points", [[], [(0, 0)]], ids=["empty", "extinction"])
def test_step_empty_or_extinct(main, points):
    main.life_model.replace(Cells({Cell(*p) for p in points}))
    main.move_to_next_step()
    assert main.life_model.get_living_cells() == []
    assert main.iteration_number_int == 1


def test_pixel_conversion_one_point_per_cell(view):
    cells = {Cell(-2, 3), Cell(4, -1), Cell(0, 0)}
    view.life_model.replace(Cells(cells))
    view.offset_x_px, view.offset_y_px = 7, -9
    view.cell_width_px, view.cell_height_px = 8, 11
    expected = {Cell(c.x * 8 + 7, c.y * 11 - 9) for c in cells}
    actual = view.get_living_cells_px()
    assert len(actual) == len(cells)
    assert set(actual) == expected


def test_none_events_and_empty_pixels(view):
    view.paintEvent(None)
    view.resizeEvent(None)
    view.population_input(enable=True)
    view.mousePressEvent(None)
    assert view.get_living_cells_px() == []


@pytest.mark.parametrize("x,y", [(0, 0), (-1, -1), (3, -4)])
def test_mouse_coordinates_after_scaling(view, x, y):
    view.resize(142, 142)
    view.life_model.replace(Cells({Cell(0, 0), Cell(9, 9)}))
    assert view.fit_population()
    assert (view.cell_width_px, view.cell_height_px) == (14, 14)
    view.life_model.clear()
    view.offset_x_px, view.offset_y_px = 40, 50
    view.population_input(enable=True)
    event = QMouseEvent(
        QEvent.Type.MouseButtonPress,
        QPointF(40 + x * 14 + 1, 50 + y * 14 + 1),
        QPointF(0, 0),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    view.mousePressEvent(event)
    assert set(view.life_model.get_living_cells()) == {Cell(x, y)}


def block(main):
    main.life_model.replace(Cells({Cell(0, 0), Cell(0, 1), Cell(1, 0), Cell(1, 1)}))
    main.life_widget.center_population()


def test_start_stop_step_and_live_interval(main):
    block(main)
    assert main.movement_timer.interval() == 3000
    main.step.click()
    assert main.iteration_number_int == 1
    main.start_stop.click()
    assert main.start_mode and main.movement_timer.isActive()
    assert main.start_stop.text() == START_DISABLED
    assert main.iteration_number_int == 2  # Current contract: immediate step on start.
    main.step_time.setValue(1)
    assert main.movement_timer.interval() == 1000
    assert main.movement_timer.isActive()
    main.start_stop.click()
    assert not main.start_mode and not main.movement_timer.isActive()
    assert main.start_stop.text() == START_ENABLED


def test_real_timer_delivers_and_stops(main):
    block(main)
    main.handle_start_stop_clicked()
    main.movement_timer.setInterval(10)
    for _ in range(100):
        if main.iteration_number_int > 1:
            break
        QTest.qWait(10)
    assert main.iteration_number_int > 1
    main.handle_start_stop_clicked()
    count = main.iteration_number_int
    QTest.qWait(50)
    assert main.iteration_number_int == count


def test_displayed_generation_matches_completed_step(main):
    block(main)
    main.step.click()
    assert main.iteration_number_int == 1
    assert main.iteration_number.text() == "1"


@pytest.mark.parametrize("fits", [False, True])
def test_main_delegates_fit_and_returns_result(main, monkeypatch, fits):
    fit = Mock(return_value=fits)
    monkeypatch.setattr(main.life_widget, "fit_population", fit)
    assert main.center_and_scaling_life_fields() is fits
    fit.assert_called_once_with()


def test_fit_includes_entire_cell_within_widget(main):
    view = main.life_widget
    main.life_model.add(Cell(0, 0))
    view.offset_x_px = view.width() - 1
    view.offset_y_px = 0
    assert main.center_and_scaling_life_fields()
    point = view.get_living_cells_px()[0]
    assert 0 <= point.x <= view.width() - view.cell_width_px


def test_large_population_fits_after_adjustment(main):
    view = main.life_widget
    main.life_model.replace(Cells({Cell(0, 0), Cell(100, 100)}))
    view.offset_x_px = view.offset_y_px = 0
    assert main.center_and_scaling_life_fields()
    for p in view.get_living_cells_px():
        assert 0 <= p.x <= view.width() - view.cell_width_px
        assert 0 <= p.y <= view.height() - view.cell_height_px


def test_quit_button(main, monkeypatch):
    quit_app = Mock()
    monkeypatch.setattr("show_life.QApplication.quit", quit_app)
    main.quit.click()
    quit_app.assert_called_once_with()


@pytest.mark.parametrize("error", [None, ValueError("bad")])
def test_error_message_both_paths(main, monkeypatch, error):
    critical = Mock()
    monkeypatch.setattr("show_life.QMessageBox.critical", critical)
    main.error_message(error, "Ошибка")
    assert critical.call_args.args == (
        main,
        "Ошибка",
        "Ошибка\n " + (str(error) if error else ""),
    )


def test_save_encoding_error(main, monkeypatch, tmp_path):
    monkeypatch.setattr(main, "save_dialog", lambda **kw: tmp_path / "x.lif")
    error = UnicodeEncodeError("ascii", "я", 0, 1, "test")
    monkeypatch.setattr(Path, "write_text", Mock(side_effect=error))
    notify = Mock()
    monkeypatch.setattr(main, "error_message", notify)
    main.handle_save_clicked()
    assert notify.call_args.args[0] is error


@pytest.mark.parametrize(
    "has_application", [False, True], ids=["no_qt_app", "qt_app_exists"]
)
def test_exception_hook_logs_prints_and_requests_qt_exit(
    monkeypatch, capsys, caplog, has_application
):
    qt_api = Mock()
    qt_api.instance.return_value = object() if has_application else None
    monkeypatch.setattr(life_start, "QApplication", qt_api)
    default_hook = Mock(wraps=sys.__excepthook__)
    monkeypatch.setattr(sys, "__excepthook__", default_hook)

    try:
        raise ValueError("regression sentinel")
    except ValueError:
        error_info = sys.exc_info()
        with caplog.at_level(logging.CRITICAL):
            assert life_start.exception_hook(*error_info) is None

    default_hook.assert_called_once_with(*error_info)
    records = [
        r for r in caplog.records if r.getMessage() == "Необработанное исключение"
    ]
    assert len(records) == 1
    assert records[0].levelno == logging.CRITICAL
    assert records[0].exc_info == error_info
    err = capsys.readouterr().err
    assert "Traceback" in err and "ValueError: regression sentinel" in err
    qt_api.instance.assert_called_once_with()
    if has_application:
        qt_api.exit.assert_called_once_with(1)
    else:
        qt_api.exit.assert_not_called()


def test_import_preserves_exception_hook():
    previous = sys.excepthook
    try:
        importlib.reload(life_start)
        assert sys.excepthook is previous
    finally:
        sys.excepthook = previous


def test_real_ui_controls(qapp):
    window = uic.loadUi(str(Path(__file__).resolve().parents[1] / "src" / "show_life.ui"))
    try:
        assert window.step_time.minimum() == 1
        assert window.step_time.maximum() == 60
        assert window.step_time.value() == 3
        assert window.life_container.layout() is not None
    finally:
        window.close()


def test_model_import_without_qt():
    code = """
import sys
class DenyQt:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == 'PyQt6' or fullname.startswith('PyQt6.'):
            raise ModuleNotFoundError('Qt deliberately unavailable')
sys.meta_path.insert(0, DenyQt())
from life_model import LifeModel
assert LifeModel().get_living_cells() == []
"""
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=Path(__file__).resolve().parents[1] / "src",
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stderr


def test_model_demo_entry():
    namespace = runpy.run_module("life_model", run_name="__main__")
    assert callable(namespace["main"])


def test_widget_demo_entry(qapp, monkeypatch):
    from PyQt6 import QtWidgets

    original_windows = set(qapp.topLevelWidgets())
    fake_app = Mock()
    fake_app.exec.return_value = 0
    factory = Mock(return_value=fake_app)
    monkeypatch.setattr(QtWidgets, "QApplication", factory)
    try:
        with pytest.raises(SystemExit) as exc:
            runpy.run_module("life_widget", run_name="__main__")
        assert exc.value.code == 0
        factory.assert_called_once_with(sys.argv)
        fake_app.exec.assert_called_once_with()
    finally:
        for window in set(qapp.topLevelWidgets()) - original_windows:
            window.close()
