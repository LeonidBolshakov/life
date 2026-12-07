"""Additional tests for the attached Life sources; sources remain unchanged."""
import runpy
import logging
import sys
from unittest.mock import Mock

import pytest

pytest.importorskip("PyQt6")
import PyQt6.QtWidgets as qt_widgets
import life_start
import life_widget
import show_life
from life_model import Cell, LifeModel


def test_script_entry_point(monkeypatch):
    # run_module configures logging and the global hook just like main().
    monkeypatch.setattr(logging, "basicConfig", Mock())
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    app = Mock()
    app.exec.return_value = 7
    window = Mock()
    app_factory = Mock(return_value=app)
    window_factory = Mock(return_value=window)
    # run_module imports these names afresh; patch their source modules.
    monkeypatch.setattr(qt_widgets, "QApplication", app_factory)
    monkeypatch.setattr(show_life, "ShowLife", window_factory)
    with pytest.raises(SystemExit) as exc:
        runpy.run_module("life_start", run_name="__main__")
    assert exc.value.code == 7
    app_factory.assert_called_once_with(life_start.sys.argv)
    window_factory.assert_called_once_with()
    window.show.assert_called_once_with()
    app.exec.assert_called_once_with()


def test_paint_none_does_not_create_painter(qapp, monkeypatch):
    view = life_widget.LifeWidget(LifeModel())
    painter = Mock()
    monkeypatch.setattr(life_widget, "QPainter", painter)
    try:
        view.paintEvent(None)
        painter.assert_not_called()
    finally:
        view.close()


def test_resize_none_preserves_offsets_and_population(qapp):
    model = LifeModel()
    model.add(Cell(-2, 3))
    view = life_widget.LifeWidget(model)
    view.offset_x_px, view.offset_y_px = 17, -9
    try:
        view.resizeEvent(None)
        assert (view.offset_x_px, view.offset_y_px) == (17, -9)
        assert set(model.get_living_cells()) == {Cell(-2, 3)}
    finally:
        view.close()


def test_missing_layout_is_currently_tolerated(qapp, monkeypatch):
    # Characterizes the existing fallback, not the validity of the real UI.
    load_ui = show_life.uic.loadUi

    def load_without_layout(path, main):
        load_ui(path, main)
        main.life_container = qt_widgets.QWidget(main)

    monkeypatch.setattr(show_life.uic, "loadUi", load_without_layout)
    main = show_life.ShowLife()
    try:
        assert main.life_container.layout() is None
        assert main.life_widget.parent() is None
        assert main.edit.text() == show_life.EDITING_ENABLED
        main.edit.click()
        assert main.edit_mode
        assert main.life_widget.press_mouse_enabled
        assert main.edit.text() == show_life.EDITING_DISABLED
    finally:
        main.life_widget.close()
        main.close()
