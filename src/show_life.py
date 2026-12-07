import os
from pathlib import Path
from typing import Sequence

from PyQt6 import uic
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import (
    QMainWindow,
    QPushButton,
    QSpinBox,
    QFileDialog,
    QWidget,
    QMessageBox,
    QApplication,
    QLabel,
)

from life_model import LifeModel, Cell, Cells
from life_widget import LifeWidget

EDITING_ENABLED = "Редактировать"
EDITING_DISABLED = "Закончить редактирование"
RECORD_SEPARATOR = ";"
START_ENABLED = "Старт"
START_DISABLED = "Стоп"
X_Y_SEPARATOR = ","


class ShowLife(QMainWindow):

    clear: QPushButton
    edit: QPushButton
    iteration_number: QLabel
    load: QPushButton
    quit: QPushButton
    save: QPushButton
    start_stop: QPushButton
    step: QPushButton
    step_time: QSpinBox

    life_container: QWidget

    def __init__(self) -> None:

        super().__init__()

        self.life_model = LifeModel()
        self.life_widget = LifeWidget(self.life_model)

        self.edit_mode: bool = False
        self.start_mode: bool = False

        self.movement_timer = QTimer(self)
        self.iteration_number_int = 0
        self.population_files_folder = self.init_population_files_folder()

        self.set_ui()
        self.set_timer()
        self.set_connection()

    @staticmethod
    def init_population_files_folder() -> str:

        raw_path = r"%LOCALAPPDATA%\MyApp\Populations"
        populations_path = Path(os.path.expandvars(raw_path))
        populations_path.mkdir(parents=True, exist_ok=True)

        return str(populations_path)

    def set_ui(self) -> None:

        uic.loadUi(str(Path(__file__).with_name("show_life.ui")), self)

        self.edit.setText(EDITING_ENABLED)

        layout = self.life_container.layout()
        if layout is not None:
            layout.addWidget(self.life_widget)

    def set_timer(self) -> None:

        self.movement_timer.setInterval(int(self.step_time.text()) * 1000)
        self.movement_timer.timeout.connect(self.move_to_next_step)

    def set_connection(self) -> None:

        self.clear.clicked.connect(self.handle_edit_clear)
        self.edit.clicked.connect(self.handle_edit_clicked)
        self.load.clicked.connect(self.handle_load_clicked)
        self.quit.clicked.connect(self.handle_quit_clicked)
        self.save.clicked.connect(self.handle_save_clicked)
        self.start_stop.clicked.connect(self.handle_start_stop_clicked)
        self.step.clicked.connect(self.handle_step_clicked)
        self.step_time.valueChanged.connect(self.handle_step_time_changed)

    def handle_edit_clear(self) -> None:

        self.life_model.clear()
        self.life_widget.update()

    def handle_edit_clicked(self) -> None:

        self.edit_mode = not self.edit_mode

        if self.edit_mode:
            self.life_widget.population_input(enable=True)
            self.edit.setText(EDITING_DISABLED)
            return

        self.life_widget.population_input(enable=False)
        self.edit.setText(EDITING_ENABLED)
        return

    def handle_load_clicked(self) -> None:

        if (file_absolute := self.save_dialog(mode_save=False)) is None:
            return

        try:
            cells_list = file_absolute.read_text(encoding="utf-8").split(
                RECORD_SEPARATOR
            )
            self.load_population(cells_list)
        except (OSError, UnicodeDecodeError) as e:
            self.error_message(e, "Ошибка чтения файла популяции")

    @staticmethod
    def handle_quit_clicked():

        QApplication.quit()

    def handle_save_clicked(self) -> None:

        if (file_absolute := self.save_dialog(mode_save=True)) is None:
            return

        output_text = RECORD_SEPARATOR.join(
            str(cell.x) + X_Y_SEPARATOR + str(cell.y)
            for cell in self.life_model.get_living_cells()
        )
        try:
            file_absolute.write_text(output_text, encoding="utf-8")
        except (OSError, UnicodeEncodeError) as e:
            self.error_message(e, "Ошибка сохранения файла")

    def handle_start_stop_clicked(self) -> None:

        self.start_mode = not self.start_mode
        if self.start_mode:
            self.move_to_next_step()
            self.movement_timer.start()

            self.start_stop.setText(START_DISABLED)
            return

        self.movement_timer.stop()
        self.start_stop.setText(START_ENABLED)

    def handle_step_clicked(self) -> None:

        self.move_to_next_step()

    def handle_step_time_changed(self) -> None:

        self.movement_timer.setInterval(int(self.step_time.text()) * 1000)

    @staticmethod
    def add_cells(cell_str: str, cells: Cells) -> tuple[Exception | None, str]:

        if not cell_str:
            return None, ""

        cell_list = cell_str.split(X_Y_SEPARATOR)

        if len(cell_list) != 2:
            return None, "Содержимое файла популяций некорректно"

        try:
            cells.add(Cell(int(cell_list[0]), int(cell_list[1])))
        except ValueError as e:
            return e, "Содержимое файла популяций некорректно"

        return None, ""

    def error_message(self, e: Exception | None, message: str) -> None:
        QMessageBox.critical(
            self, "Ошибка", f'{message}\n {str(e) if e is not None else ""}'
        )

    def load_population(self, cells_list: Sequence[str]) -> None:

        load_cells = Cells()
        for cell_str in cells_list:
            e, error = self.add_cells(cell_str, load_cells)
            if error:
                self.error_message(e, error)
                return

        self.life_model.replace(load_cells)
        self.life_widget.fit_population(force_center=True)

    def save_dialog(self, mode_save: bool) -> Path | None:

        if mode_save:
            file_path, _ = QFileDialog.getSaveFileName(
                parent=self,
                caption="Сохранить файл популяций",
                directory=self.population_files_folder,
                filter="Популяции (*.lif)",
            )
        else:
            file_path, _ = QFileDialog.getOpenFileName(
                parent=self,
                caption="Открыть файл популяций",
                directory=self.population_files_folder,
                filter="Популяции (*.lif)",
            )

        return Path(file_path) if file_path else None

    def move_to_next_step(self) -> None:

        self.life_widget.move_to_next_step()
        self.iteration_number_int += 1
        self.iteration_number.setText(str(self.iteration_number_int))
        self.center_and_scaling_life_fields()

    def center_and_scaling_life_fields(self) -> bool:
        return self.life_widget.fit_population()
