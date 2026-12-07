import sys
import logging
import os

from pathlib import Path
from types import TracebackType

from PyQt6.QtWidgets import QApplication

from show_life import ShowLife

raw_path = r"%LOCALAPPDATA%\MyApp\Logs"
log_path = Path(os.path.expandvars(raw_path))
log_path.mkdir(parents=True, exist_ok=True)
LOG_FILE = log_path / "lie.log"


def exception_hook(
        exc_type: type[BaseException],
        exc_value: BaseException,
        exc_traceback: TracebackType | None,
) -> None:

    logging.critical(
    "Необработанное исключение",
    exc_info=(exc_type, exc_value, exc_traceback),
    )

    sys.__excepthook__(exc_type, exc_value, exc_traceback)

    if QApplication.instance() is not None:
        QApplication.exit(1)


def main() -> None:
    logging.basicConfig(
        filename=LOG_FILE,
        encoding="utf-8",
        level=logging.ERROR,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )

    sys.excepthook = exception_hook

    app = QApplication(sys.argv)
    show_life = ShowLife()
    show_life.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
