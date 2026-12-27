"""End-to-end tests: clicking the bottom media status opens Media Downloader and its 3-dot menu."""

import time

import pytest
from PyQt6.QtCore import QObject, QPoint, QPointF, QEvent, Qt, pyqtSignal
from PyQt6.QtGui import QMouseEvent


class _FakeRunningWorker(QObject):
    tool_status_signal = pyqtSignal(str, str, str)
    all_finished_signal = pyqtSignal()

    def isRunning(self):
        return True


def _left_click_event():
    return QMouseEvent(
        QEvent.Type.MouseButtonPress,
        QPointF(1, 1),
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )


def _spin(qapp, timeout=2.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.02)
    qapp.processEvents()


@pytest.fixture
def win(qapp, destroy_widget):
    from ui.main_window import MainWindow

    w = MainWindow(start_ipc=False)
    yield w
    if getattr(w, "_media_downloader_dlg", None) is not None:
        destroy_widget(w._media_downloader_dlg)
    w._media_engine_worker = None
    destroy_widget(w)


def test_media_status_idle_opens_dialog_without_expanding_menu(qapp, win):
    win.update_status_bar_media()
    assert win._media_status_active is False

    win._on_media_status_clicked(_left_click_event())
    _spin(qapp, 0.4)

    dlg = win._media_downloader_dlg
    assert dlg is not None and dlg.isVisible()
    assert not dlg.options_hub.isVisible()


def test_media_status_active_opens_dialog_and_expands_menu_in_place(qapp, win):
    win._media_engine_worker = _FakeRunningWorker()
    win._media_engine_status = ("yt-dlp", "Downloading 5 MB / 10 MB", "yellow")
    win.update_status_bar_media()
    assert win._media_status_active is True
    assert "active" in win.status_media_label.text() or "%" in win.status_media_label.text()

    win._on_media_status_clicked(_left_click_event())
    _spin(qapp)

    dlg = win._media_downloader_dlg
    assert dlg is not None and dlg.isVisible()
    assert dlg.options_hub.isVisible()

    # Menu stays anchored inside the Media Downloader dialog bounds
    origin = dlg.mapToGlobal(QPoint(0, 0))
    hub = dlg.options_hub.geometry()
    assert hub.left() >= origin.x()
    assert hub.top() >= origin.y()
    assert hub.right() <= origin.x() + dlg.width()
    assert hub.bottom() <= origin.y() + dlg.height()
    assert QPoint(hub.x(), hub.y()) == dlg._options_hub_global_pos()

    # Menu follows the dialog when it moves
    previous = QPoint(hub.x(), hub.y())
    dlg.move(origin.x() + 30, origin.y() + 20)
    _spin(qapp, 0.3)
    assert QPoint(dlg.options_hub.geometry().x(), dlg.options_hub.geometry().y()) != previous
    assert QPoint(dlg.options_hub.geometry().x(), dlg.options_hub.geometry().y()) == dlg._options_hub_global_pos()
