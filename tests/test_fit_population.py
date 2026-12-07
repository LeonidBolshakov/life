"""Behavioural checks for whole-cell bounds and the new automatic fit API."""
from unittest.mock import Mock

import pytest

from life_model import Cell, Cells, LifeModel
from life_widget import LifeWidget


@pytest.fixture
def fit_view(qapp):
    view = LifeWidget(LifeModel())
    view.resize(200, 160)
    yield view
    view.close()


def populate(view, *coordinates):
    cells = {Cell(*point) for point in coordinates}
    view.life_model.replace(Cells(cells))
    return cells


def assert_whole_cells_visible(view):
    points = view.get_living_cells_px()
    assert points
    for point in points:
        assert 1 <= point.x
        assert point.x + view.cell_width_px <= view.width() - 1
        assert 1 <= point.y
        assert point.y + view.cell_height_px <= view.height() - 1


def view_state(view):
    return (view.cell_width_px, view.cell_height_px,
            view.offset_x_px, view.offset_y_px)


def test_empty_fit_preserves_view_and_requests_repaint(fit_view, monkeypatch):
    fit_view.offset_x_px, fit_view.offset_y_px = 17, -29
    before = view_state(fit_view)
    update = Mock()
    monkeypatch.setattr(fit_view, "update", update)
    assert fit_view.fit_population() is True
    assert view_state(fit_view) == before
    update.assert_called_once_with()


@pytest.mark.parametrize("width,height", [(0, 160), (1, 160), (2, 160),
                                         (200, 0), (200, 1), (200, 2)])
def test_too_small_view_reports_no_room(fit_view, monkeypatch, width, height):
    original = populate(fit_view, (-2, 3))
    fit_view.resize(width, height)
    before = view_state(fit_view)
    update = Mock()
    monkeypatch.setattr(fit_view, "update", update)
    assert fit_view.fit_population() is False
    assert view_state(fit_view) == before
    assert set(fit_view.life_model.get_living_cells()) == original
    update.assert_called_once_with()


@pytest.mark.parametrize("offset", [(0, 40), (199, 40), (40, 0), (40, 159)],
                         ids=["left", "right_whole_cell", "top", "bottom_whole_cell"])
def test_each_boundary_recenters_whole_cell(fit_view, offset):
    populate(fit_view, (0, 0))
    fit_view.offset_x_px, fit_view.offset_y_px = offset
    assert fit_view.fit_population() is True
    assert view_state(fit_view) == (20, 20, 90, 70)
    assert_whole_cells_visible(fit_view)


def test_exact_fit_includes_last_cell_and_margin(fit_view):
    fit_view.resize(202, 162)
    populate(fit_view, (0, 0), (9, 7))
    assert fit_view.fit_population() is True
    assert view_state(fit_view) == (20, 20, 1, 1)
    assert_whole_cells_visible(fit_view)


def test_large_population_fits_in_one_call(fit_view):
    original = populate(fit_view, (0, 0), (100, 100))
    assert fit_view.fit_population() is True
    assert (fit_view.cell_width_px, fit_view.cell_height_px) == (1, 1)
    assert_whole_cells_visible(fit_view)
    assert set(fit_view.life_model.get_living_cells()) == original


@pytest.mark.parametrize("last", [(300, 0), (0, 300)], ids=["too_wide", "too_high"])
def test_impossible_fit_centers_at_one_pixel_without_losing_cells(fit_view, last):
    original = populate(fit_view, (0, 0), last)
    assert fit_view.fit_population() is False
    assert (fit_view.cell_width_px, fit_view.cell_height_px) == (1, 1)
    assert set(fit_view.life_model.get_living_cells()) == original
    if last[0]:
        assert fit_view.offset_x_px == -51
    else:
        assert fit_view.offset_y_px == -71
    before = view_state(fit_view)
    assert fit_view.fit_population() is False
    assert view_state(fit_view) == before


def test_visible_population_keeps_its_position_unless_forced(fit_view):
    populate(fit_view, (0, 0))
    fit_view.offset_x_px, fit_view.offset_y_px = 10, 30
    before = view_state(fit_view)
    assert fit_view.fit_population() is True
    assert view_state(fit_view) == before
    assert fit_view.fit_population(force_center=True) is True
    assert view_state(fit_view) == (20, 20, 90, 70)


def test_negative_coordinates_and_idempotence(fit_view):
    populate(fit_view, (-20, -10), (-11, -3))
    assert fit_view.fit_population() is True
    assert (fit_view.cell_width_px, fit_view.cell_height_px) == (19, 19)
    assert_whole_cells_visible(fit_view)
    before = view_state(fit_view)
    assert fit_view.fit_population() is True
    assert view_state(fit_view) == before


def test_fit_does_not_enlarge_after_population_shrinks(fit_view):
    populate(fit_view, (0, 0), (100, 100))
    assert fit_view.fit_population() is True
    populate(fit_view, (0, 0))
    assert fit_view.fit_population(force_center=True) is True
    assert (fit_view.cell_width_px, fit_view.cell_height_px) == (1, 1)
    assert_whole_cells_visible(fit_view)


def test_real_resize_refits_and_larger_window_does_not_zoom_in(fit_view, qapp):
    populate(fit_view, (-5, -4), (4, 3))
    fit_view.show()
    qapp.processEvents()
    fit_view.resize(102, 82)
    qapp.processEvents()
    assert (fit_view.cell_width_px, fit_view.cell_height_px) == (10, 10)
    assert_whole_cells_visible(fit_view)
    fit_view.resize(400, 300)
    qapp.processEvents()
    assert (fit_view.cell_width_px, fit_view.cell_height_px) == (10, 10)
    assert_whole_cells_visible(fit_view)
