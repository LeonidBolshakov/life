from typing import Iterable, Iterator
from dataclasses import dataclass, field


@dataclass(frozen=True)
class NearbyCellOffset:
    x: int
    y: int


CELLS_OFFSET: tuple[NearbyCellOffset, ...] = (
    NearbyCellOffset(x=-1, y=-1),
    NearbyCellOffset(x=-1, y=0),
    NearbyCellOffset(x=-1, y=+1),
    NearbyCellOffset(x=0, y=-1),
    NearbyCellOffset(x=0, y=+1),
    NearbyCellOffset(x=+1, y=-1),
    NearbyCellOffset(x=+1, y=0),
    NearbyCellOffset(x=+1, y=+1),
)


@dataclass(frozen=True)
class Cell:
    x: int
    y: int


@dataclass
class Cells:

    _cells: set[Cell] = field(default_factory=set)

    def __iter__(self) -> Iterator[Cell]:

        return iter(self._cells)

    def __len__(self) -> int:

        return len(self._cells)

    def __contains__(self, cell: Cell) -> bool:

        return cell in self._cells

    def add(self, cell: Cell) -> None:

        self._cells.add(cell)

    def discard(self, cell: Cell) -> None:
        """Удаляет клетку. Если её нет — ничего не делает (без ошибки)."""

        self._cells.discard(cell)

    def remove(self, cell: Cell) -> None:
        """Удаляет клетку. Если её нет — выбросит KeyError."""

        self._cells.remove(cell)

    def replace(self, cells: Iterable[Cell]) -> None:

        self._cells = set(cells)

    def clear(self) -> None:

        self._cells.clear()

    def copy(self) -> "Cells":
        return Cells(self._cells.copy())


class LifeModel:

    def __init__(self) -> None:

        self._life_cells = Cells()

    def add(self, cell: Cell) -> None:

        self._life_cells.add(cell)

    def remove(self, cell: Cell) -> None:

        self._life_cells.remove(cell)

    def clear(self) -> None:

        self._life_cells.clear()

    def move_to_next_step(self):

        dead_cells = Cells()
        next_step = Cells()

        for cell in self._life_cells:
            life_cell_count = self._count_life_collect_dead_neighbors(
                cell,
                dead_cells,
            )
            if 2 <= life_cell_count <= 3:
                next_step.add(cell)

        for cell in dead_cells:
            dead_cell_count = self._count_life_collect_dead_neighbors(
                cell,
                None,
            )
            if dead_cell_count == 3:
                next_step.add(cell)

        self._life_cells.replace(next_step)

    def get_living_cells(self) -> list[Cell]:

        return list(self._life_cells)

    def is_life(self, cell: Cell) -> bool:

        return cell in self._life_cells

    def replace(self, cells: Cells) -> None:
        self._life_cells.replace(cells)

    def _count_life_collect_dead_neighbors(
        self, cell: Cell, dead_cells: Cells | None
    ) -> int:

        life_cell_count = 0
        for cell_offset in CELLS_OFFSET:
            cell_near = Cell(
                x=cell.x + cell_offset.x,
                y=cell.y + cell_offset.y,
            )
            if self.is_life(cell_near):
                life_cell_count += 1
            else:
                if dead_cells is not None:
                    dead_cells.add(cell_near)

        return life_cell_count


if __name__ == "__main__":  # pragma: no cover

    def main() -> None:
        living_cells = [
            Cell(0, 0),
            Cell(1, 0),
            Cell(-4, 0),
            Cell(7, 0),
            Cell(0, 1),
            Cell(4, 1),
        ]

        life_model = LifeModel()
        for cell in living_cells:
            life_model.add(cell)

        life_model.move_to_next_step()

    main()
