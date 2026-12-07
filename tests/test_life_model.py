from dataclasses import FrozenInstanceError
from itertools import product

import pytest

from life_model import Cell, Cells, LifeModel


def population(*coordinates):
    return {Cell(x, y) for x, y in coordinates}


def test_cell_value_and_hash():
    assert Cell(1, -2) == Cell(1, -2)
    assert Cell(1, -2) != Cell(-2, 1)
    assert len({Cell(1, -2), Cell(1, -2)}) == 1
    with pytest.raises(FrozenInstanceError):
        setattr(Cell(1, 2), "x", 3)


def test_cells_operations():
    cells = Cells()
    cell = Cell(1, 2)
    assert len(cells) == 0
    cells.add(cell)
    cells.add(Cell(1, 2))
    assert len(cells) == 1
    assert cell in cells
    assert set(cells) == {cell}
    cells.discard(Cell(99, 99))
    cells.remove(cell)
    assert cell not in cells
    with pytest.raises(KeyError):
        cells.remove(cell)
    cells.add(cell)
    cells.discard(cell)
    assert len(cells) == 0
    cells.add(cell)
    cells.clear()
    assert len(cells) == 0


def test_cells_independent_defaults():
    a, b = Cells(), Cells()
    a.add(Cell(1, 1))
    assert not b


def test_cells_copy_independent():
    cells = Cells(population((1, 2), (3, 4)))
    copy = cells.copy()
    assert isinstance(copy, Cells)
    assert copy is not cells
    assert set(copy) == set(cells)
    copy.clear()
    assert len(cells) == 2


def test_cells_replace_iterable_and_no_alias():
    cells = Cells(population((0, 0)))
    alias = cells
    source = population((1, 2), (-3, 4))
    cells.replace(source)
    source.clear()
    assert cells is alias
    assert set(alias) == population((1, 2), (-3, 4))
    cells.replace(Cell(i, i) for i in range(3))
    assert set(cells) == population((0, 0), (1, 1), (2, 2))
    cells.replace(cells)
    assert len(cells) == 3


def test_model_operations_and_snapshot():
    model = LifeModel()
    cell = Cell(-1, 2)
    model.add(cell)
    model.add(cell)
    assert model.is_life(cell)
    snapshot = model.get_living_cells()
    assert isinstance(snapshot, list)
    snapshot.clear()
    assert model.is_life(cell)
    model.remove(cell)
    assert not model.is_life(cell)
    with pytest.raises(KeyError):
        model.remove(cell)
    model.add(cell)
    model.clear()
    assert model.get_living_cells() == []


def test_models_independent():
    a, b = LifeModel(), LifeModel()
    a.add(Cell(0, 0))
    assert not b.get_living_cells()


def test_model_replace_preserves_container_and_copies_source():
    model = LifeModel()
    original = model._life_cells
    model.add(Cell(0, 0))
    source = Cells(population((5, 6), (-2, 3)))
    model.replace(source)
    source.clear()
    assert model._life_cells is original
    assert set(original) == population((5, 6), (-2, 3))
    model.clear()
    assert model._life_cells is original
    assert not original


@pytest.mark.parametrize(
    "before, after",
    [
        ([], []),
        ([(0, 0)], []),
        ([(0, 0), (1, 0)], []),
        ([(0, 0), (1, 0), (0, 1)], [(0, 0), (1, 0), (0, 1), (1, 1)]),
        ([(0, 0), (1, 0), (0, 1), (1, 1)], [(0, 0), (1, 0), (0, 1), (1, 1)]),
        ([(-1, 0), (0, 0), (1, 0)], [(0, -1), (0, 0), (0, 1)]),
        (
            [(0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)],
            [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)],
        ),
    ],
    ids=["empty", "single", "pair", "birth", "block", "blinker", "overpopulation"],
)
def test_next_generation(before, after):
    model = LifeModel()
    model.replace(Cells(population(*before)))
    original = model._life_cells
    model.move_to_next_step()
    assert model._life_cells is original
    assert isinstance(model._life_cells, Cells)
    assert set(model.get_living_cells()) == population(*after)


def test_blinker_two_steps():
    model = LifeModel()
    initial = population((-1, 0), (0, 0), (1, 0))
    model.replace(Cells(initial))
    for _ in range(2):
        model.move_to_next_step()
    assert set(model.get_living_cells()) == initial


def test_glider_four_steps():
    model = LifeModel()
    initial = population((1, 0), (2, 1), (0, 2), (1, 2), (2, 2))
    model.replace(Cells(initial))
    for _ in range(4):
        model.move_to_next_step()
    assert set(model.get_living_cells()) == {Cell(c.x + 1, c.y + 1) for c in initial}


def test_all_3_by_3_populations():
    # Независимый эталон B3/S23. 512 начальных конфигураций,
    # проверяем всё поле 5×5, включая рождения за пределами исходного 3×3.
    positions = [Cell(x, y) for x, y in product(range(-1, 2), repeat=2)]
    candidates = [Cell(x, y) for x, y in product(range(-2, 3), repeat=2)]
    model = LifeModel()
    original = model._life_cells
    for mask in range(1 << len(positions)):
        initial = {cell for i, cell in enumerate(positions) if mask & (1 << i)}
        expected = set()
        for candidate in candidates:
            count = sum(
                cell != candidate
                and abs(cell.x - candidate.x) <= 1
                and abs(cell.y - candidate.y) <= 1
                for cell in initial
            )
            if count == 3 or (count == 2 and candidate in initial):
                expected.add(candidate)
        model.replace(Cells(initial))
        model.move_to_next_step()
        assert model._life_cells is original
        assert set(model.get_living_cells()) == expected, f"mask={mask}"
