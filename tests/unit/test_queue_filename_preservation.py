"""Regression tests for issue #226: queued HTTP downloads must keep their
resolved filename instead of falling back to the raw URL path/token."""

import os
from unittest.mock import MagicMock, patch

import pytest
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QTableWidgetItem

from core.workers import Aria2Worker, DownloadWorker


class TestQueuedFilenamePreservation:
    @pytest.fixture(scope="class")
    def main_win(self, qapp, destroy_widget):
        from ui.main_window import MainWindow
        with patch("ui.main_window.ensure_aria2", return_value=True), \
             patch.object(MainWindow, "start_aria2_daemon", return_value=None):
            win = MainWindow(start_ipc=False)
            win.settings["silent_download"] = True
            win.settings["show_complete_dialog"] = False
            yield win
            destroy_widget(win)

    @pytest.fixture(autouse=True)
    def _clean_window(self, main_win):
        main_win.download_table.setRowCount(0)
        main_win.active_downloads.clear()
        yield
        main_win.download_table.setRowCount(0)
        main_win.active_downloads.clear()

    def _add_row(self, main_win, url, filename, status="Queued"):
        row = main_win.download_table.rowCount()
        main_win.download_table.insertRow(row)
        name_item = QTableWidgetItem(filename)
        name_item.setData(Qt.ItemDataRole.UserRole, url)
        name_item.setData(Qt.ItemDataRole.UserRole + 1, os.path.join("/tmp", filename))
        status_item = QTableWidgetItem(status)
        status_item.setData(Qt.ItemDataRole.UserRole + 1, status)
        main_win.download_table.setItem(row, 0, name_item)
        main_win.download_table.setItem(row, 1, QTableWidgetItem(""))
        main_win.download_table.setItem(row, 2, status_item)
        return name_item

    def test_try_start_queued_passes_resolved_filename(self, main_win):
        url = "https://dl.example.test/dl/X8Ni3KdQdzmV42ENh5TJsxE53opaque"
        item = self._add_row(main_win, url, "file2.rar", status="Queued")

        with patch.object(main_win, "_start_download_worker") as start:
            main_win._try_start_queued()

        start.assert_called_once()
        args, kwargs = start.call_args
        assert args[0] == url
        assert args[1] is item
        assert kwargs.get("resume_filename") == "file2.rar"

    @pytest.mark.parametrize("aria2_running,worker_cls", [
        (True, Aria2Worker),
        (False, DownloadWorker),
    ])
    def test_start_download_worker_forwards_target_filename(
        self, main_win, tmp_path, aria2_running, worker_cls
    ):
        url = "https://dl.example.test/dl/X8Ni3KdQdzmV42ENh5TJsxE53opaque"
        item = self._add_row(main_win, url, "file2.rar", status="Queued")
        item.setData(Qt.ItemDataRole.UserRole + 1, str(tmp_path / "file2.rar"))

        fake_worker = MagicMock()
        fake_worker.filename = "file2.rar"
        fake_worker.target_path = str(tmp_path / "file2.rar")
        fake_worker.isRunning.return_value = True
        fake_worker.finished_signal = MagicMock()
        fake_worker.main_progress_signal = MagicMock()

        daemon_mgr = MagicMock()
        daemon_mgr.is_running.return_value = aria2_running

        patch_target = "ui.main_window.Aria2Worker" if aria2_running else "ui.main_window.DownloadWorker"
        with patch(patch_target, return_value=fake_worker) as worker_mock, \
             patch("core.aria2_daemon.get_aria2_daemon_manager", return_value=daemon_mgr), \
             patch.object(main_win, "aria2_daemon_manager", daemon_mgr, create=True):
            main_win._start_download_worker(
                url, item, custom_save_dir=str(tmp_path), show_dialog=False
            )

        worker_mock.assert_called_once()
        ctor_args = worker_mock.call_args.args
        assert ctor_args[3] == "file2.rar"
        assert item.text() == "file2.rar"
