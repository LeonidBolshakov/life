import sys
from dataclasses import dataclass

from PyQt6 import QtGui
from PyQt6.QtCore import Qt, QLine
from PyQt6.QtWidgets import QWidget, QApplication
from PyQt6.QtGui import QPainter, QPaintEvent, QColor, QResizeEvent

from life_model import LifeModel, Cell

CELL_WIDTH_PX = 20
CELL_HEIGHT_PX = 20
MARGIN_PX = 1


@dataclass(frozen=True)
class PopulationBounds:
    min_x: int
    max_x: int
    min_y: int
    max_y: int

    @property
    def columns(self) -> int:
        return self.max_x - self.min_x + 1

    @property
    def rows(self) -> int:
        return self.max_y - self.min_y + 1


class LifeWidget(QWidget):

    def __init__(self, life_model: LifeModel):

        super().__init__()

        self.offset_x_px = 0
        self.offset_y_px = 0

        self.cell_width_px = CELL_WIDTH_PX
        self.cell_height_px = CELL_HEIGHT_PX

        self.press_mouse_enabled = False

        self.life_model = life_model

    def paintEvent(self, a0: QPaintEvent | None) -> None:

        event = a0

        if event is None:
            return

        painter = QPainter()
        painter.begin(self)
        self._draw_grid(painter)
        self._draw_life_cells(painter)
        painter.end()

    def resizeEvent(self, a0: QResizeEvent | None) -> None:

        event = a0

        if event is None:
            return

        if event.oldSize().isValid():
            self.offset_x_px += event.size().width() // 2 - event.oldSize().width() // 2
            self.offset_y_px += (
                event.size().height() // 2 - event.oldSize().height() // 2
            )

        super().resizeEvent(event)
        self.fit_population()

    def mousePressEvent(self, a0: QtGui.QMouseEvent | None) -> None:

        event = a0
        if event is None or not self.press_mouse_enabled:
            return
        point = event.position().toPoint()

        x_cells = (point.x() - self.offset_x_px) // self.cell_width_px
        y_cells = (point.y() - self.offset_y_px) // self.cell_height_px

        cell = Cell(x_cells, y_cells)

        if self.life_model.is_life(cell):
            self.life_model.remove(cell)
        else:
            self.life_model.add(Cell(x_cells, y_cells))
        self.update()

    def move_to_next_step(self):

        self.life_model.move_to_next_step()
        self.update()

    def population_input(self, *, enable: bool) -> None:

        self.press_mouse_enabled = enable

    def get_living_cells_px(self) -> list[Cell]:
        cells_list = self.life_model.get_living_cells()
        return [
            Cell(
                cell.x * self.cell_width_px + self.offset_x_px,
                cell.y * self.cell_height_px + self.offset_y_px,
            )
            for cell in cells_list
        ]

    def fit_population(self, *, force_center: bool = False) -> bool:
        """Подгоняет отображение; возвращает True, если видны все клетки."""
        cells = self.life_model.get_living_cells()
        if not cells:
            self.update()
            return True

        available_width = self.width() - 2 * MARGIN_PX
        available_height = self.height() - 2 * MARGIN_PX

        if available_width <= 0 or available_height <= 0:
            self.update()
            return False

        bounds = self._get_population_bounds(cells)

        size = self._calculate_fitting_cell_size(
            bounds,
            available_width=available_width,
            available_height=available_height,
        )

        size_changed = self.cell_width_px != size or self.cell_height_px != size

        need_centering = (
            force_center
            or size_changed
            or self._is_population_outside(
                bounds,
                cell_size_px=size,
            )
        )

        if need_centering:
            offsets = self._calculate_centering_offsets(
                bounds,
                cell_width_px=size,
                cell_height_px=size,
            )
        else:
            offsets = self.offset_x_px, self.offset_y_px

        # Применяем вычисленные параметры отображения.
        self.cell_width_px = size
        self.cell_height_px = size
        self.offset_x_px, self.offset_y_px = offsets

        self.update()

        return (
            bounds.columns * size <= available_width
            and bounds.rows * size <= available_height
        )

    def center_population(self) -> None:
        """Центрирует популяцию без изменения размера клеток."""
        cells = self.life_model.get_living_cells()

        if cells:
            bounds = self._get_population_bounds(cells)
            offsets = self._calculate_centering_offsets(
                bounds,
                cell_width_px=self.cell_width_px,
                cell_height_px=self.cell_height_px,
            )
        else:
            offsets = 0, 0

        self.offset_x_px, self.offset_y_px = offsets
        self.update()

    @staticmethod
    def _get_population_bounds(cells: list[Cell]) -> PopulationBounds:
        """Вычисляет границы непустой популяции в клеточных координатах."""
        return PopulationBounds(
            min_x=min(cell.x for cell in cells),
            max_x=max(cell.x for cell in cells),
            min_y=min(cell.y for cell in cells),
            max_y=max(cell.y for cell in cells),
        )

    def _calculate_fitting_cell_size(
        self,
        bounds: PopulationBounds,
        *,
        available_width: int,
        available_height: int,
    ) -> int:
        """Вычисляет размер квадратной клетки без автоматического увеличения."""
        return max(
            1,
            min(
                self.cell_width_px,
                self.cell_height_px,
                available_width // bounds.columns,
                available_height // bounds.rows,
            ),
        )

    def _is_population_outside(
        self,
        bounds: PopulationBounds,
        *,
        cell_size_px: int,
    ) -> bool:
        """Проверяет границы при заданном размере и текущих смещениях."""
        left = bounds.min_x * cell_size_px + self.offset_x_px
        right = (bounds.max_x + 1) * cell_size_px + self.offset_x_px

        top = bounds.min_y * cell_size_px + self.offset_y_px
        bottom = (bounds.max_y + 1) * cell_size_px + self.offset_y_px

        return (
            left < MARGIN_PX
            or right > self.width() - MARGIN_PX
            or top < MARGIN_PX
            or bottom > self.height() - MARGIN_PX
        )

    def _calculate_centering_offsets(
        self,
        bounds: PopulationBounds,
        *,
        cell_width_px: int,
        cell_height_px: int,
    ) -> tuple[int, int]:
        """Вычисляет смещения для центрирования, не изменяя состояние."""
        population_width_px = bounds.columns * cell_width_px
        population_height_px = bounds.rows * cell_height_px

        offset_x_px = (
            self.width() - population_width_px
        ) // 2 - bounds.min_x * cell_width_px
        offset_y_px = (
            self.height() - population_height_px
        ) // 2 - bounds.min_y * cell_height_px

        return offset_x_px, offset_y_px

    def _draw_life_cells(self, painter: QPainter) -> None:

        cells = self.life_model.get_living_cells()

        painter.setBrush(QColor(Qt.GlobalColor.blue))
        for cell in cells:
            painter.drawRect(
                cell.x * self.cell_width_px + self.offset_x_px,
                cell.y * self.cell_height_px + self.offset_y_px,
                self.cell_width_px,
                self.cell_height_px,
            )

    def _draw_grid(self, painter: QPainter) -> None:

        width_px = self.width()
        height_px = self.height()

        start_x_px = self.offset_x_px % self.cell_width_px
        start_y_px = self.offset_y_px % self.cell_height_px

        lines: list[QLine] = []

        for x_px in range(start_x_px, width_px, self.cell_width_px):
            lines.append(QLine(x_px, 0, x_px, height_px))

        for y_px in range(start_y_px, height_px, self.cell_height_px):
            lines.append(QLine(0, y_px, width_px, y_px))

        painter.save()
        painter.setPen(QColor(Qt.GlobalColor.lightGray))
        if lines:
            painter.drawLines(lines[0], *lines[1:])
        painter.restore()


if __name__ == "__main__":  # pragma: no cover

    def init_ui(widget: LifeWidget) -> None:
        widget.setGeometry(1300, 500, 350, 300)
        widget.setWindowTitle("Жизнь")
        widget.center_population()

    def main() -> None:

        living_cells = [
            Cell(0, 0),
            Cell(1, 0),
            Cell(-4, 0),
            Cell(7, 0),
            Cell(0, 1),
            Cell(-4, 1),
        ]

        life_model = LifeModel()
        for cell in living_cells:
            life_model.add(cell)

        app = QApplication(sys.argv)
        ex = LifeWidget(life_model)
        ex.show()
        init_ui(ex)

        ex.population_input(enable=True)

        sys.exit(app.exec())

    main()
