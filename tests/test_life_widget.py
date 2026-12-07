from typing import Callable, cast
from unittest.mock import Mock

import pytest

pytest.importorskip("PyQt6")
from PyQt6.QtCore import QPoint, QSize, Qt, QLine
from PyQt6.QtGui import QColor, QResizeEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QWidget

from life_model import Cell, LifeModel
from life_widget import LifeWidget

# QtTest.pyi incorrectly declares mouseClick with self.
# cast corrects its static type without changing the runtime callable.
mouse_click = cast(
    Callable[[QWidget, Qt.MouseButton, Qt.KeyboardModifier, QPoint, int], None],
    cast(object, QTest.mouseClick),
)


@pytest.fixture
def widget(qapp):
    model = LifeModel()
    view = LifeWidget(model)
    view.resize(200, 160)
    view.show()
    qapp.processEvents()
    yield view
    view.close()


def test_center_population(widget, monkeypatch):
    widget.life_model.add(Cell(-2, 3))
    widget.life_model.add(Cell(0, 4))
    update = Mock()
    monkeypatch.setattr(widget, "update", update)
    widget.center_population()
    assert (widget.offset_x_px, widget.offset_y_px) == (110, 0)
    update.assert_called_once_with()


def test_center_empty(widget):
    widget.offset_x_px, widget.offset_y_px = 10, 30
    widget.center_population()
    assert (widget.offset_x_px, widget.offset_y_px) == (0, 0)


def test_mouse_edit_disabled(widget):
    mouse_click(
        widget,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        QPoint(5, 5),
        -1,
    )
    assert not widget.life_model.get_living_cells()


def test_mouse_toggle_with_negative_coordinates(widget, monkeypatch):
    widget.offset_x_px = widget.offset_y_px = 40
    widget.population_input(enable=True)
    update = Mock()
    monkeypatch.setattr(widget, "update", update)
    pos = QPoint(25, 45)
    mouse_click(
        widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pos, -1
    )
    assert set(widget.life_model.get_living_cells()) == {Cell(-1, 0)}
    mouse_click(
        widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pos, -1
    )
    assert not widget.life_model.get_living_cells()
    assert update.call_count == 2
    widget.population_input(enable=False)
    mouse_click(
        widget, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pos, -1
    )
    assert not widget.life_model.get_living_cells()
    assert update.call_count == 2


def test_resize_offsets(widget):
    widget.offset_x_px, widget.offset_y_px = 10, -5
    event = QResizeEvent(QSize(240, 180), QSize(200, 160))
    widget.resizeEvent(event)
    assert (widget.offset_x_px, widget.offset_y_px) == (30, 5)


def test_step_changes_model_and_requests_update(widget, monkeypatch):
    for x in (-1, 0, 1):
        widget.life_model.add(Cell(x, 0))
    update = Mock()
    monkeypatch.setattr(widget, "update", update)
    widget.move_to_next_step()
    assert set(widget.life_model.get_living_cells()) == {Cell(0, y) for y in (-1, 0, 1)}
    update.assert_called_once_with()


def test_paint_live_cell(widget, qapp):
    widget.life_model.add(Cell(1, 1))
    widget.show()
    qapp.processEvents()
    widget.offset_x_px = widget.offset_y_px = 0
    pixmap = widget.grab()
    image = pixmap.toImage()
    pixel = round(30 * pixmap.devicePixelRatio())
    assert image.pixelColor(pixel, pixel) == QColor(Qt.GlobalColor.blue)


@pytest.mark.parametrize("size", [0, 40], ids=["empty", "nonempty"])
def test_draw_grid_handles_empty_and_nonempty(widget, monkeypatch, size):
    monkeypatch.setattr(widget, "width", lambda: size)
    monkeypatch.setattr(widget, "height", lambda: size)
    widget.offset_x_px = widget.offset_y_px = 0
    widget.cell_width_px = widget.cell_height_px = 20

    painter = Mock()
    widget._draw_grid(painter)

    painter.save.assert_called_once_with()
    painter.restore.assert_called_once_with()

    if size == 0:
        painter.drawLines.assert_not_called()
    else:
        painter.drawLines.assert_called_once_with(
            QLine(0, 0, 0, 40),
            QLine(20, 0, 20, 40),
            QLine(0, 0, 40, 0),
            QLine(0, 20, 40, 20),
        )
