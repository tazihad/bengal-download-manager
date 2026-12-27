"""
Main Application Window Component
=================================
Coordinates download management UI, table views, categories, dialogs, and workers.
"""

import sys
import os

# Add the directory containing this script to sys.path
# This helps both during development and when bundled with PyInstaller
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

# For PyInstaller onefile bundles
if getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS'):
    if sys._MEIPASS not in sys.path:
        sys.path.insert(0, sys._MEIPASS)

import time
from datetime import datetime
import json
import shutil
import subprocess
import socket
import threading
import platform
import re
import glob
import configparser
from pathlib import Path
from typing import Optional, Tuple

if platform.system() == "Windows":
    import ctypes
    from ctypes import wintypes

from http.server import HTTPServer, BaseHTTPRequestHandler
import urllib.request
from urllib.parse import urlparse, unquote
from PyQt6 import sip
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QToolBar, QToolButton, QStatusBar, QStyle, QStyledItemDelegate,
    QStyleOptionViewItem, QSplitter, QTreeWidget, QTreeWidgetItem, QTableWidget, 
    QTableWidgetItem, QHeaderView, QAbstractItemView, QMessageBox, QMenu,
    QFileIconProvider, QInputDialog, QDialog, QWidget,
    QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QCheckBox, QLineEdit,
    QSystemTrayIcon, QRubberBand, QToolTip
)
from PyQt6.QtGui import QAction, QActionGroup, QFont, QCloseEvent, QIcon, QColor, QPalette, QDesktopServices, QKeySequence, QPixmap, QImage, QShortcut, QKeyEvent, QCursor
from PyQt6.QtCore import Qt, QByteArray, QFileInfo, QSize, QMimeDatabase, QUrl, QTimer, QThread, pyqtSignal, pyqtSlot, QObject, QEvent, QPoint, QRect, QItemSelectionModel, QItemSelection
from PyQt6.QtNetwork import QLocalServer, QLocalSocket

try:
    from PyQt6 import QtDBus
    _HAS_QTDBUS = True
except Exception:
    _HAS_QTDBUS = False



from core.workers import DownloadWorker, Aria2Worker
from ui.dialogs import (
    AddUrlDialog, OptionsDialog, DownloadProgressDialog, 
    PropertiesDialog, DownloadCompleteDialog, ColumnDialog, DeleteDialog, RenameDialog,
    MediaDownloaderDialog, SchedulerDialog
)
import logging
from core.config import load_category_config
from core.utils import (
    get_data_dir, get_config_dir, get_unique_filepath, ensure_aria2, 
    load_proxy_config, load_extension_config, get_aria2_proxy_url,
    show_in_folder, resolve_filename, open_file_generic, open_with, choose_portal_save_path,
    is_media_downloader_url, format_bytes, get_clean_env, is_debug_mode,
    get_process_memory, get_user_downloads_dir, is_autostart_enabled
)

logger = logging.getLogger("bengal.main_window")
from core.memory_guard import MemoryGuard

from core.services.ipc_service import (
    DM_CONNECTOR_PORT,
    SignalEmitter,
    IPCEmitter,
    IPCRequestHandler,
    TcpListenerThread,
    IPCListenerThread,
    get_single_instance_key,
    SingleInstanceServer,
    check_single_instance,
)

from core.database import (
    init_db,
    get_all_downloads,
    save_all_downloads,
    get_all_queues,
    save_all_queues,
    upsert_queue,
    delete_queue,
)



from core.services.theme_service import (
    ACCENT_COLORS,
    CURRENT_ICON_THEME,
    CATEGORY_EXTENSIONS,
    FREEDESKTOP_MAP,
    apply_app_theme,
    apply_titlebar_theme,
    detect_accent,
    ensure_adaptive_icon_theme,
    ensure_control_contrast,
    ensure_hover_surface,
    format_timestamp_relative,
    get_app_icon,
    get_monochrome_app_icon,
    get_category_for_filename,
    get_file_icon,
    get_themed_icon,
    get_themed_tray_icon,
    get_current_titlebar_mode,
    is_theme_change_active,
    init_app_font,
    make_faded_icon,
    normalize_accent_name,
    normalize_highlight_text_name,
    normalize_icon_theme_name,
    normalize_theme_name,
    normalize_titlebar_name,
    normalize_tray_icon_name,
    parse_size_to_bytes,
    parse_time_to_sec,
)

from ui.components import (
    SortableTableWidgetItem,
    EmptyAreaClickFilter,
    SidebarItemDelegate,
    ToolbarHoverFilter,
    DataUsageWidget,
    DetailsPanel,
    DetailsToggleButton,
)

def _resolve_symbol(name: str, fallback):
    """Dynamically resolves a symbol from main module or returns fallback to support monkeypatching."""
    main_mod = sys.modules.get("main")
    if main_mod and hasattr(main_mod, name):
        return getattr(main_mod, name)
    return fallback


# Minimum dwell (ms) before a non-terminal status change is applied to the UI,
# preventing rapid status flickering on small/fast downloads.
STATUS_DWELL_MS = 300


# --- CUSTOM DIALOG FOR DELETING COMPLETED ITEMS ---
class MainWindow(QMainWindow):
    def __init__(self, start_ipc=True, start_minimized=False):
        super().__init__()
        self.setObjectName("MainWindow")
        self.start_ipc = start_ipc
        self.start_minimized = start_minimized or ("--minimized" in sys.argv)
        self.setWindowTitle("Bengal Download Manager")
        
        # Set window icon from global app icon
        self.setWindowIcon(QApplication.windowIcon())
        
        self.setGeometry(200, 150, 1000, 600)
        
        from core.download_store import DownloadStore
        self.download_store = DownloadStore(parent=self)

        self.setup_actions()
        self.setup_menu_bar()
        self.setup_toolbar()
        self.setup_tray_icon()
        self.setup_central_widget()
        self.setup_status_bar()
        
        self.settings = self.load_settings()
        
        # Restore data usage summary visibility preference
        show_data_usage = self.settings.get("show_data_usage", False) if isinstance(self.settings, dict) else False
        self.toggle_data_usage(show_data_usage, save=False)

        if getattr(self, "start_minimized", False):
            # We use a timer to hide because some window managers might show it briefly otherwise
            self._is_in_tray = True
            QTimer.singleShot(0, self.hide)
            # Update tray icon action to "Show"
            QTimer.singleShot(0, self.update_tray_action)
        else:
            self._is_in_tray = False
        
        from core.download_controller import DownloadController, set_global_download_controller
        self.download_controller = DownloadController()
        set_global_download_controller(self.download_controller)
        self.active_downloads = self.download_controller
        self.active_speeds = self.download_controller._speeds
        self.download_controller.aggregate_speed_changed.connect(lambda total, count: self.update_status_bar_speed())
        self._pending_tray_updates = {}
        self._status_dwell = {}  # item_key -> last status change timestamp (monotonic)
        self._rate_dwell = {}  # item_key -> last rate change timestamp (monotonic)
        self._size_dwell = {}  # item_key -> last size change timestamp (monotonic)
        self._time_dwell = {}  # item_key -> last time-left change timestamp (monotonic)
        self._date_dwell = {}  # item_key -> last date change timestamp (monotonic)
        self.MAX_CONCURRENT_DOWNLOADS = 4  # Default max simultaneous downloads
        self.active_file_info_dialogs = {}
        self.active_complete_dialogs = {}
        self.active_media_fetchers = []
        self.load_data()

        # 1. Restore selected download item from previous session
        saved_sel = self.settings.get("selected_download", {}) if isinstance(self.settings, dict) else {}
        matched_row = -1
        if isinstance(saved_sel, dict) and self.download_table.rowCount() > 0:
            target_url = saved_sel.get("url")
            target_name = saved_sel.get("filename")
            target_path = saved_sel.get("path")
            target_row = saved_sel.get("row", -1)

            for r in range(self.download_table.rowCount()):
                it = self.download_table.item(r, 0)
                if not it:
                    continue
                r_url = it.data(Qt.ItemDataRole.UserRole)
                r_path = it.data(Qt.ItemDataRole.UserRole + 1)
                if target_url and r_url == target_url:
                    matched_row = r
                    break
                if target_path and r_path == target_path:
                    matched_row = r
                    break
                if target_name and it.text() == target_name:
                    matched_row = r
                    break

            if matched_row < 0 and 0 <= target_row < self.download_table.rowCount():
                matched_row = target_row

        if matched_row < 0 and self.download_table.rowCount() > 0:
            matched_row = 0

        if matched_row >= 0 and matched_row < self.download_table.rowCount():
            self.download_table.selectRow(matched_row)
            self.download_table.setCurrentCell(matched_row, 0)

        # 2. Restore bottom details panel visibility, tab, and sizes preference
        if isinstance(self.settings, dict):
            self._show_details_panel_pref = bool(self.settings.get("show_details_panel", False))
            saved_tab = self.settings.get("details_panel_tab", 0)

            saved_splitter_sizes = self.settings.get("table_details_splitter_sizes")
            if saved_splitter_sizes and hasattr(self, "table_details_splitter") and len(saved_splitter_sizes) == 2:
                try:
                    sizes = [int(s) for s in saved_splitter_sizes]
                    if sum(sizes) > 0 and sizes[1] > 10:
                        self._last_details_splitter_sizes = sizes
                        self.table_details_splitter.setSizes(sizes)
                except (ValueError, TypeError):
                    pass

            if self._show_details_panel_pref:
                self.show_details_panel(save=False)
            else:
                self.hide_details_panel(save=False)

            if hasattr(self, "details_panel") and hasattr(self.details_panel, "switch_tab"):
                try:
                    self.details_panel.switch_tab(int(saved_tab))
                except (ValueError, TypeError):
                    pass

        # Ensure toggle button and details panel selection are in sync
        self.update_details_panel_selection()

        # Warm up build info & source verification in background for instant About dialog
        try:
            from core.build_info import warmup_build_info_async
            warmup_build_info_async()
        except Exception:
            pass
        
        # FEATURE: Timer for periodic timestamp updates (Run every 10 seconds)
        self.timestamp_timer = QTimer(self)
        self.timestamp_timer.timeout.connect(self.update_timestamp_display)
        self.timestamp_timer.start(10000) # Update every 10 seconds

        # FEATURE: Timer for real-time status bar updates (Run every second)
        self.status_bar_timer = QTimer(self)
        self.status_bar_timer.timeout.connect(self.update_periodic_status)
        self.status_bar_timer.start(1000)
        
        # FEATURE: Periodic memory compaction and leak protection (Run every 45 seconds)
        self.memory_guard_timer = MemoryGuard.start_periodic_trim(self, interval_ms=45000)

        # Enable Drag-and-Drop
        self.setAcceptDrops(True)

        # --- IPC Setup: Listener for Browser Extension ---
        self.ipc_emitter = SignalEmitter()
        # Connect the thread's signal to the GUI slot (start_download)
        # Route extension downloads to the pre-fetcher instead of starting immediately
        self.ipc_emitter.new_download_signal.connect(self.process_incoming_url) 
        self.ipc_emitter.batch_download_signal.connect(lambda links: self.open_batch_download(links, is_import=True))
        ext_cfg = load_extension_config()
        try:
            init_ipc_port = int(ext_cfg.get("ipc_port", DM_CONNECTOR_PORT))
        except (ValueError, TypeError):
            init_ipc_port = DM_CONNECTOR_PORT
        self.listener_thread = TcpListenerThread(init_ipc_port, self.ipc_emitter)
        
        self.active_fetchers = [] # Prevent fetcher threads from being garbage collected
        self._processing_urls = set()  # Track URLs currently being fetched to prevent duplicate fetchers

        if self.start_ipc:
            self.listener_thread.start()

        # Initial UI State Update
        self.update_ui_states()

        # Listen for dynamic system/OS theme changes
        app_inst = QApplication.instance()
        if app_inst:
            sh_inst = app_inst.styleHints()
            if hasattr(sh_inst, "colorSchemeChanged"):
                sh_inst.colorSchemeChanged.connect(self.on_system_theme_changed)

        # On Linux / FreeDesktop, listen to XDG Desktop Portal SettingChanged D-Bus signal for real-time theme changes
        try:
            from PyQt6 import QtDBus
            bus = QtDBus.QDBusConnection.sessionBus()
            if bus.isConnected():
                bus.connect(
                    "org.freedesktop.portal.Desktop",
                    "/org/freedesktop/portal/desktop",
                    "org.freedesktop.portal.Settings",
                    "SettingChanged",
                    self._on_portal_setting_changed
                )
        except Exception:
            pass
        
        # Auto-start local Aria2 daemon for accelerated downloading
        from core.aria2_daemon import get_aria2_daemon_manager
        self.aria2_daemon_manager = get_aria2_daemon_manager()
        self.aria2_daemon_manager.status_changed.connect(lambda running, msg: self.update_status_bar_aria2())
        self.aria2_process = self.start_aria2_daemon()
        self.is_quitting = False
        
        # Scheduler periodic background timer driven by QueueManager
        self.download_retry_counts = {}
        if hasattr(self, "queue_manager") and self.queue_manager:
            self.queue_manager.start_timer()
            # Check and start queues configured to run on application startup
            QTimer.singleShot(100, self.queue_manager.check_startup_queues)
        else:
            self.scheduler_timer = QTimer(self)
            self.scheduler_timer.setInterval(1000)
            self.scheduler_timer.timeout.connect(self._check_scheduled_queues)
            self.scheduler_timer.start()
            QTimer.singleShot(100, self._check_startup_queues)

        # Automatically check and update media engine on application startup
        QTimer.singleShot(1500, self._check_media_engine_startup)

    def restart_ipc_listener(self, port=None):
        """Safely restart the background TCP IPC listener with updated port configuration."""
        if port is None:
            ext_cfg = load_extension_config()
            try:
                port = int(ext_cfg.get("ipc_port", DM_CONNECTOR_PORT))
            except (ValueError, TypeError):
                port = DM_CONNECTOR_PORT
        if hasattr(self, 'listener_thread') and self.listener_thread:
            try:
                self.listener_thread.stop()
                self.listener_thread.wait(1000)
            except Exception:
                pass
        self.listener_thread = TcpListenerThread(port, self.ipc_emitter)
        if getattr(self, "start_ipc", True):
            self.listener_thread.start()

    def stop_aria2_daemon(self):
        """Gracefully shuts down the internal aria2 daemon process and releases its port."""
        if hasattr(self, "aria2_daemon_manager") and self.aria2_daemon_manager:
            self.aria2_daemon_manager.stop()
        self.aria2_process = None

    def _handle_options_accepted(self):
        # Clean restart aria2 daemon
        if hasattr(self, "aria2_daemon_manager") and self.aria2_daemon_manager:
            self.aria2_daemon_manager.restart()
            self.aria2_process = self.aria2_daemon_manager.process
        else:
            self.stop_aria2_daemon()
            self.aria2_process = self.start_aria2_daemon()
        self.update_status_bar_aria2()
        self.update_status_bar_proxy(force=True)

        # Check and restart IPC listener if port was updated
        ext_cfg = load_extension_config()
        try:
            target_ipc_port = int(ext_cfg.get("ipc_port", DM_CONNECTOR_PORT))
        except (ValueError, TypeError):
            target_ipc_port = DM_CONNECTOR_PORT
        current_ipc_port = getattr(self.listener_thread, "port", None) if hasattr(self, "listener_thread") else None
        if current_ipc_port != target_ipc_port:
            self.restart_ipc_listener(target_ipc_port)

    def start_aria2_daemon(self, port: Optional[int] = None):
        """Starts the internal aria2 daemon process via the core Aria2DaemonManager."""
        from core.aria2_daemon import get_aria2_daemon_manager
        if not hasattr(self, "aria2_daemon_manager") or not self.aria2_daemon_manager:
            self.aria2_daemon_manager = get_aria2_daemon_manager()
        self.aria2_daemon_manager.start(port=port)
        self.aria2_process = self.aria2_daemon_manager.process
        return self.aria2_process

    def _stop_tray_retry_timer(self):
        """Stops the deferred system-tray initialization timer, if armed."""
        timer = getattr(self, "_tray_retry_timer", None)
        if timer is not None:
            try:
                timer.stop()
            except Exception:
                pass

    def close(self):
        self._is_closing = True
        if getattr(self, "is_quitting", False):
            self._stop_tray_retry_timer()
        if hasattr(self, "_active_retry_timers"):
            for t in list(self._active_retry_timers):
                try:
                    t.stop()
                except Exception:
                    pass
            self._active_retry_timers.clear()
        if getattr(self, "is_quitting", False):
            if hasattr(self, "download_controller") and self.download_controller:
                self.download_controller.clear()
        return super().close()

    def closeEvent(self, event: QCloseEvent):
        self._is_closing = True
        if hasattr(self, "_active_retry_timers"):
            for t in list(self._active_retry_timers):
                try:
                    t.stop()
                except Exception:
                    pass
            self._active_retry_timers.clear()
        if not self.is_quitting:
            event.ignore()
            self._is_in_tray = True
            self.hide()
            self.update_tray_action()
            return

        from core.shutdown import perform_application_shutdown
        self._stop_tray_retry_timer()
        perform_application_shutdown(self)
        event.accept()
        QApplication.quit()

    def quit_app(self):
        self.is_quitting = True
        self.close()
        try:
            QApplication.closeAllWindows()
            QApplication.quit()
        except Exception:
            pass


    def paintEvent(self, event):
        """Draw 2px left/right border strips matching the status bar border color.

        In GNOME light mode the central widget (palette(base) = white) blends
        seamlessly with the OS window frame, making the window boundaries
        invisible.  These strips use palette(Mid) — the same colour already
        applied as the status bar's top border — so the window gets a
        consistent visual frame on all four sides without any hard-coded colour.
        """
        super().paintEvent(event)
        from PyQt6.QtGui import QPainter
        painter = QPainter(self)
        color = self.palette().color(QPalette.ColorRole.Mid)
        painter.fillRect(0, 0, 2, self.height(), color)
        painter.fillRect(self.width() - 2, 0, 2, self.height(), color)
        painter.end()

    # --- DRAG AND DROP HANDLERS ---
    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        for url in event.mimeData().urls():
            self.process_incoming_url(url.toString())


    def setup_actions(self):
        _fi = make_faded_icon  # shorthand

        if not hasattr(self, "action_add_url"):
            self.action_add_url = QAction(get_themed_icon("add_url"), self.tr("Add URL"), self)
            self.action_add_url.setShortcut(QKeySequence("Ctrl+N"))
            self.action_add_url.setToolTip(self.tr("Add a new download URL address (Ctrl+N)"))
            self.action_add_url.triggered.connect(lambda: self.open_add_url(paste_clipboard=False))

            self.action_paste_url = QAction(get_themed_icon("add_url"), self.tr("Paste URL"), self)
            self.action_paste_url.setShortcut(QKeySequence("Ctrl+V"))
            self.action_paste_url.setToolTip(self.tr("Paste URL address from clipboard (Ctrl+V)"))
            self.action_paste_url.triggered.connect(lambda: self.open_add_url(paste_clipboard=True))

            self.action_batch_download = QAction(get_themed_icon("add_url"), self.tr("Add Batch Download"), self)
            self.action_batch_download.setShortcut(QKeySequence("Ctrl+Shift+N"))
            self.action_batch_download.setToolTip(self.tr("Add batch download from address pattern with wildcards (Ctrl+Shift+N)"))
            self.action_batch_download.triggered.connect(lambda: self.open_batch_pattern())

            self.action_import_links = QAction(get_themed_icon("add_url"), self.tr("Import Links from Clipboard"), self)
            self.action_import_links.setToolTip(self.tr("Import multiple download links from clipboard"))
            self.action_import_links.triggered.connect(self.open_batch_clipboard)

            self.action_exit = QAction(get_themed_icon("exit"), self.tr("Exit"), self)
            self.action_exit.setToolTip(self.tr("Exit Bengal Download Manager"))
            self.action_exit.triggered.connect(self.quit_app)

            self.action_stop = QAction(_fi(get_themed_icon("stop")), self.tr("Stop/Pause"), self)
            self.action_stop.setToolTip(self.tr("Pause or stop selected download(s)"))
            self.action_stop.triggered.connect(self.stop_selected_download)
            self.action_stop.setEnabled(False)

            self.action_stop_all = QAction(_fi(get_themed_icon("stop_all")), self.tr("Stop All"), self)
            self.action_stop_all.setToolTip(self.tr("Pause or stop all currently active downloads"))
            self.action_stop_all.triggered.connect(self.stop_all_downloads)
            self.action_stop_all.setEnabled(False)

            self.action_stop_all_queues = QAction(_fi(get_themed_icon("stop_all_queues")), self.tr("Stop All Queues"), self)
            self.action_stop_all_queues.setToolTip(self.tr("Stop all active download queues except Synchronization queue"))
            self.action_stop_all_queues.triggered.connect(self.stop_all_queues)
            self.action_stop_all_queues.setEnabled(False)

            self.action_resume = QAction(_fi(get_themed_icon("resume")), self.tr("Resume"), self)
            self.action_resume.setToolTip(self.tr("Resume downloading selected file(s)"))
            self.action_resume.triggered.connect(self.resume_selected_download)
            self.action_resume.setEnabled(False)

            self.action_download_now = QAction(_fi(get_themed_icon("resume")), self.tr("Download Now"), self)
            self.action_download_now.setToolTip(self.tr("Start downloading selected file immediately"))
            self.action_download_now.triggered.connect(self.resume_selected_download)

            self.action_redownload = QAction(_fi(get_themed_icon("unfinished")), self.tr("Redownload"), self)
            self.action_redownload.setToolTip(self.tr("Restart download from the beginning"))
            self.action_redownload.triggered.connect(self.redownload_selected)

            self.action_delete = QAction(_fi(get_themed_icon("delete")), self.tr("Delete"), self)
            self.action_delete.setToolTip(self.tr("Delete selected download(s) from the list (Delete key)"))
            self.action_delete.triggered.connect(self.delete_selected_download)
            self.action_delete.setEnabled(False)
            self.action_delete.setShortcut(QKeySequence.StandardKey.Delete)

            self.action_clear = QAction(get_themed_icon("clear_completed"), self.tr("Clear Completed"), self)
            self.action_clear.setToolTip(self.tr("Remove completed downloads from the list"))
            self.action_clear.triggered.connect(self.clear_finished_downloads)

            self.action_options = QAction(get_themed_icon("options"), self.tr("Options"), self)
            self.action_options.setToolTip(self.tr("Configure download manager options, connection limits, and engine settings"))
            self.action_options.triggered.connect(self.open_options)

            self.action_scheduler = QAction(get_themed_icon("scheduler"), self.tr("Scheduler"), self)
            self.action_scheduler.setToolTip(self.tr("Manage download queues and scheduling"))
            self.action_scheduler.triggered.connect(self.open_scheduler)

            self.action_grabber = QAction(get_themed_icon("grabber"), self.tr("Site Grabber"), self)
            self.action_grabber.setToolTip(self.tr("Crawl websites and batch download media, documents, and files"))
            self.action_grabber.triggered.connect(self.open_grabber)

            self.action_media_downloader = QAction(get_themed_icon("media_downloader"), self.tr("Media Downloader"), self)
            self.action_media_downloader.setToolTip(self.tr("Parse and download video or audio streams and playlists from media sites"))
            self.action_media_downloader.triggered.connect(self.open_media_downloader)

            self.action_open_folder = QAction(get_themed_icon("open_folder"), self.tr("Open Downloads Folder"), self)
            self.action_open_folder.setToolTip(self.tr("Open default downloads directory"))
            self.action_open_folder.triggered.connect(self.open_downloads_folder_generic)
        else:
            self.action_add_url.setText(self.tr("Add URL"))
            self.action_add_url.setToolTip(self.tr("Add a new download URL address (Ctrl+N)"))
            self.action_paste_url.setText(self.tr("Paste URL"))
            self.action_paste_url.setToolTip(self.tr("Paste URL address from clipboard (Ctrl+V)"))
            self.action_batch_download.setText(self.tr("Add Batch Download"))
            self.action_batch_download.setToolTip(self.tr("Add batch download from address pattern with wildcards (Ctrl+Shift+N)"))
            self.action_import_links.setText(self.tr("Import Links from Clipboard"))
            self.action_import_links.setToolTip(self.tr("Import multiple download links from clipboard"))
            self.action_exit.setText(self.tr("Exit"))
            self.action_exit.setToolTip(self.tr("Exit Bengal Download Manager"))
            self.action_stop.setText(self.tr("Stop/Pause"))
            self.action_stop.setToolTip(self.tr("Pause or stop selected download(s)"))
            self.action_stop_all.setText(self.tr("Stop All"))
            self.action_stop_all.setToolTip(self.tr("Pause or stop all currently active downloads"))
            self.action_stop_all_queues.setText(self.tr("Stop All Queues"))
            self.action_stop_all_queues.setToolTip(self.tr("Stop all active download queues except Synchronization queue"))
            self.action_resume.setText(self.tr("Resume"))
            self.action_resume.setToolTip(self.tr("Resume downloading selected file(s)"))
            self.action_download_now.setText(self.tr("Download Now"))
            self.action_download_now.setToolTip(self.tr("Start downloading selected file immediately"))
            self.action_redownload.setText(self.tr("Redownload"))
            self.action_redownload.setToolTip(self.tr("Restart download from the beginning"))
            self.action_delete.setText(self.tr("Delete"))
            self.action_delete.setToolTip(self.tr("Delete selected download(s) from the list (Delete key)"))
            self.action_clear.setText(self.tr("Clear Completed"))
            self.action_clear.setToolTip(self.tr("Remove completed downloads from the list"))
            self.action_options.setText(self.tr("Options"))
            self.action_options.setToolTip(self.tr("Configure download manager options, connection limits, and engine settings"))
            self.action_scheduler.setText(self.tr("Scheduler"))
            self.action_scheduler.setToolTip(self.tr("Manage download queues and scheduling"))
            self.action_grabber.setText(self.tr("Site Grabber"))
            self.action_grabber.setToolTip(self.tr("Crawl websites and batch download media, documents, and files"))
            self.action_media_downloader.setText(self.tr("Media Downloader"))
            self.action_media_downloader.setToolTip(self.tr("Parse and download video or audio streams and playlists from media sites"))
            self.action_open_folder.setText(self.tr("Open Downloads Folder"))
            self.action_open_folder.setToolTip(self.tr("Open default downloads directory"))

        cb = QApplication.clipboard()
        if cb and not getattr(self, "_clipboard_listener_connected", False):
            try:
                cb.dataChanged.connect(self.update_import_links_action_state)
                self._clipboard_listener_connected = True
            except Exception:
                pass
        self.update_import_links_action_state()

    def setup_menu_bar(self):
        menu_bar = self.menuBar()
        menu_bar.clear()

        # 1. Tasks
        tasks_menu = menu_bar.addMenu(self.tr("&Tasks"))
        tasks_menu.aboutToShow.connect(self.update_import_links_action_state)
        tasks_menu.addAction(self.action_add_url)
        tasks_menu.addAction(self.action_paste_url)
        tasks_menu.addAction(self.action_batch_download)
        tasks_menu.addAction(self.action_import_links)
        tasks_menu.addAction(self.action_grabber)
        tasks_menu.addSeparator()
        tasks_menu.addAction(self.action_exit)

        # 2. File
        file_menu = menu_bar.addMenu(self.tr("&File"))
        file_menu.addAction(self.action_stop)
        file_menu.addAction(self.action_delete)
        file_menu.addAction(self.action_download_now)
        file_menu.addAction(self.action_redownload)
        file_menu.addSeparator()
        file_menu.addAction(self.action_open_folder)

        # 3. Downloads
        downloads_menu = menu_bar.addMenu(self.tr("&Downloads"))
        downloads_menu.aboutToShow.connect(self.update_ui_states)
        downloads_menu.addAction(self.action_resume)
        downloads_menu.addAction(self.action_stop)
        downloads_menu.addAction(self.action_stop_all)
        downloads_menu.addAction(self.action_stop_all_queues)
        downloads_menu.addSeparator()
        downloads_menu.addAction(self.action_delete)
        downloads_menu.addAction(self.action_clear)
        downloads_menu.addSeparator()
        downloads_menu.addAction(self.action_options)
        downloads_menu.addAction(self.action_scheduler)
        downloads_menu.addAction(self.action_grabber)
        downloads_menu.addAction(self.action_media_downloader)

        # 4. View
        view_menu = menu_bar.addMenu(self.tr("&View"))

        table_style_menu = view_menu.addMenu(self.tr("Table style"))
        self.table_style_group = QActionGroup(self)
        self.table_style_group.setExclusive(True)

        is_classic = getattr(self, "table_style", "classic") == "classic"
        self.action_table_style_classic = QAction(self.tr("Classic"), self)
        self.action_table_style_classic.setCheckable(True)
        self.action_table_style_classic.setChecked(is_classic)
        self.action_table_style_classic.triggered.connect(lambda checked: self.set_table_style("classic") if checked else None)
        self.table_style_group.addAction(self.action_table_style_classic)
        table_style_menu.addAction(self.action_table_style_classic)

        self.action_table_style_modern = QAction(self.tr("Modern"), self)
        self.action_table_style_modern.setCheckable(True)
        self.action_table_style_modern.setChecked(not is_classic)
        self.action_table_style_modern.triggered.connect(lambda checked: self.set_table_style("modern") if checked else None)
        self.table_style_group.addAction(self.action_table_style_modern)
        table_style_menu.addAction(self.action_table_style_modern)

        view_menu.addSeparator()

        sort_menu = view_menu.addMenu(self.tr("Sort by"))
        self.sort_action_group = QActionGroup(self)
        self.sort_action_group.setExclusive(True)
        self.sort_actions = {}
        sort_fields = [
            ("File Name", 0), ("Size", 1), ("Status", 2), ("Time Left", 3), 
            ("Transfer Rate", 4), ("Last Try", 5), ("Date Added", 6)
        ]
        for name, col_idx in sort_fields:
            action = QAction(self.tr(name), self)
            action.setCheckable(True)
            self.sort_action_group.addAction(action)
            action.triggered.connect(lambda checked, c=col_idx: self._on_sort_action_triggered(c))
            sort_menu.addAction(action)
            self.sort_actions[col_idx] = action

        # Initialize checked state based on current table sort or default to column 0
        curr_sort_col = self.download_table.horizontalHeader().sortIndicatorSection() if hasattr(self, "download_table") else 0
        if curr_sort_col in self.sort_actions:
            self.sort_actions[curr_sort_col].setChecked(True)
        elif 0 in self.sort_actions:
            self.sort_actions[0].setChecked(True)

        view_menu.addSeparator()

        # Status Bar Submenu with child items (Memory, Aria2 Status, IPC Status, Speed, Public IP)
        self.status_bar_menu = view_menu.addMenu(self.tr("&Status Bar"))

        prev_sb_show = getattr(self, "action_status_bar_toggle", None).isChecked() if hasattr(self, "action_status_bar_toggle") else True
        self.action_status_bar_toggle = QAction(self.tr("&Show Status Bar"), self)
        self.action_status_bar_toggle.setCheckable(True)
        self.action_status_bar_toggle.setChecked(prev_sb_show)
        self.action_status_bar_toggle.triggered.connect(self.toggle_status_bar)
        self.status_bar_menu.addAction(self.action_status_bar_toggle)

        self.status_bar_menu.addSeparator()

        prev_mem = getattr(self, "action_sb_memory", None).isChecked() if hasattr(self, "action_sb_memory") else True
        self.action_sb_memory = QAction(self.tr("&Memory"), self)
        self.action_sb_memory.setCheckable(True)
        self.action_sb_memory.setChecked(prev_mem)
        self.action_sb_memory.triggered.connect(self._on_status_bar_child_toggled)
        self.status_bar_menu.addAction(self.action_sb_memory)

        prev_aria2 = getattr(self, "action_sb_aria2", None).isChecked() if hasattr(self, "action_sb_aria2") else False
        self.action_sb_aria2 = QAction(self.tr("&Aria2 Status"), self)
        self.action_sb_aria2.setCheckable(True)
        self.action_sb_aria2.setChecked(prev_aria2)
        self.action_sb_aria2.triggered.connect(self._on_status_bar_child_toggled)
        self.status_bar_menu.addAction(self.action_sb_aria2)

        prev_ipc = getattr(self, "action_sb_ipc", None).isChecked() if hasattr(self, "action_sb_ipc") else False
        self.action_sb_ipc = QAction(self.tr("&IPC Status"), self)
        self.action_sb_ipc.setCheckable(True)
        self.action_sb_ipc.setChecked(prev_ipc)
        self.action_sb_ipc.triggered.connect(self._on_status_bar_child_toggled)
        self.status_bar_menu.addAction(self.action_sb_ipc)

        prev_media = getattr(self, "action_sb_media", None).isChecked() if hasattr(self, "action_sb_media") else True
        self.action_sb_media = QAction(self.tr("&Media Status"), self)
        self.action_sb_media.setCheckable(True)
        self.action_sb_media.setChecked(prev_media)
        self.action_sb_media.triggered.connect(self._on_status_bar_child_toggled)
        self.status_bar_menu.addAction(self.action_sb_media)

        prev_speed = getattr(self, "action_sb_speed", None).isChecked() if hasattr(self, "action_sb_speed") else False
        self.action_sb_speed = QAction(self.tr("&Speed"), self)
        self.action_sb_speed.setCheckable(True)
        self.action_sb_speed.setChecked(prev_speed)
        self.action_sb_speed.triggered.connect(self._on_status_bar_child_toggled)
        self.status_bar_menu.addAction(self.action_sb_speed)

        prev_ip = getattr(self, "action_sb_public_ip", None).isChecked() if hasattr(self, "action_sb_public_ip") else False
        self.action_sb_public_ip = QAction(self.tr("&Public IP"), self)
        self.action_sb_public_ip.setCheckable(True)
        self.action_sb_public_ip.setChecked(prev_ip)
        self.action_sb_public_ip.triggered.connect(self._on_status_bar_child_toggled)
        self.status_bar_menu.addAction(self.action_sb_public_ip)

        prev_proxy = getattr(self, "action_sb_proxy", None).isChecked() if hasattr(self, "action_sb_proxy") else False
        self.action_sb_proxy = QAction(self.tr("&Proxy Status"), self)
        self.action_sb_proxy.setCheckable(True)
        self.action_sb_proxy.setChecked(prev_proxy)
        self.action_sb_proxy.triggered.connect(self._on_status_bar_child_toggled)
        self.status_bar_menu.addAction(self.action_sb_proxy)

        self.action_toolbar_toggle = QAction(self.tr("&Toolbar"), self)
        self.action_toolbar_toggle.setCheckable(True)
        self.action_toolbar_toggle.setChecked(True)
        self.action_toolbar_toggle.triggered.connect(self._on_toolbar_toggled)
        view_menu.addAction(self.action_toolbar_toggle)

        self.action_hide_categories = QAction(self.tr("&Hide left panel"), self)
        self.action_hide_categories.setCheckable(True)
        self.action_hide_categories.setChecked(getattr(self, "_categories_hidden", False))
        self.action_hide_categories.setEnabled(True)
        self.action_hide_categories.triggered.connect(self.toggle_hide_categories)
        view_menu.addAction(self.action_hide_categories)

        self.action_data_usage_toggle = QAction(self.tr("&Data usage summary"), self)
        self.action_data_usage_toggle.setCheckable(True)
        self.action_data_usage_toggle.setChecked(False)
        self.action_data_usage_toggle.triggered.connect(self.toggle_data_usage)
        view_menu.addAction(self.action_data_usage_toggle)

        # 5. Help
        help_menu = menu_bar.addMenu(self.tr("&Help"))
        self.action_homepage = QAction(self.tr("BDM &Homepage"), self)
        self.action_homepage.triggered.connect(lambda: QDesktopServices.openUrl(QUrl("https://zihad.com.bd/bengal-download-manager")))
        help_menu.addAction(self.action_homepage)

        self.action_bug_report = QAction(self.tr("&File bug report"), self)
        self.action_bug_report.triggered.connect(lambda: QDesktopServices.openUrl(QUrl("https://github.com/tazihad/bengal-download-manager/issues")))
        help_menu.addAction(self.action_bug_report)

        # Browser Extension submenu (Firefox & Chromium-based browsers)
        ext_menu = help_menu.addMenu(self.tr("&Browser Extension"))

        ext_firefox = QAction(self.tr("&Firefox Add-ons Store"), self)
        ext_firefox.triggered.connect(lambda: QDesktopServices.openUrl(QUrl("https://addons.mozilla.org/en-US/firefox/addon/bengal-dm-integration-module")))
        ext_menu.addAction(ext_firefox)

        ext_chromium = QAction(self.tr("&Chromium / Chrome (GitHub Releases)"), self)
        ext_chromium.triggered.connect(lambda: QDesktopServices.openUrl(QUrl("https://github.com/tazihad/bengal-download-manager/releases")))
        ext_menu.addAction(ext_chromium)

        ext_chrome_store = QAction(self.tr("&Chrome Web Store"), self)
        ext_chrome_store.triggered.connect(lambda: QDesktopServices.openUrl(QUrl("https://chromewebstore.google.com/detail/bengal-dm-connector/maabnenhophnabkehjgdaidaglneocbi")))
        ext_menu.addAction(ext_chrome_store)

        ext_edge_store = QAction(self.tr("&Edge Add-ons Store"), self)
        ext_edge_store.triggered.connect(lambda: QDesktopServices.openUrl(QUrl("https://microsoftedge.microsoft.com/addons/detail/bengal-dm-connector/omnmodiiakocdfgeihfgcdabifjpkekk")))
        ext_menu.addAction(ext_edge_store)

        help_menu.addSeparator()

        about_action = QAction(self.tr("&About Bengal DM"), self)
        about_action.triggered.connect(self.show_about)
        help_menu.addAction(about_action)

    def is_dark_theme(self) -> bool:
        theme = getattr(self, "settings", {}).get("theme", "BDM Auto (Default)")
        theme_lower = str(theme).lower()
        if "light" in theme_lower:
            return False
        if any(d in theme_lower for d in ("dark", "dracula", "nord", "obsidian")):
            return True
        app = QApplication.instance()
        if app:
            pal = app.palette()
            return pal.color(QPalette.ColorRole.Window).value() < 128
        return True

    def get_toolbar_stylesheet(self) -> str:
        app = QApplication.instance()
        pal = app.palette() if app else self.palette()
        hover_bg = ensure_hover_surface(pal.color(QPalette.ColorRole.Window))
        hover_text = ensure_control_contrast(
            pal.color(QPalette.ColorRole.WindowText),
            hover_bg,
            min_contrast=4.5,
        )
        hover_border = ensure_control_contrast(
            pal.color(QPalette.ColorRole.Link),
            hover_bg,
        )
        return f"""
            QToolBar {{
                background-color: palette(window);
                border: none;
                spacing: 3px;
                padding: 2px 4px;
            }}
            QToolButton {{
                color: palette(window-text);
                background-color: transparent;
                border: 1px solid transparent;
                border-radius: 5px;
                padding: 4px 6px;
                font-weight: normal;
                opacity: 1.0;
            }}
            QToolButton:hover {{
                color: {hover_text.name()};
                background-color: {hover_bg.name()};
                border: 1px solid {hover_border.name()};
                font-weight: bold;
                opacity: 1.0;
            }}
            QToolButton:pressed {{
                background-color: palette(highlight);
                color: palette(highlighted-text);
                border: 1px solid palette(highlight);
                font-weight: bold;
            }}
            QToolButton:disabled {{
                opacity: 0.30;
                background-color: transparent;
                border: 1px solid transparent;
            }}
        """

    def setup_toolbar(self):
        toolbar = self.findChild(QToolBar, "MainToolbar")
        if toolbar is None:
            toolbar = QToolBar("Main Toolbar", self)
            toolbar.setObjectName("MainToolbar")
            self.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)
        else:
            for action in toolbar.actions():
                toolbar.removeAction(action)
        self.toolbar = toolbar

        toolbar.setMovable(False)
        toolbar.setContextMenuPolicy(Qt.ContextMenuPolicy.PreventContextMenu)
        toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        toolbar.setIconSize(QSize(24, 24))
        toolbar.setStyleSheet(self.get_toolbar_stylesheet())

        toolbar.addAction(self.action_add_url)
        toolbar.addAction(self.action_resume)
        toolbar.addAction(self.action_stop)
        toolbar.addAction(self.action_stop_all)
        toolbar.addAction(self.action_delete) 
        toolbar.addAction(self.action_clear)
        toolbar.addAction(self.action_scheduler)
        toolbar.addAction(self.action_grabber)
        toolbar.addAction(self.action_options)
        toolbar.addAction(self.action_media_downloader)

        self.toolbar_hover_filter = ToolbarHoverFilter(self)
        for child in toolbar.findChildren(QToolButton):
            child.installEventFilter(self.toolbar_hover_filter)

    def setup_central_widget(self):
        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.category_tree = QTreeWidget()
        self.category_tree.setMouseTracking(True)
        self.category_tree.viewport().setMouseTracking(True)
        self.category_tree.setItemDelegate(SidebarItemDelegate(self.category_tree))
        self.category_tree.setHeaderHidden(True)
        self.category_tree.setRootIsDecorated(False)
        self.category_tree.setIconSize(QSize(18, 18))
        self.category_tree.setIndentation(10)
        self.category_tree.setAnimated(True)
        self.category_tree.itemClicked.connect(self.filter_downloads)
        self.category_tree.setExpandsOnDoubleClick(False)
        self.category_tree.itemDoubleClicked.connect(self._sidebar_item_double_clicked)

        self.category_tree.setStyleSheet("""
            QTreeWidget {
                show-decoration-selected: 0;
                font-size: 13px;
                font-weight: 500;
                padding: 4px 2px;
                border: none;
                outline: 0;
                background-color: palette(base);
                color: palette(window-text);
            }
            QTreeWidget::item {
                height: 26px;
                padding: 2px 8px;
                margin: 1px 2px;
                border-radius: 4px;
                color: palette(window-text);
            }
            QTreeWidget::item:focus {
                outline: none;
                border: none;
            }
            QTreeWidget::item:hover {
                background-color: palette(highlight);
                color: palette(highlighted-text);
            }
            QTreeWidget::item:selected {
                background-color: palette(highlight);
                color: palette(highlighted-text);
                font-weight: 600;
            }
            QTreeWidget::item:disabled {
                background: transparent;
                background-color: transparent;
                color: palette(placeholder-text);
            }
            QTreeWidget::branch {
                background: transparent;
                background-color: transparent;
                border: none;
                outline: none;
            }
            QTreeWidget::branch:selected,
            QTreeWidget::branch:selected:active,
            QTreeWidget::branch:selected:inactive,
            QTreeWidget::branch:hover {
                background: transparent;
                background-color: transparent;
            }
        """)

        def make_section_header(title: str, tooltip: str = ""):
            header_item = QTreeWidgetItem(self.category_tree, [title])
            header_item.setFlags(Qt.ItemFlag.NoItemFlags)  # Non-selectable, non-interactive
            header_item.setData(0, Qt.ItemDataRole.UserRole, "header")
            header_font = QFont(self.font())
            header_font.setPointSize(8)
            header_font.setBold(True)
            header_item.setFont(0, header_font)
            if tooltip:
                header_item.setToolTip(0, tooltip)
            return header_item

        # 1. Categories Section Header
        self.header_categories = make_section_header(self.tr("Categories"), self.tr("Download categories"))

        self.all_downloads_header = QTreeWidgetItem(self.category_tree, [self.tr("All Downloads")])
        all_downloads = self.all_downloads_header
        all_downloads.setIcon(0, get_themed_icon("all_downloads"))
        all_downloads.setData(0, Qt.ItemDataRole.UserRole + 1, "All Downloads")
        all_downloads.setToolTip(0, self.tr("Show all downloads regardless of category or status"))
        all_downloads.setExpanded(True)


        cat_items = [
            ("Compressed", self.tr("Compressed"), get_themed_icon("compressed"), self.tr("Filter downloads in Compressed category")),
            ("Documents", self.tr("Documents"), get_themed_icon("documents"), self.tr("Filter downloads in Documents category")),
            ("Music", self.tr("Music"), get_themed_icon("music"), self.tr("Filter downloads in Music category")),
            ("Programs", self.tr("Programs"), get_themed_icon("programs"), self.tr("Filter downloads in Programs category")),
            ("Video", self.tr("Video"), get_themed_icon("video"), self.tr("Filter downloads in Video category")),
        ]
        for cat_key, cat_display, cat_icon, cat_tip in cat_items:
            child = QTreeWidgetItem(all_downloads, [cat_display])
            child.setIcon(0, cat_icon)
            child.setData(0, Qt.ItemDataRole.UserRole + 1, cat_key)
            child.setToolTip(0, cat_tip)

        # 2. Status Section Header
        self.header_status = make_section_header(self.tr("Status"), self.tr("Filter by download status"))

        self.item_unfinished = QTreeWidgetItem(self.category_tree, [self.tr("Incomplete")])
        item_unfinished = self.item_unfinished
        item_unfinished.setIcon(0, get_themed_icon("unfinished"))
        item_unfinished.setData(0, Qt.ItemDataRole.UserRole + 1, "Incomplete")
        item_unfinished.setToolTip(0, self.tr("Show active, paused, or pending downloads"))

        self.item_finished = QTreeWidgetItem(self.category_tree, [self.tr("Finished")])
        item_finished = self.item_finished
        item_finished.setIcon(0, get_themed_icon("finished"))
        item_finished.setData(0, Qt.ItemDataRole.UserRole + 1, "Finished")
        item_finished.setToolTip(0, self.tr("Show completed downloads"))

        # 3. Schedule Section Header
        self.header_schedule = make_section_header(self.tr("Schedule"), self.tr("Download scheduler and queues"))

        self.queues_header = QTreeWidgetItem(self.category_tree, [self.tr("Queues")])
        self.queues_header.setIcon(0, get_themed_icon("scheduler"))
        self.queues_header.setData(0, Qt.ItemDataRole.UserRole + 1, "Queues")
        self.queues_header.setToolTip(0, self.tr("Download queues and scheduler"))
        self.queues_header.setExpanded(True)

        from core.queue_manager import QueueManager, DEFAULT_QUEUES, make_default_queue, _make_default_queue
        self.queue_manager = QueueManager(active_count_provider=self._get_active_count_for_queue, auto_start_timer=False, parent=self)
        self.queue_manager.queueStartRequested.connect(lambda q_name, max_c: self._start_queue_downloads(q_name, max_concurrent=max_c, show_dialog=False))
        self.queue_manager.queueStopRequested.connect(self._stop_queue_downloads)
        self._queues_data = self.queue_manager._queues
        for q in self._queues_data:
            q["daily_days"] = list(q.get("daily_days", [True, True, True, True, True, True, True]))
        self._sidebar_queue_names = []
        for q in self._queues_data:
            q_name = q["name"]
            display_q = self.tr("Main download queue") if q_name == "Main download queue" else (self.tr("Synchronization queue") if q_name == "Synchronization queue" else self.tr(q_name))
            child = QTreeWidgetItem(self.queues_header, [display_q])
            child.setIcon(0, get_themed_icon("scheduler"))
            child.setToolTip(0, self.tr("Queue: %1").replace("%1", display_q))
            child.setData(0, Qt.ItemDataRole.UserRole, "queue")
            child.setData(0, Qt.ItemDataRole.UserRole + 1, q_name)
            self._sidebar_queue_names.append(q["name"])

        self.category_tree.setCurrentItem(all_downloads)

        # Enable right-click context menu on the category tree for queue items
        self.category_tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.category_tree.customContextMenuRequested.connect(self._show_sidebar_context_menu)
        
        self.download_table = QTableWidget()
        self.download_table.setWordWrap(False)
        self.download_table.setTextElideMode(Qt.TextElideMode.ElideRight)
        from ui.delegates import NoFocusTableDelegate
        self._default_table_delegate = NoFocusTableDelegate(self.download_table)
        self.download_table.setItemDelegate(self._default_table_delegate)
        self.table_style = "classic"
        self.download_table.setIconSize(QSize(16, 16))
        self.download_table.setColumnCount(7)
        self.download_table.verticalHeader().setVisible(False)
        
        # Ensure row selection is correctly set up
        self.download_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.download_table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.download_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.download_table.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.download_table.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)

        # Install event filter to clear selection on empty area click
        self.empty_area_filter = EmptyAreaClickFilter(self.download_table, self)
        self.download_table.installEventFilter(self.empty_area_filter)
        self.download_table.viewport().installEventFilter(self.empty_area_filter)

        # Remove focus rectangle on selection and adapt text color to palette
        self.download_table.setStyleSheet("""
            QTableWidget {
                selection-color: palette(highlighted-text);
                selection-background-color: palette(highlight);
                outline: 0;
            }
            QTableWidget::item:selected, QTableWidget::item:selected:active, QTableWidget::item:selected:!active {
                color: palette(highlighted-text);
                background-color: palette(highlight);
                outline: 0;
                border: none;
            }
            QTableWidget::item:focus { 
                border: none; 
                outline: 0; 
            }
            QHeaderView::section {
                font-weight: normal;
            }
        """)

        self.download_table.itemSelectionChanged.connect(self.update_ui_states)
        
        self.download_table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.download_table.customContextMenuRequested.connect(self.show_context_menu)
        self.download_table.cellDoubleClicked.connect(self._on_table_cell_double_clicked)
        
        header_labels_info = [
            ("File Name", "Name of the downloaded file"),
            ("Size", "Total file size"),
            ("Status", "Current download status and percentage"),
            ("Time Left", "Estimated time remaining until completion"),
            ("Transfer Rate", "Current download transfer speed"),
            ("Last Try", "Timestamp of the last download attempt"),
            ("Date Added", "Timestamp when the download was added")
        ]
        self.download_table.setHorizontalHeaderLabels([self.tr(h[0]) for h in header_labels_info])
        header = self.download_table.horizontalHeader()
        for idx, (_, tooltip) in enumerate(header_labels_info):
            item = self.download_table.horizontalHeaderItem(idx)
            if item:
                item.setToolTip(self.tr(tooltip))
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setHighlightSections(False)
        
        # Enable column customization features
        header.setSectionsMovable(True)
        header.setSectionsClickable(True)
        header.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        header.customContextMenuRequested.connect(self.show_header_context_menu)
        header.sortIndicatorChanged.connect(self._on_table_sort_indicator_changed)

        # Change resize mode to Interactive for all columns
        for i in range(self.download_table.columnCount()):
            header.setSectionResizeMode(i, QHeaderView.ResizeMode.Interactive)

        # Left panel sidebar container with categories and data usage summary
        self.left_panel_container = QWidget()
        self.left_panel_container.setObjectName("leftPanelContainer")
        self.left_panel_container.setMinimumWidth(180)
        left_layout = QVBoxLayout(self.left_panel_container)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(0)
        left_layout.addWidget(self.category_tree, 1)

        self.data_usage_widget = DataUsageWidget(self.left_panel_container)
        self.data_usage_widget.setVisible(False)
        left_layout.addWidget(self.data_usage_widget, 0)

        # Right pane: vertical splitter with download_table on top and collapsible details_panel at bottom
        self.details_panel = DetailsPanel(self)
        self.details_panel.setVisible(False)
        self.details_panel.close_requested.connect(self.hide_details_panel)
        self.details_panel.tab_changed.connect(lambda *_: self.save_settings() if hasattr(self, "save_settings") else None)

        self.table_details_splitter = QSplitter(Qt.Orientation.Vertical)
        self.table_details_splitter.setObjectName("tableDetailsSplitter")
        self.table_details_splitter.setStyleSheet("""
            QSplitter#tableDetailsSplitter::handle:vertical {
                height: 4px;
                background-color: palette(mid);
            }
            QSplitter#tableDetailsSplitter::handle:vertical:hover {
                background-color: palette(highlight);
            }
        """)
        self.table_details_splitter.addWidget(self.download_table)
        self.table_details_splitter.addWidget(self.details_panel)
        self.table_details_splitter.setCollapsible(0, False)
        self.table_details_splitter.setCollapsible(1, False)
        self.table_details_splitter.splitterMoved.connect(self._on_table_details_splitter_moved)

        self.splitter = splitter
        splitter.addWidget(self.left_panel_container)
        splitter.addWidget(self.table_details_splitter)
        splitter.setSizes([230, 770])
        splitter.setCollapsible(0, False)

        # 4px Left and Right padding container matching toolbar color palette (palette(window))
        # 4px Bottom padding when status bar is unchecked/hidden
        self.central_container = QWidget()
        self.central_container.setObjectName("centralContainer")
        self.central_container.setStyleSheet("""
            QWidget#centralContainer {
                background-color: palette(window);
            }
        """)
        central_layout = QHBoxLayout(self.central_container)
        bottom_margin = 0 if (not hasattr(self, "action_status_bar_toggle") or not self.action_status_bar_toggle or self.action_status_bar_toggle.isChecked()) else 4
        central_layout.setContentsMargins(4, 0, 4, bottom_margin)
        central_layout.setSpacing(0)
        central_layout.addWidget(splitter)
        self.setCentralWidget(self.central_container)


    def setup_status_bar(self):
        status_bar = self.statusBar()
        status_bar.setSizeGripEnabled(False)
        if status_bar.layout():
            status_bar.layout().setSpacing(3)
        status_bar.setStyleSheet("""
            QStatusBar {
                background-color: palette(window);
                color: palette(window-text);
                border-top: 1px solid palette(mid);
                min-height: 26px;
                max-height: 26px;
                font-size: 11px;
                padding: 0px 4px;
            }
            QStatusBar::item {
                border: none;
            }
            QStatusBar QToolTip, QToolTip {
                background-color: palette(alternate-base);
                color: palette(window-text);
                border: 1px solid palette(mid);
                padding: 4px 6px;
                border-radius: 4px;
                font-size: 11px;
            }
        """)

        tnum_font = QFont(self.font())
        tnum_font.setPointSize(9)
        tnum_font.setFeature(QFont.Tag.fromString('tnum'), 1)

        # 1. Item Selection Status (Left, stretchable)
        self.status_items_label = QLabel("0 items", self)
        self.status_items_label.setFont(tnum_font)
        self.status_items_label.setStyleSheet("color: palette(window-text); padding: 0px 3px;")
        status_bar.addWidget(self.status_items_label, 1)

        # Permanent widgets (Right): Speed, Aria2 Status, IPC Status, Public IP, Memory
        def create_sep():
            sep = QLabel("│", self)
            sep.setStyleSheet("color: palette(mid); padding: 0px 1px;")
            return sep

        # 1. Speed Status
        self.sep_speed = create_sep()
        self.status_speed_label = QLabel("Speed: 0 B/s", self)
        self.status_speed_label.setFont(tnum_font)
        self.status_speed_label.setStyleSheet("color: palette(window-text); padding: 0px 3px;")
        self.status_speed_label.setToolTip("Total Transfer Rate")
        status_bar.addPermanentWidget(self.sep_speed)
        status_bar.addPermanentWidget(self.status_speed_label)

        # 2. Aria2 Status
        self.sep_aria2 = create_sep()
        self.status_aria2_label = QLabel("● Aria2: Ready", self)
        self.status_aria2_label.setFont(tnum_font)
        self.status_aria2_label.setStyleSheet("color: palette(window-text); padding: 0px 3px;")
        self.status_aria2_label.setToolTip("Aria2 RPC Status")
        status_bar.addPermanentWidget(self.sep_aria2)
        status_bar.addPermanentWidget(self.status_aria2_label)

        # 3. IPC Status
        self.sep_ipc = create_sep()
        self.status_ipc_label = QLabel("● IPC: Ready", self)
        self.status_ipc_label.setFont(tnum_font)
        self.status_ipc_label.setStyleSheet("color: palette(window-text); padding: 0px 3px;")
        self.status_ipc_label.setToolTip("Browser Extension IPC Status")
        status_bar.addPermanentWidget(self.sep_ipc)
        status_bar.addPermanentWidget(self.status_ipc_label)

        # 4. Media Background / Engine Status
        self.sep_media = create_sep()
        self.status_media_label = QLabel("● Media: Ready", self)
        self.status_media_label.setFont(tnum_font)
        self.status_media_label.setStyleSheet("color: palette(window-text); padding: 0px 3px;")
        self.status_media_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.status_media_label.setToolTip("Media Status (Click to open Media Downloader)")
        self.status_media_label.mousePressEvent = self._on_media_status_clicked
        self._media_status_active = False
        status_bar.addPermanentWidget(self.sep_media)
        status_bar.addPermanentWidget(self.status_media_label)

        # 5. Public IP Status
        self.sep_public_ip = create_sep()
        self.status_public_ip_label = QLabel("IP: Detecting...", self)
        self.status_public_ip_label.setFont(tnum_font)
        self.status_public_ip_label.setStyleSheet("color: palette(window-text); padding: 0px 3px;")
        self.status_public_ip_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.status_public_ip_label.setToolTip("Public IP Address (Click to copy)")
        self.status_public_ip_label.mousePressEvent = self._on_public_ip_clicked
        status_bar.addPermanentWidget(self.sep_public_ip)
        status_bar.addPermanentWidget(self.status_public_ip_label)

        # 6. Proxy Status
        self.sep_proxy = create_sep()
        self.status_proxy_label = QLabel("Proxy: Direct", self)
        self.status_proxy_label.setFont(tnum_font)
        self.status_proxy_label.setStyleSheet("color: palette(window-text); padding: 0px 3px;")
        self.status_proxy_label.setCursor(Qt.CursorShape.PointingHandCursor)
        self.status_proxy_label.setToolTip("Proxy Status (Click to configure)")
        self.status_proxy_label.mousePressEvent = self._on_proxy_status_clicked
        status_bar.addPermanentWidget(self.sep_proxy)
        status_bar.addPermanentWidget(self.status_proxy_label)

        # 7. Memory Status
        self.sep_memory = create_sep()
        self.status_memory_label = QLabel("Memory: 0 B", self)
        self.status_memory_label.setFont(tnum_font)
        self.status_memory_label.setStyleSheet("color: palette(window-text); padding: 0px 3px;")
        self.status_memory_label.setToolTip("Application Memory Usage (Resident Set Size)")
        status_bar.addPermanentWidget(self.sep_memory)
        status_bar.addPermanentWidget(self.status_memory_label)

        # 8. Details Toggle (Bottom Right Button)
        self.sep_details = create_sep()
        status_bar.addPermanentWidget(self.sep_details)
        self.btn_details_toggle = DetailsToggleButton(self)
        self.btn_details_toggle.clicked.connect(self.toggle_details_panel)
        status_bar.addPermanentWidget(self.btn_details_toggle)

        # Enable right-click context menu on status bar
        status_bar.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        status_bar.customContextMenuRequested.connect(self._show_status_bar_context_menu)

        # Connect video thumbnail generation updates
        try:
            from core.video_thumbnail import VideoThumbnailManager
            VideoThumbnailManager.instance().thumbnail_ready.connect(self._on_video_thumbnail_ready)
        except Exception:
            pass

        self._update_status_bar_visibility()
        self.update_status_bar()

    def _on_video_thumbnail_ready(self, filepath: str, thumb_path: str):
        """Called when video thumbnail is generated or downloaded."""
        if not hasattr(self, "download_table") or not self.download_table:
            return
        norm_fp = os.path.normpath(os.path.abspath(filepath))
        # Repaint download table row for this video
        for r in range(self.download_table.rowCount()):
            item = self.download_table.item(r, 0)
            if item:
                item_fp = item.data(Qt.ItemDataRole.UserRole + 1)
                if item_fp and os.path.normpath(os.path.abspath(str(item_fp))) == norm_fp:
                    self.download_table.update(self.download_table.model().index(r, 0))
                    break
        # Update details panel if this video is currently selected
        if hasattr(self, "details_panel") and self.details_panel and self.details_panel.isVisible():
            sel_row = self.download_table.currentRow()
            if sel_row >= 0:
                item = self.download_table.item(sel_row, 0)
                if item:
                    item_fp = item.data(Qt.ItemDataRole.UserRole + 1)
                    if item_fp and os.path.normpath(os.path.abspath(str(item_fp))) == norm_fp:
                        self.update_details_panel()

    def _update_status_bar_visibility(self):
        """Shows or hides status bar widgets and separators according to user preferences."""
        items = [
            (getattr(self, "status_speed_label", None), getattr(self, "sep_speed", None), self.action_sb_speed.isChecked() if hasattr(self, "action_sb_speed") else False),
            (getattr(self, "status_aria2_label", None), getattr(self, "sep_aria2", None), self.action_sb_aria2.isChecked() if hasattr(self, "action_sb_aria2") else False),
            (getattr(self, "status_ipc_label", None), getattr(self, "sep_ipc", None), self.action_sb_ipc.isChecked() if hasattr(self, "action_sb_ipc") else False),
            (getattr(self, "status_media_label", None), getattr(self, "sep_media", None), self.action_sb_media.isChecked() if hasattr(self, "action_sb_media") else True),
            (getattr(self, "status_public_ip_label", None), getattr(self, "sep_public_ip", None), self.action_sb_public_ip.isChecked() if hasattr(self, "action_sb_public_ip") else False),
            (getattr(self, "status_proxy_label", None), getattr(self, "sep_proxy", None), self.action_sb_proxy.isChecked() if hasattr(self, "action_sb_proxy") else False),
            (getattr(self, "status_memory_label", None), getattr(self, "sep_memory", None), self.action_sb_memory.isChecked() if hasattr(self, "action_sb_memory") else True),
        ]

        first_visible = True
        for lbl, sep, is_visible in items:
            if lbl:
                lbl.setVisible(is_visible)
            if sep:
                if is_visible:
                    sep.setVisible(not first_visible)
                    first_visible = False
                else:
                    sep.setVisible(False)

    def _on_status_bar_child_toggled(self):
        self._update_status_bar_visibility()
        if hasattr(self, "action_sb_public_ip") and self.action_sb_public_ip.isChecked():
            self.fetch_public_ip_async()
        if hasattr(self, "action_sb_proxy") and self.action_sb_proxy.isChecked():
            self.update_status_bar_proxy()
        if hasattr(self, "action_sb_media") and self.action_sb_media.isChecked():
            self.update_status_bar_media()
        if hasattr(self, "save_settings"):
            self.save_settings()

    def _show_status_bar_context_menu(self, pos):
        if hasattr(self, "status_bar_menu") and self.status_bar_menu:
            self.status_bar_menu.exec(self.statusBar().mapToGlobal(pos))

    def _on_sort_action_triggered(self, col_idx: int):
        header = self.download_table.horizontalHeader()
        curr_col = header.sortIndicatorSection()
        curr_order = header.sortIndicatorOrder()
        if curr_col == col_idx:
            new_order = Qt.SortOrder.DescendingOrder if curr_order == Qt.SortOrder.AscendingOrder else Qt.SortOrder.AscendingOrder
        else:
            new_order = Qt.SortOrder.AscendingOrder
        self.download_table.sortItems(col_idx, new_order)
        if hasattr(self, "sort_actions") and col_idx in self.sort_actions:
            self.sort_actions[col_idx].setChecked(True)

    def _on_table_sort_indicator_changed(self, logical_index: int, order: Qt.SortOrder):
        if hasattr(self, "sort_actions") and logical_index in self.sort_actions:
            self.sort_actions[logical_index].setChecked(True)

    def update_status_bar_items(self):
        if not hasattr(self, "status_items_label") or not hasattr(self, "download_table"):
            return
        total_rows = self.download_table.rowCount()
        selected_rows = set(item.row() for item in self.download_table.selectedItems())
        sel_count = len(selected_rows)

        visible_rows = 0
        for r in range(total_rows):
            if not self.download_table.isRowHidden(r):
                visible_rows += 1

        if total_rows == 0:
            self.status_items_label.setText("0 items")
            self.status_items_label.setToolTip("No downloads in list")
        elif sel_count == 0:
            unit = "item" if total_rows == 1 else "items"
            if visible_rows < total_rows:
                self.status_items_label.setText(f"{visible_rows} of {total_rows} {unit}")
                self.status_items_label.setToolTip(f"{visible_rows} visible ({total_rows} total downloads)")
            else:
                self.status_items_label.setText(f"{total_rows} {unit}")
                self.status_items_label.setToolTip(f"{total_rows} total downloads")
        else:
            unit = "item" if total_rows == 1 else "items"
            self.status_items_label.setText(f"Selected: {sel_count} of {total_rows} {unit}")
            tot_bytes = 0
            for r in selected_rows:
                size_item = self.download_table.item(r, 1)
                if size_item:
                    tot_bytes += parse_size_to_bytes(size_item.text())
            size_str = f" — Total size: {format_bytes(tot_bytes)}" if tot_bytes > 0 else ""
            self.status_items_label.setToolTip(f"{sel_count} of {total_rows} {unit} selected{size_str}")

        self.update_details_panel_selection()

    def update_status_bar_speed(self):
        if hasattr(self, "download_controller") and self.download_controller:
            total_speed = self.download_controller.get_total_speed()
            active_count = self.download_controller.get_active_count()
        else:
            total_speed = sum(self.active_speeds.values()) if hasattr(self, "active_speeds") and self.active_speeds else 0.0
            active_count = len(self.active_speeds) if hasattr(self, "active_speeds") else 0

        # Update status bar speed label
        if hasattr(self, "status_speed_label") and self.status_speed_label:
            speed_str = f"Speed: {format_bytes(total_speed)}/s" if total_speed > 0 else "Speed: 0 B/s"
            if self.status_speed_label.text() != speed_str:
                self.status_speed_label.setText(speed_str)
                plural = "downloads" if active_count != 1 else "download"
                self.status_speed_label.setToolTip(f"Total Transfer Rate: {speed_str} ({active_count} active {plural})")

        # Immediately update Data Usage Widget speed and active count in sync with download status
        if hasattr(self, "data_usage_widget") and self.data_usage_widget and hasattr(self.data_usage_widget, "update_live_speed"):
            self.data_usage_widget.update_live_speed(total_speed, active_count)

        # Update Tray Icon ToolTip
        if hasattr(self, "tray_icon") and self.tray_icon:
            try:
                if total_speed > 0:
                    plural = "downloads" if active_count != 1 else "download"
                    self.tray_icon.setToolTip(f"Bengal Download Manager\n{format_bytes(total_speed)}/s — {active_count} active {plural}")
                elif active_count > 0:
                    plural = "downloads" if active_count != 1 else "download"
                    self.tray_icon.setToolTip(f"Bengal Download Manager\nConnecting... ({active_count} active {plural})")
                else:
                    self.tray_icon.setToolTip("Bengal Download Manager")
            except Exception:
                pass

    def update_status_bar_aria2(self):
        if not hasattr(self, "status_aria2_label"):
            return
        try:
            if sip.isdeleted(self.status_aria2_label):
                return
        except Exception:
            return
        from core.aria2_daemon import get_aria2_daemon_manager
        mgr = getattr(self, "aria2_daemon_manager", None) or get_aria2_daemon_manager()
        is_running = mgr.is_running()
        pid = mgr.pid
        port = mgr.port

        if is_running:
            pid_info = f", PID {pid}" if pid else ""
            self.status_aria2_label.setText("● Aria2: Connected")
            self.status_aria2_label.setStyleSheet("color: #2ecc71; font-weight: 500; padding: 0px 3px;")
            self.status_aria2_label.setToolTip(f"Aria2 RPC Engine: Connected (Port {port}{pid_info})")
        else:
            self.status_aria2_label.setText("● Aria2: Stopped")
            self.status_aria2_label.setStyleSheet("color: #e74c3c; font-weight: 500; padding: 0px 3px;")
            self.status_aria2_label.setToolTip(f"Aria2 RPC Engine: Stopped (Port {port})")

    def update_status_bar_ipc(self):
        if not hasattr(self, "status_ipc_label"):
            return
        is_running = False
        try:
            from core.services.ipc_service import get_ipc_port
            port = getattr(self.listener_thread, "port", None) or get_ipc_port()
        except Exception:
            port = 56900

        is_running = bool(hasattr(self, "listener_thread") and self.listener_thread and self.listener_thread.isRunning())

        if is_running:
            self.status_ipc_label.setText("● IPC: Active")
            self.status_ipc_label.setStyleSheet("color: #2ecc71; font-weight: 500; padding: 0px 3px;")
            self.status_ipc_label.setToolTip(f"Browser Extension IPC Listener: Active (Port {port})")
        else:
            self.status_ipc_label.setText("● IPC: Stopped")
            self.status_ipc_label.setStyleSheet("color: #e74c3c; font-weight: 500; padding: 0px 3px;")
            self.status_ipc_label.setToolTip(f"Browser Extension IPC Listener: Stopped (Port {port})")

    def update_status_bar_media(self):
        """Updates the media background download and engine status bar indicator."""
        if not hasattr(self, "status_media_label"):
            return

        # 1. First priority: active background/foreground media downloads
        active_media = []
        if hasattr(self, "active_downloads") and self.active_downloads:
            try:
                from core.media_downloader import YtDlpDownloadWorker
                for key in list(self.active_downloads.keys()):
                    worker = None
                    if hasattr(self.active_downloads, "get_worker"):
                        worker = self.active_downloads.get_worker(key)
                    else:
                        entry = self.active_downloads.get(key)
                        worker = getattr(entry, "worker", entry)

                    if isinstance(worker, YtDlpDownloadWorker) and worker.isRunning():
                        cur = getattr(worker, "current_bytes", 0)
                        tot = getattr(worker, "total_bytes", 0)
                        pct = int((cur / tot) * 100) if tot > 0 else None
                        speed = 0.0
                        if hasattr(self, "active_speeds") and self.active_speeds:
                            speed = float(self.active_speeds.get(key, 0.0))
                        name = getattr(worker, "filename", "media")
                        active_media.append({
                            "name": name,
                            "pct": pct,
                            "speed": speed,
                            "cur": cur,
                            "tot": tot,
                        })
            except Exception as e:
                logger.debug("[MainWindow] Error querying active media downloads: %s", e)

        if active_media:
            self._media_status_active = True
            count = len(active_media)
            if count == 1:
                item = active_media[0]
                if item["pct"] is not None:
                    label_text = f"● Media: 1 active ({item['pct']}%)"
                else:
                    label_text = "● Media: 1 active"
            else:
                label_text = f"● Media: {count} active"

            self.status_media_label.setText(label_text)
            self.status_media_label.setStyleSheet("color: #3498db; font-weight: 500; padding: 0px 3px;")

            from core.utils import format_bytes
            tooltip_lines = [f"Media Background Downloads ({count} active):"]
            for m in active_media:
                pct_str = f"{m['pct']}%" if m['pct'] is not None else "--%"
                speed_str = format_bytes(m['speed']) + "/s" if m['speed'] > 0 else "0 B/s"
                tooltip_lines.append(f"• {m['name']} — {pct_str} ({speed_str})")
            tooltip_lines.append("\nClick to open Media Downloader")
            self.status_media_label.setToolTip("\n".join(tooltip_lines))
            return

        # 2. Second priority: media engine downloading, checking, or updating
        if getattr(self, "_media_engine_worker", None) and self._media_engine_worker.isRunning():
            self._media_status_active = True
            tool_info = getattr(self, "_media_engine_status", None)
            tool_name = tool_info[0] if tool_info else "Engine"
            display_text = tool_info[1] if tool_info else "Checking..."

            m = re.search(r"([\d.]+)\s*MB\s*/\s*([\d.]+)\s*MB", display_text)
            if m:
                dl = float(m.group(1))
                tot = float(m.group(2))
                pct = int((dl / tot) * 100) if tot > 0 else 0
                label_text = f"● Media: {tool_name} {pct}%"
            elif "MB" in display_text:
                m_dl = re.search(r"([\d.]+)\s*MB", display_text)
                if m_dl:
                    label_text = f"● Media: {tool_name} {m_dl.group(1)}M"
                else:
                    label_text = f"● Media: dl {tool_name}"
            elif "Downloading" in display_text:
                label_text = f"● Media: dl {tool_name}"
            elif "Checking" in display_text:
                label_text = "● Media: Checking..."
            elif "Installing" in display_text or "Extracting" in display_text:
                label_text = f"● Media: {tool_name}..."
            else:
                label_text = f"● Media: {tool_name}..."

            self.status_media_label.setText(label_text)
            self.status_media_label.setStyleSheet("color: #e5a50a; font-weight: 500; padding: 0px 3px;")
            self.status_media_label.setToolTip(f"Media Engine: {display_text}\nClick to open Media Downloader")
            return

        # 3. Third priority: idle media engine state
        self._media_status_active = False
        try:
            from core.media_downloader import YtDlpManager, get_tool_version
            is_ready = YtDlpManager.is_binary_available()
        except Exception:
            is_ready = False

        if is_ready:
            try:
                ver = get_tool_version("yt-dlp", local_only=True)
            except Exception:
                ver = ""
            ver_str = f" ({ver})" if ver else ""
            self.status_media_label.setText("● Media: Ready")
            self.status_media_label.setStyleSheet("color: #2ecc71; font-weight: 500; padding: 0px 3px;")
            self.status_media_label.setToolTip(f"Media Engine: Ready{ver_str}\nClick to open Media Downloader")
        else:
            self.status_media_label.setText("● Media: Missing")
            self.status_media_label.setStyleSheet("color: #e67e22; font-weight: 500; padding: 0px 3px;")
            self.status_media_label.setToolTip("Media Engine: Missing or not installed\nClick to open Media Downloader and install")

    def _on_media_status_clicked(self, event):
        if event and event.button() == Qt.MouseButton.LeftButton:
            self.open_media_downloader(expand_options=bool(getattr(self, "_media_status_active", False)))

    def _expand_media_downloader_options(self, _attempt: int = 0):
        """Click the Media Downloader 3-dot button once the dialog is shown and positioned."""
        dlg = getattr(self, "_media_downloader_dlg", None)
        if dlg is None or not hasattr(dlg, "btn_three_dots") or not MemoryGuard.is_widget_alive(dlg) or dlg.isHidden():
            return
        hub = getattr(dlg, "options_hub", None)
        if hub is not None and hub.isVisible():
            return
        pos = dlg.mapToGlobal(QPoint(0, 0))
        prev_pos = getattr(self, "_media_dlg_last_pos", None)
        self._media_dlg_last_pos = pos
        if _attempt < 12 and (prev_pos is None or prev_pos != pos):
            QTimer.singleShot(30, lambda: self._expand_media_downloader_options(_attempt + 1))
            return
        try:
            dlg.btn_three_dots.click()
        except Exception as e:
            logger.debug("[MainWindow] Failed to expand Media Downloader options hub: %s", e)

    def _check_media_engine_startup(self):
        """Automatically checks for missing media engine tools or updates on application startup."""
        if getattr(self, "is_quitting", False) or getattr(self, "_is_closing", False):
            return
        if "pytest" in sys.modules and not getattr(self, "_force_media_engine_startup_test", False):
            return
        config = load_category_config()
        media_defaults = config.get("media_downloader_defaults", {})
        if not media_defaults.get("auto_update_engine_startup", True):
            return

        self._start_media_engine_check(force_download=True)

    def _start_media_engine_check(self, force_download: bool = True):
        """Spawns background DependencyManagerWorker to verify and download/update media engine."""
        if getattr(self, "_media_engine_worker", None) and self._media_engine_worker.isRunning():
            return
        try:
            from core.media_downloader import DependencyManagerWorker
            self._media_engine_worker = DependencyManagerWorker(force_download=force_download)
            self._media_engine_worker.tool_status_signal.connect(self._on_media_engine_status_updated)
            self._media_engine_worker.all_finished_signal.connect(self._on_media_engine_finished)
            self._media_engine_status = ("yt-dlp", "Checking...", "yellow")
            self.update_status_bar_media()
            self._media_engine_worker.start()
        except Exception as e:
            logger.debug("[MainWindow] Failed to start media engine worker: %s", e)

    def _on_media_engine_status_updated(self, tool_name: str, display_text: str, color_type: str):
        self._media_engine_status = (tool_name, display_text, color_type)
        self.update_status_bar_media()

    def _on_media_engine_finished(self):
        self._media_engine_status = None
        self.update_status_bar_media()

    def fetch_public_ip_async(self, force: bool = False):
        if not hasattr(self, "status_public_ip_label"):
            return
        if hasattr(self, "action_sb_public_ip") and not self.action_sb_public_ip.isChecked():
            return

        now = time.time()
        cached_ip = getattr(self, "_cached_public_ip", None)
        last_fetch = getattr(self, "_last_ip_fetch_time", 0)
        if not force and cached_ip and (now - last_fetch < 600):
            flag = getattr(self, "_cached_public_flag", "🌐")
            country = getattr(self, "_cached_public_country", "")
            self.status_public_ip_label.setText(f"IP: {flag} {cached_ip}")
            tooltip = f"Public IP Address: {cached_ip}"
            if country:
                tooltip += f"\nCountry: {country}"
            tooltip += "\n(Click to copy)"
            self.status_public_ip_label.setToolTip(tooltip)
            return

        if getattr(self, "_ip_worker", None) and self._ip_worker.isRunning():
            return

        from core.services.ip_service import PublicIpWorker
        self._ip_worker = PublicIpWorker(self)
        self._ip_worker.ip_fetched.connect(self._on_public_ip_fetched)
        self._ip_worker.start()

    def _on_public_ip_fetched(self, result):
        if not hasattr(self, "status_public_ip_label"):
            return
        from core.services.ip_service import PublicIpInfo
        if isinstance(result, PublicIpInfo):
            ip = result.ip
            flag = result.flag_emoji or "🌐"
            country = result.country
        elif isinstance(result, str):
            ip = result
            flag = "🌐"
            country = ""
        else:
            ip = ""
            flag = "🌐"
            country = ""

        if ip:
            self._cached_public_ip = ip
            self._cached_public_flag = flag
            self._cached_public_country = country
            self._last_ip_fetch_time = time.time()
            self.status_public_ip_label.setText(f"IP: {flag} {ip}")
            tooltip = f"Public IP Address: {ip}"
            if country:
                tooltip += f"\nCountry: {country}"
            tooltip += "\n(Click to copy)"
            self.status_public_ip_label.setToolTip(tooltip)
        else:
            self.status_public_ip_label.setText("IP: Unavailable")
            self.status_public_ip_label.setToolTip("Public IP: Unable to detect (offline or blocked)")

    def _on_public_ip_clicked(self, event):
        ip = getattr(self, "_cached_public_ip", None)
        if ip:
            cb = QApplication.clipboard()
            if cb:
                cb.setText(ip)
            QToolTip.showText(QCursor.pos(), self.tr("Public IP copied to clipboard!"), self.status_public_ip_label, QRect(), 2000)

    def _on_proxy_status_clicked(self, event):
        self.open_options(target_tab="Proxy / Socks")

    def on_proxy_verified(self, result):
        """Called when OptionsDialog verifies a proxy connection."""
        self._cached_proxy_result = result
        self._last_proxy_check_time = time.time()
        self._render_proxy_status(result)

    def update_status_bar_proxy(self, force: bool = False):
        if not hasattr(self, "status_proxy_label"):
            return
        if hasattr(self, "action_sb_proxy") and not self.action_sb_proxy.isChecked():
            return

        from core.utils import load_proxy_config
        proxy_config = load_proxy_config()
        mode = proxy_config.get("mode", "no_proxy")

        if mode != "manual":
            self.status_proxy_label.setText("Proxy: Direct")
            self.status_proxy_label.setToolTip("Direct connection (No proxy configured)\nClick to configure")
            return

        host = proxy_config.get("host", "").strip()
        if not host:
            self.status_proxy_label.setText("Proxy: Direct")
            self.status_proxy_label.setToolTip("Direct connection (Proxy host is empty)\nClick to configure")
            return

        now = time.time()
        cached = getattr(self, "_cached_proxy_result", None)
        last_check = getattr(self, "_last_proxy_check_time", 0)
        if not force and cached and (now - last_check < 600):
            self._render_proxy_status(cached)
            return

        if getattr(self, "_proxy_sb_worker", None) and self._proxy_sb_worker.isRunning():
            return

        from core.services.proxy_service import ProxyDetectorWorker
        self._proxy_sb_worker = ProxyDetectorWorker(proxy_config, timeout=6.0, parent=self)
        self._proxy_sb_worker.detection_finished.connect(self._on_status_bar_proxy_detected)
        self._proxy_sb_worker.start()

    def _on_status_bar_proxy_detected(self, result):
        self._cached_proxy_result = result
        self._last_proxy_check_time = time.time()
        self._render_proxy_status(result)

    def _render_proxy_status(self, result):
        if not hasattr(self, "status_proxy_label"):
            return
        from core.utils import load_proxy_config
        proxy_config = load_proxy_config()
        ptype = str(proxy_config.get("type", "http")).upper()
        host = proxy_config.get("host", "")
        port = proxy_config.get("port", 8080)

        if result.is_working:
            flag = result.flag_emoji or "🌐"
            ip_display = result.ip if result.ip else "Active"
            self.status_proxy_label.setText(f"Proxy: {flag} {ip_display}")
            country_info = result.country if result.country else "Unknown"
            if result.city:
                country_info = f"{result.city}, {country_info}"
            tooltip = (
                f"Proxy is working\n"
                f"Protocol: {ptype}\n"
                f"Server: {host}:{port}\n"
                f"Public IP: {result.ip}\n"
                f"Country: {country_info}\n"
                f"Click to configure"
            )
            self.status_proxy_label.setToolTip(tooltip)
        else:
            self.status_proxy_label.setText("Proxy: Error")
            self.status_proxy_label.setToolTip(
                f"Proxy connection failed: {result.error_message}\n"
                f"Server: {host}:{port} ({ptype})\n"
                f"Click to configure"
            )

    def update_status_bar_memory(self):
        if not hasattr(self, "status_memory_label"):
            return
        mem_bytes = get_process_memory()
        self.status_memory_label.setText(f"Memory: {format_bytes(mem_bytes)}")
        self.status_memory_label.setToolTip(f"Application Memory Usage (RSS): {format_bytes(mem_bytes)}")

    def update_periodic_status(self):
        # Background watchdog & sleep/resume detection
        now_wall = time.time()
        last_wall = getattr(self, "_last_watchdog_wall_time", None)
        self._last_watchdog_wall_time = now_wall

        system_resumed = False
        if last_wall is not None and (now_wall - last_wall > 6.0):
            system_resumed = True
            logger.info("[Watchdog] System resume from sleep/suspend detected (gap: %.1fs). Verifying services...", now_wall - last_wall)

        watchdog_ticks = getattr(self, "_watchdog_ticks", 0) + 1
        self._watchdog_ticks = watchdog_ticks

        # Check and recover services on sleep resume or every 5 seconds
        if system_resumed or (watchdog_ticks % 5 == 0):
            self._check_and_recover_services(force_restart=system_resumed)

        self.update_status_bar_memory()
        self.update_status_bar_aria2()
        self.update_status_bar_ipc()
        self.update_status_bar_media()
        self.update_status_bar_speed()
        if hasattr(self, "action_sb_public_ip") and self.action_sb_public_ip.isChecked():
            self.fetch_public_ip_async()
        if hasattr(self, "action_sb_proxy") and self.action_sb_proxy.isChecked():
            self.update_status_bar_proxy()
        if hasattr(self, "data_usage_widget") and self.data_usage_widget:
            self.data_usage_widget.refresh_stats(self)

    def _check_and_recover_services(self, force_restart: bool = False):
        """Monitors background service health (Aria2 daemon and Extension IPC listener).
        Automatically reclaims ports and restores inactive services without manual intervention."""
        if getattr(self, "is_quitting", False) or getattr(self, "_is_closing", False):
            return

        from core.services.ipc_service import get_ipc_port
        ext_data = load_extension_config()
        aria2_port = ext_data.get("port", 56800)
        ipc_port = get_ipc_port()

        # 1. Aria2 daemon health check
        from core.aria2_daemon import get_aria2_daemon_manager
        mgr = getattr(self, "aria2_daemon_manager", None) or get_aria2_daemon_manager()
        aria2_dead = (
            not hasattr(self, "aria2_process")
            or self.aria2_process is None
            or (hasattr(self.aria2_process, "poll") and self.aria2_process.poll() is not None)
            or not mgr.is_running()
        )
        if aria2_dead:
            logger.info("[Watchdog] Aria2 daemon is inactive (port %d). Auto-restarting...", aria2_port)
            self.start_aria2_daemon(port=aria2_port)

        # 2. Extension IPC listener health check
        if getattr(self, "start_ipc", True):
            ipc_dead = (
                not hasattr(self, "listener_thread")
                or self.listener_thread is None
                or not self.listener_thread.isRunning()
            )
            if ipc_dead:
                logger.info("[Watchdog] Extension IPC listener is inactive (port %d). Auto-restarting...", ipc_port)
                self.restart_ipc_listener(port=ipc_port)

    def update_status_bar(self):
        self.update_status_bar_items()
        self.update_status_bar_speed()
        self.update_status_bar_aria2()
        self.update_status_bar_ipc()
        self.update_status_bar_media()
        self.update_status_bar_memory()
        if hasattr(self, "action_sb_public_ip") and self.action_sb_public_ip.isChecked():
            self.fetch_public_ip_async()
        if hasattr(self, "action_sb_proxy") and self.action_sb_proxy.isChecked():
            self.update_status_bar_proxy()
        if hasattr(self, "data_usage_widget") and self.data_usage_widget:
            self.data_usage_widget.refresh_stats(self)

    def toggle_hide_categories(self, hide: bool, save: bool = True):
        """Hides or shows the left categories panel."""
        if hasattr(self, "left_panel_container") and self.left_panel_container:
            self.left_panel_container.setVisible(not hide)
        elif hasattr(self, "category_tree") and self.category_tree:
            self.category_tree.setVisible(not hide)
        if hasattr(self, "action_hide_categories") and self.action_hide_categories:
            self.action_hide_categories.setChecked(hide)
        if save and hasattr(self, "save_settings"):
            self.save_settings()

    def _on_toolbar_toggled(self, checked: bool, save: bool = True):
        tb = self.findChild(QToolBar, "MainToolbar")
        if tb:
            tb.setVisible(checked)
        if hasattr(self, "action_toolbar_toggle") and self.action_toolbar_toggle:
            self.action_toolbar_toggle.setChecked(checked)
        if save and hasattr(self, "save_settings"):
            self.save_settings()

    def toggle_status_bar(self, visible: bool, save: bool = True):
        """Shows or hides the bottom status bar."""
        sb = self.statusBar()
        if sb:
            sb.setVisible(visible)
        if hasattr(self, "action_status_bar_toggle") and self.action_status_bar_toggle:
            self.action_status_bar_toggle.setChecked(visible)
        if hasattr(self, "central_container") and self.central_container and self.central_container.layout():
            bottom_margin = 0 if visible else 4
            self.central_container.layout().setContentsMargins(4, 0, 4, bottom_margin)
        if save and hasattr(self, "save_settings"):
            self.save_settings()

    def toggle_data_usage(self, visible: bool, save: bool = True):
        """Shows or hides the bottom data usage widget in the left sidebar."""
        if hasattr(self, "data_usage_widget") and self.data_usage_widget:
            self.data_usage_widget.setVisible(visible)
        if hasattr(self, "action_data_usage_toggle") and self.action_data_usage_toggle:
            self.action_data_usage_toggle.setChecked(visible)
        if save and hasattr(self, "save_settings"):
            self.save_settings()

    def _on_table_details_splitter_moved(self, pos, index):
        if hasattr(self, "table_details_splitter") and self.table_details_splitter:
            sizes = self.table_details_splitter.sizes()
            if len(sizes) == 2 and sizes[1] > 10:
                self._last_details_splitter_sizes = sizes

    def toggle_details_panel(self):
        """Toggles visibility of the bottom details panel."""
        if not hasattr(self, "details_panel"):
            return
        if self.details_panel.isVisible():
            self.hide_details_panel()
        else:
            self.show_details_panel()

    def show_details_panel(self, save: bool = True):
        """Opens and populates the bottom details panel."""
        if not hasattr(self, "details_panel"):
            return
        self._show_details_panel_pref = True
        if not self.download_table.selectedItems() and self.download_table.rowCount() > 0:
            self.download_table.selectRow(0)

        self.details_panel.setVisible(True)
        if hasattr(self, "btn_details_toggle"):
            self.btn_details_toggle.set_open(True)

        if hasattr(self, "table_details_splitter"):
            curr_sizes = self.table_details_splitter.sizes()
            # If details panel had 0 height previously or not partitioned, set default sizes
            if len(curr_sizes) == 2 and curr_sizes[1] <= 10:
                saved_sizes = getattr(self, "_last_details_splitter_sizes", None)
                if saved_sizes and len(saved_sizes) == 2 and saved_sizes[1] > 10:
                    self.table_details_splitter.setSizes(saved_sizes)
                else:
                    total_h = self.table_details_splitter.height()
                    if total_h > 350:
                        self.table_details_splitter.setSizes([int(total_h * 0.65), int(total_h * 0.35)])
                    else:
                        self.table_details_splitter.setSizes([260, 240])

        self.update_details_panel()
        if save and hasattr(self, "save_settings"):
            self.save_settings()

    def hide_details_panel(self, save: bool = True):
        """Hides the bottom details panel."""
        if not hasattr(self, "details_panel"):
            return
        self._show_details_panel_pref = False
        if hasattr(self, "table_details_splitter"):
            sizes = self.table_details_splitter.sizes()
            if len(sizes) == 2 and sizes[1] > 10:
                self._last_details_splitter_sizes = sizes
        self.details_panel.setVisible(False)
        if hasattr(self, "btn_details_toggle"):
            self.btn_details_toggle.set_open(False)
        if save and hasattr(self, "save_settings"):
            self.save_settings()

    def update_details_panel_selection(self):
        """Updates the status bar toggle button and refreshes details if visible."""
        if not hasattr(self, "download_table") or not hasattr(self, "btn_details_toggle"):
            return

        row = self.download_table.currentRow()
        if row < 0:
            selected_rows = self.download_table.selectionModel().selectedRows()
            if selected_rows:
                row = selected_rows[0].row()

        if row >= 0 and row < self.download_table.rowCount():
            item_name = self.download_table.item(row, 0)
            if item_name:
                self.btn_details_toggle.set_filename(item_name.text())
                if hasattr(self, "details_panel") and (getattr(self, "_show_details_panel_pref", False) or not self.details_panel.isHidden()):
                    self.update_details_panel()
                return

        if self.download_table.rowCount() == 0:
            self.btn_details_toggle.set_filename("No downloads")
            if hasattr(self, "details_panel") and (getattr(self, "_show_details_panel_pref", False) or not self.details_panel.isHidden()):
                self.details_panel.set_download_data({})
        else:
            self.btn_details_toggle.set_filename("No selection")
            if hasattr(self, "details_panel") and (getattr(self, "_show_details_panel_pref", False) or not self.details_panel.isHidden()):
                self.details_panel.set_download_data({})

    def update_details_panel(self):
        """Extracts data for the current download row and updates the DetailsPanel."""
        if not hasattr(self, "details_panel"):
            return
        if not getattr(self, "_show_details_panel_pref", False) and self.details_panel.isHidden():
            return

        row = self.download_table.currentRow()
        if row < 0:
            selected_rows = self.download_table.selectionModel().selectedRows()
            if selected_rows:
                row = selected_rows[0].row()
            elif self.download_table.rowCount() > 0:
                row = 0
                self.download_table.selectRow(0)

        if row < 0 or row >= self.download_table.rowCount():
            self.details_panel.set_download_data({})
            return

        item_name = self.download_table.item(row, 0)
        if not item_name:
            self.details_panel.set_download_data({})
            return

        item_size = self.download_table.item(row, 1)
        item_status = self.download_table.item(row, 2)
        item_time = self.download_table.item(row, 3)
        item_speed = self.download_table.item(row, 4)
        item_added = self.download_table.item(row, 6)

        url = item_name.data(Qt.ItemDataRole.UserRole) or ""
        filepath = item_name.data(Qt.ItemDataRole.UserRole + 1) or ""
        date_added = item_added.text() if item_added else (item_name.data(Qt.ItemDataRole.UserRole + 3) or "--")

        total_bytes = item_name.data(Qt.ItemDataRole.UserRole + 26) or (item_size.data(Qt.ItemDataRole.UserRole) if item_size else 0) or 0
        if not total_bytes and item_size:
            from core.services.theme_service import parse_size_to_bytes
            total_bytes = parse_size_to_bytes(item_size.text())

        downloaded_bytes = item_name.data(Qt.ItemDataRole.UserRole + 25) or 0

        key = self._get_item_key(item_name)
        worker = None
        if hasattr(self, "active_downloads") and key in self.active_downloads:
            entry = self.active_downloads[key]
            worker = getattr(entry, "worker", entry)

        if worker:
            w_tot = getattr(worker, "total_bytes", 0) or getattr(worker, "total_length", 0)
            if w_tot > 0:
                total_bytes = w_tot
            w_dl = getattr(worker, "current_bytes", 0) or getattr(worker, "downloaded", 0) or getattr(worker, "completed_length", 0)
            if w_dl > 0:
                downloaded_bytes = w_dl

        status_text = item_status.text() if item_status else ""
        logic_status = item_status.data(Qt.ItemDataRole.UserRole + 1) if item_status else status_text
        percent_raw = item_status.data(Qt.ItemDataRole.UserRole) if item_status else 0.0
        percent = 0.0
        try:
            if isinstance(percent_raw, str):
                cleaned_pct = percent_raw.replace("%", "").strip()
                percent = float(cleaned_pct)
            elif isinstance(percent_raw, (int, float)):
                percent = float(percent_raw)
        except (ValueError, TypeError):
            percent = 0.0

        if percent == 0.0 and total_bytes > 0 and downloaded_bytes > 0:
            percent = min(100.0, (downloaded_bytes / total_bytes) * 100.0)

        if not downloaded_bytes and total_bytes > 0 and percent > 0:
            downloaded_bytes = int((percent / 100.0) * total_bytes)

        if item_name.data(Qt.ItemDataRole.UserRole + 11) == "Complete" or percent >= 100.0:
            percent = 100.0
            logic_status = "Complete"
            if total_bytes > 0 and not downloaded_bytes:
                downloaded_bytes = total_bytes

        time_left = item_time.text() if item_time else "--"
        speed = item_speed.text() if item_speed else "0 B/s"

        ext_cfg = load_extension_config()
        num_connections = ext_cfg.get("max_connections", 8)
        try:
            num_connections = int(num_connections)
        except Exception:
            num_connections = 8

        data = {
            "key": key,
            "filename": item_name.text(),
            "url": url,
            "filepath": filepath,
            "thumbnail_url": item_name.data(Qt.ItemDataRole.UserRole + 27) or "",
            "icon": item_name.icon(),
            "total_bytes": total_bytes,
            "downloaded_bytes": downloaded_bytes,
            "status": logic_status or status_text,
            "percent": percent,
            "speed": speed,
            "time_left": time_left,
            "date_added": date_added,
            "num_connections": num_connections,
        }
        self.btn_details_toggle.set_filename(item_name.text())
        self.details_panel.set_download_data(data, worker=worker)


    def setup_tray_icon(self):
        """Sets up the system tray icon and its context menu safely."""
        self.tray_icon = None
        self.action_tray_toggle = None
        if not QSystemTrayIcon.isSystemTrayAvailable():
            # If system tray host (e.g. StatusNotifierWatcher / desktop shell) is still initializing, retry deferred
            if not hasattr(self, "_tray_retry_timer"):
                self._tray_retry_timer = QTimer(self)
                self._tray_retry_count = 0
                def _retry_tray():
                    self._tray_retry_count += 1
                    if QSystemTrayIcon.isSystemTrayAvailable():
                        self._tray_retry_timer.stop()
                        self._init_tray_icon()
                    elif self._tray_retry_count >= 10:
                        self._tray_retry_timer.stop()
                        # No tray host will ever appear (e.g. GNOME without an
                        # AppIndicator extension): never leave the user with a
                        # hidden, unretrievable window.
                        if getattr(self, "start_minimized", False) or getattr(self, "_is_in_tray", False):
                            print("Warning: system tray unavailable; restoring main window")
                            self.restore_window()
                self._tray_retry_timer.timeout.connect(_retry_tray)
                self._tray_retry_timer.start(1500)
            return

        self._init_tray_icon()

    def _init_tray_icon(self):
        """Initializes the QSystemTrayIcon instance and its context menu."""
        if hasattr(self, "tray_icon") and self.tray_icon is not None:
            return
        try:
            self.tray_icon = QSystemTrayIcon(self)

            # Set themed icon for tray
            tray_opt = getattr(self, "settings", {}).get("tray_icon", None)
            icon = get_themed_tray_icon(tray_opt)
            if icon.isNull():
                icon = self.windowIcon()
            if icon.isNull():
                icon = self.style().standardIcon(QStyle.StandardPixmap.SP_DriveNetIcon)
            self.tray_icon.setIcon(icon)        
            # Create tray menu
            tray_menu = QMenu(self)
            
            # Show/Hide Action
            toggle_text = self.tr("Show") if getattr(self, "_is_in_tray", False) or not self.isVisible() else self.tr("Hide")
            self.action_tray_toggle = QAction(toggle_text, self)
            self.action_tray_toggle.setIcon(get_themed_icon("show_hide"))
            self.action_tray_toggle.triggered.connect(self.toggle_window)
            
            tray_menu.addAction(self.action_tray_toggle)
            tray_menu.addSeparator()
            tray_menu.addAction(self.action_add_url)
            tray_menu.addAction(self.action_media_downloader)
            tray_menu.addAction(self.action_options)
            tray_menu.addSeparator()
            tray_menu.addAction(self.action_exit)
            
            self.tray_icon.setContextMenu(tray_menu)
            self.tray_icon.setToolTip("Bengal Download Manager")
            self.tray_icon.show()
            
            # Double click to show/hide
            self.tray_icon.activated.connect(self.on_tray_icon_activated)
            self.update_tray_action()
        except Exception as e:
            print(f"Warning: System tray icon initialization failed ({e})")
            self.tray_icon = None

    def show_download_progress_dialog(self, target):
        """
        Brings the DownloadProgressDialog for an active download to the foreground.
        Creates and connects the dialog on-the-fly if running in headless/silent mode.
        """
        key = None
        if isinstance(target, str):
            key = target
        elif isinstance(target, int):
            row = target
            if 0 <= row < self.download_table.rowCount():
                item_ref = self.download_table.item(row, 0)
                if item_ref:
                    key = self._get_item_key(item_ref)
        elif isinstance(target, QTableWidgetItem):
            key = self._get_item_key(target)

        if not key or key not in getattr(self, "active_downloads", {}):
            return None

        entry = self.active_downloads[key]
        dialog = None
        if isinstance(entry, DownloadProgressDialog) and MemoryGuard.is_widget_alive(entry):
            dialog = entry
        else:
            worker = getattr(entry, "worker", entry)
            if worker:
                dialog = DownloadProgressDialog(worker, None)
                dialog.finished.connect(self.refresh_toolbar_state_on_dialog_close)
                dialog.finished.connect(lambda *_, k=key: self.active_downloads.pop(k, None))
                dialog.finished.connect(self._try_start_queued)
                self.active_downloads[key] = dialog

        if dialog and MemoryGuard.is_widget_alive(dialog):
            if dialog.isMinimized():
                dialog.setWindowState(dialog.windowState() & ~Qt.WindowState.WindowMinimized | Qt.WindowState.WindowActive)
            dialog.show()
            dialog.showNormal()
            dialog.raise_()
            dialog.activateWindow()
            return dialog
        return None

    def show_all_active_progress_dialogs(self):
        """Brings all active download progress dialogs to the front."""
        active_keys = list(getattr(self, "active_downloads", {}).keys())
        for key in active_keys:
            self.show_download_progress_dialog(key)

    def on_tray_icon_activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.toggle_window()

    def restore_window(self):
        """Restores the window from minimized or hidden state and brings it to the foreground."""
        self._is_in_tray = False
        if self.isMinimized():
            self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized | Qt.WindowState.WindowActive)
        self.show()
        self.showNormal()
        self.raise_()
        self.activateWindow()
        self.update_tray_action()
        self._flush_pending_tray_updates()

    def toggle_window(self):
        """Toggles the visibility of the main window."""
        if self.isVisible() and not self.isMinimized():
            self._is_in_tray = True
            self.hide()
            self.update_tray_action()
        else:
            self.restore_window()


    def update_tray_action(self):
        """Updates the tray action text and icon based on window visibility."""
        if not hasattr(self, "action_tray_toggle") or self.action_tray_toggle is None:
            return
        if self.isVisible():
            self.action_tray_toggle.setText(self.tr("Hide"))
            self.action_tray_toggle.setIcon(get_themed_icon("show_hide"))
        else:
            self.action_tray_toggle.setText(self.tr("Show"))
            self.action_tray_toggle.setIcon(get_themed_icon("show_hide"))
        
    def update_timestamp_display(self):
        """
        Periodically updates the displayed format of 'Last Try' and 'Date Added'
        columns. 'Last Try' uses 5-minute relative time threshold. 'Date Added' 
        uses a 30-second threshold.
        """
        
        # Temporarily disable sorting/signals to prevent flickering during mass update
        sorting_was_enabled = self.download_table.isSortingEnabled()
        if sorting_was_enabled:
            self.download_table.setSortingEnabled(False)
            
        self.download_table.blockSignals(True)
        
        try:
            for row in range(self.download_table.rowCount()):
                item_name = self.download_table.item(row, 0)
                if not item_name: continue
                
                is_active = self._is_download_active(item_name)
                
                # --- Update Last Try (Column 5) ---
                # Threshold: 5 minutes (300 seconds)
                LAST_TRY_MAX_REL_TIME = 300 
                last_try_ts = item_name.data(Qt.ItemDataRole.UserRole + 2)
                
                # Only run periodic formatting if the download is NOT currently active 
                if last_try_ts and not is_active:
                    new_display_text = format_timestamp_relative(last_try_ts, max_relative_seconds=LAST_TRY_MAX_REL_TIME)
                    item_5 = self.download_table.item(row, 5)
                    if item_5 is not None:
                        if item_5.text() != new_display_text:
                            item_5.setText(new_display_text)

                # --- Update Date Added (Column 6) ---
                # Threshold: 30 seconds
                DATE_ADDED_MAX_REL_TIME = 30
                date_added_ts = item_name.data(Qt.ItemDataRole.UserRole + 3)
                if date_added_ts:
                    new_display_text = format_timestamp_relative(date_added_ts, max_relative_seconds=DATE_ADDED_MAX_REL_TIME)
                    item_6 = self.download_table.item(row, 6)
                    if item_6 is not None:
                        if item_6.text() != new_display_text:
                            item_6.setText(new_display_text)
                        
        finally:
            self.download_table.blockSignals(False)
            if sorting_was_enabled:
                self.download_table.setSortingEnabled(True)
            self.download_table.viewport().update()
            self._notify_views_changed()

    def _notify_views_changed(self):
        """Notifies scheduler dialog of download list/progress changes."""
        if not self.isVisible():
            return
        now = time.monotonic()
        if hasattr(self, "_last_view_notify_time") and (now - self._last_view_notify_time < 0.3):
            return
        self._last_view_notify_time = now

        if MemoryGuard.is_widget_alive(getattr(self, '_scheduler_dlg', None)):
            if hasattr(self._scheduler_dlg, 'tabs') and self._scheduler_dlg.tabs.currentIndex() == 1:
                self._scheduler_dlg._refresh_files_table(self._scheduler_dlg._selected_index)

    def update_ui_states(self):
        if sip.isdeleted(self) or getattr(self, "download_table", None) is None or sip.isdeleted(self.download_table):
            return
        selected_rows = self.download_table.selectedItems()
        has_selection = len(selected_rows) > 0
        
        has_active_downloads = False
        has_active_queues = False
        for r in range(self.download_table.rowCount()):
            item = self.download_table.item(r, 0)
            status_item = self.download_table.item(r, 2)
            logic_status = status_item.data(Qt.ItemDataRole.UserRole + 1) if status_item else ""
            status_text = status_item.text() if status_item else ""
            current_status = logic_status or status_text

            is_act = self._is_row_active(r)
            is_queued_or_progress = current_status in ["Queued", "Starting", "Resuming", "Downloading", "Pending"]

            if is_act or is_queued_or_progress:
                has_active_downloads = True
                item_q = (item.data(Qt.ItemDataRole.UserRole + 8) if item else None) or "Main download queue"
                if item_q != "Synchronization queue":
                    has_active_queues = True

            if has_active_downloads and has_active_queues:
                break

        if (not has_active_downloads or not has_active_queues) and hasattr(self, "active_downloads"):
            for key, entry in self.active_downloads.items():
                worker = getattr(entry, 'worker', entry)
                if worker is not None and not getattr(worker, 'is_paused', False) and not getattr(worker, 'is_pause_requested', False):
                    has_active_downloads = True
                    item_ref = getattr(entry, 'item_ref', None)
                    item_q = (item_ref.data(Qt.ItemDataRole.UserRole + 8) if item_ref else None) or "Main download queue"
                    if item_q != "Synchronization queue":
                        has_active_queues = True

        selection_has_active = False
        selection_has_pausable = False
        selection_has_resumable = False
        
        if has_selection:
            rows = set(item.row() for item in selected_rows)
            for r in rows:
                item = self.download_table.item(r, 0)
                if not item:
                    continue
                key = self._get_item_key(item)
                
                status_item = self.download_table.item(r, 2)
                logic_status = status_item.data(Qt.ItemDataRole.UserRole + 1) if status_item else None
                status = logic_status if logic_status else (status_item.text() if status_item else "")
                
                is_active = self._is_download_active(item)
                if is_active:
                    selection_has_active = True
                
                is_complete = status in ["Complete", "Finished"] or (item.data(Qt.ItemDataRole.UserRole + 11) == "Complete")
                is_resuming_or_connecting = logic_status in ["Resuming", "Starting", "Pending"] or status in ["Resuming", "Starting", "Pending"]
                is_queued = logic_status == "Queued" or status == "Queued"
                
                if is_queued:
                    selection_has_pausable = True
                elif not is_complete and not is_resuming_or_connecting:
                    if is_active:
                        selection_has_active = True
                        selection_has_pausable = True
                    else:
                        selection_has_resumable = True
                elif is_active:
                    selection_has_pausable = True
        
        # STOP action is for pausing an active download
        self.action_stop.setEnabled(selection_has_pausable)
        self.action_stop_all.setEnabled(has_active_downloads)
        if hasattr(self, "action_stop_all_queues"):
            self.action_stop_all_queues.setEnabled(has_active_queues)
        
        # RESUME action is for starting a paused/errored/cancelled download
        self.action_resume.setEnabled(selection_has_resumable)
        self.action_download_now.setEnabled(selection_has_resumable)
        
        self.action_delete.setEnabled(has_selection)
        self.action_redownload.setEnabled(has_selection)
        self.update_status_bar_items()
        for r in range(self.download_table.rowCount()):
            self._set_row_bold(r, self._is_row_active(r))
        
    def refresh_toolbar_state_on_dialog_close(self):
        """
        Called when a DownloadProgressDialog is closed (either by completion,
        cancellation, or manual closing).
        """
        if sip.isdeleted(self) or getattr(self, "download_table", None) is None or sip.isdeleted(self.download_table):
            return
        self.save_data() # Save status changes
        self.update_ui_states()
        
    def redownload_selected(self):
        rows = sorted(set(item.row() for item in self.download_table.selectedItems()))
        for row in rows:
            item = self.download_table.item(row, 0)
            self.ctx_redownload(item)

    def filter_downloads(self, item, column):
        if item.data(0, Qt.ItemDataRole.UserRole) == "header":
            return

        category = item.data(0, Qt.ItemDataRole.UserRole + 1) or item.text(0)
        ext_map = CATEGORY_EXTENSIONS

        # Queues header — double-click toggles collapse (handled in _sidebar_item_double_clicked)
        if item is getattr(self, "queues_header", None):
            return

        # Queue child — filter by queue name stored in UserRole+8
        if item.data(0, Qt.ItemDataRole.UserRole) == "queue":
            queue_name = item.data(0, Qt.ItemDataRole.UserRole + 1) or item.text(0)
            for row in range(self.download_table.rowCount()):
                row_item = self.download_table.item(row, 0)
                row_queue = row_item.data(Qt.ItemDataRole.UserRole + 8) if row_item else None
                # Rows with no queue tag belong to the Main download queue
                if row_queue is None:
                    row_queue = "Main download queue"
                self.download_table.setRowHidden(row, row_queue != queue_name)
            self.update_status_bar_items()
            return

        for row in range(self.download_table.rowCount()):
            self.download_table.setRowHidden(row, False) 
            filename = self.download_table.item(row, 0).text().lower()
            item_2 = self.download_table.item(row, 2)
            status = (item_2.data(Qt.ItemDataRole.UserRole + 1) if item_2 else None) or (item_2.text() if item_2 else "")
            should_hide = False
            
            if category == "All Downloads":
                should_hide = False
            elif category in ("Incomplete", "Unfinished"):
                if status in ("Complete", "Finished"): should_hide = True
            elif category in ("Finished", "Complete", "Completed"):
                if status not in ("Complete", "Finished"): should_hide = True
            elif category in ext_map:
                extensions = ext_map[category]
                if not any(filename.endswith(ext) for ext in extensions):
                    should_hide = True
            
            if should_hide:
                self.download_table.setRowHidden(row, True)

        self.update_status_bar_items()

    def _sidebar_item_double_clicked(self, item, column):
        """Handles double-click on sidebar tree items.

        - All Downloads header: toggle expand/collapse.
        - Queues header: toggle expand/collapse.
        """
        if item.data(0, Qt.ItemDataRole.UserRole) == "header":
            return
        if item is getattr(self, "all_downloads_header", None):
            item.setExpanded(not item.isExpanded())
            return
        if item is getattr(self, "queues_header", None):
            item.setExpanded(not item.isExpanded())
            return

    def _is_queue_active(self, queue_name: str) -> bool:
        """Returns True if any incomplete download in the queue is actively downloading, resuming, connecting, or queued."""
        for r in range(self.download_table.rowCount()):
            item_name = self.download_table.item(r, 0)
            if not item_name:
                continue
            row_q = item_name.data(Qt.ItemDataRole.UserRole + 8) or "Main download queue"
            if row_q != queue_name:
                continue

            status_item = self.download_table.item(r, 2)
            logic_status = status_item.data(Qt.ItemDataRole.UserRole + 1) if status_item else ""
            status_text = status_item.text() if status_item else ""
            is_completed = (
                logic_status in ["Complete", "Finished"] or
                status_text in ["Complete", "Finished"] or
                (item_name.data(Qt.ItemDataRole.UserRole + 11) == "Complete")
            )
            if is_completed:
                continue

            if self._is_download_active(item_name):
                return True
            if logic_status in ("Downloading", "Resuming", "Starting", "Queued"):
                return True
            if status_text in ("Downloading", "Resuming", "Starting", "Queued"):
                return True
        return False

    def _show_sidebar_context_menu(self, pos):
        """Shows a context menu for queue items in the sidebar tree."""
        item = self.category_tree.itemAt(pos)
        if not item:
            return

        # Only show context menu for queue child items or the Queues header
        is_queue_child = item.data(0, Qt.ItemDataRole.UserRole) == "queue"
        is_queue_header = item is getattr(self, "queues_header", None)

        if not is_queue_child and not is_queue_header:
            return

        # Select the right-clicked item so selection updates to it
        self.category_tree.setCurrentItem(item)
        if is_queue_child:
            self.filter_downloads(item, 0)

        menu = QMenu(self)

        if is_queue_child:
            queue_name = item.data(0, Qt.ItemDataRole.UserRole + 1) or item.text(0)
            queue_is_running = self._is_queue_active(queue_name)

            act_start = menu.addAction(self.tr("Start now"))
            act_start.setEnabled(not queue_is_running)
            act_start.triggered.connect(lambda: self._queue_action_start(queue_name))

            act_stop = menu.addAction(self.tr("Stop"))
            act_stop.setEnabled(queue_is_running)
            act_stop.triggered.connect(lambda: self._queue_action_stop(queue_name))

            menu.addSeparator()

            act_edit = menu.addAction(self.tr("Edit queue"))
            act_edit.triggered.connect(lambda: self._open_scheduler_for_queue(queue_name, tab_index=1))

            act_schedule = menu.addAction(self.tr("Schedule"))
            act_schedule.triggered.connect(lambda: self._open_scheduler_for_queue(queue_name, tab_index=0))

            menu.addSeparator()

            # Determine if this is a default queue (cannot delete)
            is_default = queue_name in ("Main download queue", "Synchronization queue")
            act_delete = menu.addAction(self.tr("Delete"))
            act_delete.setIcon(make_faded_icon(get_themed_icon("delete")) if is_default else get_themed_icon("delete"))
            act_delete.setEnabled(not is_default)
            act_delete.triggered.connect(lambda: self._delete_sidebar_queue(item))

        act_new = menu.addAction(self.tr("Create new queue"))
        act_new.triggered.connect(self._create_sidebar_queue)

        menu.exec(self.category_tree.viewport().mapToGlobal(pos))

    def _open_scheduler_for_queue(self, queue_name, tab_index=0):
        """Opens the scheduler dialog, selects the given queue, and activates the specified tab."""
        self.open_scheduler()
        if MemoryGuard.is_widget_alive(getattr(self, "_scheduler_dlg", None)):
            # Find and select the queue by name
            for i, q in enumerate(self._scheduler_dlg.queues):
                if q["name"] == queue_name:
                    self._scheduler_dlg.queue_list.setCurrentRow(i)
                    break
            if hasattr(self._scheduler_dlg, "tabs") and tab_index < self._scheduler_dlg.tabs.count():
                self._scheduler_dlg.tabs.setCurrentIndex(tab_index)

    def _check_scheduled_queues(self):
        """Periodically checks queue schedules (delegated to QueueManager)."""
        if hasattr(self, "queue_manager") and self.queue_manager:
            self.queue_manager.check_scheduled_queues()
            return

    def _check_startup_queues(self):
        """Starts any queues configured to run on application startup."""
        if hasattr(self, "queue_manager") and self.queue_manager:
            self.queue_manager.check_startup_queues()
            return

    def _start_queue_downloads(self, queue_name: str, max_concurrent: int = None, show_dialog: bool = False):
        """Starts incomplete downloads belonging to the specified queue."""
        if max_concurrent is None:
            max_concurrent = self._get_queue_max_concurrent(queue_name)
        active_in_queue = 0
        for r in range(self.download_table.rowCount()):
            item_name = self.download_table.item(r, 0)
            if not item_name:
                continue
            row_q = item_name.data(Qt.ItemDataRole.UserRole + 8) or "Main download queue"
            if row_q != queue_name:
                continue

            status_item = self.download_table.item(r, 2)
            logic_status = status_item.data(Qt.ItemDataRole.UserRole + 1) if status_item else ""
            status_text = status_item.text() if status_item else ""
            is_completed = (logic_status in ["Complete", "Finished"] or status_text in ["Complete", "Finished"] or (item_name.data(Qt.ItemDataRole.UserRole + 11) == "Complete"))
            if is_completed:
                continue

            key = self._get_item_key(item_name)
            if key in self.active_downloads and self._is_download_active(item_name):
                active_in_queue += 1
                continue

            url = item_name.data(Qt.ItemDataRole.UserRole)
            if not url:
                continue

            if active_in_queue < max_concurrent:
                active_in_queue += 1
                item_name.setData(Qt.ItemDataRole.UserRole + 14, True)  # Mark as active queue batch execution
                filename = item_name.text()
                self._set_status_text(r, "Resuming", logic_status="Resuming")
                if status_item:
                    status_item.setData(Qt.ItemDataRole.UserRole + 1, "Resuming")
                new_timestamp = str(time.time())
                item_name.setData(Qt.ItemDataRole.UserRole + 2, new_timestamp)
                self._set_timestamp_item(r, 5, format_timestamp_relative(new_timestamp, max_relative_seconds=300))
                self._set_row_bold(r, True)

                # Check media vs HTTP
                format_spec = item_name.data(Qt.ItemDataRole.UserRole + 6)
                if format_spec is not None:
                    from core.media_downloader import YtDlpDownloadWorker
                    save_dir = os.path.dirname(item_name.data(Qt.ItemDataRole.UserRole + 1) or "")
                    is_audio_only = bool(item_name.data(Qt.ItemDataRole.UserRole + 7))
                    cookies_browser = item_name.data(Qt.ItemDataRole.UserRole + 9)
                    cookies_file = item_name.data(Qt.ItemDataRole.UserRole + 10)
                    config = load_category_config()
                    temp_dir = config.get("temp_dir")
                    worker = YtDlpDownloadWorker(
                        url=url,
                        row_index=r,
                        save_dir=save_dir,
                        filename=filename,
                        format_spec=format_spec,
                        is_audio_only=is_audio_only,
                        cookies_browser=cookies_browser,
                        cookies_file=cookies_file,
                        referrer=item_name.data(Qt.ItemDataRole.UserRole + 15),
                        user_agent=item_name.data(Qt.ItemDataRole.UserRole + 16),
                        cookies=raw_cookies,
                        temp_dir=temp_dir,
                        merge_output_format=item_name.data(Qt.ItemDataRole.UserRole + 19),
                        audio_format=item_name.data(Qt.ItemDataRole.UserRole + 20)
                    )
                    progress_dialog = DownloadProgressDialog(worker, None)
                    progress_dialog.finished.connect(self.refresh_toolbar_state_on_dialog_close)
                    self.active_downloads[key] = progress_dialog
                    progress_dialog.finished.connect(lambda *_, k=key: self.active_downloads.pop(k, None))
                    progress_dialog.finished.connect(self._try_start_queued)
                    silent = getattr(self, "settings", {}).get("silent_download", False)
                    show_start = getattr(self, "settings", {}).get("show_start_dialog", True)
                    show_prog = getattr(self, "settings", {}).get("show_progress_dialog", True) and show_start
                    if show_dialog and (not silent) and show_prog:
                        progress_dialog.show()
                    else:
                        progress_dialog.hide()
                    worker.main_progress_signal.connect(lambda _, data, ref=item_name: self.update_download_row(ref, data))
                    worker.finished_signal.connect(lambda _, path, ref=item_name, k=key: self._on_media_download_finished(k, ref, path))
                    self._set_status_text(r, "Downloading")
                    if not worker.isRunning():
                        worker.start()
                else:
                    self._start_download_worker(url, item_name, resume_filename=filename, show_dialog=show_dialog)
            else:
                item_name.setData(Qt.ItemDataRole.UserRole + 14, True)  # Mark as active queue batch execution
                self._set_status_text(r, "Queued", logic_status="Queued")
                if status_item:
                    status_item.setData(Qt.ItemDataRole.UserRole + 1, "Queued")

    def _stop_queue_downloads(self, queue_name: str):
        """Pauses/stops active and queued downloads in the specified queue."""
        for r in range(self.download_table.rowCount()):
            item_name = self.download_table.item(r, 0)
            if not item_name:
                continue
            row_q = item_name.data(Qt.ItemDataRole.UserRole + 8) or "Main download queue"
            if row_q != queue_name:
                continue

            status_item = self.download_table.item(r, 2)
            logic_status = status_item.data(Qt.ItemDataRole.UserRole + 1) if status_item else ""
            status_text = status_item.text() if status_item else ""
            is_completed = (
                logic_status in ["Complete", "Finished"] or
                status_text in ["Complete", "Finished"] or
                (item_name.data(Qt.ItemDataRole.UserRole + 11) == "Complete")
            )
            if is_completed:
                continue

            key = self._get_item_key(item_name)
            if key in self.active_downloads:
                dialog = self.active_downloads[key]
                worker = getattr(dialog, 'worker', dialog)
                if worker is not None and hasattr(worker, 'pause'):
                    try:
                        worker.pause()
                    except Exception:
                        pass
                from core.media_downloader import YtDlpDownloadWorker
                if isinstance(worker, YtDlpDownloadWorker):
                    self.active_downloads.pop(key, None)
                    if hasattr(self, "active_speeds"):
                        self.active_speeds.pop(key, None)
                    self.update_status_bar_speed()

            item_name.setData(Qt.ItemDataRole.UserRole + 11, "Paused")
            if status_item:
                status_item.setData(Qt.ItemDataRole.UserRole + 1, "Paused")
            self._set_status_text(r, "Paused", logic_status="Paused")
            self._set_row_bold(r, False)

    def _get_queue_config(self, queue_name: str):
        """Returns the dictionary configuration for the specified queue."""
        target = queue_name or "Main download queue"
        queues = getattr(self, "_queues_data", None)
        if queues:
            for q in queues:
                if isinstance(q, dict) and q.get("name") == target:
                    return q
        if hasattr(self, "queue_manager") and self.queue_manager:
            for q in self.queue_manager.get_queues():
                if isinstance(q, dict) and q.get("name") == target:
                    return q
        try:
            from core.database import get_all_queues
            for q in (get_all_queues() or []):
                if isinstance(q, dict) and q.get("name") == target:
                    return q
        except Exception:
            pass
        return None

    def _should_send_notification_for_item(self, item_ref) -> bool:
        """
        Determines whether a desktop system notification should be dispatched when an item completes.
        - For 'Main download queue' (and standalone downloads): uses the global Options setting 'system_notifications'.
        - For other custom queues: uses the queue's specific 'show_notification' setting (unmarked/False by default).
        """
        if not item_ref:
            return False
        is_batch_item = bool(item_ref.data(Qt.ItemDataRole.UserRole + 18))
        if is_batch_item:
            return False

        queue_name = item_ref.data(Qt.ItemDataRole.UserRole + 8) or "Main download queue"
        if queue_name == "Main download queue":
            is_queue_run = bool(item_ref.data(Qt.ItemDataRole.UserRole + 14))
            if is_queue_run:
                return False
            return bool(getattr(self, "system_notifications", False) or (isinstance(getattr(self, "settings", {}), dict) and self.settings.get("system_notifications", False)))
        else:
            q_config = self._get_queue_config(queue_name)
            return bool(q_config and q_config.get("show_notification", False))

    def _get_queue_max_concurrent(self, queue_name: str) -> int:
        """Returns the configured max_concurrent value for the specified queue."""
        target = queue_name or "Main download queue"
        queues = getattr(self, "_queues_data", None)
        if queues:
            for q in queues:
                if isinstance(q, dict) and q.get("name") == target:
                    try:
                        return max(1, int(q.get("max_concurrent", 4)))
                    except (ValueError, TypeError):
                        return 4
        if hasattr(self, "queue_manager") and self.queue_manager:
            return self.queue_manager.get_queue_max_concurrent(target)
        if target == "Main download queue":
            return max(1, getattr(self, "MAX_CONCURRENT_DOWNLOADS", 4))
        return 4

    def _get_active_count_for_queue(self, queue_name: str) -> int:
        """Counts active downloading items belonging to the specified queue."""
        target = queue_name or "Main download queue"
        count = 0
        for r in range(self.download_table.rowCount()):
            item = self.download_table.item(r, 0)
            if not item:
                continue
            item_q = item.data(Qt.ItemDataRole.UserRole + 8) or "Main download queue"
            if item_q == target:
                status_item = self.download_table.item(r, 2)
                logic_status = status_item.data(Qt.ItemDataRole.UserRole + 1) if status_item else ""
                status_text = status_item.text() if status_item else ""
                if logic_status in ["Complete", "Finished"] or status_text in ["Complete", "Finished"] or (item.data(Qt.ItemDataRole.UserRole + 11) == "Complete"):
                    continue
                if self._is_download_active(item):
                    count += 1
        return count

    def _queue_action_start(self, queue_name):
        """Starts downloads in the named queue."""
        if hasattr(self, "queue_manager") and self.queue_manager:
            self.queue_manager.start_queue(queue_name)
        else:
            max_c = self._get_queue_max_concurrent(queue_name)
            self._start_queue_downloads(queue_name, max_concurrent=max_c, show_dialog=False)

    def _queue_action_stop(self, queue_name):
        """Stops downloads in the named queue."""
        if hasattr(self, "queue_manager") and self.queue_manager:
            self.queue_manager.stop_queue(queue_name)
        else:
            self._stop_queue_downloads(queue_name)

    def _delete_sidebar_queue(self, item):
        """Deletes a queue from the sidebar and from the scheduler if open."""
        queue_name = item.data(0, Qt.ItemDataRole.UserRole + 1) or item.text(0)
        if queue_name in ("Main download queue", "Synchronization queue"):
            return

        parent = item.parent()
        if parent:
            parent.removeChild(item)

        if queue_name in self._sidebar_queue_names:
            self._sidebar_queue_names.remove(queue_name)

        # Remove from persistent queue data
        if hasattr(self, "queue_manager") and self.queue_manager:
            self.queue_manager.delete_queue(queue_name)
            self._queues_data = self.queue_manager._queues
        else:
            self._queues_data = [q for q in self._queues_data if q["name"] != queue_name]
            try:
                delete_queue(queue_name)
            except Exception:
                pass

        # Also remove from scheduler if it's open
        if MemoryGuard.is_widget_alive(getattr(self, "_scheduler_dlg", None)):
            for i, q in enumerate(self._scheduler_dlg.queues):
                if q["name"] == queue_name:
                    self._scheduler_dlg._selected_index = -1
                    del self._scheduler_dlg.queues[i]
                    self._scheduler_dlg.queue_list.takeItem(i)
                    break

    def _create_sidebar_queue(self):
        """Creates a new queue and adds it to both sidebar and scheduler."""
        base = "Queue"
        existing = set(self._sidebar_queue_names)
        i = 1
        while f"{base} # {i}" in existing:
            i += 1
        name = f"{base} # {i}"

        # Persist into the source-of-truth list
        if hasattr(self, "queue_manager") and self.queue_manager:
            new_q = self.queue_manager.create_queue(name)
            self._queues_data = self.queue_manager._queues
        else:
            from core.queue_manager import make_default_queue
            new_q = make_default_queue(name)
            self._queues_data.append(new_q)
            try:
                upsert_queue(new_q)
            except Exception:
                pass

        # Add to sidebar
        child = QTreeWidgetItem(self.queues_header, [name])
        child.setIcon(0, get_themed_icon("scheduler"))
        child.setToolTip(0, self.tr("Queue: %1").replace("%1", name))
        child.setData(0, Qt.ItemDataRole.UserRole, "queue")
        child.setData(0, Qt.ItemDataRole.UserRole + 1, name)
        self._sidebar_queue_names.append(name)

        # Reflect in scheduler dialog if it's open
        if MemoryGuard.is_widget_alive(getattr(self, "_scheduler_dlg", None)):
            self._scheduler_dlg.queues.append(dict(new_q))
            self._scheduler_dlg.queues[-1]["daily_days"] = list(new_q["daily_days"])
            from PyQt6.QtWidgets import QListWidgetItem as QLWI
            self._scheduler_dlg.queue_list.addItem(QLWI(name))
            self._scheduler_dlg.queue_list.setCurrentRow(len(self._scheduler_dlg.queues) - 1)
            self._scheduler_dlg.show()
            self._scheduler_dlg.raise_()
            self._scheduler_dlg.activateWindow()

    def _sync_sidebar_queues(self):
        """Synchronizes the sidebar queue list with the scheduler dialog's queue list."""
        if not MemoryGuard.is_widget_alive(getattr(self, "_scheduler_dlg", None)):
            return

        # Save the dialog's current queue state back into the persistent store
        if hasattr(self, "queue_manager") and self.queue_manager:
            self.queue_manager.set_queues(self._scheduler_dlg.queues)
            self._queues_data = self.queue_manager._queues
        else:
            self._queues_data = [dict(q) for q in self._scheduler_dlg.queues]
            for q in self._queues_data:
                q["daily_days"] = list(q["daily_days"])
            try:
                save_all_queues(self._queues_data)
            except Exception:
                pass

        # Capture currently selected queue name before clearing children
        current_item = self.category_tree.currentItem()
        selected_queue_name = None
        if current_item and current_item.data(0, Qt.ItemDataRole.UserRole) == "queue":
            selected_queue_name = current_item.text(0)

        # Rebuild sidebar from the updated persistent store
        while self.queues_header.childCount() > 0:
            self.queues_header.removeChild(self.queues_header.child(0))
        self._sidebar_queue_names.clear()

        item_to_select = None
        for q in self._queues_data:
            child = QTreeWidgetItem(self.queues_header, [q["name"]])
            child.setIcon(0, get_themed_icon("scheduler"))
            child.setToolTip(0, f"Queue: {q['name']}")
            child.setData(0, Qt.ItemDataRole.UserRole, "queue")
            self._sidebar_queue_names.append(q["name"])
            if selected_queue_name and q["name"] == selected_queue_name:
                item_to_select = child

        # If the queue was renamed in the dialog, fall back to dialog's selected row
        if item_to_select is None and selected_queue_name:
            dlg_idx = getattr(self._scheduler_dlg, "_selected_index", -1)
            if 0 <= dlg_idx < self.queues_header.childCount():
                item_to_select = self.queues_header.child(dlg_idx)

        if item_to_select is not None:
            self.category_tree.setCurrentItem(item_to_select)
            self.filter_downloads(item_to_select, 0)

    def schedule_save_data(self, delay_ms: int = 400):
        """Debounces calls to save_data to avoid redundant disk and DB writes during rapid download events."""
        if not hasattr(self, "_debounced_save_timer"):
            self._debounced_save_timer = QTimer(self)
            self._debounced_save_timer.setSingleShot(True)
            self._debounced_save_timer.timeout.connect(self.save_data)
        self._debounced_save_timer.start(delay_ms)

    def save_data(self):
        try:
            downloads = []
            for row in range(self.download_table.rowCount()):
                item_name = self.download_table.item(row, 0)
                if not item_name: continue
                
                def safe_get(col):
                    it = self.download_table.item(row, col)
                    return it.text() if it else ""
                
                url = item_name.data(Qt.ItemDataRole.UserRole)
                path = item_name.data(Qt.ItemDataRole.UserRole + 1) 
                filename = item_name.text()
                size = safe_get(1)
                if (not size or size in ["Unknown", "?", "Calculating...", "0 B", "0.00 B"]) and path and os.path.exists(path) and os.path.isfile(path):
                    try:
                        file_sz = os.path.getsize(path)
                        if file_sz > 0:
                            size = format_bytes(file_sz)
                            self._set_sortable_item(row, 1, size, parse_size_to_bytes)
                    except Exception:
                        pass
                # Use standardized internal status if available, otherwise fallback to text
                status_item = self.download_table.item(row, 2)
                internal_status = status_item.data(Qt.ItemDataRole.UserRole + 1) if status_item else ""
                display_text = safe_get(2)
                pct_data = status_item.data(Qt.ItemDataRole.UserRole) if status_item else None
                complete_flag = item_name.data(Qt.ItemDataRole.UserRole + 11)
                
                status = internal_status if internal_status else display_text
                
                # Normalize exact 100% or Complete variations to "Complete"
                if status == "Complete" or display_text == "Complete" or complete_flag == "Complete" or "100.00%" in str(status) or "100.00%" in str(display_text):
                    status = "Complete"
                elif status in ["Downloading", "Starting", "Pending", "Resuming", "Paused", "Cancelled"]:
                    # Verify if file already fully exists on disk without temp/part files
                    if path and os.path.exists(path) and os.path.isfile(path) and not os.path.exists(path + ".aria2") and not os.path.exists(path + ".tmpbdm") and not path.endswith(".part"):
                        file_sz = os.path.getsize(path)
                        parsed_table_sz = parse_size_to_bytes(size)
                        if file_sz > 0 and (parsed_table_sz == 0 or file_sz >= parsed_table_sz):
                            status = "Complete"

                    if status != "Complete":
                        if pct_data and "%" in str(pct_data):
                            status = pct_data
                        elif "%" in display_text:
                            # Fallback to parsing text if UserRole is empty
                            status = display_text
                        else:
                            status = "Paused"
                
                # STRICT 100% CHECK: only force "Complete" if it's exactly 100%
                if isinstance(status, str) and "100.00%" in status:
                    status = "Complete"
                
                # Retrieve raw timestamp values for persistence
                last_try_ts = item_name.data(Qt.ItemDataRole.UserRole + 2) or ""
                date_added_ts = item_name.data(Qt.ItemDataRole.UserRole + 3) or ""
                
                dl_data = {
                    "url": url,
                    "filename": filename,
                    "path": path,
                    "size": size,
                    "status": status,
                    "time_left": safe_get(3),
                    "rate": safe_get(4),
                    "last_try": str(last_try_ts),   # Save raw timestamp
                    "date_added": str(date_added_ts), # Save raw timestamp
                    "queue": item_name.data(Qt.ItemDataRole.UserRole + 8) if item_name.data(Qt.ItemDataRole.UserRole + 8) is not None else "Main download queue",
                    "extra_data": {
                        "referer": item_name.data(Qt.ItemDataRole.UserRole + 15) or url,
                        "thumbnail_url": item_name.data(Qt.ItemDataRole.UserRole + 27) or "",
                        "audio_url": item_name.data(Qt.ItemDataRole.UserRole + 30) or ""
                    }
                }
                downloads.append(dl_data)
            
            if hasattr(self, "download_store") and self.download_store:
                self.download_store.set_all_items(downloads, persist=True)
            else:
                save_all_downloads(downloads)

            if hasattr(self, "queue_manager") and self.queue_manager:
                self.queue_manager.persist()
            else:
                save_all_queues(self._queues_data)
        except Exception:
            pass

    def load_data(self):
        try:
            if hasattr(self, "download_store") and self.download_store:
                downloads = self.download_store.load_from_database()
            else:
                downloads = get_all_downloads()
            if not downloads:
                return
            
            self.download_table.setSortingEnabled(False)
                
            for d in downloads:
                row = self.download_table.rowCount()
                self.download_table.insertRow(row)
                
                filename = d.get("filename", "Unknown")
                item_name = QTableWidgetItem(filename)
                item_name.setToolTip(filename)
                
                # Store raw timestamps in item data
                date_added_ts = d.get("date_added", str(time.time()))
                last_try_ts = d.get("last_try", date_added_ts)
                
                item_name.setData(Qt.ItemDataRole.UserRole, d.get("url", ""))
                item_name.setData(Qt.ItemDataRole.UserRole + 1, d.get("path", ""))
                item_name.setData(Qt.ItemDataRole.UserRole + 2, last_try_ts)   # Raw Last Try TS
                item_name.setData(Qt.ItemDataRole.UserRole + 3, date_added_ts) # Raw Date Added TS
                item_name.setData(Qt.ItemDataRole.UserRole + 8, d.get("queue", "Main download queue") if d.get("queue") is not None else "Main download queue")  # Queue
                extra = d.get("extra_data", {})
                item_name.setData(Qt.ItemDataRole.UserRole + 15, extra.get("referer", d.get("url", "")) if isinstance(extra, dict) else d.get("url", ""))
                item_name.setData(Qt.ItemDataRole.UserRole + 27, extra.get("thumbnail_url", "") if isinstance(extra, dict) else "")
                if isinstance(extra, dict) and extra.get("audio_url"):
                    item_name.setData(Qt.ItemDataRole.UserRole + 30, extra.get("audio_url"))
                item_name.setIcon(get_file_icon(filename))
                
                self.download_table.setItem(row, 0, item_name)
                
                # Col 1: Size
                file_path = d.get("path", "")
                saved_size = d.get("size", "")
                if (not saved_size or saved_size in ["Unknown", "?", "Calculating...", "0 B", "0.00 B"]) and file_path and os.path.exists(file_path) and os.path.isfile(file_path):
                    try:
                        file_sz = os.path.getsize(file_path)
                        if file_sz > 0:
                            saved_size = format_bytes(file_sz)
                    except Exception:
                        pass
                self._set_sortable_item(row, 1, saved_size if saved_size else "Unknown", parse_size_to_bytes)
                
                # Col 2: Status (Sanitize: show percentage, never "Paused")
                raw_status = d.get("status", "0.00%")
                display_status = raw_status
                
                # Determine internal state based on status text and file existence
                is_actually_complete = False
                if raw_status == "Complete" or "100.00%" in str(raw_status):
                    is_actually_complete = True
                elif file_path and os.path.exists(file_path) and os.path.isfile(file_path) and not os.path.exists(file_path + ".aria2") and not os.path.exists(file_path + ".tmpbdm") and not file_path.endswith(".part"):
                    file_sz = os.path.getsize(file_path)
                    expected_sz = parse_size_to_bytes(d.get("size", "0"))
                    if file_sz > 0 and (expected_sz == 0 or file_sz >= expected_sz):
                        is_actually_complete = True

                if is_actually_complete:
                    display_status = "Complete"
                    internal_state = "Complete"
                    item_name.setData(Qt.ItemDataRole.UserRole + 11, "Complete")
                elif "%" in raw_status:
                    display_status = raw_status
                    internal_state = "Paused"
                elif raw_status in ["Paused", "Cancelled", "Error"]:
                    display_status = "0.00%" if raw_status != "Error" else "Error"
                    internal_state = raw_status
                else:
                    internal_state = raw_status

                status_item = QTableWidgetItem(display_status)
                # Store the standardized internal state in UserRole + 1
                status_item.setData(Qt.ItemDataRole.UserRole + 1, internal_state)
                # Also restore the raw percentage string in UserRole for resume logic
                if "%" in raw_status:
                    status_item.setData(Qt.ItemDataRole.UserRole, raw_status)
                
                # Apply bold tabular numbers font
                self._set_status_text(row, display_status)
                
                # Re-fetch status_item because _set_status_text might have created/updated it
                status_item = self.download_table.item(row, 2)
                status_item.setData(Qt.ItemDataRole.UserRole + 1, internal_state)
                if "%" in raw_status:
                    status_item.setData(Qt.ItemDataRole.UserRole, raw_status)
                self._set_sortable_item(row, 3, d.get("time_left", ""), parse_time_to_sec)
                self._set_sortable_item(row, 4, d.get("rate", ""), parse_size_to_bytes)
                
                # Display formatted timestamps (Last Try uses 5 min/300s threshold, Date Added uses 30s)
                self._set_timestamp_item(row, 5, format_timestamp_relative(last_try_ts, max_relative_seconds=300))
                self._set_timestamp_item(row, 6, format_timestamp_relative(date_added_ts, max_relative_seconds=30))
                self._set_row_bold(row, self._is_row_active(row))

            self.download_table.setSortingEnabled(True)
            self.update_status_bar_items()
            if hasattr(self, "data_usage_widget") and self.data_usage_widget:
                self.data_usage_widget.refresh_stats(self)

            # Cleanup orphaned cached thumbnails not present in download table
            try:
                from core.video_thumbnail import cleanup_orphaned_thumbnails
                active_fps = {
                    self.download_table.item(r, 0).data(Qt.ItemDataRole.UserRole + 1)
                    for r in range(self.download_table.rowCount())
                    if self.download_table.item(r, 0) and self.download_table.item(r, 0).data(Qt.ItemDataRole.UserRole + 1)
                }
                QThreadPool.globalInstance().start(lambda: cleanup_orphaned_thumbnails(active_fps))
            except Exception:
                pass
            
        except Exception:
            pass

    def _set_sortable_item(self, row, col, text, parser_func):
        item = self.download_table.item(row, col)
        created = False
        if not item:
            item = SortableTableWidgetItem(text)
            self.download_table.setItem(row, col, item)
            created = True
        elif item.text() != text:
            item.setText(text)
            
        # Set descriptive tooltips based on column
        col_names = {1: "Size", 3: "Time Left", 4: "Transfer Rate"}
        if col in col_names:
            item.setToolTip(f"{col_names[col]}: {text}" if text else f"{col_names[col]}: N/A")

    def _is_item_valid(self, item):
        """Checks if a QTableWidgetItem is still valid and not deleted in C++."""
        if item is None:
            return False
        try:
            if sip.isdeleted(item):
                return False
        except Exception:
            pass
        try:
            r = item.row()
            return r >= 0
        except (RuntimeError, AttributeError, Exception):
            return False

    def _get_item_key(self, item):
        """Returns a persistent, unique identifier for a download table item."""
        if not self._is_item_valid(item):
            return None
        try:
            # Always check column 0 item if this is from another column
            if hasattr(item, "column") and item.column() != 0 and hasattr(self, "download_table"):
                r = item.row()
                if r >= 0:
                    col0 = self.download_table.item(r, 0)
                    if not self._is_item_valid(col0):
                        return None
                    item = col0
            uid = item.data(Qt.ItemDataRole.UserRole + 12)
            if not uid:
                import uuid
                uid = str(uuid.uuid4())
                item.setData(Qt.ItemDataRole.UserRole + 12, uid)
            return uid
        except (RuntimeError, AttributeError, Exception):
            return None

    def _is_download_active(self, item):
        """Checks if a download item is actively downloading (not paused, cancelled, or finished)."""
        if not self._is_item_valid(item):
            return False
        try:
            row = self.download_table.row(item)
            if row >= 0:
                user_intent = item.data(Qt.ItemDataRole.UserRole + 11)
                if user_intent in ["Paused", "Cancelled", "Complete"]:
                    return False
                status_item = self.download_table.item(row, 2)
                if status_item and self._is_item_valid(status_item):
                    logic_status = status_item.data(Qt.ItemDataRole.UserRole + 1) or status_item.text()
                    if logic_status in ["Paused", "Cancelled", "Error", "Complete", "Finished"]:
                        return False

            key = self._get_item_key(item)
            if not key or key not in getattr(self, "active_downloads", {}):
                return False
            entry = self.active_downloads.get(key)
            if entry is not None:
                try:
                    worker = getattr(entry, "worker", entry)
                    if getattr(worker, "is_paused", False) or getattr(worker, "is_pause_requested", False):
                        return False
                    return True
                except (RuntimeError, AttributeError, Exception):
                    pass
            return False
        except (RuntimeError, Exception):
            return False
        return True

    def _is_row_active(self, row: int) -> bool:
        """Determines if a table row represents an actively running download."""
        if row < 0 or row >= self.download_table.rowCount():
            return False
        item_0 = self.download_table.item(row, 0)
        return self._is_download_active(item_0)

    def _set_row_bold(self, row: int, is_bold: bool):
        """Sets bold/normal font weight for all items in a table row based on active state."""
        if getattr(self, "table_style", "classic") == "modern":
            return
        if row < 0 or row >= self.download_table.rowCount():
            return
        changed = False
        for col in range(self.download_table.columnCount()):
            item = self.download_table.item(row, col)
            if item:
                font = item.font()
                if font.bold() != is_bold:
                    font.setBold(is_bold)
                    font.setFeature(QFont.Tag.fromString('tnum'), 1)
                    item.setFont(font)
                    changed = True
        if changed and hasattr(self, "download_table"):
            row_top = self.download_table.rowViewportPosition(row)
            row_height = self.download_table.rowHeight(row)
            if row_height > 0:
                self.download_table.viewport().update(0, row_top, self.download_table.viewport().width(), row_height)

    def _set_sortable_item(self, row, col, text, parser_func):
        item = self.download_table.item(row, col)
        created = False
        if not item:
            item = SortableTableWidgetItem(text)
            font = QFont(QApplication.font())
            font.setFeature(QFont.Tag.fromString('tnum'), 1)
            item.setFont(font)
            self.download_table.setItem(row, col, item)
            created = True
        elif item.text() != text:
            item.setText(text)
            
        # Set descriptive tooltips based on column
        col_names = {1: "Size", 3: "Time Left", 4: "Transfer Rate"}
        if col in col_names:
            item.setToolTip(f"{col_names[col]}: {text}" if text else f"{col_names[col]}: N/A")
            
        raw_val = parser_func(text)
        if item.data(Qt.ItemDataRole.UserRole) != raw_val:
            item.setData(Qt.ItemDataRole.UserRole, raw_val)

    def _set_status_text(self, row, text, logic_status=None):
        item = self.download_table.item(row, 2)
        created = False
        if not item:
            item = QTableWidgetItem(text)
            font = QFont(QApplication.font())
            font.setFeature(QFont.Tag.fromString('tnum'), 1)
            item.setFont(font)
            self.download_table.setItem(row, 2, item)
            created = True
        elif item.text() != text:
            item.setText(text)
            
        item.setToolTip(f"Status: {text}" if text else "Status: N/A")
        if logic_status is not None:
            item.setData(Qt.ItemDataRole.UserRole + 1, logic_status)
        elif text in ["Paused", "Complete", "Error", "Cancelled", "Downloading", "Resuming", "Queued", "Starting", "Preparing", "Analyzing", "Merging", "Processing", "Finalizing"]:
            item.setData(Qt.ItemDataRole.UserRole + 1, text)

    def _set_timestamp_item(self, row, col, text):
        item = self.download_table.item(row, col)
        if not item:
            item = QTableWidgetItem(text)
            font = QFont(QApplication.font())
            font.setFeature(QFont.Tag.fromString('tnum'), 1)
            item.setFont(font)
            self.download_table.setItem(row, col, item)
        elif item.text() != text:
            item.setText(text)

        col_name = "Last Attempt" if col == 5 else "Date Added"
        item.setToolTip(f"{col_name}: {text}" if text else f"{col_name}: N/A")
        return item

    def add_new_download(self, url, category="General", save_path=""):
        if url:
            self.start_download(url, custom_save_dir=save_path if save_path else None)

    def save_settings(self):
        try:
            config_dir = get_config_dir()
            
            column_data = []
            header = self.download_table.horizontalHeader()
            for i in range(self.download_table.columnCount()):
                logical_idx = header.logicalIndex(i)
                column_data.append({
                    "logical_index": logical_idx,
                    "width": self.download_table.columnWidth(logical_idx),
                    "visible": not self.download_table.isColumnHidden(logical_idx)
                })

            selected_row = self.download_table.currentRow() if hasattr(self, "download_table") else -1
            if selected_row < 0 and hasattr(self, "download_table") and hasattr(self.download_table, "selectionModel"):
                sel_rows = self.download_table.selectionModel().selectedRows()
                if sel_rows:
                    selected_row = sel_rows[0].row()

            selected_download = {}
            if selected_row >= 0 and hasattr(self, "download_table") and selected_row < self.download_table.rowCount():
                item0 = self.download_table.item(selected_row, 0)
                if item0:
                    selected_download = {
                        "url": item0.data(Qt.ItemDataRole.UserRole) or "",
                        "filename": item0.text() or "",
                        "path": item0.data(Qt.ItemDataRole.UserRole + 1) or "",
                        "date_added": item0.data(Qt.ItemDataRole.UserRole + 3) or "",
                        "row": selected_row,
                    }
            elif hasattr(self, "settings") and isinstance(self.settings, dict) and self.settings.get("selected_download"):
                selected_download = self.settings.get("selected_download", {})

            splitter_sizes = []
            if hasattr(self, "table_details_splitter") and self.table_details_splitter:
                sizes = self.table_details_splitter.sizes()
                if len(sizes) == 2 and sizes[1] > 10:
                    splitter_sizes = sizes
                elif hasattr(self, "_last_details_splitter_sizes") and self._last_details_splitter_sizes:
                    splitter_sizes = self._last_details_splitter_sizes

            show_details = getattr(self, "_show_details_panel_pref", False)
            if not hasattr(self, "_show_details_panel_pref") and hasattr(self, "details_panel") and self.details_panel:
                show_details = not self.details_panel.isHidden()

            autostart_pref = getattr(self, "autostart_enabled_pref", None)
            if autostart_pref is None:
                autostart_pref = is_autostart_enabled()

            settings = {
                "geometry": self.saveGeometry().toHex().data().decode(),
                "windowState": self.saveState().toHex().data().decode(),
                "column_data": column_data,
                "start_minimized": bool(getattr(self, "start_minimized_on_autostart", False)),
                "autostart_enabled": bool(autostart_pref),
                "flatpak_autostart": (
                    self.settings.get("flatpak_autostart", {})
                    if isinstance(getattr(self, "settings", None), dict)
                    else {}
                ),
                "ui_scale": getattr(self, "settings", {}).get("ui_scale", "100%"),
                "theme": getattr(self, "settings", {}).get("theme", "BDM Auto (Default)"),
                "accent": getattr(self, "settings", {}).get("accent", "BDM (Default)"),
                "icon_theme": getattr(self, "settings", {}).get("icon_theme", "BDM Auto (Default)"),
                "tray_icon": getattr(self, "settings", {}).get("tray_icon", "App Icon (Default)"),
                "title_bar": getattr(self, "settings", {}).get("title_bar", "Automatic"),
                "highlight_text": getattr(self, "settings", {}).get("highlight_text", "Automatic"),
                "language": getattr(self, "settings", {}).get("language", "system"),
                "table_style": getattr(self, "table_style", "classic"),
                "system_notifications": bool(getattr(self, "system_notifications", self.settings.get("system_notifications", False) if isinstance(getattr(self, "settings", None), dict) else False)),
                "show_status_bar": not self.statusBar().isHidden() if self.statusBar() else True,
                "show_toolbar": not self.findChild(QToolBar, "MainToolbar").isHidden() if self.findChild(QToolBar, "MainToolbar") else True,
                "hide_categories": (
                    self.left_panel_container.isHidden() if hasattr(self, "left_panel_container") and self.left_panel_container
                    else (self.category_tree.isHidden() if hasattr(self, "category_tree") and self.category_tree else False)
                ),
                "show_data_usage": not self.data_usage_widget.isHidden() if hasattr(self, "data_usage_widget") and self.data_usage_widget else False,
                "silent_download": getattr(self, "settings", {}).get("silent_download", False),
                "show_start_dialog": getattr(self, "settings", {}).get("show_start_dialog", True),
                "show_progress_dialog": getattr(self, "settings", {}).get("show_progress_dialog", True),
                "show_complete_dialog": getattr(self, "settings", {}).get("show_complete_dialog", True),
                "show_queue_complete_dialog": getattr(self, "settings", {}).get("show_queue_complete_dialog", False),
                "show_details_panel": show_details,
                "prefetch_download": getattr(self, "settings", {}).get("prefetch_download", True),
                "details_panel_tab": self.details_panel.stacked_widget.currentIndex() if hasattr(self, "details_panel") and hasattr(self.details_panel, "stacked_widget") else 0,
                "table_details_splitter_sizes": splitter_sizes,
                "selected_download": selected_download,
                "status_bar_items": {
                    "memory": self.action_sb_memory.isChecked() if hasattr(self, "action_sb_memory") else True,
                    "aria2": self.action_sb_aria2.isChecked() if hasattr(self, "action_sb_aria2") else False,
                    "ipc": self.action_sb_ipc.isChecked() if hasattr(self, "action_sb_ipc") else False,
                    "media": self.action_sb_media.isChecked() if hasattr(self, "action_sb_media") else True,
                    "speed": self.action_sb_speed.isChecked() if hasattr(self, "action_sb_speed") else False,
                    "public_ip": self.action_sb_public_ip.isChecked() if hasattr(self, "action_sb_public_ip") else False,
                    "proxy": self.action_sb_proxy.isChecked() if hasattr(self, "action_sb_proxy") else False,
                }
            }
            with open(os.path.join(config_dir, "settings.json"), "w") as f:
                json.dump(settings, f)
            if hasattr(self, "settings") and isinstance(self.settings, dict):
                self.settings.update(settings)
        except Exception:
            pass

    def apply_appearance_setting(self, theme_name, accent_name=None, icon_theme_name=None, tray_icon_name=None, title_bar_mode=None, highlight_text=None):
        self._is_previewing = False
        if getattr(self, "_is_applying_theme", False):
            return
        self._is_applying_theme = True
        try:
            if not hasattr(self, "settings") or not isinstance(self.settings, dict):
                self.settings = {}
            self.settings["theme"] = theme_name
            self.settings["accent"] = accent_name
            self.settings["icon_theme"] = icon_theme_name
            self.settings["tray_icon"] = tray_icon_name
            if title_bar_mode is not None:
                self.settings["title_bar"] = title_bar_mode
            if highlight_text is not None:
                self.settings["highlight_text"] = highlight_text
            apply_app_theme(
                theme_name, accent_name, icon_theme_name, tray_icon_name,
                title_bar_mode=self.settings.get("title_bar", "Automatic"),
                highlight_text=self.settings.get("highlight_text", "Automatic")
            )
            self.save_settings()
            self.refresh_theme_ui()
        finally:
            self._is_applying_theme = False

    def retranslate_ui(self):
        """Dynamically refresh all UI labels, menus, actions, table headers, and sidebar when language changes."""
        from core.services.theme_service import init_app_font
        from core.services.language_service import get_current_language_code
        new_font = init_app_font(get_current_language_code())
        self.setFont(new_font)
        if hasattr(self, "download_table") and self.download_table:
            self.download_table.setFont(new_font)
        if hasattr(self, "category_tree") and self.category_tree:
            self.category_tree.setFont(new_font)
        if hasattr(self, "menuBar") and self.menuBar():
            self.menuBar().setFont(new_font)

        self.setup_actions()
        self.setup_menu_bar()
        self.setup_toolbar()

        # Retranslate table headers
        header_labels_info = [
            ("File Name", "Name of the downloaded file"),
            ("Size", "Total file size"),
            ("Status", "Current download status and percentage"),
            ("Time Left", "Estimated time remaining until completion"),
            ("Transfer Rate", "Current download transfer speed"),
            ("Last Try", "Timestamp of the last download attempt"),
            ("Date Added", "Timestamp when the download was added")
        ]
        if hasattr(self, "download_table") and self.download_table:
            self.download_table.setHorizontalHeaderLabels([self.tr(h[0]) for h in header_labels_info])
            for idx, (_, tooltip) in enumerate(header_labels_info):
                item = self.download_table.horizontalHeaderItem(idx)
                if item:
                    item.setToolTip(self.tr(tooltip))

        # Retranslate sidebar items
        if hasattr(self, "header_categories") and self.header_categories:
            self.header_categories.setText(0, self.tr("Categories"))
            self.header_categories.setToolTip(0, self.tr("Download categories"))
        if hasattr(self, "all_downloads_header") and self.all_downloads_header:
            self.all_downloads_header.setText(0, self.tr("All Downloads"))
            self.all_downloads_header.setToolTip(0, self.tr("Show all downloads regardless of category or status"))
            cat_map = {
                "Compressed": (self.tr("Compressed"), self.tr("Filter downloads in Compressed category")),
                "Documents": (self.tr("Documents"), self.tr("Filter downloads in Documents category")),
                "Music": (self.tr("Music"), self.tr("Filter downloads in Music category")),
                "Programs": (self.tr("Programs"), self.tr("Filter downloads in Programs category")),
                "Video": (self.tr("Video"), self.tr("Filter downloads in Video category")),
            }
            for i in range(self.all_downloads_header.childCount()):
                ch = self.all_downloads_header.child(i)
                orig_cat = ch.data(0, Qt.ItemDataRole.UserRole + 1)
                if orig_cat in cat_map:
                    ch.setText(0, cat_map[orig_cat][0])
                    ch.setToolTip(0, cat_map[orig_cat][1])
        if hasattr(self, "header_status") and self.header_status:
            self.header_status.setText(0, self.tr("Status"))
            self.header_status.setToolTip(0, self.tr("Filter by download status"))
        if hasattr(self, "item_unfinished") and self.item_unfinished:
            self.item_unfinished.setText(0, self.tr("Incomplete"))
            self.item_unfinished.setToolTip(0, self.tr("Show active, paused, or pending downloads"))
        if hasattr(self, "item_finished") and self.item_finished:
            self.item_finished.setText(0, self.tr("Finished"))
            self.item_finished.setToolTip(0, self.tr("Show completed downloads"))
        if hasattr(self, "header_schedule") and self.header_schedule:
            self.header_schedule.setText(0, self.tr("Schedule"))
            self.header_schedule.setToolTip(0, self.tr("Download scheduler and queues"))
        if hasattr(self, "queues_header") and self.queues_header:
            self.queues_header.setText(0, self.tr("Queues"))
            self.queues_header.setToolTip(0, self.tr("Download queues and scheduler"))
            for i in range(self.queues_header.childCount()):
                ch = self.queues_header.child(i)
                orig_q = ch.data(0, Qt.ItemDataRole.UserRole + 1) or ch.text(0)
                display_q = self.tr("Main download queue") if orig_q == "Main download queue" else (self.tr("Synchronization queue") if orig_q == "Synchronization queue" else self.tr(orig_q))
                ch.setText(0, display_q)
                ch.setToolTip(0, self.tr("Queue: %1").replace("%1", display_q))
        if hasattr(self, "data_usage_widget") and self.data_usage_widget and hasattr(self.data_usage_widget, "retranslate_ui"):
            self.data_usage_widget.retranslate_ui()

    def preview_appearance(self, theme_name, accent_name=None, icon_theme_name=None, tray_icon_name=None, title_bar_mode=None, highlight_text=None):
        self._is_previewing = True
        if getattr(self, "_is_applying_theme", False):
            return
        self._is_applying_theme = True
        try:
            tb = title_bar_mode if title_bar_mode is not None else getattr(self, "settings", {}).get("title_bar", "Automatic")
            ht = highlight_text if highlight_text is not None else getattr(self, "settings", {}).get("highlight_text", "Automatic")
            apply_app_theme(theme_name, accent_name, icon_theme_name, tray_icon_name, title_bar_mode=tb, highlight_text=ht)
            self.refresh_theme_ui()
        finally:
            self._is_applying_theme = False

    def hideEvent(self, event):
        super().hideEvent(event)
        if hasattr(self, "timestamp_timer") and self.timestamp_timer.isActive():
            self.timestamp_timer.stop()
        if hasattr(self, "status_bar_timer") and self.status_bar_timer.isActive():
            self.status_bar_timer.stop()
        MemoryGuard.clean_and_trim()
        self.update_tray_action()

    def showEvent(self, event):
        super().showEvent(event)
        apply_titlebar_theme(get_current_titlebar_mode(), window=self)
        if hasattr(self, "timestamp_timer") and not self.timestamp_timer.isActive():
            self.timestamp_timer.start(10000)
        if hasattr(self, "status_bar_timer") and not self.status_bar_timer.isActive():
            self.status_bar_timer.start(1000)
        self._flush_pending_tray_updates()
        if getattr(self, "_show_details_panel_pref", False):
            self.update_details_panel()
        self.update_tray_action()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event and event.type() == QEvent.Type.WindowStateChange:
            if self.isMinimized():
                if hasattr(self, "timestamp_timer") and self.timestamp_timer.isActive():
                    self.timestamp_timer.stop()
                if hasattr(self, "status_bar_timer") and self.status_bar_timer.isActive():
                    self.status_bar_timer.stop()
                MemoryGuard.clean_and_trim()
            elif not self.isMinimized() and self.isVisible():
                if hasattr(self, "timestamp_timer") and not self.timestamp_timer.isActive():
                    self.timestamp_timer.start(10000)
                if hasattr(self, "status_bar_timer") and not self.status_bar_timer.isActive():
                    self.status_bar_timer.start(1000)
                self._flush_pending_tray_updates()

    def _flush_pending_tray_updates(self):
        if not getattr(self, "_pending_tray_updates", None):
            return
        updates = list(self._pending_tray_updates.values())
        self._pending_tray_updates.clear()
        
        sorting_was_enabled = self.download_table.isSortingEnabled()
        if sorting_was_enabled:
            self.download_table.setSortingEnabled(False)
        self.download_table.blockSignals(True)
        try:
            for item_ref, data in updates:
                if not self._is_item_valid(item_ref):
                    continue
                try:
                    self._apply_download_row_data(item_ref, data)
                except Exception:
                    pass
        finally:
            self.download_table.blockSignals(False)
            if sorting_was_enabled:
                self.download_table.setSortingEnabled(True)
            self._notify_views_changed()
            self.update_status_bar_speed()
            self.download_table.viewport().update()

    if _HAS_QTDBUS:
        @pyqtSlot(str, str, QtDBus.QDBusVariant)
        def _on_portal_setting_changed(self, namespace: str, key: str, value):
            if namespace == "org.freedesktop.appearance" and key == "color-scheme":
                self.on_system_theme_changed(force=True)
    else:
        def _on_portal_setting_changed(self, namespace: str, key: str, value):
            pass

    def on_system_theme_changed(self, *args, force=False):
        if getattr(self, "_is_previewing", False):
            return
        if not force and (
            getattr(self, "_is_applying_theme", False)
            or is_theme_change_active()
        ):
            return
        if not force:
            app = QApplication.instance()
            if app:
                for top in app.topLevelWidgets():
                    if top and top.isWindow() and top.isVisible() and type(top).__name__ == "OptionsDialog":
                        return
        current_theme = getattr(self, "settings", {}).get("theme", "BDM Auto (Default)")
        current_titlebar = getattr(self, "settings", {}).get("title_bar", "Automatic")
        if (str(current_theme).lower() in ("bdm auto (default)", "bdm auto", "bdmauto", "automatic", "auto", "system") or
            str(current_titlebar).lower() in ("auto", "auto (default)", "automatic", "system")):
            self.apply_theme_setting(current_theme)

    def apply_theme_setting(self, theme_name):
        accent_name = getattr(self, "settings", {}).get("accent", "BDM (Default)")
        icon_theme_name = getattr(self, "settings", {}).get("icon_theme", "BDM Auto (Default)")
        tray_icon_name = getattr(self, "settings", {}).get("tray_icon", "App Icon (Default)")
        title_bar_mode = getattr(self, "settings", {}).get("title_bar", "Automatic")
        highlight_text = getattr(self, "settings", {}).get("highlight_text", "Automatic")
        self.apply_appearance_setting(theme_name, accent_name, icon_theme_name, tray_icon_name, title_bar_mode, highlight_text)

    def refresh_theme_ui(self):
        app = QApplication.instance()
        if app:
            self.setPalette(app.palette())
        apply_titlebar_theme(get_current_titlebar_mode(), window=self)

        # Refresh category tree style & icons
        if hasattr(self, "category_tree"):
            self.style().unpolish(self.category_tree)
            self.style().polish(self.category_tree)
            self.category_tree.update()
            if hasattr(self, "all_downloads_header") and self.all_downloads_header:
                self.all_downloads_header.setIcon(0, get_themed_icon("all_downloads"))
                cat_icons = {
                    "Compressed": get_themed_icon("compressed"),
                    "Documents": get_themed_icon("documents"),
                    "Music": get_themed_icon("music"),
                    "Programs": get_themed_icon("programs"),
                    "Video": get_themed_icon("video")
                }
                for i in range(self.all_downloads_header.childCount()):
                    child = self.all_downloads_header.child(i)
                    if child and child.text(0) in cat_icons:
                        child.setIcon(0, cat_icons[child.text(0)])

            if hasattr(self, "item_unfinished") and self.item_unfinished:
                self.item_unfinished.setIcon(0, get_themed_icon("unfinished"))
            if hasattr(self, "item_finished") and self.item_finished:
                self.item_finished.setIcon(0, get_themed_icon("finished"))

            # Refresh Queues section icons
            if hasattr(self, "queues_header") and self.queues_header:
                self.queues_header.setIcon(0, get_themed_icon("scheduler"))
                for i in range(self.queues_header.childCount()):
                    child = self.queues_header.child(i)
                    if child:
                        child.setIcon(0, get_themed_icon("scheduler"))

        # Refresh action icons
        action_icon_map = {
            "action_add_url": ("add_url", False),
            "action_paste_url": ("add_url", False),
            "action_batch_download": ("add_url", False),
            "action_import_links": ("add_url", False),
            "action_exit": ("exit", False),
            "action_stop": ("stop", True),
            "action_stop_all": ("stop_all", True),
            "action_resume": ("resume", True),
            "action_download_now": ("resume", True),
            "action_redownload": ("unfinished", True),
            "action_delete": ("delete", True),
            "action_clear": ("clear_completed", False),
            "action_options": ("options", False),
            "action_open_folder": ("open_folder", False),
            "action_scheduler": ("scheduler", False),
            "action_grabber": ("grabber", False),
            "action_media_downloader": ("media_downloader", False)
        }
        _fi = make_faded_icon
        for attr, (icon_name, use_fi) in action_icon_map.items():
            if hasattr(self, attr):
                ic = get_themed_icon(icon_name)
                if use_fi:
                    ic = _fi(ic)
                getattr(self, attr).setIcon(ic)

        if hasattr(self, "update_tray_action"):
            self.update_tray_action()

        if hasattr(self, "tray_icon") and self.tray_icon:
            tray_ic = get_themed_tray_icon()
            if not tray_ic.isNull():
                self.tray_icon.setIcon(tray_ic)

        if hasattr(self, "toolbar_hover_filter") and self.toolbar_hover_filter:
            self.toolbar_hover_filter.clear_cache()

        toolbar = self.findChild(QToolBar, "MainToolbar")
        if toolbar and hasattr(self, "get_toolbar_stylesheet"):
            toolbar.setStyleSheet(self.get_toolbar_stylesheet())

        app = QApplication.instance()
        if app:
            self.setPalette(app.palette())

        mb = self.menuBar()
        if mb and app:
            mb.setPalette(app.palette())
            app.style().unpolish(mb)
            app.style().polish(mb)
            mb.update()
            for m in mb.findChildren(QMenu):
                m.setPalette(app.palette())
                app.style().unpolish(m)
                app.style().polish(m)
                m.update()

        sb = self.statusBar()
        if sb and app:
            sb.setPalette(app.palette())
            app.style().unpolish(sb)
            app.style().polish(sb)
            sb.update()

        # Refresh central container, central splitter, splitter handles, and download table header
        if hasattr(self, "central_container") and self.central_container and app:
            self.central_container.setPalette(app.palette())
            app.style().unpolish(self.central_container)
            app.style().polish(self.central_container)
            self.central_container.update()

        splitter = getattr(self, "splitter", self.centralWidget())
        if splitter and isinstance(splitter, QSplitter) and app:
            splitter.setPalette(app.palette())
            app.style().unpolish(splitter)
            app.style().polish(splitter)
            for i in range(splitter.count()):
                h = splitter.handle(i)
                if h:
                    h.setPalette(app.palette())
                    app.style().unpolish(h)
                    app.style().polish(h)
                    h.update()
            splitter.update()

        if hasattr(self, "download_table") and self.download_table and app:
            self.download_table.setPalette(app.palette())
            app.style().unpolish(self.download_table)
            app.style().polish(self.download_table)
            hdr = self.download_table.horizontalHeader()
            if hdr:
                hdr.setPalette(app.palette())
                app.style().unpolish(hdr)
                app.style().polish(hdr)
                hdr.update()
            for row in range(self.download_table.rowCount()):
                item = self.download_table.item(row, 0)
                if item:
                    filename = item.text()
                    if filename:
                        item.setIcon(get_file_icon(filename))
            self.download_table.update()

        self.update_status_bar()
        self.update()
        self.repaint()

    def load_settings(self):
        settings = {
            "theme": "BDM Auto (Default)",
            "accent": "BDM (Default)",
            "icon_theme": "BDM Auto (Default)",
            "tray_icon": "App Icon (Default)",
            "title_bar": "Automatic",
            "highlight_text": "Automatic",
            "language": "system"
        }
        config_dir = get_config_dir()
        path = os.path.join(config_dir, "settings.json")
        if os.path.exists(path):
            try:
                with open(path, "r") as f:
                    file_settings = json.load(f)
                    settings.update(file_settings)
                    if "geometry" in settings:
                        self.restoreGeometry(QByteArray.fromHex(settings["geometry"].encode()))
                    if "windowState" in settings:
                        self.restoreState(QByteArray.fromHex(settings["windowState"].encode()))
                    
                    self.start_minimized_on_autostart = settings.get("start_minimized", False)
                    autostart_val = settings.get("autostart_enabled")
                    if autostart_val is None:
                        # Missing/null (e.g. upgraded from <= 0.3.3): fall back to
                        # the real desktop/portal state instead of persisting None.
                        self.autostart_enabled_pref = is_autostart_enabled()
                    else:
                        self.autostart_enabled_pref = bool(autostart_val)

                    header = self.download_table.horizontalHeader()
                    if "column_data" in settings:
                        for i, col in enumerate(settings["column_data"]):
                            logical_idx = col["logical_index"]
                            header.moveSection(header.visualIndex(logical_idx), i)
                            self.download_table.setColumnHidden(logical_idx, not col["visible"])
                            self.download_table.setColumnWidth(logical_idx, col["width"])
                    elif "column_widths" in settings:
                        for i, width in enumerate(settings["column_widths"]):
                            self.download_table.setColumnWidth(i, width)
            except Exception:
                pass

        from core.services.language_service import normalize_language_code
        settings["theme"] = normalize_theme_name(settings.get("theme"))
        settings["accent"] = normalize_accent_name(settings.get("accent"))
        settings["icon_theme"] = normalize_icon_theme_name(settings.get("icon_theme"))
        settings["tray_icon"] = normalize_tray_icon_name(settings.get("tray_icon"))
        settings["title_bar"] = normalize_titlebar_name(settings.get("title_bar"))
        settings["highlight_text"] = normalize_highlight_text_name(settings.get("highlight_text"))
        settings["language"] = normalize_language_code(settings.get("language", "system"))
        settings["table_style"] = settings.get("table_style", "classic")
        self.system_notifications = settings.get("system_notifications", False)
        settings["system_notifications"] = self.system_notifications
        settings["silent_download"] = settings.get("silent_download", False)
        settings["show_start_dialog"] = settings.get("show_start_dialog", True)
        settings["show_progress_dialog"] = settings.get("show_progress_dialog", True)
        settings["show_complete_dialog"] = settings.get("show_complete_dialog", True)
        settings["show_queue_complete_dialog"] = settings.get("show_queue_complete_dialog", False)
        settings["show_details_panel"] = settings.get("show_details_panel", False)
        settings["details_panel_tab"] = settings.get("details_panel_tab", 0)
        settings["selected_download"] = settings.get("selected_download", {})
        settings["table_details_splitter_sizes"] = settings.get("table_details_splitter_sizes", [])
        settings["precheck_delete_files_from_disk"] = settings.get("precheck_delete_files_from_disk", False)
        self.precheck_delete_files_from_disk = settings["precheck_delete_files_from_disk"]
        settings["prefetch_download"] = settings.get("prefetch_download", True)

        apply_app_theme(
            settings["theme"],
            settings["accent"],
            settings["icon_theme"],
            settings["tray_icon"],
            title_bar_mode=settings["title_bar"],
            highlight_text=settings["highlight_text"]
        )

        if hasattr(self, "tray_icon") and self.tray_icon:
            tray_ic = get_themed_tray_icon(settings["tray_icon"])
            if not tray_ic.isNull():
                self.tray_icon.setIcon(tray_ic)

        self.set_table_style(settings["table_style"], initial=True)

        show_status_bar = settings.get("show_status_bar", True)
        self.toggle_status_bar(show_status_bar, save=False)

        sb_items = settings.get("status_bar_items", {})
        if hasattr(self, "action_sb_memory"):
            self.action_sb_memory.setChecked(sb_items.get("memory", True))
        if hasattr(self, "action_sb_aria2"):
            self.action_sb_aria2.setChecked(sb_items.get("aria2", False))
        if hasattr(self, "action_sb_ipc"):
            self.action_sb_ipc.setChecked(sb_items.get("ipc", False))
        if hasattr(self, "action_sb_media"):
            self.action_sb_media.setChecked(sb_items.get("media", True))
            if sb_items.get("media", True):
                self.update_status_bar_media()
        if hasattr(self, "action_sb_speed"):
            self.action_sb_speed.setChecked(sb_items.get("speed", False))
        if hasattr(self, "action_sb_public_ip"):
            self.action_sb_public_ip.setChecked(sb_items.get("public_ip", False))
            if sb_items.get("public_ip", False):
                self.fetch_public_ip_async()
        if hasattr(self, "action_sb_proxy"):
            self.action_sb_proxy.setChecked(sb_items.get("proxy", False))
            if sb_items.get("proxy", False):
                self.update_status_bar_proxy()
        self._update_status_bar_visibility()

        show_toolbar = settings.get("show_toolbar", True)
        self._on_toolbar_toggled(show_toolbar, save=False)

        hide_categories = settings.get("hide_categories", False)
        self.toggle_hide_categories(hide_categories, save=False)

        show_data_usage = settings.get("show_data_usage", False)
        self.toggle_data_usage(show_data_usage, save=False)
        self.settings = settings
        return settings

    def set_table_style(self, style_name: str, initial=False):
        """Switches between Classic and Modern table presentation styles."""
        style_name = (style_name or "classic").lower()
        self.table_style = style_name

        if hasattr(self, "action_table_style_classic"):
            self.action_table_style_classic.setChecked(style_name == "classic")
        if hasattr(self, "action_table_style_modern"):
            self.action_table_style_modern.setChecked(style_name == "modern")

        if style_name == "modern":
            from ui.delegates import ModernTableDelegate
            if not hasattr(self, "_modern_delegate") or self._modern_delegate is None:
                self._modern_delegate = ModernTableDelegate(self.download_table)
            self.download_table.setItemDelegate(self._modern_delegate)
            self.download_table.verticalHeader().setDefaultSectionSize(50)
            for r in range(self.download_table.rowCount()):
                self.download_table.setRowHeight(r, 50)
        else:
            # Classic style - exact unmodified original
            if hasattr(self, "_default_table_delegate") and self._default_table_delegate:
                self.download_table.setItemDelegate(self._default_table_delegate)
            self.download_table.verticalHeader().setDefaultSectionSize(26)
            for r in range(self.download_table.rowCount()):
                self.download_table.setRowHeight(r, 26)

        self.download_table.viewport().update()
        if not initial and hasattr(self, "save_settings"):
            self.save_settings()

    def show_header_context_menu(self, pos):
        menu = QMenu(self)
        header = self.download_table.horizontalHeader()

        # Add toggle action for each column in visual order
        for visual_idx in range(self.download_table.columnCount()):
            logical_idx = header.logicalIndex(visual_idx)
            header_item = self.download_table.horizontalHeaderItem(logical_idx)
            col_name = header_item.text() if header_item else f"Column {logical_idx + 1}"
            is_visible = not self.download_table.isColumnHidden(logical_idx)

            act = QAction(col_name, menu)
            act.setCheckable(True)
            act.setChecked(is_visible)

            def make_toggle(l_idx=logical_idx):
                return lambda checked: self.toggle_column_visibility(l_idx, checked)

            act.triggered.connect(make_toggle(logical_idx))
            menu.addAction(act)

        menu.addSeparator()
        act_columns = QAction("Columns...", self)
        act_columns.triggered.connect(self.open_column_dialog)
        menu.addAction(act_columns)
        menu.exec(self.download_table.horizontalHeader().viewport().mapToGlobal(pos))

    def toggle_column_visibility(self, logical_idx: int, visible: bool):
        if not visible:
            visible_count = sum(
                1 for i in range(self.download_table.columnCount())
                if not self.download_table.isColumnHidden(i) and i != logical_idx
            )
            if visible_count == 0:
                return
        self.download_table.setColumnHidden(logical_idx, not visible)
        self.save_settings()

    def open_column_dialog(self):
        header = self.download_table.horizontalHeader()
        columns_data = []
        
        # Map visual index to logical index to get current visual order
        for i in range(self.download_table.columnCount()):
            logical_idx = header.logicalIndex(i)
            name = self.download_table.horizontalHeaderItem(logical_idx).text()
            visible = not self.download_table.isColumnHidden(logical_idx)
            width = self.download_table.columnWidth(logical_idx)
            columns_data.append({
                "name": name, 
                "visible": visible, 
                "width": width, 
                "logical_index": logical_idx
            })
            
        from ui.dialogs import ColumnDialog
        dlg = ColumnDialog(columns_data, self)
        if dlg.exec():
            new_data = dlg.get_results()
            self.apply_column_settings(new_data)
            self.save_settings()
        dlg.deleteLater()

    def apply_column_settings(self, data):
        header = self.download_table.horizontalHeader()
        for i, col in enumerate(data):
            logical_idx = col["logical_index"]
            header.moveSection(header.visualIndex(logical_idx), i)
            self.download_table.setColumnHidden(logical_idx, not col["visible"])
            self.download_table.setColumnWidth(logical_idx, col["width"])

    def _on_table_cell_double_clicked(self, row: int, column: int):
        """Restores progress dialog on double click if download is active, or opens file if complete."""
        if row < 0 or row >= self.download_table.rowCount():
            return
        item_0 = self.download_table.item(row, 0)
        if not item_0:
            return

        if self._is_download_active(item_0):
            self.show_download_progress_dialog(item_0)
        else:
            status_item = self.download_table.item(row, 2)
            logic_status = status_item.data(Qt.ItemDataRole.UserRole + 1) if status_item else ""
            status_text = status_item.text() if status_item else ""
            is_completed = (logic_status in ["Complete", "Finished"] or status_text in ["Complete", "Finished"] or (item_0.data(Qt.ItemDataRole.UserRole + 11) == "Complete"))
            if is_completed:
                path = item_0.data(Qt.ItemDataRole.UserRole + 1)
                if path and os.path.exists(path):
                    open_file_generic(path)
                else:
                    self.ctx_properties(item_0)
            elif logic_status in ["Paused", "Cancelled", "Error"]:
                self.resume_selected_download()

    def show_context_menu(self, pos):
        item = self.download_table.itemAt(pos)
        if not item: return

        selected_rows = set(it.row() for it in self.download_table.selectedItems())
        if item.row() not in selected_rows:
            self.download_table.selectRow(item.row())
        
        row_index = item.row()
        item_0 = self.download_table.item(row_index, 0)
        
        status_item = self.download_table.item(row_index, 2)
        logic_status = status_item.data(Qt.ItemDataRole.UserRole + 1) if status_item else ""
        status_text = status_item.text() if status_item else ""
        
        is_completed = (logic_status in ["Complete", "Finished"] or status_text in ["Complete", "Finished"] or (item_0.data(Qt.ItemDataRole.UserRole + 11) == "Complete"))
        is_active = self._is_download_active(item_0)
        is_pausable = not is_completed and is_active
        is_resumable = not is_completed and not is_active

        menu = QMenu(self)
        
        _fi = make_faded_icon

        act_open     = QAction(_fi(get_themed_icon("documents")),   "Open",             self)
        act_open_with= QAction(_fi(get_themed_icon("documents")),   "Open with...",     self)
        act_open_folder = QAction(get_themed_icon("open_folder"),   "Open folder",      self)
        act_move     = QAction(_fi(get_themed_icon("open_folder")), "Move...",           self)
        act_rename   = QAction(_fi(get_themed_icon("documents")),   "Rename...",         self)

        act_move.setEnabled(is_completed)
        act_rename.setEnabled(is_completed)
        act_open.setEnabled(is_completed)
        act_open_with.setEnabled(is_completed)

        menu.addActions([act_open, act_open_with, act_open_folder, act_move, act_rename])
        menu.addSeparator()

        # Enhanced State Logic for Context Menu
        act_stop = QAction(_fi(get_themed_icon("stop")),   "Stop/Pause Download", self)
        act_stop.triggered.connect(self.stop_selected_download)
        act_stop.setEnabled(is_pausable)

        act_resume = QAction(_fi(get_themed_icon("resume")), "Resume download", self)
        act_resume.triggered.connect(self.resume_selected_download)
        act_resume.setEnabled(is_resumable)

        # Check if progress dialog is currently visible or hidden
        is_progress_hidden = True
        key = self._get_item_key(item_0)
        if key and key in getattr(self, "active_downloads", {}):
            entry = self.active_downloads.get(key)
            if isinstance(entry, DownloadProgressDialog) and MemoryGuard.is_widget_alive(entry):
                if entry.isVisible() and not entry.isMinimized() and not entry.isHidden():
                    is_progress_hidden = False
        elif not is_active:
            is_progress_hidden = False

        can_show_progress = (is_active and is_progress_hidden) or (logic_status == "Queued")
        act_show_progress = QAction(get_themed_icon("resume") if can_show_progress else _fi(get_themed_icon("resume")), self.tr("Show progress window"), self)
        act_show_progress.triggered.connect(lambda _, it=item_0: self.ctx_show_progress_dialog(it))
        act_show_progress.setEnabled(bool(can_show_progress))
        
        menu.addActions([act_resume, act_stop, act_show_progress])
        menu.addSeparator()

        act_redownload = QAction(get_themed_icon("unfinished"), "Redownload", self)
        act_refresh = QAction(get_themed_icon("clear_completed"), "Refresh download address", self)
        menu.addActions([act_redownload, act_refresh])
        menu.addSeparator()
        
        act_delete = QAction(get_themed_icon("delete"), "Delete", self)
        act_delete.triggered.connect(self.delete_selected_download)
        menu.addAction(act_delete)
        menu.addSeparator()

        # Queue Management: Move to queue & Delete from queue (Below Delete, Above Properties)
        menu_queue = menu.addMenu(get_themed_icon("scheduler"), "Move to queue")
        
        existing_queues = []
        if hasattr(self, "_queues_data") and self._queues_data:
            for q in self._queues_data:
                qname = q.get("name") if isinstance(q, dict) else str(q)
                if qname and qname not in existing_queues:
                    existing_queues.append(qname)
        if "Main download queue" not in existing_queues:
            existing_queues.insert(0, "Main download queue")
        if "Synchronization queue" not in existing_queues:
            existing_queues.append("Synchronization queue")

        current_item_queue = item_0.data(Qt.ItemDataRole.UserRole + 8) or "Main download queue"

        for qname in existing_queues:
            act_q = menu_queue.addAction(qname)
            if qname == current_item_queue:
                act_q.setCheckable(True)
                act_q.setChecked(True)
            act_q.triggered.connect(lambda checked=False, qn=qname: self._move_selected_to_queue(qn))

        menu_queue.addSeparator()
        act_create_queue = menu_queue.addAction(get_themed_icon("add_url"), "Create new queue...")
        act_create_queue.triggered.connect(self._create_new_queue_and_move_selected)

        act_del_from_queue = QAction(get_themed_icon("clear"), "Delete from queue", self)
        act_del_from_queue.triggered.connect(self._delete_selected_from_queue)
        act_del_from_queue.setEnabled(bool(item_0.data(Qt.ItemDataRole.UserRole + 8)))
        menu.addAction(act_del_from_queue)
        menu.addSeparator()
        
        act_props = QAction(get_themed_icon("options"), "Properties", self)
        menu.addAction(act_props)

        act_open.triggered.connect(lambda: self.ctx_open_file(item))
        act_open_with.triggered.connect(lambda: self.ctx_open_with(item))
        act_open_folder.triggered.connect(lambda: self.ctx_open_folder(item))
        act_move.triggered.connect(lambda: self.ctx_move(item))
        act_rename.triggered.connect(lambda: self.ctx_rename(item))
        act_redownload.triggered.connect(lambda: self.ctx_redownload(item))
        act_refresh.triggered.connect(lambda: self.ctx_refresh_address(item))
        act_props.triggered.connect(lambda: self.ctx_properties(item))

        menu.exec(self.download_table.viewport().mapToGlobal(pos))

    def ctx_show_progress_dialog(self, item):
        if not item:
            return
        row = item.row() if hasattr(item, "row") else -1
        if row >= 0:
            item_0 = self.download_table.item(row, 0)
            if item_0:
                if not self._is_download_active(item_0):
                    self.resume_selected_download()
                    return
                self.show_download_progress_dialog(item_0)
                return
        self.show_download_progress_dialog(item)

    def ctx_open_file(self, item):
        row = item.row()
        item_0 = self.download_table.item(row, 0)
        path = item_0.data(Qt.ItemDataRole.UserRole + 1)
        if path and os.path.exists(path):
            if not open_file_generic(path):
                QMessageBox.critical(self, "Error", "Failed to open the file with the system default application.")
        else:
            QMessageBox.warning(self, "Error", "File does not exist.")

    def ctx_open_with(self, item):
        row = item.row()
        item_0 = self.download_table.item(row, 0)
        path = item_0.data(Qt.ItemDataRole.UserRole + 1)
        if not path or not os.path.exists(path):
             QMessageBox.warning(self, "Error", "File does not exist.")
             return
        
        open_with(path)

    def ctx_open_folder(self, item):
        row = item.row()
        item_0 = self.download_table.item(row, 0)
        path = item_0.data(Qt.ItemDataRole.UserRole + 1)
        show_in_folder(path)

    def open_downloads_folder_generic(self):
        path = get_user_downloads_dir()
        show_in_folder(path)

    def ctx_move(self, item):
        row = item.row()
        item_0 = self.download_table.item(row, 0)
        old_path = item_0.data(Qt.ItemDataRole.UserRole + 1)
        if not old_path or not os.path.exists(old_path):
            QMessageBox.warning(self, "Error", "File not found to move.")
            return

        filename = os.path.basename(old_path)
        folder = os.path.dirname(old_path)

        portal_fn = _resolve_symbol("choose_portal_save_path", choose_portal_save_path)
        new_path = portal_fn("Move File", filename, folder)

        if new_path and new_path != old_path:
            try:
                shutil.move(old_path, new_path)
                new_filename = os.path.basename(new_path)
                item_0.setText(new_filename)
                item_0.setToolTip(new_filename)
                item_0.setData(Qt.ItemDataRole.UserRole + 1, new_path)
                self.save_data()
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to move file: {e}")

    def ctx_rename(self, item):
        row = item.row()
        item_0 = self.download_table.item(row, 0)
        old_path = item_0.data(Qt.ItemDataRole.UserRole + 1)
        if not old_path or not os.path.exists(old_path):
            QMessageBox.warning(self, "Error", "File not found to rename.")
            return

        folder = os.path.dirname(old_path)
        old_filename = os.path.basename(old_path)

        rename_dlg_cls = _resolve_symbol("RenameDialog", RenameDialog)
        dialog = rename_dlg_cls(old_filename, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            new_filename = dialog.get_filename()

            if new_filename and new_filename != old_filename:
                new_path = os.path.join(folder, new_filename)

                if os.path.exists(new_path):
                    QMessageBox.warning(self, "Error", f"A file named '{new_filename}' already exists in this directory.")
                    return

                try:
                    shutil.move(old_path, new_path)
                    item_0.setText(new_filename)
                    item_0.setToolTip(new_filename)
                    item_0.setData(Qt.ItemDataRole.UserRole + 1, new_path)
                    self.save_data()
                except Exception as e:
                    QMessageBox.critical(self, "Error", f"Failed to rename file: {e}")

    def ctx_redownload(self, item):
        row = item.row()
        item_0 = self.download_table.item(row, 0)
        path = item_0.data(Qt.ItemDataRole.UserRole + 1)
        url = item_0.data(Qt.ItemDataRole.UserRole)
        
        # Stop any active download for this item first
        key = self._get_item_key(item_0)
        if key in self.active_downloads:
            dialog = self.active_downloads.pop(key, None)
            self._stop_worker_entry(dialog)
            
        if path and os.path.exists(path):
            try: os.remove(path)
            except: pass
        if path and os.path.exists(path + ".tmpbdm"):
            try: os.remove(path + ".tmpbdm")
            except: pass
        if path and os.path.exists(path + ".aria2"):
            try: os.remove(path + ".aria2")
            except: pass
        
        # Clear completed flag & reset status metadata
        item_0.setData(Qt.ItemDataRole.UserRole + 11, None)
        self._set_status_text(row, "Pending")
        status_item = self.download_table.item(row, 2)
        if status_item:
            status_item.setData(Qt.ItemDataRole.UserRole, None)
            status_item.setData(Qt.ItemDataRole.UserRole + 1, "Pending")
        
        self._set_sortable_item(row, 3, "...", parse_time_to_sec)
        self._set_sortable_item(row, 4, "...", parse_size_to_bytes)
        self._set_row_bold(row, True)
        
        # Update last try timestamp immediately before restarting
        new_timestamp = str(time.time())
        item_0.setData(Qt.ItemDataRole.UserRole + 2, new_timestamp)
        self._set_timestamp_item(row, 5, format_timestamp_relative(new_timestamp, max_relative_seconds=300))

        self._start_download_worker(url, item_0)

    def ctx_refresh_address(self, item):
        row = item.row()
        item_0 = self.download_table.item(row, 0)
        url = item_0.data(Qt.ItemDataRole.UserRole)
        
        from ui.dialogs import RefreshAddressDialog
        dlg = RefreshAddressDialog(url, self)
        if dlg.exec():
            new_url = dlg.get_url()
            if new_url:
                item_0.setData(Qt.ItemDataRole.UserRole, new_url)
                self.save_data()

    def ctx_properties(self, item):
        row = item.row()
        item_0 = self.download_table.item(row, 0)
        data = {
            "row": row,
            "item": item_0,
            "url": item_0.data(Qt.ItemDataRole.UserRole) or "",
            "referer": item_0.data(Qt.ItemDataRole.UserRole + 15) or item_0.data(Qt.ItemDataRole.UserRole) or "",
            "path": item_0.data(Qt.ItemDataRole.UserRole + 1) or "",
            "filename": item_0.text(),
            "status": self.download_table.item(row, 2).text(),
            "size": self.download_table.item(row, 1).text(),
            "date_added": format_timestamp_relative(item_0.data(Qt.ItemDataRole.UserRole + 3), max_relative_seconds=0), # Force full time for properties
            "last_try": format_timestamp_relative(item_0.data(Qt.ItemDataRole.UserRole + 2), max_relative_seconds=0) # Force full time for properties
        }
        # Keep reference
        self._prop_dlg = PropertiesDialog(data, self)
        self._prop_dlg.show()

    def _move_selected_to_queue(self, queue_name: str):
        """Assigns selected download items to the specified queue."""
        selected_rows = set(it.row() for it in self.download_table.selectedItems())
        if not selected_rows:
            return
        for r in selected_rows:
            item_0 = self.download_table.item(r, 0)
            if item_0:
                item_0.setData(Qt.ItemDataRole.UserRole + 8, queue_name)
        self.save_data()
        current_cat = self.category_tree.currentItem()
        if current_cat:
            self.filter_downloads(current_cat, 0)

    def _delete_selected_from_queue(self):
        """Removes selected download items from any queue."""
        selected_rows = set(it.row() for it in self.download_table.selectedItems())
        if not selected_rows:
            return
        for r in selected_rows:
            item_0 = self.download_table.item(r, 0)
            if item_0:
                item_0.setData(Qt.ItemDataRole.UserRole + 8, "")
        self.save_data()
        current_cat = self.category_tree.currentItem()
        if current_cat:
            self.filter_downloads(current_cat, 0)

    def _create_new_queue_and_move_selected(self):
        """Prompts for a new queue name, creates it, and moves selected items to it."""
        from PyQt6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, self.tr("New Queue"), self.tr("Enter queue name:"))
        if ok and name.strip():
            queue_name = name.strip()
            from ui.dialogs.scheduler import _make_default_queue
            if not hasattr(self, "_queues_data") or not self._queues_data:
                self._queues_data = []

            if not any(q.get("name") == queue_name for q in self._queues_data):
                new_q = _make_default_queue(queue_name)
                self._queues_data.append(new_q)
                try:
                    upsert_queue(new_q)
                except Exception:
                    pass

                if hasattr(self, "queues_header") and self.queues_header:
                    child = QTreeWidgetItem(self.queues_header, [queue_name])
                    child.setIcon(0, get_themed_icon("scheduler"))
                    child.setToolTip(0, self.tr("Queue: %1").replace("%1", queue_name))
                    child.setData(0, Qt.ItemDataRole.UserRole, "queue")
                    child.setData(0, Qt.ItemDataRole.UserRole + 1, queue_name)
                    if not hasattr(self, "_sidebar_queue_names"):
                        self._sidebar_queue_names = []
                    self._sidebar_queue_names.append(queue_name)

            self._move_selected_to_queue(queue_name)

    def open_add_url(self, paste_clipboard=False):
        from ui.dialogs import AddUrlDialog
        self._add_url_dialog = AddUrlDialog(self, paste_clipboard=paste_clipboard)
        self._add_url_dialog.accepted.connect(lambda: self._handle_add_url_accepted(self._add_url_dialog))
        self._add_url_dialog.show()
        self._add_url_dialog.raise_()
        self._add_url_dialog.activateWindow()

    def _handle_add_url_accepted(self, dialog):
        if getattr(dialog, "is_batch_mode", False):
            url = dialog.get_url()
            self.open_batch_pattern(initial_url=url)
            return
        if getattr(dialog, "is_batch_list_mode", False):
            urls = getattr(dialog, "batch_urls", [])
            if urls:
                self.open_batch_download(urls, is_import=True)
                return
        url = dialog.get_url()
        if url:
            if getattr(dialog, "is_media_mode", False):
                self.open_media_downloader(url=url, auto_analyze=True)
            else:
                prefetched = getattr(dialog, "get_prefetched_info", lambda: None)()
                if prefetched and isinstance(prefetched, dict) and prefetched.get("url") == url and not prefetched.get("error"):
                    self.on_file_info_fetched(prefetched)
                else:
                    self.process_incoming_url(url)

    def open_batch_pattern(self, initial_url: str = None):
        """Opens the Batch Pattern Dialog to generate wildcard URLs.

        Uses show() (non-blocking) instead of exec() so the Qt modal event loop
        is not seized, keeping any concurrently shown download popup interactive.
        """
        from ui.dialogs import BatchPatternDialog
        dlg = BatchPatternDialog(self, initial_url=initial_url or "")
        if not hasattr(self, "_batch_pattern_dialogs"):
            self._batch_pattern_dialogs = []
        self._batch_pattern_dialogs.append(dlg)
        dlg.finished.connect(lambda _result, d=dlg: self._batch_pattern_dialogs.remove(d)
                             if d in self._batch_pattern_dialogs else None)
        dlg.accepted.connect(lambda d=dlg: self._on_batch_pattern_accepted(d))
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _on_batch_pattern_accepted(self, dlg):
        """Called when BatchPatternDialog is accepted; chains into open_batch_download."""
        urls = dlg.get_generated_urls()
        if urls:
            self.open_batch_download(urls, is_import=False)

    def update_import_links_action_state(self):
        """Disables 'Import Links from Clipboard' action when clipboard is empty or has no download links."""
        if not hasattr(self, "action_import_links"):
            return
        try:
            cb = QApplication.clipboard()
            text = cb.text().strip() if cb else ""
            has_links = bool(text and any(
                line.strip().startswith(("http://", "https://", "ftp://", "magnet:"))
                for line in text.split("\n")
            ))
            self.action_import_links.setEnabled(has_links)
        except Exception:
            pass

    def open_batch_clipboard(self):
        """Extracts URLs from system clipboard and opens Batch Download Review."""
        text = QApplication.clipboard().text().strip()
        lines = [line.strip() for line in text.split("\n") if line.strip().startswith(("http://", "https://", "ftp://", "magnet:"))]
        if lines:
            self.open_batch_download(lines, is_import=True)

    def open_batch_download(self, urls_or_items, is_import: bool = False):
        """Opens the Batch Download Review dialog with the provided items.

        Uses show() (non-blocking) instead of exec() so the Qt modal event loop
        is not seized, allowing browser-extension download popups (DownloadFileInfoDialog)
        to remain fully interactive while the batch dialog is open.
        """
        if not urls_or_items:
            return
        from ui.dialogs import BatchDownloadDialog
        dlg = BatchDownloadDialog(urls_or_items, parent=self, main_window=self, is_import=is_import)
        # Keep a strong reference so the dialog is not garbage-collected while open.
        if not hasattr(self, "_batch_download_dialogs"):
            self._batch_download_dialogs = []
        self._batch_download_dialogs.append(dlg)
        dlg.finished.connect(lambda _result, d=dlg: self._batch_download_dialogs.remove(d)
                             if d in self._batch_download_dialogs else None)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def add_batch_downloads(self, batch_files: list, queue_name: str = None, start_immediate: bool = True):
        """
        Adds multiple downloads from a batch in a single optimized pass, avoiding
        table redraw churn, redundant disk serialization, and thread starvation.
        """
        if not batch_files:
            return

        target_queue = queue_name or "Main download queue"
        queue_max = self._get_queue_max_concurrent(target_queue)
        active_in_queue = self._get_active_count_for_queue(target_queue)
        available_slots = max(0, queue_max - active_in_queue) if start_immediate else 0

        sorting_was_enabled = self.download_table.isSortingEnabled()
        self.download_table.setSortingEnabled(False)
        self.download_table.setUpdatesEnabled(False)
        self.download_table.blockSignals(True)

        config = load_category_config()
        categories = config.get("categories", {})
        current_ts = str(time.time())

        items_to_start = []
        added_count = 0

        try:
            for f in batch_files:
                url = f.get("url")
                if not url:
                    continue

                filename_guess = f.get("filename") or resolve_filename(url, {})
                custom_save_dir = f.get("save_dir")
                start_paused = f.get("start_paused", not start_immediate)
                referer = f.get("referer") or url
                user_agent = f.get("user_agent")
                cookies = f.get("cookies")

                # Determine category and save directory
                ext = os.path.splitext(filename_guess)[1].replace(".", "").lower()
                final_category = "General"
                for cat_name, cat_data in categories.items():
                    if ext in cat_data.get("extensions", "").split():
                        final_category = cat_name
                        break
                save_dir = custom_save_dir if custom_save_dir else (categories.get(final_category, {}).get("path") or get_user_downloads_dir())
                target_path = os.path.join(save_dir, filename_guess)

                row = 0
                self.download_table.insertRow(row)

                item_name = QTableWidgetItem(filename_guess)
                item_name.setToolTip(filename_guess)
                item_name.setData(Qt.ItemDataRole.UserRole, url)
                item_name.setIcon(get_file_icon(filename_guess))

                item_name.setData(Qt.ItemDataRole.UserRole + 1, target_path)
                item_name.setData(Qt.ItemDataRole.UserRole + 2, current_ts)  # Last Try
                item_name.setData(Qt.ItemDataRole.UserRole + 3, current_ts)  # Date Added
                item_name.setData(Qt.ItemDataRole.UserRole + 4, user_agent)
                item_name.setData(Qt.ItemDataRole.UserRole + 5, cookies)
                item_name.setData(Qt.ItemDataRole.UserRole + 8, target_queue)
                item_name.setData(Qt.ItemDataRole.UserRole + 14, True)  # Active queue execution
                item_name.setData(Qt.ItemDataRole.UserRole + 15, referer)
                item_name.setData(Qt.ItemDataRole.UserRole + 18, True)  # Batch item flag

                self.download_table.setItem(row, 0, item_name)
                self._set_sortable_item(row, 1, "?", parse_size_to_bytes)

                can_start = start_immediate and not start_paused and (len(items_to_start) < available_slots)
                if can_start:
                    self._set_status_text(row, "Pending")
                    self._set_sortable_item(row, 3, "...", parse_time_to_sec)
                    self._set_sortable_item(row, 4, "...", parse_size_to_bytes)
                    self._set_row_bold(row, True)
                    items_to_start.append((url, item_name, filename_guess, save_dir, referer, user_agent, cookies))
                elif start_immediate and not start_paused:
                    self._set_status_text(row, "Queued")
                    self._set_sortable_item(row, 3, "", parse_time_to_sec)
                    self._set_sortable_item(row, 4, "", parse_size_to_bytes)
                    self._set_row_bold(row, False)
                else:
                    self._set_status_text(row, "Paused")
                    self._set_sortable_item(row, 3, "", parse_time_to_sec)
                    self._set_sortable_item(row, 4, "", parse_size_to_bytes)
                    self._set_row_bold(row, False)

                self._set_timestamp_item(row, 5, format_timestamp_relative(current_ts, max_relative_seconds=300))
                self._set_timestamp_item(row, 6, format_timestamp_relative(current_ts, max_relative_seconds=30))
                added_count += 1
        finally:
            self.download_table.blockSignals(False)
            self.download_table.setUpdatesEnabled(True)
            if sorting_was_enabled:
                self.download_table.setSortingEnabled(True)
            self.download_table.viewport().update()

        # Start workers only up to queue concurrency limit
        for url, item_ref, fn, sdir, ref, ua, ck in items_to_start:
            try:
                self._start_download_worker(
                    url, item_ref, resume_filename=fn, custom_save_dir=sdir,
                    show_dialog=False, user_agent=ua, cookies=ck, referrer=ref
                )
            except Exception:
                pass

        self.save_data()
        self.update_ui_states()
        self.update_status_bar_items()
        self.update_status_bar_speed()

        QMessageBox.information(
            self,
            self.tr("Batch Added"),
            self.tr(f"Successfully added {added_count} download{'s' if added_count != 1 else ''} to '{target_queue}'.")
        )

    def process_incoming_url(self, data, allow_duplicate=False):
        """Fetches file info and shows the popup without stealing focus for main window"""
        if is_debug_mode():
            logger.debug("[MainWindow] process_incoming_url invoked with data: %s", data[:300])

        url = ""
        user_agent = ""
        cookies = ""
        referrer = ""
        is_media_flag = False
        selected_quality = ""
        custom_title = ""
        size_bytes = 0
        size_str = ""
        req_ext = ""
        req_method = ""
        req_filename = ""
        req_audio_url = ""
        req_sabr = None

        is_json = False
        if isinstance(data, str) and data.strip().startswith("{"):
            try:
                import json
                j = json.loads(data)
                url = j.get("url", "")
                user_agent = j.get("userAgent") or j.get("user_agent", "")
                cookies = j.get("cookies", "")
                referrer = j.get("referrer", "")
                is_media_flag = bool(j.get("isMedia") or j.get("is_media", False))
                selected_quality = j.get("quality", "")
                custom_title = j.get("title", "")
                size_bytes = int(j.get("sizeBytes") or j.get("size_bytes", 0) or 0)
                size_str = j.get("sizeStr") or j.get("size_str", "")
                req_ext = j.get("ext") or ""
                req_method = str(j.get("method") or "").strip()
                req_filename = str(j.get("filename") or "").strip()
                req_audio_url = str(j.get("audioUrl") or "").strip()
                raw_sabr = j.get("sabr")
                req_sabr = raw_sabr if isinstance(raw_sabr, dict) and raw_sabr else None
                is_json = True
            except Exception:
                is_json = False
                req_ext = ""
                req_method = ""
                req_filename = ""
                req_audio_url = ""
                req_sabr = None

        if not is_json:
            parts = str(data).split("|")
            url = parts[0]
            user_agent = parts[1] if len(parts) > 1 else ""
            cookies = parts[2] if len(parts) > 2 else ""
            referrer = parts[3] if len(parts) > 3 else ""
            is_media_flag = (len(parts) > 4 and parts[4] in ("1", "true", "True"))
            selected_quality = parts[5] if len(parts) > 5 else ""
            if len(parts) >= 9:
                if parts[-2].strip().isdigit() or parts[-1].strip().startswith("~") or any(u in parts[-1] for u in ("B", "KB", "MB", "GB")):
                    size_str = parts[-1]
                    size_bytes = int(parts[-2].strip()) if parts[-2].strip().isdigit() else 0
                    custom_title = "|".join(parts[6:-2])
                else:
                    custom_title = "|".join(parts[6:])
            elif len(parts) > 6:
                custom_title = "|".join(parts[6:])

        if not url:
            if is_debug_mode():
                logger.debug("[MainWindow] process_incoming_url: Empty URL, skipping.")
            return

        from urllib.parse import urlparse

        parsed_incoming = urlparse(url)
        if parsed_incoming.scheme not in ("http", "https"):
            if is_debug_mode():
                logger.debug(
                    "[MainWindow] process_incoming_url: Rejecting URL without http/https scheme: %s",
                    url[:300],
                )
            return

        from core.utils import is_media_downloader_url, is_canonical_media_page_url, is_generic_media_title, POPULAR_MEDIA_DOMAINS

        if is_debug_mode():
            logger.debug("[MainWindow] Parsed IPC input: url=%s, is_media_flag=%s, quality=%r, title=%r, size_str=%s",
                         url, is_media_flag, selected_quality, custom_title, size_str or size_bytes)

        # Direct method: the extension resolved the chosen quality into stream URLs and
        # Aria2 performs every transfer. Never fall through to the yt-dlp pipeline.
        if req_method == "direct":
            from core.media.direct import start_direct_download
            handled = start_direct_download(self, {
                "url": url,
                "userAgent": user_agent,
                "cookies": cookies,
                "referrer": referrer,
                "title": custom_title,
                "filename": req_filename,
                "ext": req_ext,
                "sizeBytes": size_bytes,
                "sizeStr": size_str,
                "audioUrl": req_audio_url,
                "sabr": req_sabr,
            })
            if not handled:
                logger.warning("[Direct] URL is not directly downloadable: %s", url[:200])
                self.statusBar().showMessage(
                    self.tr("Direct download cancelled - this link is not a direct media stream. Use Standard mode."),
                    5000,
                )
            return

        # Fail-safe: If referrer originates from a popular media platform (Facebook, YouTube, etc.)
        # and url is a CDN chunk, blob, or raw media segment, rewrite url to the canonical referrer page!
        if referrer and is_media_downloader_url(referrer) and is_canonical_media_page_url(referrer):
            try:
                ref_parsed = urlparse(referrer)
                ref_domain = ref_parsed.netloc.lower()
                if any(ref_domain == d or ref_domain.endswith("." + d) for d in POPULAR_MEDIA_DOMAINS):
                    url_parsed = urlparse(url)
                    url_domain = url_parsed.netloc.lower()
                    clean_url = url.lower().split("?")[0].split("#")[0]
                    is_chunk = (
                        url.startswith("blob:") or
                        clean_url.endswith((".m4s", ".ts", ".mpd", ".m3u8")) or
                        "fbcdn.net" in url_domain or
                        "googlevideo.com" in url_domain or
                        "twimg.com" in url_domain or
                        "tiktokcdn.com" in url_domain or
                        "redditmedia.com" in url_domain or
                        "/videoplayback" in url.lower() or
                        "/hls/" in url.lower() or
                        "/dash/" in url.lower() or
                        (url_domain != ref_domain and not is_media_downloader_url(url))
                    )
                    if is_chunk:
                        url = referrer
                        is_media_flag = True
            except Exception:
                pass

        if is_generic_media_title(custom_title):
            custom_title = ""

        # 0. Check if URL is a media / video streaming link supported by yt-dlp
        # Bare homepages of popular platforms must never trigger MediaExtractor!
        if (is_media_flag and is_canonical_media_page_url(url)) or is_media_downloader_url(url):
            from core.config import load_category_config
            cfg = load_category_config()
            media_defaults = cfg.get("media_downloader_defaults", {})

            # Respect auto_start_media setting from Options
            auto_start = bool(media_defaults.get("auto_start_media", False))
            target_preset = selected_quality or media_defaults.get("auto_media_quality_preset", "Best Quality (Video + Audio merged)")

            # Cookie priority: browser extension cookies take precedence (freshest, session-bound).
            # Fall back to the user-configured cookies.txt only when the extension sends nothing.
            opt_cookies_path = cfg.get("media_downloader_cookies_path") or media_defaults.get("cookies_path", "")
            if cookies:
                # Extension sent cookies — use them; ignore the options file
                effective_cookies_file = None
                effective_cookies = cookies
            elif opt_cookies_path and os.path.exists(opt_cookies_path):
                # No extension cookies — fall back to the configured cookies.txt
                effective_cookies_file = opt_cookies_path
                effective_cookies = None
            else:
                effective_cookies_file = None
                effective_cookies = None

            if is_media_flag:
                # Direct download from media popup selecting resolution, skipping analysis
                is_audio = bool(
                    "audio" in selected_quality.lower() or 
                    "mp3" in selected_quality.lower() or 
                    "opus" in selected_quality.lower()
                )
                m_h = re.search(r"(\d{3,4})", selected_quality)
                height = int(m_h.group(1)) if m_h else None

                # Resolve user-configured output formats and codec preferences from Options > Media
                _vc_display = media_defaults.get("video_container", "Auto (Best / Native) (Default)")
                _video_container = _vc_display.split()[0].lower()
                _af_display = media_defaults.get("audio_format", "Auto (Best / Native) (Default)")
                _audio_format = _af_display.split()[0].lower()
                _codec_display = media_defaults.get("video_codec", "Auto (Default)").lower()
                _vcodec_filter = ""
                if "av1" in _codec_display:
                    _vcodec_filter = "[vcodec^=av01]"
                elif "h264" in _codec_display or "avc" in _codec_display:
                    _vcodec_filter = "[vcodec^=avc1]"
                elif "vp9" in _codec_display:
                    _vcodec_filter = "[vcodec^=vp9]"

                is_youtube = bool(url and ("youtube.com" in url.lower() or "youtu.be" in url.lower()))
                if is_audio:
                    format_spec = "bestaudio/best"
                    if req_ext:
                        ext = req_ext if req_ext.startswith(".") else ("." + req_ext)
                    else:
                        ext = "." + (_audio_format if _audio_format not in ("auto", "best") else "opus")
                elif height:
                    if _video_container == "webm":
                        format_spec = f"bestvideo[height<={height}]{_vcodec_filter}[ext=webm]+bestaudio[ext=webm]/bestvideo[height<={height}][ext=webm]+bestaudio/bestvideo[height<={height}]+bestaudio/bestvideo+bestaudio/best"
                        ext = ".webm"
                    elif _video_container == "mp4":
                        format_spec = f"bestvideo[height<={height}]{_vcodec_filter}[ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<={height}][ext=mp4]+bestaudio/bestvideo[height<={height}]+bestaudio/bestvideo+bestaudio/best"
                        ext = ".mp4"
                    elif _video_container == "mkv":
                        format_spec = f"bestvideo[height<={height}]{_vcodec_filter}+bestaudio/bestvideo[height<={height}]+bestaudio/bestvideo+bestaudio/best"
                        ext = ".mkv"
                    else:
                        format_spec = f"bestvideo[height<={height}]{_vcodec_filter}+bestaudio/bestvideo[height<={height}]+bestaudio/bestvideo+bestaudio/best" if _vcodec_filter else f"bestvideo[height<={height}]+bestaudio/bestvideo+bestaudio/best"
                        if req_ext:
                            ext = req_ext if req_ext.startswith(".") else ("." + req_ext)
                        elif is_youtube:
                            ext = ".mkv"
                        else:
                            ext = ".mp4"
                else:
                    if _video_container == "webm":
                        format_spec = f"bestvideo{_vcodec_filter}[ext=webm]+bestaudio[ext=webm]/bestvideo[ext=webm]+bestaudio/bestvideo+bestaudio/best"
                        ext = ".webm"
                    elif _video_container == "mp4":
                        format_spec = f"bestvideo{_vcodec_filter}[ext=mp4]+bestaudio[ext=m4a]/bestvideo[ext=mp4]+bestaudio/bestvideo+bestaudio/best"
                        ext = ".mp4"
                    elif _video_container == "mkv":
                        format_spec = f"bestvideo{_vcodec_filter}+bestaudio/bestvideo+bestaudio/best" if _vcodec_filter else "bestvideo+bestaudio/best"
                        ext = ".mkv"
                    else:
                        format_spec = f"bestvideo{_vcodec_filter}+bestaudio/bestvideo+bestaudio/best" if _vcodec_filter else "bestvideo+bestaudio/best"
                        if req_ext:
                            ext = req_ext if req_ext.startswith(".") else ("." + req_ext)
                        elif is_youtube:
                            ext = ".mkv"
                        else:
                            ext = ".mp4"

                # Construct appropriate filename
                from core.utils import sanitize_media_filename
                title = custom_title.strip() if custom_title and not is_generic_media_title(custom_title) else ""
                video_id = ""
                is_special_case = False

                is_tiktok = bool((url and "tiktok.com" in url.lower()) or (referrer and "tiktok.com" in referrer.lower()))
                is_instagram = bool((url and "instagram.com" in url.lower()) or (referrer and "instagram.com" in referrer.lower()))
                is_facebook = bool((url and ("facebook.com" in url.lower() or "fb.watch" in url.lower() or "fb.com" in url.lower())) or (referrer and ("facebook.com" in referrer.lower() or "fb.watch" in referrer.lower() or "fb.com" in referrer.lower())))
                is_twitter_or_x = bool((url and ("x.com" in url.lower() or "twitter.com" in url.lower())) or (referrer and ("x.com" in referrer.lower() or "twitter.com" in referrer.lower())))

                # 1. TikTok: @<username>/video/<videoid> -> username_id
                if is_tiktok:
                    m_tt = re.search(r"@([^/?#&]+)/(?:video|v)/(\d+)", url or "") or (re.search(r"@([^/?#&]+)/(?:video|v)/(\d+)", referrer or "") if referrer else None)
                    if m_tt:
                        user_id = m_tt.group(1)
                        v_id = m_tt.group(2)
                        title = f"{user_id}_{v_id}"
                        video_id = title
                        is_special_case = True

                # 2. Instagram: /<username>/reels/<id> or /reels/<id> -> username-urlid (e.g. filmygyan-Dc_7ZNGChot)
                if not is_special_case and is_instagram:
                    m_ig_user = (
                        re.search(r"instagram\.com/([A-Za-z0-9_.]+)/(?:reels?|p|tv)/([A-Za-z0-9_-]+)", url or "") or
                        (re.search(r"instagram\.com/([A-Za-z0-9_.]+)/(?:reels?|p|tv)/([A-Za-z0-9_-]+)", referrer or "") if referrer else None)
                    )
                    if m_ig_user and m_ig_user.group(1).lower() not in ('reels', 'reel', 'p', 'tv', 'explore', 'stories', 'direct', 'accounts'):
                        username = m_ig_user.group(1)
                        v_id = m_ig_user.group(2)
                        title = f"{username}-{v_id}"
                        video_id = title
                        is_special_case = True
                    else:
                        m_ig = (
                            re.search(r"instagram\.com/(?:reels?|p|tv)/([A-Za-z0-9_-]+)", url or "") or
                            (re.search(r"instagram\.com/(?:reels?|p|tv)/([A-Za-z0-9_-]+)", referrer or "") if referrer else None)
                        )
                        if m_ig:
                            v_id = m_ig.group(1)
                            if title and (title.endswith(f"-{v_id}") or title.endswith(f"_{v_id}")):
                                u = re.split(r"[-_]", title)[0]
                                title = f"{u}-{v_id}"
                                video_id = title
                            elif title and not is_generic_media_title(title) and title != v_id and not title.lower().startswith("instagram"):
                                m_by = re.search(r"(?:video|reel)?\s*by\s+([A-Za-z0-9_.]+)", title, re.I)
                                m_on = re.search(r"(?:^|[\s\-])([A-Za-z0-9_.]+)\s+on\s+instagram", title, re.I)
                                if m_by:
                                    clean_u = m_by.group(1)
                                elif m_on:
                                    clean_u = m_on.group(1)
                                else:
                                    clean_u = re.split(r"[-_]", title)[0]
                                title = f"{clean_u}-{v_id}"
                                video_id = title
                            else:
                                title = v_id
                                video_id = v_id
                            is_special_case = True

                # 3. Facebook: /reel/<id>, /videos/<id>, ?v=<id> -> <id>
                if not is_special_case and is_facebook:
                    m_fb = (
                        re.search(r"(?:facebook\.com|fb\.watch|fb\.com)/(?:reel|reels|videos?|share/[vr])/([A-Za-z0-9_-]+)", url or "") or
                        re.search(r"[?&]v=(\d+)", url or "") or
                        (re.search(r"(?:facebook\.com|fb\.watch|fb\.com)/(?:reel|reels|videos?|share/[vr])/([A-Za-z0-9_-]+)", referrer or "") if referrer else None) or
                        (re.search(r"[?&]v=(\d+)", referrer or "") if referrer else None)
                    )
                    if m_fb:
                        video_id = m_fb.group(1)
                        title = video_id
                        is_special_case = True

                # 4. Twitter / X: username-status_id (e.g. i_m_harshitsing-2095888237944525003)
                if not is_special_case and is_twitter_or_x:
                    m_x = (
                        re.search(r"(?:twitter\.com|x\.com)/([A-Za-z0-9_]+)/status/(\d+)", url or "") or
                        (re.search(r"(?:twitter\.com|x\.com)/([A-Za-z0-9_]+)/status/(\d+)", referrer or "") if referrer else None)
                    )
                    if m_x and m_x.group(1).lower() not in ("home", "explore", "messages", "i", "notifications", "search"):
                        username = m_x.group(1)
                        status_id = m_x.group(2)
                        title = f"{username}-{status_id}"
                        video_id = title
                        is_special_case = True
                    elif m_x and m_x.group(1).lower() == "i":
                        status_id = m_x.group(2)
                        title = f"x-{status_id}"
                        video_id = title
                        is_special_case = True

                # 5. YouTube
                if not video_id:
                    m_yt = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", url or "") or (re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", referrer or "") if referrer else None)
                    if m_yt:
                        video_id = m_yt.group(1)

                # 5. Twitter / X
                if not title or is_generic_media_title(title):
                    m_x = re.search(r"/(?:twitter|x)\.com/([^/?#&]+)/status/(\d+)", url or "") or (re.search(r"/(?:twitter|x)\.com/([^/?#&]+)/status/(\d+)", referrer or "") if referrer else None)
                    if m_x and m_x.group(1).lower() not in ("home", "explore", "messages", "i"):
                        video_id = m_x.group(2)
                        title = f"{m_x.group(1)}-{m_x.group(2)}"

                # 6. Other referrers or URLs with ID
                if not video_id and referrer:
                    m_ref = re.search(r"/(?:reel|reels|watch|videos?|p|v|status|post|embed)/([A-Za-z0-9_-]{5,})", referrer)
                    if m_ref:
                        video_id = m_ref.group(1)

                if not video_id:
                    m_any_id = re.search(r"/(?:watch|video|v|post|embed|p)/([A-Za-z0-9_-]{5,})", url or "")
                    if m_any_id:
                        video_id = m_any_id.group(1)

                if not title or is_generic_media_title(title):
                    if video_id:
                        host_label = ""
                        try:
                            from urllib.parse import urlparse
                            parsed_src = urlparse(referrer or url)
                            host_label = parsed_src.netloc.lower().replace("www.", "").split(".")[0]
                        except Exception:
                            pass
                        title = f"{host_label}-{video_id}" if host_label and host_label not in ("video", "watch") else f"video_{video_id}"
                    else:
                        title = "video"

                if is_special_case:
                    full_title = title
                else:
                    clean_title = title.rstrip("-_| ").strip() or title
                    has_id_in_title = bool(video_id and video_id in clean_title)
                    if has_id_in_title:
                        full_title = f"{clean_title} [{height}p]" if (height and not is_audio) else clean_title
                    elif video_id:
                        full_title = f"{clean_title} [{video_id}]" if is_audio else (f"{clean_title} [{video_id}] [{height}p]" if height else f"{clean_title} [{video_id}]")
                    elif height and not is_audio:
                        full_title = f"{clean_title} [{height}p]"
                    else:
                        full_title = clean_title
                filename = sanitize_media_filename(full_title, ext=ext)

                from core.utils import format_bytes
                size_is_approximate = bool(size_str and str(size_str).startswith("~"))
                init_size_str = None
                if size_str and str(size_str).strip() not in ("Calculating...", "Probing...", "Unavailable"):
                    init_size_str = str(size_str).strip()
                elif size_bytes > 0:
                    init_size_str = (("~" if size_is_approximate else "") + format_bytes(size_bytes))
                else:
                    init_size_str = "Calculating..."

                self.start_media_download(
                    url=url,
                    filename=filename,
                    format_spec=format_spec,
                    is_audio_only=is_audio,
                    cookies_file=effective_cookies_file,
                    total_size_bytes=size_bytes,
                    size_str=init_size_str,
                    size_is_approximate=size_is_approximate,
                    referrer=referrer,
                    user_agent=user_agent,
                    show_file_info=not auto_start,
                    cookies=effective_cookies,
                    merge_output_format=_video_container,
                    audio_format=_audio_format
                )

                if size_bytes == 0:
                    from core.media import MediaInfoFetcherWorker
                    fetcher = MediaInfoFetcherWorker(
                        url=url,
                        selected_quality=selected_quality,
                        height=height,
                        is_audio=is_audio,
                        video_container=_video_container,
                        audio_format=_audio_format,
                        video_codec=_codec_display,
                        cookies_file=effective_cookies_file,
                        referrer=referrer,
                        user_agent=user_agent,
                        cookies=effective_cookies,
                        custom_title=full_title,
                        format_spec=format_spec,
                        initial_ext=ext,
                        fallback_size_bytes=size_bytes,
                        is_special_case=is_special_case,
                    )
                    self.active_media_fetchers.append(fetcher)
                    fetcher.finished_signal.connect(
                        lambda media_info, f=fetcher: self._handle_media_fetch_complete(media_info, f)
                    )
                    fetcher.start()
                return
            else:
                # Send link from context menu or raw URL: open media downloader and analyze
                try:
                    self.open_media_downloader(
                        url=url,
                        auto_analyze=True,
                        auto_start=auto_start,
                        target_preset=target_preset,
                        referrer=referrer,
                        user_agent=user_agent,
                        custom_title=custom_title,
                        cookies=effective_cookies,
                        estimated_size_bytes=size_bytes,
                        cookies_file=effective_cookies_file
                    )
                except TypeError:
                    try:
                        self.open_media_downloader(
                            url=url,
                            auto_analyze=True,
                            auto_start=auto_start,
                            target_preset=target_preset,
                            referrer=referrer,
                            user_agent=user_agent,
                            custom_title=custom_title,
                            cookies=effective_cookies,
                            estimated_size_bytes=size_bytes
                        )
                    except TypeError:
                        try:
                            self.open_media_downloader(
                                url=url,
                                auto_analyze=True,
                                auto_start=auto_start,
                                target_preset=target_preset,
                                referrer=referrer,
                                user_agent=user_agent,
                                custom_title=custom_title
                            )
                        except TypeError:
                            try:
                                self.open_media_downloader(
                                    url=url,
                                    auto_analyze=True,
                                    auto_start=auto_start,
                                    target_preset=target_preset,
                                    referrer=referrer,
                                    user_agent=user_agent
                                )
                            except TypeError:
                                self.open_media_downloader(
                                    url=url,
                                    auto_analyze=True,
                                    auto_start=auto_start,
                                    target_preset=target_preset
                                )
                return

        GENERIC_ENDPOINTS = {"uc", "download", "get", "fetch", "file", "files", "attachment", "export", "dl", "release", "index.php", "index.html", "view"}

        def _canonical_fn(target_url):
            if not target_url: return ""
            clean = target_url.split("?")[0].split("#")[0]
            seg = [s for s in clean.split("/") if s and s not in ("http:", "https:")]
            if not seg: return ""
            last = seg[-1].lower()
            if last in GENERIC_ENDPOINTS:
                return ""
            if "." in last and len(last.split(".")[-1]) <= 6:
                return last
            return ""

        canon_name = _canonical_fn(url)

        if not allow_duplicate:
            # 0. Check if this URL is already being processed (prevents race condition on rapid drops)
            if url in self._processing_urls:
                if is_debug_mode():
                    logger.debug("[MainWindow] URL already being processed, skipping: %s", url)
                return

            # 1. Check if a fetcher worker is already actively fetching info for this URL / filename
            for fetcher in getattr(self, 'active_fetchers', []):
                if hasattr(fetcher, 'url') and (fetcher.url == url or (_canonical_fn(fetcher.url) == canon_name and canon_name)):
                    return

            # 2. Check if a popup dialog is ALREADY open for this URL / filename
            for dialog in getattr(self, 'active_file_info_dialogs', {}).values():
                if hasattr(dialog, 'file_info') and isinstance(dialog.file_info, dict):
                    existing_d_url = dialog.file_info.get("url")
                    if existing_d_url == url or (_canonical_fn(existing_d_url) == canon_name and canon_name):
                        dialog.show()
                        dialog.raise_()
                        dialog.activateWindow()
                        return

            # 3. Check if download already exists in main download table for this URL / filename
            for row in range(self.download_table.rowCount()):
                item = self.download_table.item(row, 0)
                if item:
                    existing_url = item.data(Qt.ItemDataRole.UserRole)
                    if existing_url == url or (_canonical_fn(existing_url) == canon_name and canon_name):
                        self._handle_duplicate_download(row, item, url, user_agent, cookies)
                        return

        # 4. Start the fetcher
        # Track this URL as being processed to prevent duplicate fetchers on rapid drops
        if not allow_duplicate:
            self._processing_urls.add(url)

        from core.workers import FileInfoFetcherWorker
        fetcher = FileInfoFetcherWorker(url, user_agent=user_agent, cookies=cookies, referrer=referrer)
        self.active_fetchers.append(fetcher)
        
        # Connect to a wrapper that cleans up the thread memory when done
        fetcher.finished_signal.connect(lambda info, f=fetcher: self._handle_fetch_complete(info, f))
        fetcher.start()

    def _handle_duplicate_download(self, row, item_ref, url, user_agent, cookies):
        """Handles duplicate download requests based on download status (IDM style)."""
        if not self._is_item_valid(item_ref):
            return
        filename = item_ref.text()
        saved_path = item_ref.data(Qt.ItemDataRole.UserRole + 1) or ""
        status_item = self.download_table.item(row, 2)
        status_text = status_item.text() if status_item else ""
        logic_status = (status_item.data(Qt.ItemDataRole.UserRole + 1) if status_item else "") or status_text
        size_item = self.download_table.item(row, 1)
        size_str = size_item.text() if size_item else "Unknown"

        key = self._get_item_key(item_ref)
        is_in_active = key in self.active_downloads
        is_active = (is_in_active and logic_status not in ["Paused", "Cancelled", "Canceled", "Error", "Complete"]) or logic_status in ["Downloading", "Starting", "Pending", "Queued", "Resuming"]

        # Case 1: Actively downloading or queued
        if is_active:
            self.show()
            self.raise_()
            self.activateWindow()
            self.download_table.selectRow(row)
            if is_in_active:
                dlg = self.active_downloads.get(key)
                if dlg and MemoryGuard.is_widget_alive(dlg):
                    dlg.show()
                    dlg.raise_()
                    dlg.activateWindow()
            if hasattr(self, 'statusBar') and self.statusBar():
                self.statusBar().showMessage(f"Download is already in progress: {filename}", 5000)
            return

        # Case 2: Completed or Paused/Incomplete
        is_complete = logic_status in ["Complete", "Finished", "Downloaded"] or status_text in ["Complete", "100%"]
        
        file_data = {
            "url": url or item_ref.data(Qt.ItemDataRole.UserRole),
            "filename": filename,
            "path": saved_path,
            "size": size_str,
            "status": "Complete" if is_complete else logic_status,
            "user_agent": user_agent,
            "cookies": cookies
        }

        from ui.dialogs.duplicate import DuplicateDownloadDialog
        dlg = DuplicateDownloadDialog(file_data, parent=None)

        def _on_dup_accepted(d=dlg, _row=row, _item_ref=item_ref, _url=url, _ua=user_agent, _ck=cookies):
            action = d.get_action()
            if action == "resume":
                self.download_table.selectRow(_row)
                self.resume_selected_download()
            elif action in ["restart", "redownload"]:
                self._restart_download_row(_row, _item_ref, _url, _ua, _ck)
            elif action == "download_copy":
                self._start_duplicate_copy(_url, _ua, _ck)

        dlg.accepted.connect(_on_dup_accepted)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _restart_download_row(self, row, item_ref, url=None, user_agent=None, cookies=None):
        """Restarts a download from 0%, resetting progress and deleting previous partial chunks."""
        if not self._is_item_valid(item_ref):
            return

        key = self._get_item_key(item_ref)
        if key in self.active_downloads:
            dlg = self.active_downloads.pop(key, None)
            if dlg:
                try:
                    worker = getattr(dlg, 'worker', dlg)
                    if worker and hasattr(worker, 'stop'):
                        worker.stop()
                    dlg.close()
                except Exception:
                    pass

        url = url or item_ref.data(Qt.ItemDataRole.UserRole)
        filename = item_ref.text()
        user_agent = user_agent or item_ref.data(Qt.ItemDataRole.UserRole + 4)
        cookies = cookies or item_ref.data(Qt.ItemDataRole.UserRole + 5)

        # Reset item intent status
        item_ref.setData(Qt.ItemDataRole.UserRole + 11, "Normal")

        # Reset status column & progress percentage to 0%
        self._set_status_text(row, "Starting", logic_status="Starting")
        status_item = self.download_table.item(row, 2)
        if status_item:
            status_item.setData(Qt.ItemDataRole.UserRole, "0%")
            status_item.setData(Qt.ItemDataRole.UserRole + 1, "Starting")

        self._set_sortable_item(row, 3, "...", parse_time_to_sec)
        self._set_sortable_item(row, 4, "...", parse_size_to_bytes)

        new_ts = str(time.time())
        item_ref.setData(Qt.ItemDataRole.UserRole + 2, new_ts)
        self._set_timestamp_item(row, 5, format_timestamp_relative(new_ts, max_relative_seconds=300))
        self._set_row_bold(row, True)

        from core.config import load_category_config
        config = load_category_config()
        temp_dir = config.get("temp_dir")
        saved_path = item_ref.data(Qt.ItemDataRole.UserRole + 1)
        custom_save_dir = os.path.dirname(saved_path) if saved_path else None

        # Clean all existing partial or target files on disk
        dirs_to_clean = [d for d in [custom_save_dir, temp_dir] if d and os.path.exists(d)]
        for d in dirs_to_clean:
            for ext_pattern in ["", ".aria2", ".tmpbdm", ".tmpbdm.bdmx", ".part", ".ytdl"]:
                fp = os.path.join(d, filename + ext_pattern)
                if os.path.exists(fp):
                    try:
                        os.remove(fp)
                    except Exception:
                        pass
            try:
                clean_base = os.path.splitext(filename)[0] if filename else ""
                for f in os.listdir(d):
                    fl = f.lower()
                    if (".part" in fl or ".frag" in fl or fl.endswith(".ytdl")):
                        if (filename and filename.lower() in fl) or (clean_base and clean_base.lower() in fl):
                            try:
                                os.remove(os.path.join(d, f))
                            except Exception:
                                pass
            except Exception:
                pass

        # Start worker with allow_resume=False for clean restart
        self._start_download_worker(
            url, item_ref, resume_filename=filename,
            custom_save_dir=custom_save_dir,
            user_agent=user_agent, cookies=cookies,
            allow_resume=False
        )
        self.save_data()

    def _start_duplicate_copy(self, url, user_agent=None, cookies=None):
        """Initiates a new duplicate download copy for an existing URL."""
        data = f"{url}|{user_agent or ''}|{cookies or ''}"
        self.process_incoming_url(data, allow_duplicate=True)


    def _handle_fetch_complete(self, file_info, fetcher):
        # Remove the finished thread from memory
        if fetcher in self.active_fetchers:
            self.active_fetchers.remove(fetcher)
        
        # Remove URL from processing set to allow future downloads of the same URL
        url = file_info.get("url") if isinstance(file_info, dict) else None
        if url and url in self._processing_urls:
            self._processing_urls.discard(url)
             
        # Trigger existing popup dialog!
        self.on_file_info_fetched(file_info)

    def _handle_media_fetch_complete(self, media_info, fetcher=None):
        """Callback when MediaInfoFetcherWorker finishes resolving accurate media size and title."""
        if fetcher and fetcher in getattr(self, "active_media_fetchers", []):
            try:
                self.active_media_fetchers.remove(fetcher)
            except ValueError:
                pass

        if not media_info or not media_info.get("url"):
            return

        try:
            url = media_info["url"]
            size_str = media_info.get("size_str")
            size_bytes = media_info.get("size_bytes", 0)
            filename = media_info.get("filename")
            format_spec = media_info.get("format_spec")
            cookies_file = media_info.get("cookies_file")
            cookies_browser = media_info.get("cookies_browser")
            cookies = media_info.get("cookies")

            updated_dialog = False
            # 1. Update any active DownloadFileInfoDialog for this URL
            for dialog in list(getattr(self, "active_file_info_dialogs", {}).values()):
                if hasattr(dialog, "file_info") and isinstance(dialog.file_info, dict):
                    if dialog.file_info.get("url") == url:
                        if hasattr(dialog, "update_file_info"):
                            dialog.update_file_info(size_str=size_str, size_bytes=size_bytes, filename=filename)
                        updated_dialog = True

            # 2. Update table row if download was already added/queued
            updated_table = False
            for r in range(self.download_table.rowCount()):
                it = self.download_table.item(r, 0)
                if it and it.data(Qt.ItemDataRole.UserRole) == url:
                    if size_str:
                        self._set_sortable_item(r, 1, size_str, parse_size_to_bytes)
                    if format_spec:
                        it.setData(Qt.ItemDataRole.UserRole + 6, format_spec)
                    if cookies_browser:
                        it.setData(Qt.ItemDataRole.UserRole + 9, cookies_browser)
                    if cookies_file:
                        it.setData(Qt.ItemDataRole.UserRole + 10, cookies_file)
                    if cookies:
                        it.setData(Qt.ItemDataRole.UserRole + 5, cookies)
                        it.setData(Qt.ItemDataRole.UserRole + 17, cookies)

                    row_key = self._get_item_key(it)
                    if hasattr(self, "workers") and row_key in self.workers:
                        worker = self.workers[row_key]
                        if hasattr(worker, "total_bytes") and size_bytes > 0:
                            worker.total_bytes = size_bytes
                    updated_table = True

            if updated_table:
                self.save_data()

            # 3. If neither dialog nor table row was present, start media download
            if not updated_dialog and not updated_table:
                self.start_media_download(
                    url=url,
                    filename=filename or "media.mp4",
                    format_spec=format_spec or "bestvideo+bestaudio/best",
                    is_audio_only=media_info.get("is_audio_only", False),
                    cookies_file=cookies_file,
                    cookies_browser=cookies_browser,
                    total_size_bytes=size_bytes,
                    size_str=size_str,
                    size_is_approximate=media_info.get("size_is_approximate", False),
                    referrer=media_info.get("referrer"),
                    user_agent=media_info.get("user_agent"),
                    show_file_info=True,
                    cookies=cookies,
                    merge_output_format=media_info.get("video_container"),
                    audio_format=media_info.get("audio_format"),
                )
        except Exception as e:
            logger.error("Error processing media fetch completion for %s: %s", media_info.get("url", "unknown"), e, exc_info=True)

    def on_file_info_fetched(self, file_info):
        silent = getattr(self, "settings", {}).get("silent_download", False)
        show_start = getattr(self, "settings", {}).get("show_start_dialog", True)
        prefetch_enabled = getattr(self, "settings", {}).get("prefetch_download", True)
        
        if silent or not show_start:
            # Bypass FileInfoDialog: auto-start immediately
            filename = file_info.get("filename") or resolve_filename(file_info.get("url"), {})
            show_prog = False if (silent or not show_start) else getattr(self, "settings", {}).get("show_progress_dialog", True)
            self.start_download(
                url=file_info["url"], 
                custom_filename=filename,
                size_data=(file_info.get("size_str", "?"), file_info.get("size_bytes", 0)),
                start_paused=False,
                show_dialog=show_prog,
                user_agent=file_info.get("user_agent"),
                cookies=file_info.get("cookies"),
                referer=file_info.get("referer") or file_info.get("url"),
                supports_range=file_info.get("supports_range", True)
            )
            return

        from ui.dialogs import DownloadFileInfoDialog

        def _canonical_fn(target_url):
            if not target_url: return ""
            clean = target_url.split("?")[0].split("#")[0]
            seg = [s for s in clean.split("/") if s]
            if not seg: return ""
            last = seg[-1].lower()
            if last == "download" and len(seg) > 1:
                last = seg[-2].lower()
            return last

        # Deduplicate: if a popup dialog for this URL or canonical filename is ALREADY open, bring it to front
        target_url = file_info.get("url") if isinstance(file_info, dict) else None
        canon_name = _canonical_fn(target_url) if target_url else ""
        if target_url:
            for dialog in getattr(self, 'active_file_info_dialogs', {}).values():
                if hasattr(dialog, 'file_info') and isinstance(dialog.file_info, dict):
                    existing_d_url = dialog.file_info.get("url")
                    if existing_d_url == target_url or (_canonical_fn(existing_d_url) == canon_name and canon_name):
                        dialog.show()
                        dialog.raise_()
                        dialog.activateWindow()
                        return

        existing_filenames = set()
        existing_paths = set()
        for r in range(self.download_table.rowCount()):
            it = self.download_table.item(r, 0)
            if it:
                existing_filenames.add(it.text())
                sp = it.data(Qt.ItemDataRole.UserRole + 1)
                if sp:
                    existing_paths.add(os.path.normpath(sp))

        # Create the dialog
        dialog = DownloadFileInfoDialog(
            file_info,
            parent=None,
            existing_paths=existing_paths,
            existing_names=existing_filenames,
            main_window=self
        )
        
        # PREFETCH: Start downloading to temp file in background (no table entry)
        # This happens BEFORE showing the dialog, so the file starts downloading immediately
        prefetch_worker = None
        prefetch_key = None
        if prefetch_enabled and not silent and show_start and not file_info.get("sabr_session"):
            # Start prefetch download directly (single connection, temp .bdpart file)
            # We create the worker manually to avoid adding to the table
            prefetch_worker, prefetch_key = self._start_prefetch_download(
                url=file_info["url"],
                filename=file_info.get("filename") or resolve_filename(file_info.get("url"), {}),
                custom_save_dir=os.path.dirname(file_info.get("save_path", "")) if file_info.get("save_path") else None,
                size_data=(file_info.get("size_str", "?"), file_info.get("size_bytes", 0)),
                user_agent=file_info.get("user_agent"),
                cookies=file_info.get("cookies"),
                referer=file_info.get("referer") or file_info.get("url"),
                supports_range=file_info.get("supports_range", True)
            )
            
            # Store the prefetch worker reference on the dialog for later handling
            dialog._prefetch_worker = prefetch_worker
            dialog._prefetch_key = prefetch_key
        
        # Track the dialog to prevent garbage collection and allow cleanup
        dialog_id = prefetch_key if prefetch_key else str(id(dialog))
        self.active_file_info_dialogs[dialog_id] = dialog
        dialog.finished.connect(lambda *_, d_id=dialog_id: self.active_file_info_dialogs.pop(d_id, None))

        # Connect signals to handle the dialog result
        dialog.accepted.connect(lambda: self._handle_download_dialog_accepted(dialog, file_info, prefetch_worker, prefetch_key))
        dialog.rejected.connect(lambda: self._handle_download_dialog_rejected(prefetch_worker, prefetch_key))
        
        # Show and bring to foreground without stealing focus for the main app
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def _handle_download_dialog_accepted(self, dialog, file_info, prefetch_worker, prefetch_key):
        results = dialog.get_results()
        
        if results.get("dont_show_again"):
            if hasattr(self, "settings") and isinstance(self.settings, dict):
                self.settings["show_start_dialog"] = False
            self.show_start_dialog = False
            self.save_settings()
            if hasattr(self, "_options_dlg") and MemoryGuard.is_widget_alive(self._options_dlg):
                if hasattr(self._options_dlg, "chk_show_start_dialog"):
                    self._options_dlg.chk_show_start_dialog.setChecked(False)
        
        # Remove dialog from tracking
        if prefetch_key and prefetch_key in self.active_file_info_dialogs:
            self.active_file_info_dialogs.pop(prefetch_key, None)
        
        # If "Start Download" was clicked
        if results["action"] == 'start':
            show_prog = getattr(self, "settings", {}).get("show_progress_dialog", True)
            
            if prefetch_worker:
                # Get the worker state
                logic_status = getattr(prefetch_worker, 'final_status', '')
                
                # Use the worker's save_path (points to temp/cache directory for prefetch)
                bdpart_path = getattr(prefetch_worker, 'save_path', '')
                if not bdpart_path:
                    config = load_category_config()
                    temp_dir = config.get("temp_dir") or os.path.join(get_cache_dir(), "downloads")
                    fn = getattr(prefetch_worker, 'filename', '') or results["filename"]
                    bdpart_path = os.path.join(temp_dir, fn + ".bdpart")
                
                bdpart_state = bdpart_path + ".bdmx"
                bdpart_aria2 = bdpart_path + ".aria2"
                
                expected_size = results.get("size_bytes", 0) or getattr(prefetch_worker, 'total_bytes', 0)
                actual_size = os.path.getsize(bdpart_path) if bdpart_path and os.path.exists(bdpart_path) else 0
                
                # Check if prefetch completed. Only trust the worker's explicit
                # completion status: download engines preallocate the .bdpart file
                # to its final size, so a still-running prefetch already appears
                # full-size on disk (as a sparse file). Inferring completion from
                # os.path.getsize() would move an incomplete file to the final
                # destination and falsely report "Complete".
                bdpart_complete = False
                if logic_status == "Prefetch Complete" and bdpart_path and os.path.exists(bdpart_path):
                    if expected_size <= 0 or actual_size >= expected_size:
                        bdpart_complete = True
                
                if bdpart_complete:
                    # Prefetch already finished - instant complete like IDM
                    try:
                        final_path = results["save_path"]
                        final_dir = os.path.dirname(final_path)
                        if final_dir:
                            os.makedirs(final_dir, exist_ok=True)
                        if os.path.exists(final_path):
                            os.remove(final_path)
                        # Move from cache/temp to final destination
                        shutil.move(bdpart_path, final_path)
                        # Remove state and control files
                        for extra in [bdpart_state, bdpart_aria2]:
                            if os.path.exists(extra):
                                try: os.remove(extra)
                                except Exception: pass
                        
                        # Stop and wait on prefetch worker before adding to table
                        if hasattr(prefetch_worker, 'stop'):
                            prefetch_worker.stop()
                            if hasattr(prefetch_worker, 'wait'):
                                prefetch_worker.wait(500)
                        if prefetch_key and prefetch_key in self.active_downloads:
                            self.active_downloads.pop(prefetch_key, None)
                        
                        # Add to table as COMPLETED
                        self._add_completed_download(
                            url=file_info["url"],
                            filename=results["filename"],
                            save_path=final_path,
                            size_str=results["size_str"],
                            size_bytes=actual_size or expected_size,
                            category=results["category"],
                            referer=file_info.get("referer") or file_info.get("url"),
                            user_agent=file_info.get("user_agent"),
                            cookies=file_info.get("cookies")
                        )
                        return  # Don't start a new worker or duplicate row
                    except Exception as e:
                        if is_debug_mode():
                            logger.error("[MainWindow] Error finalizing prefetch download: %s", e, exc_info=True)
                
                # Stop the prefetch worker so regular worker can resume it
                if hasattr(prefetch_worker, 'stop'):
                    prefetch_worker.stop()
                    if hasattr(prefetch_worker, 'wait'):
                        prefetch_worker.wait(1000)
                elif hasattr(prefetch_worker, 'is_running'):
                    prefetch_worker.is_running = False
                
                # Remove from active downloads
                if prefetch_key and prefetch_key in self.active_downloads:
                    self.active_downloads.pop(prefetch_key, None)

                # Clean up partial prefetch files if server does not support range/resume
                if not file_info.get("supports_range", True):
                    for extra in [bdpart_path, bdpart_state, bdpart_aria2]:
                        if extra and os.path.exists(extra):
                            try:
                                os.remove(extra)
                            except Exception:
                                pass
            
            # Start normal download (will resume from .bdpart if it exists)
            self.start_download(
                url=file_info["url"],
                custom_filename=results["filename"],
                custom_save_dir=os.path.dirname(results["save_path"]),
                size_data=(results["size_str"], results["size_bytes"]),
                start_paused=False,
                show_dialog=show_prog,
                user_agent=file_info.get("user_agent"),
                cookies=file_info.get("cookies"),
                referer=file_info.get("referer") or file_info.get("url"),
                supports_range=file_info.get("supports_range", True),
                direct_audio_url=file_info.get("direct_audio_url"),
                sabr_session=file_info.get("sabr_session"),
            )
        elif results["action"] == 'later':
            # "Download Later" - stop prefetch worker, keep partial files for resume, add to table as Paused
            if prefetch_worker:
                if hasattr(prefetch_worker, 'stop'):
                    prefetch_worker.stop()
                    if hasattr(prefetch_worker, 'wait'):
                        prefetch_worker.wait(1000)
                elif hasattr(prefetch_worker, 'is_running'):
                    prefetch_worker.is_running = False
                
                if prefetch_key and prefetch_key in self.active_downloads:
                    self.active_downloads.pop(prefetch_key, None)
            
            # Add to table as Paused - the existing .bdpart file will be resumed later
            self.start_download(
                url=file_info["url"],
                custom_filename=results["filename"],
                custom_save_dir=os.path.dirname(results["save_path"]),
                size_data=(results["size_str"], results["size_bytes"]),
                start_paused=True,
                show_dialog=False,
                user_agent=file_info.get("user_agent"),
                cookies=file_info.get("cookies"),
                referer=file_info.get("referer") or file_info.get("url"),
                direct_audio_url=file_info.get("direct_audio_url"),
                sabr_session=file_info.get("sabr_session")
            )

    def _handle_download_dialog_rejected(self, prefetch_worker, prefetch_key):
        # Remove dialog from tracking
        if prefetch_key and prefetch_key in self.active_file_info_dialogs:
            self.active_file_info_dialogs.pop(prefetch_key, None)
        
        # Prefetch mode: cancel the download and clean up temp files
        if prefetch_worker:
            # Stop the worker and wait for it to finish
            if hasattr(prefetch_worker, 'stop'):
                prefetch_worker.stop()
                if hasattr(prefetch_worker, 'wait'):
                    prefetch_worker.wait(1000)
            elif hasattr(prefetch_worker, 'is_running'):
                prefetch_worker.is_running = False
            
            # Remove from active downloads
            if prefetch_key and prefetch_key in self.active_downloads:
                self.active_downloads.pop(prefetch_key, None)
            
            filename = getattr(prefetch_worker, 'filename', '')
            temp_dir = getattr(prefetch_worker, 'working_dir', None)
            if not temp_dir:
                config = load_category_config()
                temp_dir = config.get("temp_dir") or os.path.join(get_cache_dir(), "downloads")
            
            if filename and temp_dir:
                for variant in [
                    filename,
                    filename + ".aria2",
                    filename + ".tmpbdm",
                    filename + ".tmpbdm.bdmx",
                    filename + ".bdpart",
                    filename + ".bdpart.bdmx",
                    filename + ".bdpart.aria2",
                ]:
                    p = os.path.join(temp_dir, variant)
                    if os.path.exists(p):
                        try:
                            os.remove(p)
                        except Exception:
                            pass

    def start_download(self, url, custom_filename=None, custom_save_dir=None, size_data=None, start_paused=False, show_dialog=None, user_agent=None, cookies=None, referer=None, queue_name=None, prefetch=False, supports_range=True, direct_audio_url=None, sabr_session=None):
        if is_debug_mode():
            logger.debug("[MainWindow] start_download called: url=%s, custom_filename=%s, custom_save_dir=%s, start_paused=%s, show_dialog=%s, queue_name=%s, prefetch=%s, supports_range=%s",
                         url, custom_filename, custom_save_dir, start_paused, show_dialog, queue_name, prefetch, supports_range)

        if show_dialog is None:
            silent = getattr(self, "settings", {}).get("silent_download", False)
            show_start = getattr(self, "settings", {}).get("show_start_dialog", True)
            show_dialog = (not silent) and show_start and getattr(self, "settings", {}).get("show_progress_dialog", True)

        sorting_was_enabled = self.download_table.isSortingEnabled()
        self.download_table.setSortingEnabled(False)

        # Insert new downloads at the top of the table
        row = 0
        self.download_table.insertRow(row)
        
        try:
             filename_guess = resolve_filename(url, {})
        except:
             filename_guess = "file"
             
        if custom_filename:
             filename_guess = custom_filename
        
        current_ts = str(time.time())

        item_name = QTableWidgetItem(filename_guess)
        item_name.setToolTip(filename_guess)
        item_name.setData(Qt.ItemDataRole.UserRole, url)
        item_name.setIcon(get_file_icon(filename_guess))
        
        # Store raw timestamp data, cookies, and referer in the item
        item_name.setData(Qt.ItemDataRole.UserRole + 3, current_ts) # Date Added
        item_name.setData(Qt.ItemDataRole.UserRole + 2, current_ts) # Last Try
        item_name.setData(Qt.ItemDataRole.UserRole + 4, user_agent) # User-Agent
        item_name.setData(Qt.ItemDataRole.UserRole + 5, cookies)    # Cookies
        target_queue = queue_name or "Main download queue"
        item_name.setData(Qt.ItemDataRole.UserRole + 8, target_queue)  # Queue
        if queue_name:
            item_name.setData(Qt.ItemDataRole.UserRole + 14, True)  # Mark as active queue execution
        item_name.setData(Qt.ItemDataRole.UserRole + 15, referer or url)  # Referer
        # Direct adaptive picks download this audio stream alongside the video URL.
        if direct_audio_url:
            item_name.setData(Qt.ItemDataRole.UserRole + 30, direct_audio_url)
        # SABR session rows stream via the Deno helper instead of the Aria2 engine.
        if sabr_session:
            item_name.setData(Qt.ItemDataRole.UserRole + 31, sabr_session)
        # Mark as prefetch if applicable
        if prefetch:
            item_name.setData(Qt.ItemDataRole.UserRole + 21, True)  # Prefetch flag
        item_name.setData(Qt.ItemDataRole.UserRole + 22, supports_range) # Range support flag
        
        # Determine explicit metadata bindings
        size_str = size_data[0] if size_data else "Fetching"
        
        self.download_table.setItem(row, 0, item_name)
        self._set_sortable_item(row, 1, size_str, parse_size_to_bytes)
        
        status_txt = "Paused" if start_paused else "Pending"
        if prefetch:
            status_txt = "Starting"
        self._set_status_text(row, status_txt)
        
        self._set_sortable_item(row, 3, "", parse_time_to_sec) if start_paused else self._set_sortable_item(row, 3, "...", parse_time_to_sec)
        self._set_sortable_item(row, 4, "", parse_size_to_bytes) if start_paused else self._set_sortable_item(row, 4, "...", parse_size_to_bytes)
        
        # Display formatted timestamp
        self._set_timestamp_item(row, 5, format_timestamp_relative(current_ts, max_relative_seconds=300))
        self._set_timestamp_item(row, 6, format_timestamp_relative(current_ts, max_relative_seconds=30))
        self._set_row_bold(row, not start_paused)

        self.download_table.setSortingEnabled(sorting_was_enabled)
        
        # Pre-calculate and bind the target directory strictly to UserRole+1 to survive App restarts
        # even if the initial load is bypassed via "Download Later".
        config = load_category_config()
        categories = config.get("categories", {})
        ext = os.path.splitext(filename_guess)[1].replace(".", "").lower()
        
        final_category = "General"
        for cat_name, cat_data in categories.items():
            if ext in cat_data.get("extensions", "").split():
                final_category = cat_name
                break
                
        save_dir = custom_save_dir if custom_save_dir else categories[final_category]["path"]
        target_path = os.path.join(save_dir, filename_guess)
        item_name.setData(Qt.ItemDataRole.UserRole + 1, target_path)
        
        if not start_paused:
            queue_max = self._get_queue_max_concurrent(target_queue)
            active_in_queue = self._get_active_count_for_queue(target_queue)
            if active_in_queue < queue_max:
                self._start_download_worker(url, item_name, resume_filename=filename_guess, custom_save_dir=save_dir, show_dialog=show_dialog, user_agent=user_agent, cookies=cookies, referrer=referer or url, prefetch=prefetch, supports_range=supports_range, direct_audio_url=direct_audio_url, sabr_session=sabr_session)
            else:
                # Slot full for this queue — mark as queued; _try_start_queued will pick it up
                self._set_status_text(row, "Queued")
                self._set_row_bold(row, False)
            
        self.save_data()
        return item_name

    def _start_prefetch_download(self, url, filename, custom_save_dir=None, size_data=None, user_agent=None, cookies=None, referer=None, supports_range=True):
        """Start a prefetch download in background (no table entry, single connection, .bdpart file).
        Returns (worker, key) tuple."""
        config = load_category_config()
        categories = config.get("categories", {})
        ext = os.path.splitext(filename)[1].replace(".", "").lower()
        
        final_category = "General"
        for cat_name, cat_data in categories.items():
            if ext in cat_data.get("extensions", "").split():
                final_category = cat_name
                break
        
        save_dir = custom_save_dir if custom_save_dir else categories[final_category]["path"]
        if not os.path.exists(save_dir):
            try: os.makedirs(save_dir)
            except: save_dir = get_user_downloads_dir()
        
        temp_dir = config.get("temp_dir") or os.path.join(get_cache_dir(), "downloads")
        if not os.path.exists(temp_dir):
            try: os.makedirs(temp_dir, exist_ok=True)
            except Exception: pass
        
        # Determine engine (Aria2 preferred)
        use_aria2 = True
        try:
            from core.aria2_daemon import get_aria2_daemon_manager
            mgr = getattr(self, "aria2_daemon_manager", None) or get_aria2_daemon_manager()
            use_aria2 = mgr.is_running()
        except Exception:
            use_aria2 = False
        
        if use_aria2:
            if is_debug_mode():
                logger.debug("[MainWindow] Prefetch routing to Aria2Worker (supports_range=%s)", supports_range)
            worker = Aria2Worker(
                url, 0, save_dir, filename,
                user_agent=user_agent, cookies=cookies, temp_dir=temp_dir,
                referrer=referer or url,
                allow_resume=True,
                prefetch=True,
                supports_range=supports_range
            )
        else:
            if is_debug_mode():
                logger.debug("[MainWindow] Prefetch routing to DownloadWorker (supports_range=%s)", supports_range)
            worker = DownloadWorker(
                url, 0, save_dir, filename,
                user_agent=user_agent, cookies=cookies, temp_dir=temp_dir,
                referrer=referer or url,
                allow_resume=True,
                prefetch=True,
                supports_range=supports_range
            )
        
        # Generate unique key for tracking
        key = f"prefetch_{id(worker)}"
        worker.generation = 1
        
        # Store worker in active_downloads for tracking
        self.active_downloads[key] = worker
        
        # Connect finished signal to capture final status
        def on_prefetch_finished(_, status):
            worker.final_status = status
        
        worker.finished_signal.connect(on_prefetch_finished)
        
        # Start the worker
        worker.start()
        
        return worker, key

    def _add_completed_download(self, url, filename, save_path, size_str, size_bytes, category, referer, user_agent, cookies):
        """Add a completed download to the table (for instant prefetch completion)."""
        sorting_was_enabled = self.download_table.isSortingEnabled()
        self.download_table.setSortingEnabled(False)
        
        current_ts = str(time.time())
        if not size_str or size_str == "?":
            if size_bytes > 0:
                size_str = format_bytes(size_bytes)
            else:
                size_str = "Unavailable"
        
        # Check if URL already exists in table to prevent duplicate rows
        for r in range(self.download_table.rowCount()):
            it = self.download_table.item(r, 0)
            if it and it.data(Qt.ItemDataRole.UserRole) == url:
                it.setText(filename)
                it.setToolTip(filename)
                it.setIcon(get_file_icon(filename))
                it.setData(Qt.ItemDataRole.UserRole + 1, save_path)
                it.setData(Qt.ItemDataRole.UserRole + 2, current_ts)
                self._set_sortable_item(r, 1, size_str, parse_size_to_bytes)
                self._set_status_text(r, "Complete")
                self._set_sortable_item(r, 3, "", parse_time_to_sec)
                self._set_sortable_item(r, 4, "", parse_size_to_bytes)
                self._set_row_bold(r, False)
                self.download_table.setSortingEnabled(sorting_was_enabled)
                self.save_data()
                self.update_ui_states()
                self.update_status_bar_items()
                if getattr(self, "settings", {}).get("show_complete_dialog", True):
                    from ui.dialogs.complete import DownloadCompleteDialog
                    file_data = {
                        "url": url,
                        "path": save_path,
                        "size": size_str
                    }
                    dialog = DownloadCompleteDialog(file_data, parent=None, main_window=self)
                    key = self._get_item_key(it)
                    self.active_complete_dialogs[key] = dialog
                    dialog.finished.connect(lambda *_, k=key: self.active_complete_dialogs.pop(k, None))
                    dialog.show()
                return
        
        row = 0
        self.download_table.insertRow(row)
        
        item_name = QTableWidgetItem(filename)
        item_name.setToolTip(filename)
        item_name.setData(Qt.ItemDataRole.UserRole, url)
        item_name.setIcon(get_file_icon(filename))
        
        item_name.setData(Qt.ItemDataRole.UserRole + 3, current_ts)  # Date Added
        item_name.setData(Qt.ItemDataRole.UserRole + 2, current_ts)  # Last Try
        item_name.setData(Qt.ItemDataRole.UserRole + 4, user_agent)  # User-Agent
        item_name.setData(Qt.ItemDataRole.UserRole + 5, cookies)     # Cookies
        item_name.setData(Qt.ItemDataRole.UserRole + 8, "Main download queue")
        item_name.setData(Qt.ItemDataRole.UserRole + 15, referer)    # Referer
        item_name.setData(Qt.ItemDataRole.UserRole + 1, save_path)   # Full path
        
        self.download_table.setItem(row, 0, item_name)
        self._set_sortable_item(row, 1, size_str, parse_size_to_bytes)
        self._set_status_text(row, "Complete")
        self._set_sortable_item(row, 3, "", parse_time_to_sec)
        self._set_sortable_item(row, 4, "", parse_size_to_bytes)
        self._set_timestamp_item(row, 5, format_timestamp_relative(current_ts, max_relative_seconds=300))
        self._set_timestamp_item(row, 6, format_timestamp_relative(current_ts, max_relative_seconds=30))
        self._set_row_bold(row, False)
        
        self.download_table.setSortingEnabled(sorting_was_enabled)
        self.save_data()
        self.update_ui_states()
        self.update_status_bar_items()
        
        # Show complete dialog if enabled
        if getattr(self, "settings", {}).get("show_complete_dialog", True):
            from ui.dialogs.complete import DownloadCompleteDialog
            file_data = {
                "url": url,
                "path": save_path,
                "size": size_str
            }
            dialog = DownloadCompleteDialog(file_data, parent=None, main_window=self)
            key = self._get_item_key(item_name)
            self.active_complete_dialogs[key] = dialog
            dialog.finished.connect(lambda *_, k=key: self.active_complete_dialogs.pop(k, None))
            dialog.show()

    def _start_download_worker(self, url, item_ref, resume_filename=None, custom_save_dir=None, show_dialog=None, user_agent=None, cookies=None, referrer=None, allow_resume=True, prefetch=False, supports_range=None, direct_audio_url=None, sabr_session=None):
        silent = getattr(self, "settings", {}).get("silent_download", False)
        pref_show_start = getattr(self, "settings", {}).get("show_start_dialog", True)
        pref_show_progress = getattr(self, "settings", {}).get("show_progress_dialog", True) and pref_show_start
        if show_dialog is None:
            should_show_progress = (not silent) and pref_show_progress
        else:
            should_show_progress = bool(show_dialog) and (not silent) and pref_show_progress

        # Get prefetch flag from item data if not explicitly passed
        if not prefetch:
            prefetch = bool(item_ref.data(Qt.ItemDataRole.UserRole + 21))

        if supports_range is None:
            raw_supports_range = item_ref.data(Qt.ItemDataRole.UserRole + 22)
            supports_range = True if raw_supports_range is None else bool(raw_supports_range)

        format_spec = item_ref.data(Qt.ItemDataRole.UserRole + 6)
        if format_spec is not None:
            from core.media_downloader import YtDlpDownloadWorker
            saved_path = item_ref.data(Qt.ItemDataRole.UserRole + 1)
            if saved_path and not custom_save_dir:
                custom_save_dir = os.path.dirname(saved_path)
            if not custom_save_dir or not os.path.exists(custom_save_dir):
                config = load_category_config()
                categories = config.get("categories", {})
                final_category = item_ref.data(Qt.ItemDataRole.UserRole + 3) or "Video"
                custom_save_dir = categories.get(final_category, {}).get("path") or get_user_downloads_dir()

            filename = resume_filename if resume_filename else item_ref.text()
            is_audio_only = bool(item_ref.data(Qt.ItemDataRole.UserRole + 7))
            cookies_browser = item_ref.data(Qt.ItemDataRole.UserRole + 9)
            cookies_file = item_ref.data(Qt.ItemDataRole.UserRole + 10)
            raw_cookies = cookies or item_ref.data(Qt.ItemDataRole.UserRole + 5) or item_ref.data(Qt.ItemDataRole.UserRole + 17)
            row = item_ref.row()

            config = load_category_config()
            temp_dir = config.get("temp_dir")

            est_size_str = self.download_table.item(row, 1).text() if self.download_table.item(row, 1) else ""
            est_bytes = parse_size_to_bytes(est_size_str)
            worker = YtDlpDownloadWorker(
                url=url,
                row_index=row,
                save_dir=custom_save_dir,
                filename=filename,
                format_spec=format_spec,
                is_audio_only=is_audio_only,
                cookies_browser=cookies_browser,
                cookies_file=cookies_file,
                referrer=referrer or item_ref.data(Qt.ItemDataRole.UserRole + 15),
                user_agent=user_agent or item_ref.data(Qt.ItemDataRole.UserRole + 16),
                cookies=raw_cookies,
                total_bytes=est_bytes,
                temp_dir=temp_dir,
                merge_output_format=item_ref.data(Qt.ItemDataRole.UserRole + 19),
                audio_format=item_ref.data(Qt.ItemDataRole.UserRole + 20)
            )
            if est_bytes > 0:
                worker.total_bytes = est_bytes

            gen = (item_ref.data(Qt.ItemDataRole.UserRole + 13) or 0) + 1
            item_ref.setData(Qt.ItemDataRole.UserRole + 13, gen)
            item_ref.setData(Qt.ItemDataRole.UserRole + 11, "Normal")
            worker.generation = gen

            key = self._get_item_key(item_ref)
            worker.main_progress_signal.connect(lambda _, data, ref=item_ref: self.update_download_row(ref, data))
            worker.finished_signal.connect(lambda _, path, ref=item_ref, k=key: self._on_media_download_finished(k, ref, path))

            if should_show_progress:
                progress_dialog = DownloadProgressDialog(worker, None)
                progress_dialog.finished.connect(self.refresh_toolbar_state_on_dialog_close)
                self.active_downloads[key] = progress_dialog
                progress_dialog.finished.connect(lambda *_, k=key: self.active_downloads.pop(k, None))
                progress_dialog.finished.connect(self._try_start_queued)
                progress_dialog.show()
            else:
                self.active_downloads[key] = worker
                worker.finished_signal.connect(lambda *_, k=key: self.active_downloads.pop(k, None))
                worker.finished_signal.connect(self._try_start_queued)
                worker.finished_signal.connect(lambda *_: self.refresh_toolbar_state_on_dialog_close())

            self._set_status_text(row, "Downloading")
            self._set_row_bold(row, True)
            if not worker.isRunning():
                worker.start()
            self.update_ui_states()
            return

        if not user_agent:
            user_agent = item_ref.data(Qt.ItemDataRole.UserRole + 4)
        if not cookies:
            cookies = item_ref.data(Qt.ItemDataRole.UserRole + 5)
        if not referrer:
            referrer = item_ref.data(Qt.ItemDataRole.UserRole + 15) or url
        
        config = load_category_config()
        categories = config.get("categories", {})
        
        target_filename = resume_filename if resume_filename else item_ref.text()
        
        # If the item already has a pre-determined path bound to data, extract its directory!
        saved_path = item_ref.data(Qt.ItemDataRole.UserRole + 1)
        if saved_path and not custom_save_dir:
            custom_save_dir = os.path.dirname(saved_path)
            
        ext = os.path.splitext(target_filename)[1].replace(".", "").lower()
        
        final_category = "General"
        for cat_name, cat_data in categories.items():
            if ext in cat_data.get("extensions", "").split():
                final_category = cat_name
                break
        
        save_dir = custom_save_dir if custom_save_dir else categories[final_category]["path"]
        if not os.path.exists(save_dir):
            try: os.makedirs(save_dir)
            except: save_dir = get_user_downloads_dir()

        temp_dir = config.get("temp_dir")

        if sabr_session is None:
            sabr_session = item_ref.data(Qt.ItemDataRole.UserRole + 31)
        if sabr_session:
            from core.workers.sabr_stream import SabrStreamWorker

            target_filename = resume_filename if resume_filename else item_ref.text()
            worker = SabrStreamWorker(
                sabr_session, item_ref.row(), save_dir, target_filename,
                user_agent=user_agent, cookies=cookies, temp_dir=temp_dir,
                referrer=referrer or url,
            )

            gen = (item_ref.data(Qt.ItemDataRole.UserRole + 13) or 0) + 1
            item_ref.setData(Qt.ItemDataRole.UserRole + 13, gen)
            item_ref.setData(Qt.ItemDataRole.UserRole + 11, "Normal")
            worker.generation = gen

            item_ref.setData(Qt.ItemDataRole.UserRole + 1, worker.target_path)
            item_ref.setText(worker.filename)
            item_ref.setToolTip(worker.filename)

            worker.main_progress_signal.connect(lambda _, data, ref=item_ref: self.update_download_row(ref, data))
            worker.finished_signal.connect(lambda _, status, ref=item_ref: self.download_finished(ref, status))

            key = self._get_item_key(item_ref)
            if should_show_progress:
                progress_dialog = DownloadProgressDialog(worker, None)
                progress_dialog.show()
                progress_dialog.finished.connect(self.refresh_toolbar_state_on_dialog_close)
                self.active_downloads[key] = progress_dialog
                progress_dialog.finished.connect(lambda *_, k=key: self.active_downloads.pop(k, None))
                progress_dialog.finished.connect(self._try_start_queued)
            else:
                self.active_downloads[key] = worker
                worker.finished_signal.connect(lambda *_, k=key: self.active_downloads.pop(k, None))
                worker.finished_signal.connect(self._try_start_queued)
                worker.finished_signal.connect(lambda *_: self.refresh_toolbar_state_on_dialog_close())
                if not worker.isRunning():
                    worker.start()

            self._set_status_text(item_ref.row(), "Downloading")
            self._set_row_bold(item_ref.row(), True)
            self.update_ui_states()
            return

        if direct_audio_url is None:
            direct_audio_url = item_ref.data(Qt.ItemDataRole.UserRole + 30)
        if direct_audio_url:
            from core.workers.direct_mux import DirectMuxWorker

            try:
                from core.aria2_daemon import get_aria2_daemon_manager
                mgr = getattr(self, "aria2_daemon_manager", None) or get_aria2_daemon_manager()
                if not mgr.is_running():
                    self.start_aria2_daemon()
            except Exception:
                pass

            target_filename = resume_filename if resume_filename else item_ref.text()
            worker = DirectMuxWorker(
                url, direct_audio_url, item_ref.row(), save_dir, target_filename,
                user_agent=user_agent, cookies=cookies, temp_dir=temp_dir,
                referrer=referrer or url,
            )

            gen = (item_ref.data(Qt.ItemDataRole.UserRole + 13) or 0) + 1
            item_ref.setData(Qt.ItemDataRole.UserRole + 13, gen)
            item_ref.setData(Qt.ItemDataRole.UserRole + 11, "Normal")
            worker.generation = gen

            item_ref.setData(Qt.ItemDataRole.UserRole + 1, worker.target_path)
            item_ref.setText(worker.filename)
            item_ref.setToolTip(worker.filename)

            worker.main_progress_signal.connect(lambda _, data, ref=item_ref: self.update_download_row(ref, data))
            worker.finished_signal.connect(lambda _, status, ref=item_ref: self.download_finished(ref, status))

            key = self._get_item_key(item_ref)
            if should_show_progress:
                progress_dialog = DownloadProgressDialog(worker, None)
                progress_dialog.show()
                progress_dialog.finished.connect(self.refresh_toolbar_state_on_dialog_close)
                self.active_downloads[key] = progress_dialog
                progress_dialog.finished.connect(lambda *_, k=key: self.active_downloads.pop(k, None))
                progress_dialog.finished.connect(self._try_start_queued)
            else:
                self.active_downloads[key] = worker
                worker.finished_signal.connect(lambda *_, k=key: self.active_downloads.pop(k, None))
                worker.finished_signal.connect(self._try_start_queued)
                worker.finished_signal.connect(lambda *_: self.refresh_toolbar_state_on_dialog_close())
                if not worker.isRunning():
                    worker.start()

            self._set_status_text(item_ref.row(), "Downloading")
            self._set_row_bold(item_ref.row(), True)
            self.update_ui_states()
            return

        # SMART ROUTING: Use Aria2 as the primary engine.
        # Fallback to internal downloader only if Aria2 binary is missing or daemon failed.
        use_aria2 = True
        try:
            from core.aria2_daemon import get_aria2_daemon_manager
            mgr = getattr(self, "aria2_daemon_manager", None) or get_aria2_daemon_manager()
            use_aria2 = mgr.is_running()
            is_aria2_live = use_aria2
        except Exception:
            use_aria2 = False
            is_aria2_live = False

        if use_aria2:
            if is_debug_mode():
                logger.debug("[MainWindow] Routing '%s' to Aria2Worker engine (save_dir=%s, supports_range=%s)",
                             resume_filename or target_filename, save_dir, supports_range)
            worker = Aria2Worker(
                url, item_ref.row(), save_dir, resume_filename,
                user_agent=user_agent, cookies=cookies, temp_dir=temp_dir,
                referrer=referrer,
                allow_resume=allow_resume,
                prefetch=prefetch,
                supports_range=supports_range
            )
        else:
            if is_debug_mode():
                logger.debug("[MainWindow] Routing '%s' to Python DownloadWorker engine (save_dir=%s, is_aria2_live=%s, supports_range=%s)",
                             resume_filename or target_filename, save_dir, is_aria2_live, supports_range)
            worker = DownloadWorker(
                url, item_ref.row(), save_dir, resume_filename,
                user_agent=user_agent, cookies=cookies, temp_dir=temp_dir,
                referrer=referrer,
                allow_resume=allow_resume,
                prefetch=prefetch,
                supports_range=supports_range
            )

        
        gen = (item_ref.data(Qt.ItemDataRole.UserRole + 13) or 0) + 1
        item_ref.setData(Qt.ItemDataRole.UserRole + 13, gen)
        item_ref.setData(Qt.ItemDataRole.UserRole + 11, "Normal")
        worker.generation = gen

        item_ref.setData(Qt.ItemDataRole.UserRole + 1, worker.target_path)
        item_ref.setText(worker.filename)
        item_ref.setToolTip(worker.filename)
        
        worker.main_progress_signal.connect(lambda _, data, ref=item_ref: self.update_download_row(ref, data))
        worker.finished_signal.connect(lambda _, status, ref=item_ref: self.download_finished(ref, status))

        key = self._get_item_key(item_ref)
        if should_show_progress:
            # Top-level window (parent=None) sharing app WM_CLASS so it stacks under single app launcher icon
            progress_dialog = DownloadProgressDialog(worker, None)
            progress_dialog.show()
            progress_dialog.finished.connect(self.refresh_toolbar_state_on_dialog_close)
            self.active_downloads[key] = progress_dialog
            progress_dialog.finished.connect(lambda *_, k=key: self.active_downloads.pop(k, None))
            progress_dialog.finished.connect(self._try_start_queued)
        else:
            self.active_downloads[key] = worker
            worker.finished_signal.connect(lambda *_, k=key: self.active_downloads.pop(k, None))
            worker.finished_signal.connect(self._try_start_queued)
            worker.finished_signal.connect(lambda *_: self.refresh_toolbar_state_on_dialog_close())
            if hasattr(worker, 'isRunning'):
                if not worker.isRunning():
                    worker.start()
            elif hasattr(worker, 'start'):
                worker.start()

        # Trigger UI Update for Stop Buttons
        self.update_ui_states()

    def resume_selected_download(self):
        selected_items = self.download_table.selectedItems()
        if not selected_items:
            return
        
        sorting_was_enabled = self.download_table.isSortingEnabled()
        if sorting_was_enabled:
            self.download_table.setSortingEnabled(False)
        self.download_table.blockSignals(True)
        try:
            rows = set(item.row() for item in selected_items)
            if is_debug_mode():
                logger.debug("[MainWindow] Resuming downloads for rows: %s", rows)
            for row in rows:
                item_name = self.download_table.item(row, 0)
                if not item_name:
                    continue
                # If already active, bring dialog to front (or create/restore if silent/hidden) and resume if paused
                key = self._get_item_key(item_name)
                format_spec = item_name.data(Qt.ItemDataRole.UserRole + 6)
                if format_spec is not None:
                    # Media download: clean up any existing paused/inactive worker from active_downloads
                    if key in self.active_downloads:
                        entry = self.active_downloads.pop(key, None)
                        if entry:
                            self._stop_worker_entry(entry)
                elif key in self.active_downloads or self._is_download_active(item_name):
                    silent = getattr(self, "settings", {}).get("silent_download", False)
                    show_start = getattr(self, "settings", {}).get("show_start_dialog", True)
                    show_prog = getattr(self, "settings", {}).get("show_progress_dialog", True) and show_start
                    if (not silent) and show_prog:
                        dialog = self.show_download_progress_dialog(item_name)
                    else:
                        entry = self.active_downloads.get(key)
                        dialog = entry if isinstance(entry, DownloadProgressDialog) else None
                    status_item = self.download_table.item(row, 2)
                    logic_status = status_item.data(Qt.ItemDataRole.UserRole + 1) if status_item else ""
                    
                    worker = None
                    if dialog:
                        worker = getattr(dialog, 'worker', None)
                    elif key in self.active_downloads:
                        entry = self.active_downloads[key]
                        worker = getattr(entry, 'worker', entry)

                    if worker and (getattr(worker, 'is_paused', False) or getattr(worker, 'is_pause_requested', False) or logic_status in ["Paused", "Cancelled", "Error"]):
                        gen = (item_name.data(Qt.ItemDataRole.UserRole + 13) or 0) + 1
                        item_name.setData(Qt.ItemDataRole.UserRole + 13, gen)
                        item_name.setData(Qt.ItemDataRole.UserRole + 11, "Normal")
                        worker.generation = gen
                        # Forward resume to existing worker
                        try:
                            if hasattr(worker, 'resume'):
                                worker.resume()
                        except (RuntimeError, Exception):
                            pass
                        if dialog and hasattr(dialog, 'lbl_main_status'):
                            try:
                                dialog.lbl_main_status.setText("Resuming")
                                dialog.btn_pause.setText("Pause")
                                dialog.btn_cancel.setText("Cancel")
                            except Exception:
                                pass
                        self._set_status_text(row, "Resuming", logic_status="Resuming")
                        if status_item:
                            status_item.setData(Qt.ItemDataRole.UserRole + 1, "Resuming")
                        self._set_row_bold(row, True)
                    continue
                
                # Start/Resume download
                url = item_name.data(Qt.ItemDataRole.UserRole)
                filename = item_name.text()
                
                if url:
                    self._set_status_text(row, "Resuming", logic_status="Resuming")
                    status_item = self.download_table.item(row, 2)
                    if status_item:
                        status_item.setData(Qt.ItemDataRole.UserRole + 1, "Resuming")
                    # Update last try timestamp before resuming
                    new_timestamp = str(time.time())
                    item_name.setData(Qt.ItemDataRole.UserRole + 2, new_timestamp)
                    self._set_timestamp_item(row, 5, format_timestamp_relative(new_timestamp, max_relative_seconds=300))
                    self._set_row_bold(row, True)
                    
                    self._start_download_worker(url, item_name, resume_filename=filename)
        finally:
            self.download_table.blockSignals(False)
            if sorting_was_enabled:
                self.download_table.setSortingEnabled(True)
            self.download_table.viewport().update()
        
        self.update_ui_states()

    def stop_selected_download(self):
        selected_items = self.download_table.selectedItems()
        if not selected_items:
            return
        
        sorting_was_enabled = self.download_table.isSortingEnabled()
        if sorting_was_enabled:
            self.download_table.setSortingEnabled(False)
        self.download_table.blockSignals(True)
        try:
            rows = set(item.row() for item in selected_items)
            if is_debug_mode():
                logger.debug("[MainWindow] Stopping/pausing downloads for rows: %s", rows)
            for r in rows:
                item = self.download_table.item(r, 0)
                if not item:
                    continue
                item.setData(Qt.ItemDataRole.UserRole + 11, "Paused")
                key = self._get_item_key(item)
                if key in self.active_downloads:
                    dialog = self.active_downloads[key]
                    worker = getattr(dialog, 'worker', dialog)
                    if worker is not None and hasattr(worker, 'pause'):
                        try:
                            worker.pause()
                        except Exception:
                            pass
                    from core.media_downloader import YtDlpDownloadWorker
                    if isinstance(worker, YtDlpDownloadWorker):
                        self.active_downloads.pop(key, None)
                        if hasattr(self, "active_speeds"):
                            self.active_speeds.pop(key, None)
                        self.update_status_bar_speed()
                    
                    if hasattr(dialog, 'lbl_main_status'):
                        try:
                            dialog.lbl_main_status.setText("Paused")
                            dialog.btn_pause.setText("Resume")
                            dialog.btn_cancel.setText("Close")
                            dialog.lbl_speed.setText("0.00 B/s")
                            dialog.lbl_time.setText("-")
                        except Exception:
                            pass

                # Update status preserving percentage string
                status_item = self.download_table.item(r, 2)
                if status_item:
                    current_status = status_item.data(Qt.ItemDataRole.UserRole + 1)
                    if current_status == "Complete" or status_item.text() == "Complete" or item.data(Qt.ItemDataRole.UserRole + 11) == "Complete":
                        continue
                if not status_item:
                    status_item = QTableWidgetItem()
                    self.download_table.setItem(r, 2, status_item)
                status_item.setData(Qt.ItemDataRole.UserRole + 1, "Paused")
                pct_data = status_item.data(Qt.ItemDataRole.UserRole)
                final_display = pct_data if pct_data and "%" in str(pct_data) else "Paused"
                self._set_status_text(r, final_display, logic_status="Paused")

                # Reset Time Left and Rate on pause
                self._set_sortable_item(r, 3, "", parse_time_to_sec)
                self._set_sortable_item(r, 4, "", parse_size_to_bytes)

                # Update last try timestamp on pause
                new_timestamp = str(time.time())
                item.setData(Qt.ItemDataRole.UserRole + 2, new_timestamp)
                self._set_timestamp_item(r, 5, format_timestamp_relative(new_timestamp, max_relative_seconds=300))
                self._set_row_bold(r, False)
        finally:
            self.download_table.blockSignals(False)
            if sorting_was_enabled:
                self.download_table.setSortingEnabled(True)
            self.download_table.viewport().update()
        
        self.update_ui_states()

    def _get_display_state(self, item_ref, worker_status, comp_bytes=0, tot_bytes=0):
        """
        Central IDM-style State Resolver.
        User Intent State (item_ref UserRole+11) is the supreme authority.
        Engine State (worker_status) is only considered when User Intent is Normal/Active.
        """
        user_state = item_ref.data(Qt.ItemDataRole.UserRole + 11) # "Complete", "Paused", "Cancelled", "Normal"
        row = self.download_table.row(item_ref) if hasattr(self, "download_table") else -1
        status_item = self.download_table.item(row, 2) if (row >= 0 and hasattr(self, "download_table")) else None
        prev_pct_str = status_item.data(Qt.ItemDataRole.UserRole) if status_item else None
        
        # Canonical one-word status mapping (worker status -> display status)
        CANONICAL_STATUS = {
            "Connecting to server...": "Starting",
            "Connecting to Aria2 engine...": "Starting",
            "Connecting...": "Starting",
            "Receiving data...": "Downloading",
            "Resume GET...": "Resuming",
            "Resuming...": "Resuming",
            "Complete": "Complete",
            "Prefetch Complete": "Complete",
            "Error": "Error",
            "Prefetch Error": "Error",
            "Cancelled": "Cancelled",
            "Prefetch Cancelled": "Cancelled",
            "Paused": "Paused",
            # Media pipeline statuses (already canonical one-word)
            "Preparing": "Preparing",
            "Analyzing": "Analyzing",
            "Starting": "Starting",
            "Downloading": "Downloading",
            "Merging": "Merging",
            "Processing": "Processing",
            "Finalizing": "Finalizing",
            "Queued": "Queued",
        }
        # Media / active statuses that pass through unchanged
        ACTIVE_STATUSES = {"Downloading", "Preparing", "Analyzing", "Starting", "Merging", "Processing", "Finalizing", "Resuming"}
        
        # Calculate percentage string
        pct_str = ""
        if tot_bytes > 0:
            pct_val = min(100.0, (comp_bytes / tot_bytes) * 100.0)
            if prev_pct_str and "%" in str(prev_pct_str) and pct_val == 0.0:
                try:
                    prev_val = float(str(prev_pct_str).replace("%", "").strip())
                    if prev_val > 0:
                        pct_val = prev_val
                except ValueError:
                    pass
            pct_str = f"{pct_val:.2f}%"
        elif prev_pct_str and "%" in str(prev_pct_str):
            pct_str = str(prev_pct_str)

        # 0. Worker reports active converting / processing state
        if worker_status.startswith("Converting") or worker_status.startswith("Processing"):
            item_ref.setData(Qt.ItemDataRole.UserRole + 11, "Normal")
            return worker_status, worker_status, "100.00%", True

        # 1. User Intent: Complete
        if user_state == "Complete" or worker_status == "Complete" or (tot_bytes > 0 and comp_bytes >= tot_bytes):
            item_ref.setData(Qt.ItemDataRole.UserRole + 11, "Complete")
            return "Complete", "Complete", pct_str or "100.00%", False

        # 2. Worker reports explicit resume action -> sync user intent to Normal
        if worker_status in ["Resuming...", "Resume GET..."]:
            item_ref.setData(Qt.ItemDataRole.UserRole + 11, "Normal")
            user_state = "Normal"

        # 3. User Intent / Progress Dialog Paused
        if user_state == "Paused" or worker_status == "Paused":
            item_ref.setData(Qt.ItemDataRole.UserRole + 11, "Paused")
            final_display = pct_str if pct_str else "Paused"
            return final_display, "Paused", pct_str, False

        # 4. User Intent: Cancelled
        if user_state == "Cancelled" or worker_status == "Cancelled":
            item_ref.setData(Qt.ItemDataRole.UserRole + 11, "Cancelled")
            final_display = pct_str if pct_str else "Cancelled"
            return final_display, "Cancelled", pct_str, False

        # 5. Worker reports active states -> sync user intent to Normal
        if worker_status in CANONICAL_STATUS and CANONICAL_STATUS[worker_status] in ACTIVE_STATUSES:
            item_ref.setData(Qt.ItemDataRole.UserRole + 11, "Normal")
            user_state = "Normal"
        elif worker_status.startswith("Receiving data") or worker_status.startswith("Downloading"):
            item_ref.setData(Qt.ItemDataRole.UserRole + 11, "Normal")
            user_state = "Normal"

        # 5. User Intent: Normal / Active -> Interpret Engine Status
        display_status = CANONICAL_STATUS.get(worker_status, worker_status if worker_status else "Downloading")
        if display_status in ACTIVE_STATUSES:
            engine_status = display_status
            final_display = pct_str if pct_str else display_status
            is_active = True
        elif display_status == "Error":
            engine_status = "Error"
            final_display = "Error"
            is_active = False
        else:
            engine_status = worker_status if worker_status else "Downloading"
            final_display = pct_str if pct_str else engine_status
            is_active = True

        return final_display, engine_status, pct_str, is_active

    def _apply_download_row_data(self, item_ref, data):
        if not self._is_item_valid(item_ref):
            return
        try:
            row = self.download_table.row(item_ref)
            if row == -1: return 

            # Freshness guard: Discard stale callbacks from older sessions
            if len(data) > 8 and data[8] is not None:
                callback_gen = data[8]
                current_gen = item_ref.data(Qt.ItemDataRole.UserRole + 13)
                if current_gen is not None and callback_gen < current_gen:
                    return

            status_item = self.download_table.item(row, 2)
            old_status = status_item.text() if status_item else ""
            old_logic_status = status_item.data(Qt.ItemDataRole.UserRole + 1) if status_item else ""

            # --- PROTECTION GUARD ---
            # If the row is already marked as Complete, ignore any late progress signals unless actively downloading (e.g. redownload)
            key = self._get_item_key(item_ref)
            if item_ref.data(Qt.ItemDataRole.UserRole + 11) == "Complete" and key not in getattr(self, "active_downloads", {}):
                return
            
            # --- Update Last Try Timestamp ---
            new_timestamp = str(time.time())
            item_ref.setData(Qt.ItemDataRole.UserRole + 2, new_timestamp)

            new_name = data[0]
            if item_ref.text() != new_name:
                item_ref.setText(new_name)
                item_ref.setToolTip(new_name)
                item_ref.setIcon(get_file_icon(new_name))
            
            # Col 1: Size (Display total file size if known)
            tot_bytes = data[6] if len(data) > 6 else 0
            comp_bytes = data[5] if len(data) > 5 else 0

            # Col 1: Size (Display total file size if known)
            worker_status = data[2] if len(data) > 2 else ""

            if tot_bytes > 0:
                size_display = format_bytes(tot_bytes)
            elif comp_bytes > 0:
                size_display = format_bytes(comp_bytes)
            else:
                # Size still being determined — show "Fetching" while size is
                # being resolved (before download starts or during active
                # transfer when total_bytes not yet known). Never show "Unknown".
                size_display = "Fetching"

            # Size dwell guard: limit Size column updates to ~300ms
            # to prevent flicker from rapid stdout line emissions
            now_mono = time.monotonic()
            last_size_time = self._size_dwell.get(key, 0.0)
            size_item = self.download_table.item(row, 1)
            last_size_text = size_item.text() if size_item else ""
            if now_mono - last_size_time >= 0.3 or size_display != last_size_text:
                self._set_sortable_item(row, 1, size_display, parse_size_to_bytes)
                self._size_dwell[key] = now_mono
            
            # Col 2: Status (Resolved centrally via IDM State Architecture)
            final_display, display_status, pct_str, is_active = self._get_display_state(item_ref, worker_status, comp_bytes, tot_bytes)

            if pct_str and pct_str != "Complete" and status_item:
                status_item.setData(Qt.ItemDataRole.UserRole, pct_str)
            
            if final_display != old_status or display_status != old_logic_status:
                # Dwell-time guard: non-terminal status changes require minimum dwell
                # to prevent rapid flickering; terminal states and short-lived media
                # transitions (Merging/Processing/Finalizing) apply immediately.
                now_mono = time.monotonic()
                immediate = display_status in ("Complete", "Error", "Cancelled", "Merging", "Processing", "Finalizing")
                if not immediate:
                    last_change = self._status_dwell.get(key, 0.0)
                    if now_mono - last_change < (STATUS_DWELL_MS / 1000.0):
                        # Skip status text update; still update progress/speed/time below.
                        pass
                    else:
                        self._status_dwell[key] = now_mono
                        self._set_status_text(row, final_display, logic_status=display_status)
                        status_item = self.download_table.item(row, 2)
                        if status_item:
                            status_item.setData(Qt.ItemDataRole.UserRole + 1, display_status)
                        if display_status != old_logic_status:
                            self.update_ui_states()
                else:
                    self._status_dwell[key] = now_mono
                    self._set_status_text(row, final_display, logic_status=display_status)
                    status_item = self.download_table.item(row, 2)
                    if status_item:
                        status_item.setData(Qt.ItemDataRole.UserRole + 1, display_status)
                    if display_status != old_logic_status:
                        self.update_ui_states()
            
            # Col 3 & 4: Time Left & Rate
            if display_status in ["Complete", "Error", "Paused", "Cancelled", "Queued"]:
                self._set_sortable_item(row, 3, "", parse_time_to_sec)
                self._set_sortable_item(row, 4, "", parse_size_to_bytes)
                if hasattr(self, "active_speeds"):
                    self.active_speeds.pop(key, None)
                self._rate_dwell.pop(key, None)
            else:
                time_val = data[3] if len(data) > 3 else ""
                rate_val = data[4] if len(data) > 4 else ""

                # Time-left dwell guard: limit Time Left column updates to ~300ms
                now_mono = time.monotonic()
                last_time_time = self._time_dwell.get(key, 0.0)
                time_item = self.download_table.item(row, 3)
                last_time_text = time_item.text() if time_item else ""
                if now_mono - last_time_time >= 0.3 or time_val != last_time_text:
                    self._set_sortable_item(row, 3, time_val, parse_time_to_sec)
                    self._time_dwell[key] = now_mono

                # Rate dwell guard: limit Transfer Rate column updates to ~300ms
                # to prevent flicker from rapid stdout line emissions
                now_mono = time.monotonic()
                last_rate_time = self._rate_dwell.get(key, 0.0)
                rate_item = self.download_table.item(row, 4)
                last_rate_text = rate_item.text() if rate_item else ""
                if now_mono - last_rate_time >= 0.3 or rate_val != last_rate_text:
                    self._set_sortable_item(row, 4, rate_val, parse_size_to_bytes)
                    self._rate_dwell[key] = now_mono
                if hasattr(self, "active_speeds"):
                    raw_speed = data[7] if len(data) > 7 and isinstance(data[7], (int, float)) else None
                    if raw_speed is not None:
                        self.active_speeds[key] = float(raw_speed)
            now_mono = time.monotonic()
            if not hasattr(self, "_last_speed_update_time") or (now_mono - self._last_speed_update_time >= 0.25):
                self._last_speed_update_time = now_mono
                self.update_status_bar_speed()
            
            # Col 5: Last Try
            formatted_last_try = format_timestamp_relative(new_timestamp, max_relative_seconds=300)
            last_try_item = self.download_table.item(row, 5)
            if not last_try_item:
                self._set_timestamp_item(row, 5, formatted_last_try)
            elif last_try_item.text() != formatted_last_try:
                # Date dwell guard: limit Date column updates to ~300ms
                now_mono = time.monotonic()
                last_date_time = self._date_dwell.get(key, 0.0)
                if now_mono - last_date_time >= 0.3:
                    last_try_item.setText(formatted_last_try)
                    self._date_dwell[key] = now_mono
            
            if comp_bytes > 0:
                item_ref.setData(Qt.ItemDataRole.UserRole + 25, comp_bytes)
            if tot_bytes > 0:
                item_ref.setData(Qt.ItemDataRole.UserRole + 26, tot_bytes)

            self._set_row_bold(row, is_active)
            if hasattr(self, "details_panel") and self.details_panel.isVisible():
                sel_row = self.download_table.currentRow()
                if sel_row < 0:
                    sel_rows = self.download_table.selectionModel().selectedRows()
                    if sel_rows:
                        sel_row = sel_rows[0].row()
                    elif self.download_table.rowCount() == 1:
                        sel_row = 0
                if sel_row == row:
                    self.update_details_panel()
        except (RuntimeError, Exception):
            return

    def _stop_worker_entry(self, entry):
        """Stop either a ProgressDialog (has .worker) or a bare worker thread (Aria2Worker, DownloadWorker, YtDlpDownloadWorker)."""
        if entry is None:
            return
        try:
            worker = getattr(entry, 'worker', None)
            is_dialog = worker is not None or hasattr(entry, 'reject')
            if worker is None:
                worker = entry

            if is_dialog:
                try:
                    if hasattr(entry, 'finished'):
                        entry.finished.disconnect()
                except Exception:
                    pass
                try:
                    entry.reject()
                except Exception:
                    pass

            if worker:
                try:
                    if hasattr(worker, 'main_progress_signal'):
                        worker.main_progress_signal.disconnect()
                except Exception:
                    pass
                try:
                    if hasattr(worker, 'finished_signal'):
                        worker.finished_signal.disconnect()
                except Exception:
                    pass
                try:
                    if hasattr(worker, 'stop'):
                        worker.stop()
                    elif hasattr(worker, 'pause'):
                        worker.pause()
                except Exception:
                    pass
                try:
                    if hasattr(worker, 'requestInterruption'):
                        worker.requestInterruption()
                    if hasattr(worker, 'quit'):
                        worker.quit()
                    if hasattr(worker, 'wait'):
                        worker.wait(300)
                except Exception:
                    pass
        except (RuntimeError, Exception):
            pass

    def stop_all_downloads(self):
        sorting_was_enabled = self.download_table.isSortingEnabled()
        if sorting_was_enabled:
            self.download_table.setSortingEnabled(False)
        self.download_table.blockSignals(True)
        try:
            if hasattr(self, "download_controller") and self.download_controller:
                self.download_controller.stop_all()
            else:
                for key, entry in list(self.active_downloads.items()):
                    worker = getattr(entry, 'worker', entry)
                    if worker is not None and hasattr(worker, 'pause'):
                        try:
                            worker.pause()
                        except Exception:
                            pass
            self.update_status_bar_speed()

            # Update all rows in download_table to ensure active, queued, and pending downloads are paused
            for r in range(self.download_table.rowCount()):
                item_ref = self.download_table.item(r, 0)
                if not item_ref:
                    continue
                status_item = self.download_table.item(r, 2)
                current_status = status_item.data(Qt.ItemDataRole.UserRole + 1) if status_item else ""
                display_status = status_item.text() if status_item else ""
                if current_status in ["Complete", "Finished"] or display_status in ["Complete", "Finished"] or item_ref.data(Qt.ItemDataRole.UserRole + 11) == "Complete":
                    continue

                item_ref.setData(Qt.ItemDataRole.UserRole + 11, "Paused")
                if not status_item:
                    status_item = QTableWidgetItem()
                    self.download_table.setItem(r, 2, status_item)
                status_item.setData(Qt.ItemDataRole.UserRole + 1, "Paused")
                pct_data = status_item.data(Qt.ItemDataRole.UserRole)
                final_display = pct_data if pct_data and "%" in str(pct_data) else "Paused"
                self._set_status_text(r, final_display, logic_status="Paused")

                self._set_sortable_item(r, 3, "", parse_time_to_sec)
                self._set_sortable_item(r, 4, "", parse_size_to_bytes)

                new_timestamp = str(time.time())
                item_ref.setData(Qt.ItemDataRole.UserRole + 2, new_timestamp)
                self._set_timestamp_item(r, 5, format_timestamp_relative(new_timestamp, max_relative_seconds=300))
                self._set_row_bold(r, False)
        finally:
            self.download_table.blockSignals(False)
            if sorting_was_enabled:
                self.download_table.setSortingEnabled(True)
            self.download_table.viewport().update()
        if hasattr(self, "active_speeds"):
            self.active_speeds.clear()
        self.save_data()
        self.update_status_bar_speed()
        self.update_ui_states()
        self._notify_views_changed()

    def stop_all_queues(self):
        """Stops all active download queues except the Synchronization queue."""
        queue_names = set()
        for q in getattr(self, "_queues_data", []):
            if isinstance(q, dict) and q.get("name"):
                queue_names.add(q["name"])
        for r in range(self.download_table.rowCount()):
            item = self.download_table.item(r, 0)
            if item:
                q_name = item.data(Qt.ItemDataRole.UserRole + 8) or "Main download queue"
                queue_names.add(q_name)

        for q_name in sorted(queue_names):
            if q_name != "Synchronization queue":
                self._queue_action_stop(q_name)

        self.update_status_bar_speed()
        self.update_ui_states()
        self._notify_views_changed()
        if hasattr(self, "statusBar") and self.statusBar():
            self.statusBar().showMessage(self.tr("Stopped all download queues (Synchronization queue preserved)"), 4000)

    def remove_from_list(self):
        rows = sorted(set(item.row() for item in self.download_table.selectedItems()), reverse=True)
        if not rows: return
        
        config = load_category_config()
        for row in rows:
            item_name = self.download_table.item(row, 0)
            if item_name:
                key = self._get_item_key(item_name)
                if key in self.active_downloads:
                    dialog = self.active_downloads.pop(key, None)
                    self._stop_worker_entry(dialog)
                if hasattr(self, "active_speeds"):
                    self.active_speeds.pop(key, None)
                if hasattr(self, "_pending_tray_updates"):
                    self._pending_tray_updates.pop(key, None)
                if hasattr(self, "active_file_info_dialogs"):
                    self.active_file_info_dialogs.pop(key, None)
                if hasattr(self, "active_complete_dialogs"):
                    self.active_complete_dialogs.pop(key, None)
                # Clean up cache files
                self._clear_cache_files(item_name, config)
            self.download_table.removeRow(row)
        self.save_data()
        self.update_ui_states()
        self.update_status_bar_items()
        self.update_status_bar_speed()
        MemoryGuard.clean_and_trim()

    def delete_selected_download(self):
        rows = sorted(set(item.row() for item in self.download_table.selectedItems()), reverse=True)
        if not rows: return
            
        count = len(rows)
        dialog = DeleteDialog(count, is_completed=False, parent=self)
        
        if dialog.exec() == QDialog.DialogCode.Accepted:
            delete_disk = dialog.should_delete_from_disk()
            config = load_category_config()
            for row in rows:
                item_name = self.download_table.item(row, 0)
                if item_name:
                    key = self._get_item_key(item_name)
                    if key in self.active_downloads:
                        dlg = self.active_downloads.pop(key, None)
                        self._stop_worker_entry(dlg)
                    if hasattr(self, "active_speeds"):
                        self.active_speeds.pop(key, None)
                    if hasattr(self, "_pending_tray_updates"):
                        self._pending_tray_updates.pop(key, None)
                    if hasattr(self, "active_file_info_dialogs"):
                        self.active_file_info_dialogs.pop(key, None)
                    if hasattr(self, "active_complete_dialogs"):
                        self.active_complete_dialogs.pop(key, None)
                
                if delete_disk and item_name:
                    path = item_name.data(Qt.ItemDataRole.UserRole + 1)
                    if path and os.path.exists(path):
                        try: os.remove(path)
                        except: pass

                # --- ALWAYS CLEAR CACHE/TEMP FILES ---
                if item_name:
                    self._clear_cache_files(item_name, config)

                self.download_table.removeRow(row)
            self.save_data()
            self.update_ui_states()
            self.update_status_bar_items()
            self.update_status_bar_speed()
            MemoryGuard.clean_and_trim()

    def _clear_cache_files(self, item_name, config):
        """Helper to remove temporary/cache files associated with a download item."""
        if not item_name:
            return
        filename = item_name.text()
        filepath = item_name.data(Qt.ItemDataRole.UserRole + 1)
        if filepath:
            try:
                from core.video_thumbnail import delete_thumbnail
                delete_thumbnail(filepath)
            except Exception:
                pass

        temp_dir = config.get("temp_dir") or os.path.join(get_cache_dir(), "downloads")
        
        candidates = set()
        if filename:
            candidates.add(filename)
            if filename.endswith(".bdpart"):
                candidates.add(filename[:-7])
        if filepath:
            fb = os.path.basename(filepath)
            if fb:
                candidates.add(fb)
                if fb.endswith(".bdpart"):
                    candidates.add(fb[:-7])

        save_dir = os.path.dirname(filepath) if filepath else None

        # 1. Clean all temp and partial file variations in temp_dir
        if temp_dir and os.path.exists(temp_dir):
            for name in candidates:
                if not name:
                    continue
                file_variants = [
                    name,
                    name + ".aria2",
                    name + ".tmpbdm",
                    name + ".tmpbdm.bdmx",
                    name + ".bdpart",
                    name + ".bdpart.bdmx",
                    name + ".bdpart.aria2",
                ]
                for var in file_variants:
                    target = os.path.join(temp_dir, var)
                    if os.path.exists(target):
                        try:
                            os.remove(target)
                        except Exception:
                            pass

        # 2. If save_dir is different from temp_dir, clean partial/temp files in save_dir
        if save_dir and os.path.exists(save_dir) and (not temp_dir or os.path.normpath(save_dir) != os.path.normpath(temp_dir)):
            for name in candidates:
                if not name:
                    continue
                partial_variants = [
                    name + ".aria2",
                    name + ".tmpbdm",
                    name + ".tmpbdm.bdmx",
                    name + ".bdpart",
                    name + ".bdpart.bdmx",
                    name + ".bdpart.aria2",
                ]
                for var in partial_variants:
                    target = os.path.join(save_dir, var)
                    if os.path.exists(target):
                        try:
                            os.remove(target)
                        except Exception:
                            pass

        # 3. yt-dlp partial and fragment files (.part, .ytdl, fragments)
        clean_base = os.path.splitext(filename)[0] if filename else ""
        dirs_to_clean = [d for d in [temp_dir, save_dir] if d and os.path.exists(d)]
        for d in dirs_to_clean:
            try:
                for f in os.listdir(d):
                    fl = f.lower()
                    if not (".part" in fl or ".frag" in fl or fl.endswith(".ytdl")):
                        continue
                    if (filename and filename.lower() in fl) or (clean_base and clean_base.lower() in fl):
                        try:
                            os.remove(os.path.join(d, f))
                        except Exception:
                            pass
            except Exception:
                pass

        # 4. Video thumbnail cache file
        if filepath:
            try:
                from core.video_thumbnail import delete_thumbnail
                delete_thumbnail(filepath)
            except Exception:
                pass

    def clear_finished_downloads(self):
        rows_to_clear = []
        for row in range(self.download_table.rowCount()):
            status_item = self.download_table.item(row, 2)
            if status_item:
                # Use logical internal status if available (UserRole + 1)
                internal_status = status_item.data(Qt.ItemDataRole.UserRole + 1)
                display_text = status_item.text()

                is_complete = False
                if internal_status == "Complete":
                    is_complete = True
                elif display_text and display_text.strip() == "Complete":
                    is_complete = True

                if is_complete:
                    rows_to_clear.append(row)

        if not rows_to_clear: return

        # Ensure daily usage for today is committed to database before rows are cleared
        if hasattr(self, "data_usage_widget") and self.data_usage_widget:
            try:
                self.data_usage_widget.refresh_stats(self)
            except Exception:
                pass

        config = load_category_config()
        # Reverse sort to delete from bottom up correctly
        for row in sorted(rows_to_clear, reverse=True):
            item_name = self.download_table.item(row, 0)
            if item_name:
                key = self._get_item_key(item_name)
                if key in self.active_downloads:
                    dlg = self.active_downloads.pop(key, None)
                    self._stop_worker_entry(dlg)
                if hasattr(self, "active_speeds"):
                    self.active_speeds.pop(key, None)
                if hasattr(self, "_pending_tray_updates"):
                    self._pending_tray_updates.pop(key, None)
                if hasattr(self, "active_file_info_dialogs"):
                    self.active_file_info_dialogs.pop(key, None)
                if hasattr(self, "active_complete_dialogs"):
                    self.active_complete_dialogs.pop(key, None)
                
                # Clear cache files for finished items too
                self._clear_cache_files(item_name, config)

            self.download_table.removeRow(row)

        self.save_data()
        self.update_ui_states()
        self.update_status_bar_items()
        self.update_status_bar_speed()
        MemoryGuard.clean_and_trim()
    
    def _update_prefetch_dialog(self, dialog, data):
        """Update the prefetch dialog with progress data from the worker."""
        try:
            if not dialog or not MemoryGuard.is_widget_alive(dialog):
                return
            # data tuple: (filename, size_str, status, time_left, speed_str, downloaded, total, speed, generation)
            if len(data) >= 8:
                downloaded = data[5] if data[5] is not None else 0
                total = data[6] if data[6] is not None else 0
                speed = data[7] if data[7] is not None else 0
                status = data[2] if len(data) > 2 else ""
                dialog.update_prefetch_progress(downloaded, total, speed, status)
        except Exception:
            pass
    
    def _update_prefetch_dialog_bar(self, dialog, done, total):
        """Update the prefetch dialog progress bar directly."""
        try:
            if not dialog or not MemoryGuard.is_widget_alive(dialog):
                return
            dialog.progress_bar.setMaximum(total if total > 0 else 100)
            dialog.progress_bar.setValue(done)
        except Exception:
            pass

    def update_download_row(self, item_ref, data):
        if not self._is_item_valid(item_ref):
            return
        try:
            # FAST PATH: When window is hibernating in tray, buffer state and avoid all UI/DOM mutations
            key = self._get_item_key(item_ref)
            if getattr(self, "_is_in_tray", False):
                if not hasattr(self, "_pending_tray_updates"):
                    self._pending_tray_updates = {}
                self._pending_tray_updates[key] = (item_ref, data)
                if hasattr(self, "active_speeds"):
                    worker_status = data[2] if len(data) > 2 else ""
                    if worker_status in ["Complete", "Error", "Paused", "Cancelled", "Queued"]:
                        self.active_speeds.pop(key, None)
                    else:
                        raw_speed = data[7] if len(data) > 7 and isinstance(data[7], (int, float)) else None
                        if raw_speed is not None:
                            self.active_speeds[key] = float(raw_speed)
                        elif len(data) > 4 and data[4]:
                            self.active_speeds[key] = parse_size_to_bytes(str(data[4]).replace("/s", "").strip())
                self.update_status_bar_speed()
                return

            self.download_table.blockSignals(True)
            try:
                self._apply_download_row_data(item_ref, data)
            finally:
                self.download_table.blockSignals(False)
                self._notify_views_changed()
        except (RuntimeError, Exception):
            return

    def download_finished(self, item_ref, status_text):
        if not self._is_item_valid(item_ref):
            return
        try:
            key = self._get_item_key(item_ref)
            if hasattr(self, "active_speeds"):
                self.active_speeds.pop(key, None)
            if hasattr(self, "_pending_tray_updates"):
                self._pending_tray_updates.pop(key, None)
            self.update_status_bar_speed()

            # Ignore spurious Paused/Cancelled signals if already Complete
            if item_ref.data(Qt.ItemDataRole.UserRole + 11) == "Complete" and status_text in ["Paused", "Cancelled"]:
                return

            # Normalize status
            if status_text == "Complete":
                display_status = "Complete"
                # SET FLAG EARLY so if confirmation comes later, it knows it's complete
                item_ref.setData(Qt.ItemDataRole.UserRole + 11, "Complete")
            elif status_text == "Cancelled":
                display_status = "Cancelled"
            elif status_text == "Paused":
                display_status = "Paused"
            else:
                display_status = "Error"

            sorting_was_enabled = self.download_table.isSortingEnabled()
            if sorting_was_enabled:
                self.download_table.setSortingEnabled(False)
            self.download_table.blockSignals(True)
            try:
                row = self.download_table.row(item_ref)
            except RuntimeError:
                self.download_table.blockSignals(False)
                if sorting_was_enabled:
                    self.download_table.setSortingEnabled(True)
                return 
                
            try:
                if row != -1:
                    status_item = self.download_table.item(row, 2)
                    if not status_item:
                        self._set_status_text(row, "")
                        status_item = self.download_table.item(row, 2)
                    
                    # Formatting final display text and updating logical status
                    status_item.setData(Qt.ItemDataRole.UserRole + 1, display_status)
                    
                    if display_status == "Complete":
                        final_display = "Complete"
                        status_item.setData(Qt.ItemDataRole.UserRole, "Complete")
                        path = item_ref.data(Qt.ItemDataRole.UserRole + 1)
                        actual_sz = 0
                        if path and os.path.exists(path) and os.path.isfile(path):
                            try:
                                actual_sz = os.path.getsize(path)
                                if actual_sz > 0:
                                    self._set_sortable_item(row, 1, format_bytes(actual_sz), parse_size_to_bytes)
                            except Exception:
                                pass
                        if actual_sz == 0:
                            size_item = self.download_table.item(row, 1)
                            if size_item:
                                actual_sz = int(parse_size_to_bytes(size_item.text()))
                        if not item_ref.data(Qt.ItemDataRole.UserRole + 17):
                            item_ref.setData(Qt.ItemDataRole.UserRole + 17, True)
                            today_str = datetime.now().strftime("%Y-%m-%d")
                            if actual_sz > 0:
                                try:
                                    from core.database import add_daily_usage
                                    add_daily_usage(today_str, actual_sz, 1)
                                except Exception:
                                    pass
                    elif display_status in ["Paused", "Cancelled"]:
                        pct = status_item.data(Qt.ItemDataRole.UserRole)
                        final_display = pct if pct else "0.00%"
                    else:
                        final_display = display_status
                    
                    self._set_status_text(row, final_display, logic_status=display_status)
                    
                    if display_status in ["Complete", "Error"]:
                         self._set_sortable_item(row, 3, "", parse_time_to_sec)
                         self._set_sortable_item(row, 4, "", parse_size_to_bytes)
                    elif display_status in ["Paused", "Cancelled"]:
                         self._set_sortable_item(row, 4, "", parse_size_to_bytes)

                    final_timestamp = str(time.time())
                    item_ref.setData(Qt.ItemDataRole.UserRole + 2, final_timestamp)
                    self._set_timestamp_item(row, 5, format_timestamp_relative(final_timestamp, max_relative_seconds=300))
                    self._set_row_bold(row, False)
            finally:
                self.download_table.blockSignals(False)
                if sorting_was_enabled:
                    self.download_table.setSortingEnabled(True)
                self.download_table.viewport().update()

            # Handle UI Popups / Dialogs
            if key in self.active_downloads:
                dlg = self.active_downloads.pop(key, None)
                if hasattr(dlg, 'is_completed') and display_status == "Complete":
                    dlg.is_completed = True
                if hasattr(dlg, 'close'):
                    dlg.close()
                if isinstance(dlg, QWidget):
                    MemoryGuard.safe_delete_later(dlg)
            if hasattr(self, "active_speeds"):
                self.active_speeds.pop(key, None)

            if display_status == "Complete":
                # Request video thumbnail generation in background if file is video
                path = item_ref.data(Qt.ItemDataRole.UserRole + 1)
                if path and os.path.exists(path):
                    try:
                        from core.video_thumbnail import VideoThumbnailManager
                        VideoThumbnailManager.instance().request_thumbnail(path)
                    except Exception:
                        pass

                # Dispatch XDG system notification if enabled for this item's queue
                if self._should_send_notification_for_item(item_ref):
                    try:
                        from core.notifications import send_system_notification
                        filename = item_ref.text() if item_ref else "File"
                        size_str = self.download_table.item(row, 1).text() if (row != -1 and self.download_table.item(row, 1)) else ""
                        save_path = item_ref.data(Qt.ItemDataRole.UserRole + 1) if item_ref else ""
                        body = f"{filename} ({size_str})" if size_str and size_str != "?" else filename
                        send_system_notification(
                            title="Download Complete",
                            message=body,
                            app_name="Bengal Download Manager",
                            icon_name="bd.com.zihad.BengalDownloadManager",
                            file_path=save_path,
                            tray_icon=getattr(self, "tray_icon", None)
                        )
                    except Exception:
                        pass

                # If File Info dialog is still open, return and wait for confirmed action
                if key in self.active_file_info_dialogs:
                    return

                # Determine whether to show Download Complete Dialog (IDM style: suppressed in queues by default)
                silent = getattr(self, "settings", {}).get("silent_download", False)
                is_queue_run = bool(item_ref.data(Qt.ItemDataRole.UserRole + 14)) if item_ref else False
                show_comp = getattr(self, "settings", {}).get("show_complete_dialog", True)
                show_q_comp = getattr(self, "settings", {}).get("show_queue_complete_dialog", False)
                should_show_complete = False if silent else (show_q_comp if is_queue_run else show_comp)

                if should_show_complete:
                    # Show IDM-style Download Complete Dialog
                    file_data = {
                        "url": item_ref.data(Qt.ItemDataRole.UserRole),
                        "path": item_ref.data(Qt.ItemDataRole.UserRole + 1),
                        "size": self.download_table.item(row, 1).text() if row != -1 else "?"
                    }
                    # Top-level window (parent=None) sharing app WM_CLASS so it stacks under single app launcher icon
                    dialog = DownloadCompleteDialog(file_data, parent=None, main_window=self)
                    self.active_complete_dialogs[key] = dialog
                    dialog.finished.connect(lambda *_, k=key: self.active_complete_dialogs.pop(k, None))
                    dialog.show()
                
                if hasattr(self, "download_retry_counts"):
                    self.download_retry_counts.pop(key, None)

            elif display_status == "Error":
                queue_name = item_ref.data(Qt.ItemDataRole.UserRole + 8) or "Main download queue"
                queues = getattr(self, "_queues_data", [])
                if not queues:
                    db_queues = get_all_queues()
                    queues = db_queues if db_queues else []
                q_config = next((q for q in queues if isinstance(q, dict) and q.get("name") == queue_name), None)
                if q_config and q_config.get("retries_enabled", False):
                    max_retries = q_config.get("retries_count", 10)
                    if not hasattr(self, "download_retry_counts"):
                        self.download_retry_counts = {}
                    if not hasattr(self, "_active_retry_timers"):
                        self._active_retry_timers = []
                    current_retries = self.download_retry_counts.get(key, 0)
                    if current_retries < max_retries:
                        self.download_retry_counts[key] = current_retries + 1
                        url = item_ref.data(Qt.ItemDataRole.UserRole)
                        if url:
                            self._set_status_text(row, "Retrying", logic_status="Retrying")
                            timer = QTimer(self)
                            timer.setSingleShot(True)
                            def _do_retry(ref=item_ref, u=url, t=timer):
                                if hasattr(self, "_active_retry_timers") and t in self._active_retry_timers:
                                    self._active_retry_timers.remove(t)
                                if getattr(self, "_is_closing", False) or not MemoryGuard.is_widget_alive(self) or not self.isVisible():
                                    return
                                if not self._is_item_valid(ref):
                                    return
                                try:
                                    if self.download_table.row(ref) == -1:
                                        return
                                except Exception:
                                    return
                                self._start_download_worker(u, ref, show_dialog=False)
                            timer.timeout.connect(_do_retry)
                            self._active_retry_timers.append(timer)
                            timer.start(3000)
                            return

            self.update_status_bar_speed()
            self.update_status_bar_items()
            self.update_ui_states()
            self.schedule_save_data()
            # Explicit repaint
            self.download_table.viewport().update()
        except (RuntimeError, Exception):
            return
    
    def open_options(self, target_tab=None):
        from ui.dialogs import OptionsDialog
        if isinstance(target_tab, bool):
            target_tab = None
        if MemoryGuard.is_widget_alive(getattr(self, "_options_dlg", None)):
            if target_tab is not None and hasattr(self._options_dlg, "select_tab"):
                self._options_dlg.select_tab(target_tab)
            self._options_dlg.raise_()
            self._options_dlg.activateWindow()
            return
        # Top-level window (parent=None) sharing app WM_CLASS so it appears as a separate icon in taskbar panel
        self._options_dlg = OptionsDialog(main_window=self, initial_tab=target_tab)
        self._options_dlg.accepted.connect(self._handle_options_accepted)
        self._options_dlg.finished.connect(lambda *_: setattr(self, "_options_dlg", None))
        self._options_dlg.show()
        self._options_dlg.raise_()
        self._options_dlg.activateWindow()

    def open_media_downloader(self, url=None, auto_analyze=False, auto_start=False, target_preset="", referrer=None, user_agent=None, custom_title=None, cookies=None, estimated_size_bytes=0, cookies_file=None, expand_options=False):
        from ui.dialogs import MediaDownloaderDialog
        if MemoryGuard.is_widget_alive(getattr(self, "_media_downloader_dlg", None)):
            if hasattr(self._media_downloader_dlg, "set_request_context"):
                try:
                    self._media_downloader_dlg.set_request_context(referrer=referrer, user_agent=user_agent, custom_title=custom_title, cookies=cookies, estimated_size_bytes=estimated_size_bytes, cookies_file=cookies_file)
                except TypeError:
                    self._media_downloader_dlg.set_request_context(referrer=referrer, user_agent=user_agent, custom_title=custom_title)
            if not auto_start:
                self._media_downloader_dlg.show()
                self._media_downloader_dlg.raise_()
                self._media_downloader_dlg.activateWindow()
            if url:
                if auto_start:
                    self._media_downloader_dlg.analyze_and_download(url, auto_start=True, target_preset=target_preset)
                else:
                    self._media_downloader_dlg.analyze_and_download(url, auto_start=False, target_preset=target_preset)
            if expand_options:
                QTimer.singleShot(0, self._expand_media_downloader_options)
            return
        self._media_downloader_dlg = MediaDownloaderDialog(main_window=self)
        self._media_downloader_dlg.finished.connect(lambda *_: setattr(self, "_media_downloader_dlg", None))
        self._media_downloader_dlg.finished.connect(self.update_status_bar_media)
        if hasattr(self._media_downloader_dlg, "set_request_context"):
            try:
                self._media_downloader_dlg.set_request_context(referrer=referrer, user_agent=user_agent, custom_title=custom_title, cookies=cookies, estimated_size_bytes=estimated_size_bytes, cookies_file=cookies_file)
            except TypeError:
                self._media_downloader_dlg.set_request_context(referrer=referrer, user_agent=user_agent, custom_title=custom_title)
        if not auto_start:
            self._media_downloader_dlg.show()
            self._media_downloader_dlg.raise_()
            self._media_downloader_dlg.activateWindow()
        if url:
            if auto_start:
                self._media_downloader_dlg.analyze_and_download(url, auto_start=True, target_preset=target_preset)
            else:
                self._media_downloader_dlg.analyze_and_download(url, auto_start=False, target_preset=target_preset)
        if expand_options:
            QTimer.singleShot(0, self._expand_media_downloader_options)

    def open_scheduler(self):
        from ui.dialogs import SchedulerDialog
        if MemoryGuard.is_widget_alive(getattr(self, "_scheduler_dlg", None)):
            self._scheduler_dlg.raise_()
            self._scheduler_dlg.activateWindow()
            return
        # Pass the persistent queue list so reopening the dialog preserves all queues
        self._scheduler_dlg = SchedulerDialog(main_window=self, initial_queues=self._queues_data)
        self._scheduler_dlg.finished.connect(self._sync_sidebar_queues)
        self._scheduler_dlg.finished.connect(lambda *_: setattr(self, "_scheduler_dlg", None))
        self._scheduler_dlg.show()
        self._scheduler_dlg.raise_()
        self._scheduler_dlg.activateWindow()

    def open_grabber(self):
        from ui.dialogs import GrabberDialog
        if MemoryGuard.is_widget_alive(getattr(self, "_grabber_dlg", None)):
            self._grabber_dlg.raise_()
            self._grabber_dlg.activateWindow()
            return
        self._grabber_dlg = GrabberDialog(parent=self)
        self._grabber_dlg.finished.connect(lambda *_: setattr(self, "_grabber_dlg", None))
        self._grabber_dlg.show()
        self._grabber_dlg.raise_()
        self._grabber_dlg.activateWindow()

    def start_media_download(
        self,
        url,
        filename="media.mp4",
        format_spec="bestvideo+bestaudio/best",
        is_audio_only=False,
        custom_save_dir=None,
        cookies_browser=None,
        cookies_file=None,
        total_size_bytes=0,
        referrer=None,
        user_agent=None,
        show_file_info=False,
        cookies=None,
        merge_output_format=None,
        audio_format=None,
        size_str=None,
        size_is_approximate=False,
        thumbnail_url=None,
        queue_name="Main download queue",
        show_progress_dialog=None,
        suppress_complete_dialog=False,
    ):
        from core.media_downloader import YtDlpDownloadWorker

        if not thumbnail_url and url:
            try:
                from core.video_thumbnail import get_youtube_thumbnail_url
                thumbnail_url = get_youtube_thumbnail_url(url)
            except Exception:
                pass

        if is_debug_mode():
            logger.debug("[MainWindow] start_media_download called: url=%s, filename=%s, format_spec=%s, is_audio=%s, total_size=%s, size_str=%s",
                         url, filename, format_spec, is_audio_only, total_size_bytes, size_str)

        config = load_category_config()
        categories = config.get("categories", {})
        media_defaults = config.get("media_downloader_defaults", {})

        explicit_format = merge_output_format is not None and merge_output_format not in ("auto", "best")
        if merge_output_format is None:
            _vc = media_defaults.get("video_container", "Auto (Best / Native) (Default)")
            merge_output_format = _vc.split()[0].lower()
        if audio_format is None:
            _af = media_defaults.get("audio_format", "Auto (Best / Native) (Default)")
            audio_format = _af.split()[0].lower()

        # If browser sent fresh cookies, use them.
        # If browser sent nothing, fall back to explicit cookies_file or configured options cookies.txt.
        opt_cookies_path = config.get("media_downloader_cookies_path") or media_defaults.get("cookies_path", "")
        if not cookies and not cookies_file and opt_cookies_path and os.path.exists(opt_cookies_path):
            cookies_file = opt_cookies_path

        if cookies:
            cookies_file = None

        final_category = "Video" if not is_audio_only else "Music"
        if final_category not in categories:
            final_category = "General"
            
        save_dir = custom_save_dir if custom_save_dir else categories[final_category]["path"]
        if not os.path.exists(save_dir):
            try:
                os.makedirs(save_dir, exist_ok=True)
            except Exception:
                save_dir = get_user_downloads_dir()

        from core.utils import sanitize_media_filename, get_unique_media_filepath, format_bytes, is_generic_media_title
        base_name, ext = os.path.splitext(filename)
        if base_name.lower().endswith(".auto"):
            base_name = base_name[:-5].rstrip("_ ").strip() or "media"
        elif base_name.lower().endswith(".best"):
            base_name = base_name[:-5].rstrip("_ ").strip() or "media"

        if is_audio_only:
            if audio_format and audio_format not in ("auto", "best"):
                ext = "." + audio_format
            elif not ext or ext.lower() in ('.mp4', '.mkv', '.webm', '.avi', '.mov', '.flv', '.ts', '.auto', '.best'):
                ext = ".opus"
        else:
            if merge_output_format and merge_output_format not in ("auto", "best"):
                ext = "." + merge_output_format
            elif not ext or ext.lower() in ('.auto', '.best'):
                ext = ".mp4"
        is_youtube = bool(url and ("youtube.com" in url.lower() or "youtu.be" in url.lower()))
        is_tiktok = bool((url and "tiktok.com" in url.lower()) or (referrer and "tiktok.com" in referrer.lower()))
        is_instagram = bool((url and "instagram.com" in url.lower()) or (referrer and "instagram.com" in referrer.lower()))
        is_facebook = bool((url and ("facebook.com" in url.lower() or "fb.watch" in url.lower() or "fb.com" in url.lower())) or (referrer and ("facebook.com" in referrer.lower() or "fb.watch" in referrer.lower() or "fb.com" in referrer.lower())))
        is_twitter_or_x = bool((url and ("x.com" in url.lower() or "twitter.com" in url.lower())) or (referrer and ("x.com" in referrer.lower() or "twitter.com" in referrer.lower())))

        if is_tiktok:
            m_tt = re.search(r"@([^/?#&]+)/(?:video|v)/(\d+)", url or "") or (re.search(r"@([^/?#&]+)/(?:video|v)/(\d+)", referrer or "") if referrer else None)
            if m_tt:
                user_id = m_tt.group(1)
                v_id = m_tt.group(2)
                base_name = f"{user_id}_{v_id}"
        elif is_instagram:
            m_ig_user = (
                re.search(r"instagram\.com/([A-Za-z0-9_.]+)/(?:reels?|p|tv)/([A-Za-z0-9_-]+)", url or "") or
                (re.search(r"instagram\.com/([A-Za-z0-9_.]+)/(?:reels?|p|tv)/([A-Za-z0-9_-]+)", referrer or "") if referrer else None)
            )
            if m_ig_user and m_ig_user.group(1).lower() not in ('reels', 'reel', 'p', 'tv', 'explore', 'stories', 'direct', 'accounts'):
                base_name = f"{m_ig_user.group(1)}-{m_ig_user.group(2)}"
            else:
                m_ig = (
                    re.search(r"instagram\.com/(?:reels?|p|tv)/([A-Za-z0-9_-]+)", url or "") or
                    (re.search(r"instagram\.com/(?:reels?|p|tv)/([A-Za-z0-9_-]+)", referrer or "") if referrer else None)
                )
                if m_ig:
                    v_id = m_ig.group(1)
                    if base_name and (base_name.endswith(f"-{v_id}") or base_name.endswith(f"_{v_id}")):
                        u = re.split(r"[-_]", base_name)[0]
                        base_name = f"{u}-{v_id}"
                    elif base_name and base_name != v_id and not is_generic_media_title(base_name) and not base_name.lower().startswith("instagram"):
                        m_by = re.search(r"(?:video|reel)?\s*by\s+([A-Za-z0-9_.]+)", base_name, re.I)
                        m_on = re.search(r"(?:^|[\s\-])([A-Za-z0-9_.]+)\s+on\s+instagram", base_name, re.I)
                        if m_by:
                            clean_u = m_by.group(1)
                        elif m_on:
                            clean_u = m_on.group(1)
                        else:
                            clean_u = re.split(r"[-_]", base_name)[0]
                        base_name = f"{clean_u}-{v_id}"
                    else:
                        base_name = v_id
        elif is_facebook:
            m_fb = (
                re.search(r"(?:facebook\.com|fb\.watch|fb\.com)/(?:reel|reels|videos?|share/[vr])/([A-Za-z0-9_-]+)", url or "") or
                re.search(r"[?&]v=(\d+)", url or "") or
                (re.search(r"(?:facebook\.com|fb\.watch|fb\.com)/(?:reel|reels|videos?|share/[vr])/([A-Za-z0-9_-]+)", referrer or "") if referrer else None) or
                (re.search(r"[?&]v=(\d+)", referrer or "") if referrer else None)
            )
            if m_fb:
                base_name = m_fb.group(1)
        elif is_twitter_or_x:
            m_x = (
                re.search(r"(?:twitter\.com|x\.com)/([A-Za-z0-9_]+)/status/(\d+)", url or "") or
                (re.search(r"(?:twitter\.com|x\.com)/([A-Za-z0-9_]+)/status/(\d+)", referrer or "") if referrer else None)
            )
            if m_x and m_x.group(1).lower() not in ("home", "explore", "messages", "i", "notifications", "search"):
                base_name = f"{m_x.group(1)}-{m_x.group(2)}"
            elif m_x and m_x.group(1).lower() == "i":
                base_name = f"x-{m_x.group(2)}"
            elif base_name and is_generic_media_title(base_name):
                m_x_id = re.search(r"/status/(\d+)", url or (referrer or ""))
                if m_x_id:
                    base_name = f"x-{m_x_id.group(1)}"
        elif is_generic_media_title(base_name) or base_name.lower() in ("media", "media_download", "master", "index", "video", "videoplayback"):
            if is_youtube:
                m_yt = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", url)
                if m_yt:
                    video_id = m_yt.group(1)
                    m_h = re.search(r"height<=(\d{3,4})", format_spec)
                    h_tag = f" [{m_h.group(1)}p]" if (m_h and not is_audio_only) else ""
                    base_name = f"YouTube_{video_id}{h_tag}"
            else:
                m_any_id = re.search(r"/(?:watch|video|v|post|embed|p)/([A-Za-z0-9_-]{5,})", referrer or url or "")
                if m_any_id:
                    v_id = m_any_id.group(1)
                    host_label = ""
                    try:
                        from urllib.parse import urlparse
                        host_label = urlparse(referrer or url).netloc.lower().replace("www.", "").split(".")[0]
                    except Exception:
                        pass
                    m_h = re.search(r"height<=(\d{3,4})", format_spec)
                    h_tag = f" [{m_h.group(1)}p]" if (m_h and not is_audio_only) else ""
                    prefix = f"{host_label}-" if host_label and host_label not in ("video", "watch") else ""
                    base_name = f"{prefix}{v_id}{h_tag}"
        sanitized_filename = sanitize_media_filename(base_name, ext=ext)
        target_path = get_unique_media_filepath(save_dir, sanitized_filename)
        filename = os.path.basename(target_path)
        if is_debug_mode():
            logger.debug("[MainWindow] Resolved media target: filename=%s, target_path=%s, show_file_info=%s",
                         filename, target_path, show_file_info)

        silent = getattr(self, "settings", {}).get("silent_download", False)
        show_start = getattr(self, "settings", {}).get("show_start_dialog", True)
        if silent or not show_start:
            show_file_info = False

        if show_file_info:
            # Deduplicate: if a popup dialog for this URL is ALREADY open, update it and bring it to front
            for dialog in getattr(self, 'active_file_info_dialogs', {}).values():
                if hasattr(dialog, 'file_info') and isinstance(dialog.file_info, dict):
                    existing_d_url = dialog.file_info.get("url")
                    if existing_d_url == url:
                        if hasattr(dialog, "update_file_info"):
                            dialog.update_file_info(size_str=size_str, size_bytes=total_size_bytes, filename=filename)
                        dialog.show()
                        dialog.raise_()
                        dialog.activateWindow()
                        return None

            existing_filenames = set()
            existing_paths = set()
            for r in range(self.download_table.rowCount()):
                it = self.download_table.item(r, 0)
                if it:
                    existing_filenames.add(it.text())
                    sp = it.data(Qt.ItemDataRole.UserRole + 1)
                    if sp:
                        existing_paths.add(os.path.normpath(sp))

            if not size_str:
                if total_size_bytes > 0:
                    size_str = (("~" if size_is_approximate else "") + format_bytes(total_size_bytes))
                else:
                    size_str = "Unavailable"
            file_info = {
                "url": url,
                "filename": filename,
                "size_str": size_str,
                "size_bytes": total_size_bytes,
                "size_is_approximate": size_is_approximate,
                "user_agent": user_agent,
                "cookies": cookies_file or cookies_browser or cookies,
                "referer": referrer or url,
                "content_type": "audio/*" if is_audio_only else "video/*",
                "custom_save_dir": save_dir
            }

            from ui.dialogs import DownloadFileInfoDialog
            dialog = DownloadFileInfoDialog(
                file_info,
                parent=None,
                existing_paths=existing_paths,
                existing_names=existing_filenames,
                main_window=self
            )

            results = dialog.get_results()
            resolved_filename = results["filename"]
            resolved_save_path = results["save_path"]

            self.download_table.setSortingEnabled(False)
            row = 0
            self.download_table.insertRow(row)
            current_ts = str(time.time())

            item_name = QTableWidgetItem(resolved_filename)
            item_name.setIcon(get_file_icon(resolved_filename))
            item_name.setToolTip(resolved_filename)
            item_name.setData(Qt.ItemDataRole.UserRole, url)
            item_name.setData(Qt.ItemDataRole.UserRole + 1, resolved_save_path)
            item_name.setData(Qt.ItemDataRole.UserRole + 2, current_ts)
            item_name.setData(Qt.ItemDataRole.UserRole + 3, current_ts)
            item_name.setData(Qt.ItemDataRole.UserRole + 4, user_agent)
            item_name.setData(Qt.ItemDataRole.UserRole + 5, cookies)
            item_name.setData(Qt.ItemDataRole.UserRole + 6, format_spec)
            item_name.setData(Qt.ItemDataRole.UserRole + 7, is_audio_only)
            item_name.setData(Qt.ItemDataRole.UserRole + 8, "Main download queue")
            item_name.setData(Qt.ItemDataRole.UserRole + 9, cookies_browser)
            item_name.setData(Qt.ItemDataRole.UserRole + 10, cookies_file)
            item_name.setData(Qt.ItemDataRole.UserRole + 19, merge_output_format)
            item_name.setData(Qt.ItemDataRole.UserRole + 20, audio_format)
            item_name.setData(Qt.ItemDataRole.UserRole + 15, referrer or url)
            item_name.setData(Qt.ItemDataRole.UserRole + 16, user_agent)
            item_name.setData(Qt.ItemDataRole.UserRole + 17, cookies)
            item_name.setData(Qt.ItemDataRole.UserRole + 27, thumbnail_url or "")
            if thumbnail_url:
                try:
                    from core.video_thumbnail import VideoThumbnailManager
                    VideoThumbnailManager.instance().request_remote_thumbnail(resolved_save_path, thumbnail_url)
                except Exception:
                    pass

            self.download_table.setItem(row, 0, item_name)
            self._set_sortable_item(row, 1, size_str, parse_size_to_bytes)
            self._set_status_text(row, "Pending")
            self._set_sortable_item(row, 3, "", parse_time_to_sec)
            self._set_sortable_item(row, 4, "", parse_size_to_bytes)
            self._set_timestamp_item(row, 5, format_timestamp_relative(current_ts, max_relative_seconds=300))
            self._set_timestamp_item(row, 6, format_timestamp_relative(current_ts, max_relative_seconds=30))
            self._set_row_bold(row, False)
            self.download_table.setSortingEnabled(True)
            self.update_ui_states()
            self._sync_sidebar_queues()
            self.save_data()

            dialog_id = self._get_item_key(item_name)
            self.active_file_info_dialogs[dialog_id] = dialog
            dialog.finished.connect(lambda *_, d_id=dialog_id: self.active_file_info_dialogs.pop(d_id, None))

            dialog.accepted.connect(lambda: self._handle_media_download_dialog_accepted(
                dialog, file_info, item_name, format_spec, is_audio_only, cookies_browser, cookies_file, referrer, user_agent, cookies
            ))
            dialog.rejected.connect(lambda: self._handle_download_dialog_rejected(None, dialog_id))

            dialog.show()
            dialog.raise_()
            dialog.activateWindow()
            return item_name

        self.download_table.setSortingEnabled(False)
        row = 0
        self.download_table.insertRow(row)

        current_ts = str(time.time())

        item_name = QTableWidgetItem(filename)
        item_name.setIcon(get_file_icon(filename))
        item_name.setToolTip(filename)
        item_name.setData(Qt.ItemDataRole.UserRole, url)
        item_name.setData(Qt.ItemDataRole.UserRole + 1, target_path)
        item_name.setData(Qt.ItemDataRole.UserRole + 2, current_ts)
        item_name.setData(Qt.ItemDataRole.UserRole + 3, current_ts)
        item_name.setData(Qt.ItemDataRole.UserRole + 4, user_agent)
        item_name.setData(Qt.ItemDataRole.UserRole + 5, cookies)
        item_name.setData(Qt.ItemDataRole.UserRole + 6, format_spec)      # for _try_start_queued
        item_name.setData(Qt.ItemDataRole.UserRole + 7, is_audio_only)    # for _try_start_queued
        item_name.setData(Qt.ItemDataRole.UserRole + 8, queue_name or "Main download queue")  # Queue
        item_name.setData(Qt.ItemDataRole.UserRole + 28, bool(suppress_complete_dialog))
        item_name.setData(Qt.ItemDataRole.UserRole + 9, cookies_browser)
        item_name.setData(Qt.ItemDataRole.UserRole + 10, cookies_file)
        item_name.setData(Qt.ItemDataRole.UserRole + 19, merge_output_format)
        item_name.setData(Qt.ItemDataRole.UserRole + 20, audio_format)
        item_name.setData(Qt.ItemDataRole.UserRole + 15, referrer or url)
        item_name.setData(Qt.ItemDataRole.UserRole + 16, user_agent)
        item_name.setData(Qt.ItemDataRole.UserRole + 17, cookies)
        item_name.setData(Qt.ItemDataRole.UserRole + 27, thumbnail_url or "")
        if thumbnail_url:
            try:
                from core.video_thumbnail import VideoThumbnailManager
                VideoThumbnailManager.instance().request_remote_thumbnail(target_path, thumbnail_url)
            except Exception:
                pass

        if size_str:
            init_size_str = size_str
        elif total_size_bytes > 0:
            init_size_str = (("~" if size_is_approximate else "") + format_bytes(total_size_bytes))
        else:
            init_size_str = "Calculating..."
        self.download_table.setItem(row, 0, item_name)
        self._set_sortable_item(row, 1, init_size_str, parse_size_to_bytes)
        self._set_status_text(row, "Downloading")
        self._set_sortable_item(row, 3, "--", parse_time_to_sec)
        self._set_sortable_item(row, 4, "--", parse_size_to_bytes)
        self._set_timestamp_item(row, 5, format_timestamp_relative(current_ts, max_relative_seconds=300))
        self._set_timestamp_item(row, 6, format_timestamp_relative(current_ts, max_relative_seconds=30))

        is_active = len(self.active_downloads) < self.MAX_CONCURRENT_DOWNLOADS
        self._set_row_bold(row, is_active)

        # Respect concurrent download cap
        if not is_active:
            # Mark as queued; _try_start_queued will start it when a slot opens
            self._set_status_text(row, "Queued")
            self._set_sortable_item(row, 3, "", parse_time_to_sec)
            self._set_sortable_item(row, 4, "", parse_size_to_bytes)
            self._set_row_bold(row, False)
            self.download_table.setSortingEnabled(True)
            self.update_ui_states()
            self._sync_sidebar_queues()
            self.save_data()
            return item_name

        config = load_category_config()
        temp_dir = config.get("temp_dir")
        worker = YtDlpDownloadWorker(
            url=url,
            row_index=row,
            save_dir=save_dir,
            filename=filename,
            format_spec=format_spec,
            is_audio_only=is_audio_only,
            cookies_browser=cookies_browser,
            cookies_file=cookies_file,
            referrer=referrer,
            user_agent=user_agent,
            cookies=cookies,
            total_bytes=total_size_bytes,
            temp_dir=temp_dir,
            merge_output_format=merge_output_format,
            audio_format=audio_format
        )
        if total_size_bytes > 0:
            worker.total_bytes = total_size_bytes

        key = self._get_item_key(item_name)
        worker.main_progress_signal.connect(lambda _, data, ref=item_name: self.update_download_row(ref, data))
        worker.finished_signal.connect(lambda _, path, ref=item_name, k=key: self._on_media_download_finished(k, ref, path))

        progress_dialog = DownloadProgressDialog(worker, None)
        progress_dialog.finished.connect(self.refresh_toolbar_state_on_dialog_close)
        self.active_downloads[key] = progress_dialog
        progress_dialog.finished.connect(lambda *_, k=key: self.active_downloads.pop(k, None))
        progress_dialog.finished.connect(self._try_start_queued)

        silent = getattr(self, "settings", {}).get("silent_download", False)
        show_start = getattr(self, "settings", {}).get("show_start_dialog", True)
        if show_progress_dialog is not None:
            show_prog = bool(show_progress_dialog)
        else:
            show_prog = getattr(self, "settings", {}).get("show_progress_dialog", True) and show_start
        if (not silent) and show_prog:
            progress_dialog.show()
        else:
            progress_dialog.hide()

        if not worker.isRunning():
            if is_debug_mode():
                logger.debug("[MainWindow] Starting YtDlpDownloadWorker for '%s' (format=%s, audio_only=%s)",
                             filename, format_spec, is_audio_only)
            worker.start()
        self.update_status_bar_media()
        self.download_table.setSortingEnabled(True)
        self.update_ui_states()
        self._sync_sidebar_queues()
        self.save_data()
        return item_name

    def _handle_media_download_dialog_accepted(self, dialog, file_info, item_ref, format_spec, is_audio_only, cookies_browser, cookies_file, referrer, user_agent, cookies=None):
        results = dialog.get_results()
        key = self._get_item_key(item_ref)
        if key:
            self.active_file_info_dialogs.pop(key, None)

        if results.get("dont_show_again"):
            if hasattr(self, "settings") and isinstance(self.settings, dict):
                self.settings["show_start_dialog"] = False
            self.show_start_dialog = False
            self.save_settings()
            if hasattr(self, "_options_dlg") and MemoryGuard.is_widget_alive(self._options_dlg):
                if hasattr(self._options_dlg, "chk_show_start_dialog"):
                    self._options_dlg.chk_show_start_dialog.setChecked(False)

        final_filename = results["filename"]
        final_save_path = results["save_path"]
        final_save_dir = os.path.dirname(final_save_path)

        item_ref.setText(final_filename)
        item_ref.setIcon(get_file_icon(final_filename))
        item_ref.setToolTip(final_filename)
        item_ref.setData(Qt.ItemDataRole.UserRole + 1, final_save_path)
        thumb_url = item_ref.data(Qt.ItemDataRole.UserRole + 27)
        if thumb_url:
            try:
                from core.video_thumbnail import VideoThumbnailManager
                VideoThumbnailManager.instance().request_remote_thumbnail(final_save_path, thumb_url)
            except Exception:
                pass

        row = self.download_table.row(item_ref)
        if row == -1:
            return

        if results["action"] == 'start':
            is_active = len(self.active_downloads) < self.MAX_CONCURRENT_DOWNLOADS
            self._set_row_bold(row, is_active)

            if not is_active:
                self._set_status_text(row, "Queued")
                self._set_sortable_item(row, 3, "", parse_time_to_sec)
                self._set_sortable_item(row, 4, "", parse_size_to_bytes)
                self._set_row_bold(row, False)
                self.download_table.setSortingEnabled(True)
                self.update_ui_states()
                self._sync_sidebar_queues()
                self.save_data()
                return

            self._set_status_text(row, "Starting")
            from core.media_downloader import YtDlpDownloadWorker
            config = load_category_config()
            temp_dir = config.get("temp_dir")
            worker = YtDlpDownloadWorker(
                url=file_info["url"],
                row_index=row,
                save_dir=final_save_dir,
                filename=final_filename,
                format_spec=format_spec,
                is_audio_only=is_audio_only,
                cookies_browser=cookies_browser,
                cookies_file=cookies_file,
                referrer=referrer,
                user_agent=user_agent,
                cookies=cookies,
                total_bytes=file_info.get("size_bytes", 0),
                temp_dir=temp_dir,
                merge_output_format=item_ref.data(Qt.ItemDataRole.UserRole + 19),
                audio_format=item_ref.data(Qt.ItemDataRole.UserRole + 20)
            )
            if file_info.get("size_bytes"):
                worker.total_bytes = file_info["size_bytes"]

            worker.main_progress_signal.connect(lambda _, data, ref=item_ref: self.update_download_row(ref, data))
            worker.finished_signal.connect(lambda _, path, ref=item_ref, k=key: self._on_media_download_finished(k, ref, path))

            progress_dialog = DownloadProgressDialog(worker, None)
            progress_dialog.finished.connect(self.refresh_toolbar_state_on_dialog_close)
            self.active_downloads[key] = progress_dialog
            progress_dialog.finished.connect(lambda *_, k=key: self.active_downloads.pop(k, None))
            progress_dialog.finished.connect(self._try_start_queued)

            silent = getattr(self, "settings", {}).get("silent_download", False)
            show_start = getattr(self, "settings", {}).get("show_start_dialog", True)
            show_prog = getattr(self, "settings", {}).get("show_progress_dialog", True) and show_start
            if (not silent) and show_prog:
                progress_dialog.show()
            else:
                progress_dialog.hide()

            self._set_status_text(row, "Downloading")
            if not worker.isRunning():
                worker.start()
            self.update_status_bar_media()
            self.download_table.setSortingEnabled(True)
            self.update_ui_states()
            self._sync_sidebar_queues()
            self.save_data()
        elif results["action"] == 'later':
            self._set_status_text(row, "Paused")
            self._set_row_bold(row, False)
            self.download_table.setSortingEnabled(True)
            self.update_ui_states()
            self._sync_sidebar_queues()
            self.save_data()

    def _on_media_download_finished(self, key, item_ref, path):
        entry = self.active_downloads.pop(key, None) if key in self.active_downloads else None
        if hasattr(self, "active_speeds"):
            self.active_speeds.pop(key, None)
        self.update_status_bar_speed()
        self.update_status_bar_media()
        if not self._is_item_valid(item_ref):
            self._try_start_queued()
            return
        try:
            row = self.download_table.row(item_ref)
            if row != -1:
                worker = getattr(entry, "worker", entry)
                if (not path or path == "Complete" or not os.path.exists(path)) and worker:
                    if getattr(worker, "final_file_path", None) and os.path.exists(worker.final_file_path):
                        path = worker.final_file_path
                    elif getattr(worker, "target_path", None) and os.path.exists(worker.target_path):
                        path = worker.target_path

                if path and os.path.exists(path):
                    filename = os.path.basename(path)
                    item_ref.setText(filename)
                    item_ref.setToolTip(filename)
                    item_ref.setData(Qt.ItemDataRole.UserRole + 1, path)
                    item_ref.setData(Qt.ItemDataRole.UserRole + 11, "Complete")
                    actual_size = os.path.getsize(path)
                    self._set_sortable_item(row, 1, format_bytes(actual_size), parse_size_to_bytes)
                    self._set_status_text(row, "Complete")
                    status_item = self.download_table.item(row, 2)
                    if status_item:
                        status_item.setData(Qt.ItemDataRole.UserRole, "Complete")
                        status_item.setData(Qt.ItemDataRole.UserRole + 1, "Complete")
                    self._set_sortable_item(row, 3, "", parse_time_to_sec)
                    self._set_sortable_item(row, 4, "", parse_size_to_bytes)

                    if not item_ref.data(Qt.ItemDataRole.UserRole + 17):
                        item_ref.setData(Qt.ItemDataRole.UserRole + 17, True)
                        today_str = datetime.now().strftime("%Y-%m-%d")
                        if actual_size > 0:
                            try:
                                from core.database import add_daily_usage
                                add_daily_usage(today_str, actual_size, 1)
                            except Exception:
                                pass

                    # Request video thumbnail generation in background
                    try:
                        from core.video_thumbnail import VideoThumbnailManager
                        VideoThumbnailManager.instance().request_thumbnail(path)
                    except Exception:
                        pass

                    # Dispatch XDG system notification if enabled for this item's queue
                    if self._should_send_notification_for_item(item_ref):
                        try:
                            from core.notifications import send_system_notification
                            size_str = self.download_table.item(row, 1).text() if self.download_table.item(row, 1) else ""
                            body = f"{filename} ({size_str})" if size_str and size_str != "?" else filename
                            send_system_notification(
                                title="Download Complete",
                                message=body,
                                app_name="Bengal Download Manager",
                                icon_name="bd.com.zihad.BengalDownloadManager",
                                file_path=path,
                                tray_icon=getattr(self, "tray_icon", None)
                            )
                        except Exception:
                            pass

                    # Determine whether to show Download Complete Dialog (IDM style: suppressed in queues by default)
                    silent = getattr(self, "settings", {}).get("silent_download", False)
                    is_queue_run = bool(item_ref.data(Qt.ItemDataRole.UserRole + 14)) if item_ref else False
                    suppress_complete = bool(item_ref.data(Qt.ItemDataRole.UserRole + 28)) if item_ref else False
                    show_comp = getattr(self, "settings", {}).get("show_complete_dialog", True)
                    show_q_comp = getattr(self, "settings", {}).get("show_queue_complete_dialog", False)
                    should_show_complete = False if (silent or suppress_complete) else (show_q_comp if is_queue_run else show_comp)

                    if should_show_complete:
                        # Show IDM-style Download Complete Dialog
                        file_data = {
                            "url": item_ref.data(Qt.ItemDataRole.UserRole),
                            "path": path,
                            "size": self.download_table.item(row, 1).text() if row != -1 else "?"
                        }
                        dialog = DownloadCompleteDialog(file_data, parent=None, main_window=self)
                        self.active_complete_dialogs[key] = dialog
                        dialog.finished.connect(lambda *_, k=key: self.active_complete_dialogs.pop(k, None))
                        dialog.show()
                else:
                    user_state = item_ref.data(Qt.ItemDataRole.UserRole + 11)
                    if user_state in ("Paused", "Cancelled"):
                        status_item = self.download_table.item(row, 2)
                        pct_data = status_item.data(Qt.ItemDataRole.UserRole) if status_item else None
                        final_display = pct_data if pct_data and "%" in str(pct_data) else user_state
                        self._set_status_text(row, final_display, logic_status=user_state)
                    else:
                        status_item = self.download_table.item(row, 2)
                        if status_item:
                            status_item.setData(Qt.ItemDataRole.UserRole + 1, "Error")
                        self._set_status_text(row, "Error")
                self._set_row_bold(row, False)

            self.update_ui_states()
            self.save_data()
            MemoryGuard.clean_and_trim()
            self._try_start_queued()
        except (RuntimeError, Exception):
            return

    def _try_start_queued(self, *_):
        """Start the next Queued row if a concurrent slot is available in its respective queue."""
        while True:
            started = False
            for r in range(self.download_table.rowCount()):
                status_item = self.download_table.item(r, 2)
                if status_item and status_item.text() == "Queued":
                    item_ref = self.download_table.item(r, 0)
                    if not item_ref:
                        continue
                    key = self._get_item_key(item_ref)
                    if not key or key in self.active_downloads:
                        continue

                    item_queue = item_ref.data(Qt.ItemDataRole.UserRole + 8) or "Main download queue"
                    queue_max = self._get_queue_max_concurrent(item_queue)
                    active_in_queue = self._get_active_count_for_queue(item_queue)
                    if active_in_queue >= queue_max:
                        continue

                    url = item_ref.data(Qt.ItemDataRole.UserRole)
                    if not url:
                        continue

                    # Determine if this is a media (yt-dlp) row by checking stored format_spec data
                    format_spec = item_ref.data(Qt.ItemDataRole.UserRole + 6)
                    if format_spec is not None:
                        # Media download row — re-launch via start_media_download path
                        from core.media_downloader import YtDlpDownloadWorker
                        save_dir = os.path.dirname(item_ref.data(Qt.ItemDataRole.UserRole + 1) or "")
                        filename = item_ref.text()
                        is_audio_only = bool(item_ref.data(Qt.ItemDataRole.UserRole + 7))
                        cookies_browser = item_ref.data(Qt.ItemDataRole.UserRole + 9)
                        cookies_file = item_ref.data(Qt.ItemDataRole.UserRole + 10)
                        raw_cookies = item_ref.data(Qt.ItemDataRole.UserRole + 5) or item_ref.data(Qt.ItemDataRole.UserRole + 17)
                        est_size_str = self.download_table.item(r, 1).text() if self.download_table.item(r, 1) else ""
                        est_bytes = parse_size_to_bytes(est_size_str)
                        config = load_category_config()
                        temp_dir = config.get("temp_dir")
                        worker = YtDlpDownloadWorker(
                            url=url,
                            row_index=r,
                            save_dir=save_dir,
                            filename=filename,
                            format_spec=format_spec,
                            is_audio_only=is_audio_only,
                            cookies_browser=cookies_browser,
                            cookies_file=cookies_file,
                            referrer=item_ref.data(Qt.ItemDataRole.UserRole + 15),
                            user_agent=item_ref.data(Qt.ItemDataRole.UserRole + 16),
                            cookies=raw_cookies,
                            total_bytes=est_bytes,
                            temp_dir=temp_dir,
                            merge_output_format=item_ref.data(Qt.ItemDataRole.UserRole + 19),
                            audio_format=item_ref.data(Qt.ItemDataRole.UserRole + 20)
                        )
                        if est_bytes > 0:
                            worker.total_bytes = est_bytes
                        worker.main_progress_signal.connect(lambda _, data, ref=item_ref: self.update_download_row(ref, data))
                        worker.finished_signal.connect(lambda _, path, ref=item_ref, k=key: self._on_media_download_finished(k, ref, path))
                        progress_dialog = DownloadProgressDialog(worker, None)
                        progress_dialog.finished.connect(self.refresh_toolbar_state_on_dialog_close)
                        self.active_downloads[key] = progress_dialog
                        progress_dialog.finished.connect(lambda *_, k=key: self.active_downloads.pop(k, None))
                        progress_dialog.finished.connect(self._try_start_queued)
                        progress_dialog.hide()
                        self._set_status_text(r, "Downloading")
                        self._set_row_bold(r, True)
                        if not worker.isRunning():
                            worker.start()
                    else:
                        # Regular HTTP download row
                        is_queue_item = bool(item_ref.data(Qt.ItemDataRole.UserRole + 14))
                        self._set_status_text(r, "Downloading")
                        self._set_row_bold(r, True)
                        self._start_download_worker(url, item_ref, show_dialog=False if is_queue_item else None)
                    started = True
                    break
            if not started:
                break


    def show_about(self):
        from ui.dialogs.about import AboutDialog
        dlg = AboutDialog(self)
        dlg.exec()


