"""Storage paths must use LOCALAPPDATA, including paths with spaces."""
import os
import runpy
from pathlib import Path
from unittest.mock import Mock

import pytest

import life_start
import show_life


def test_log_directory_is_created_and_can_be_reused(monkeypatch, tmp_path):
    local_data = tmp_path / "Local data"
    monkeypatch.setenv("LOCALAPPDATA", str(local_data))
    for _ in range(2):
        namespace = runpy.run_path(life_start.__file__, run_name="storage_test")
        log_file = namespace["LOG_FILE"]
        assert log_file.parent == local_data / "MyApp" / "Logs"
        assert log_file.parent.is_dir()
        assert log_file.suffix == ".log"
        assert not log_file.exists()  # Import does not run main().


def test_population_directory_is_created_and_can_be_reused(monkeypatch, tmp_path):
    local_data = tmp_path / "Local data"
    monkeypatch.setenv("LOCALAPPDATA", str(local_data))
    expected = local_data / "MyApp" / "Populations"
    for _ in range(2):
        actual = show_life.ShowLife.init_population_files_folder()
        assert Path(actual) == expected
        assert expected.is_dir()


@pytest.mark.parametrize("mode_save,method", [
    (True, "getSaveFileName"), (False, "getOpenFileName"),
])
def test_file_dialog_starts_in_population_directory(qapp, monkeypatch, mode_save, method):
    window = show_life.ShowLife()
    dialog = Mock(return_value=("", ""))
    monkeypatch.setattr(show_life.QFileDialog, method, dialog)
    try:
        assert window.save_dialog(mode_save) is None
        expected = Path(os.environ["LOCALAPPDATA"]) / "MyApp" / "Populations"
        assert Path(window.population_files_folder) == expected
        assert dialog.call_args.kwargs["directory"] == str(expected)
        dialog.assert_called_once()
    finally:
        window.close()
