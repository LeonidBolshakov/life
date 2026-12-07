from pathlib import Path
from unittest.mock import Mock

import pytest

pytest.importorskip("PyQt6")
from PyQt6.QtWidgets import QFileDialog, QMessageBox

from life_model import Cell, Cells
from show_life import ShowLife, EDITING_ENABLED, EDITING_DISABLED


@pytest.fixture
def window(qapp, monkeypatch):
    main = ShowLife()
    # Не открываем модальные окна при ошибках.
    monkeypatch.setattr(main, "error_message", Mock())
    yield main
    main.close()


def current(window):
    return set(window.life_model.get_living_cells())


def choose_file(monkeypatch, method, path):
    monkeypatch.setattr(QFileDialog, method, lambda **kwargs: (str(path), ""))


def test_ui_loads_from_another_working_directory(qapp, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    main = ShowLife()
    try:
        assert main.life_container.layout().indexOf(main.life_widget) >= 0
        assert main.life_widget.life_model is main.life_model
        assert not main.edit_mode
        assert main.edit.text() == EDITING_ENABLED
    finally:
        main.close()


def test_edit_button(window):
    window.edit.click()
    assert window.edit_mode
    assert window.life_widget.press_mouse_enabled
    assert window.edit.text() == EDITING_DISABLED
    window.edit.click()
    assert not window.edit_mode
    assert not window.life_widget.press_mouse_enabled
    assert window.edit.text() == EDITING_ENABLED


def test_clear_button(window, monkeypatch):
    window.life_model.add(Cell(1, 2))
    original = window.life_model._life_cells
    update = Mock()
    monkeypatch.setattr(window.life_widget, "update", update)
    window.clear.click()
    assert not current(window)
    assert window.life_model._life_cells is original
    update.assert_called_once_with()


@pytest.mark.parametrize("record, expected, exception_type, has_error", [
    ("1,-2", {Cell(1, -2)}, None, False),
    ("", set(), None, False),
    ("1", set(), None, True),
    ("1,2,3", set(), None, True),
    ("a,2", set(), ValueError, True),
    ("1,", set(), ValueError, True),
])
def test_add_cells_contract(record, expected, exception_type, has_error):
    cells = Cells()
    exc, error = ShowLife.add_cells(record, cells)
    assert isinstance(error, str)
    assert bool(error) == has_error
    if exception_type is None:
        assert exc is None
    else:
        assert isinstance(exc, exception_type)
    assert set(cells) == expected


@pytest.mark.parametrize("content, expected", [
    ("1,2;-3,4", {Cell(1, 2), Cell(-3, 4)}),
    ("1,2;1,2;", {Cell(1, 2)}),
    ("", set()),
], ids=["normal", "duplicates_and_trailing_separator", "empty"])
def test_load_population_file(window, monkeypatch, tmp_path, content, expected):
    path = tmp_path / "популяция.lif"
    path.write_text(content, encoding="utf-8")
    window.life_model.add(Cell(99, 99))
    original = window.life_model._life_cells
    fit = Mock(wraps=window.life_widget.fit_population)
    update = Mock()
    monkeypatch.setattr(window.life_widget, "fit_population", fit)
    monkeypatch.setattr(window.life_widget, "update", update)
    choose_file(monkeypatch, "getOpenFileName", path)
    window.load.click()
    assert current(window) == expected
    assert window.life_model._life_cells is original
    fit.assert_called_once_with(force_center=True)
    update.assert_called_once_with()
    window.error_message.assert_not_called()


@pytest.mark.parametrize("content, exception_type", [
    (b"1,2;bad;3,4", None),
    (b"1,2;x,4;3,4", ValueError),
    (b"1,2;\xff", UnicodeDecodeError),
    (None, OSError),
], ids=["bad_record", "bad_integer", "invalid_utf8", "missing_file"])
def test_load_error_is_atomic(window, monkeypatch, tmp_path, content, exception_type):
    path = tmp_path / "bad.lif"
    if content is not None:
        path.write_bytes(content)
    window.life_model.add(Cell(99, 99))
    original = window.life_model._life_cells
    fit = Mock()
    monkeypatch.setattr(window.life_widget, "fit_population", fit)
    choose_file(monkeypatch, "getOpenFileName", path)
    window.load.click()
    assert current(window) == {Cell(99, 99)}
    assert window.life_model._life_cells is original
    fit.assert_not_called()
    window.error_message.assert_called_once()
    exc, message = window.error_message.call_args.args
    assert message
    if exception_type is None:
        assert exc is None
    else:
        assert isinstance(exc, exception_type)


@pytest.mark.parametrize("button, dialog", [("load", "getOpenFileName"), ("save", "getSaveFileName")])
def test_cancel_file_dialog(window, monkeypatch, button, dialog):
    window.life_model.add(Cell(7, 8))
    choose_file(monkeypatch, dialog, "")
    load = Mock()
    io = Mock()
    monkeypatch.setattr(window, "load_population", load)
    monkeypatch.setattr(Path, "read_text" if button == "load" else "write_text", io)
    getattr(window, button).click()
    assert current(window) == {Cell(7, 8)}
    load.assert_not_called()
    io.assert_not_called()
    window.error_message.assert_not_called()


@pytest.mark.parametrize("cells", [{Cell(-2, 3), Cell(7, -9)}, set()], ids=["nonempty", "empty"])
def test_save_and_reload(window, monkeypatch, tmp_path, cells):
    path = tmp_path / "популяция.lif"
    window.life_model.replace(Cells(cells))
    choose_file(monkeypatch, "getSaveFileName", path)
    window.save.click()
    content = path.read_text(encoding="utf-8")
    expected_records = {f"{cell.x},{cell.y}" for cell in cells}
    if cells:
        assert set(content.split(";")) == expected_records
    else:
        assert content == ""
    window.life_model.clear()
    window.life_model.add(Cell(999, 999))
    choose_file(monkeypatch, "getOpenFileName", path)
    window.load.click()
    assert current(window) == cells
    window.error_message.assert_not_called()


def test_save_error(window, monkeypatch, tmp_path):
    path = tmp_path / "nonexistent" / "file.lif"
    window.life_model.add(Cell(1, 2))
    choose_file(monkeypatch, "getSaveFileName", path)
    window.save.click()
    assert current(window) == {Cell(1, 2)}
    window.error_message.assert_called_once()
    exc, message = window.error_message.call_args.args
    assert isinstance(exc, OSError)
    assert message


def test_error_message_without_dialog(qapp, monkeypatch):
    main = ShowLife()
    critical = Mock()
    monkeypatch.setattr(QMessageBox, "critical", critical)
    try:
        main.error_message(ValueError("bad value"), "Ошибка чтения")
        critical.assert_called_once()
        parent, title, message = critical.call_args.args
        assert parent is main
        assert title == "Ошибка"
        assert "Ошибка чтения" in message and "bad value" in message
    finally:
        main.close()
