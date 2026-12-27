from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QTabWidget, QWidget, QProgressBar, QTableWidget, 
    QTableWidgetItem, QHeaderView, QAbstractItemView, QFrame, QGridLayout, 
    QCheckBox, QSpinBox, QApplication
)
from PyQt6.QtCore import Qt, QSize, QEvent, QTimer
from PyQt6.QtGui import QFont
from core.utils import show_in_folder, load_extension_config, wrap_url_tooltip
from core.memory_guard import MemoryGuard

import time

# Minimum dwell (ms) before a non-terminal status change is applied to the UI,
# preventing rapid status flickering on small/fast downloads.
STATUS_DWELL_MS = 300

class DownloadProgressDialog(QDialog):
    def __init__(self, worker, parent=None):
        super().__init__(parent)
        self.worker = worker
        MemoryGuard.auto_manage_dialog(self)
        self.setWindowTitle(self._format_window_title())
        self.setWindowIcon(QApplication.windowIcon())
        
        # Ensure it behaves like a separate top-level window in the OS taskbar while sharing WM_CLASS
        self.setWindowModality(Qt.WindowModality.NonModal)
        self.setWindowFlags(Qt.WindowType.Window) 
        
        self.fixed_width = 520
        self.base_height = 236
        self.is_expanded = False
        self._details_height = 229
        self.segment_bars = []
        self.current_bytes = 0
        self.total_bytes = 0
        self._status_dwell_time = 0.0
        self.update_window_size()
        
        self.worker.log_signal.connect(self.append_log)
        self.worker.main_bar_signal.connect(self.update_progress)
        self.worker.main_progress_signal.connect(self.update_stats)
        self.worker.finished_signal.connect(self.on_finished)
        self.worker.init_segments_signal.connect(self.init_segment_table)
        self.worker.segment_update_signal.connect(self.update_segment_row)

        self.setup_ui()
        
        ext_data = load_extension_config()
        initial_conn = ext_data.get("max_connections", 8)
        self.init_segment_table(int(initial_conn) if isinstance(initial_conn, (int, float, str)) and str(initial_conn).isdigit() else 8)
        if hasattr(self.worker, 'isRunning'):
            if not self.worker.isRunning():
                self.worker.start()
        elif hasattr(self.worker, 'start'):
            self.worker.start()

        tb = getattr(self.worker, 'total_bytes', None)
        if isinstance(tb, (int, float)) and tb > 0:
            self.total_bytes = tb
            self.lbl_size.setText(self.worker.format_bytes(tb, precision=2, pad=False))

    def _format_window_title(self, percent_str: str = "") -> str:
        raw_name = getattr(self.worker, "filename", "") or "Download"
        # If the filename is longer than 36 chars, elide it in the middle so the extension and prefix stay intact
        if len(raw_name) > 36:
            ext_idx = raw_name.rfind(".")
            if ext_idx > 0 and (len(raw_name) - ext_idx) <= 8:
                ext = raw_name[ext_idx:]
                base = raw_name[:ext_idx]
                keep_start = 20
                keep_end = max(4, 30 - keep_start - len(ext))
                display_name = f"{base[:keep_start]}...{base[-keep_end:]}{ext}"
            else:
                display_name = f"{raw_name[:24]}...{raw_name[-6:]}"
        else:
            display_name = raw_name

        if percent_str:
            return f"{percent_str} - {display_name}"
        return display_name

    def _get_titlebar_height(self) -> int:
        tb = getattr(self, "_csd_titlebar", None)
        if tb is not None:
            return tb.height() if tb.height() > 0 else 46
        return 0

    def _get_target_height(self) -> int:
        tb_offset = self._get_titlebar_height()
        return self.base_height + (self._details_height if self.is_expanded else 0) + tb_offset

    def minimumSizeHint(self) -> QSize:
        return QSize(self.fixed_width, self._get_target_height())

    def sizeHint(self) -> QSize:
        return self.minimumSizeHint()

    def update_window_size(self):
        tb_offset = self._get_titlebar_height()
        target_height = self._get_target_height()
        content_h = target_height - tb_offset

        # Enforce size on CSD content container if attached to prevent layout cramming
        cw = getattr(self, "_csd_content_widget", None)
        if cw is not None:
            cw.setFixedSize(self.fixed_width, content_h)

        self.setFixedSize(self.fixed_width, target_height)
        wh = self.windowHandle()
        if wh:
            wh.resize(QSize(self.fixed_width, target_height))
        self.updateGeometry()

    def on_csd_attached(self, titlebar_height: int = 46):
        self.update_window_size()

    def on_csd_detached(self):
        self.update_window_size()

    def showEvent(self, event):
        super().showEvent(event)
        self.update_window_size()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        target_height = self._get_target_height()
        if self.height() < target_height or self.width() != self.fixed_width:
            self.update_window_size()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event and event.type() in (QEvent.Type.WindowStateChange, QEvent.Type.ActivationChange):
            target_height = self._get_target_height()
            if self.height() != target_height or self.width() != self.fixed_width:
                self.update_window_size()

    def setup_status_tab(self):
        layout = QVBoxLayout(self.status_tab)
        layout.setContentsMargins(5, 0, 5, 3)
        layout.setSpacing(0)

        url_text = self.worker.url

        # Use a label with elided text for the URL
        self.lbl_url = QLabel()
        self.lbl_url.setToolTip(wrap_url_tooltip(url_text))
        self.lbl_url.setStyleSheet("font-size: 8.5pt; color: palette(placeholder-text);")
        self.lbl_url.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        
        # Elide the URL text to fit the window width (with padding)
        metrics = self.lbl_url.fontMetrics()
        elided_url = metrics.elidedText(url_text, Qt.TextElideMode.ElideRight, self.fixed_width - 30)
        self.lbl_url.setText(elided_url)
        
        layout.addWidget(self.lbl_url)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(3)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setColumnMinimumWidth(0, 150)
        grid.setColumnStretch(0, 0)
        grid.setColumnStretch(1, 1)
        
        def add_row(label_text, value_widget, row):
            l = QLabel(label_text)
            l.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            grid.addWidget(l, row, 0, Qt.AlignmentFlag.AlignLeft)
            value_widget.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            grid.addWidget(value_widget, row, 1, Qt.AlignmentFlag.AlignLeft)

        self.lbl_main_status = QLabel("Connecting...")
        self.lbl_main_status.setStyleSheet("color: #0078d4; font-weight: bold;") 
        self.lbl_main_status.setFixedWidth(280)
        add_row("Status:", self.lbl_main_status, 0)

        tnum_tag = QFont.Tag.fromString('tnum')

        self.lbl_size = QLabel("Calculating...")
        font_size = QFont(self.lbl_size.font())
        font_size.setBold(True)
        font_size.setFeature(tnum_tag, 1)
        self.lbl_size.setFont(font_size)
        self.lbl_size.setStyleSheet("font-weight: bold;")
        self.lbl_size.setFixedWidth(280)
        add_row("File size:", self.lbl_size, 1)
        
        self.lbl_downloaded = QLabel("0 bytes")
        font_dl = QFont(self.lbl_downloaded.font())
        font_dl.setBold(True)
        font_dl.setFeature(tnum_tag, 1)
        self.lbl_downloaded.setFont(font_dl)
        self.lbl_downloaded.setStyleSheet("font-weight: bold;")
        self.lbl_downloaded.setFixedWidth(280)
        add_row("Downloaded:", self.lbl_downloaded, 2)

        self.lbl_speed = QLabel("0.00 B/s")
        font_sp = QFont(self.lbl_speed.font())
        font_sp.setBold(True)
        font_sp.setFeature(tnum_tag, 1)
        self.lbl_speed.setFont(font_sp)
        self.lbl_speed.setStyleSheet("font-weight: bold;")
        self.lbl_speed.setFixedWidth(280)
        add_row("Transfer rate:", self.lbl_speed, 3)

        self.lbl_time = QLabel("Calculating...")
        font_tm = QFont(self.lbl_time.font())
        font_tm.setBold(True)
        font_tm.setFeature(tnum_tag, 1)
        self.lbl_time.setFont(font_tm)
        self.lbl_time.setStyleSheet("font-weight: bold;")
        self.lbl_time.setFixedWidth(280)
        add_row("Time left:", self.lbl_time, 4)
        
        self.lbl_resume = QLabel("Unknown")
        if getattr(self.worker, 'supports_resume', False) or hasattr(self.worker, 'gid'):
            self.lbl_resume.setText("Yes")
        self.lbl_resume.setFixedWidth(280)
        add_row("Resume capability:", self.lbl_resume, 5)

        grid.setColumnStretch(1, 1)
        layout.addLayout(grid)
    
    def setup_limiter_tab(self):
        layout = QVBoxLayout(self.limiter_tab)
        layout.setContentsMargins(10, 5, 10, 5)
        layout.setSpacing(5)
        
        lbl_desc = QLabel("Limit download speed to avoid slowing down internet browsing.")
        lbl_desc.setWordWrap(True)
        layout.addWidget(lbl_desc)
        
        control_layout = QHBoxLayout()
        self.chk_limit = QCheckBox("Use Speed Limiter")
        self.chk_limit.setStyleSheet("font-weight: bold;")
        self.chk_limit.toggled.connect(self.apply_speed_limit)
        control_layout.addWidget(self.chk_limit)
        layout.addLayout(control_layout)
        
        input_layout = QHBoxLayout()
        input_layout.addWidget(QLabel("Max speed:"))
        
        self.spin_limit = QSpinBox()
        self.spin_limit.setRange(1, 100000)
        self.spin_limit.setValue(512)
        self.spin_limit.setEnabled(False) 
        self.spin_limit.valueChanged.connect(self.apply_speed_limit)
        input_layout.addWidget(self.spin_limit)
        input_layout.addWidget(QLabel("KB/sec"))
        input_layout.addStretch()
        layout.addLayout(input_layout)


    def setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 5, 10, 5)
        main_layout.setSpacing(0)
        main_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        
        self.tabs = QTabWidget()
        self.tabs.setFixedHeight(170)
        main_layout.addWidget(self.tabs)
        
        self.status_tab = QWidget()
        self.setup_status_tab()
        self.tabs.addTab(self.status_tab, "Download status")
        
        self.limiter_tab = QWidget()
        self.setup_limiter_tab()
        self.tabs.addTab(self.limiter_tab, "Speed Limiter")

        # Add padding above the progress bar
        main_layout.addSpacing(5)

        self.pbar = QProgressBar()
        self.pbar.setFixedHeight(16)
        self.pbar.setTextVisible(False)
        self.pbar.setToolTip("Overall download progress")
        self.pbar.setStyleSheet("""
            QProgressBar {
                border: 1px solid palette(mid);
                border-radius: 0px;
                background-color: palette(base);
            }
            QProgressBar::chunk {
                background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, 
                                                  stop:0 #90EE90, stop:0.5 #32CD32, stop:1 #228B22);
            }
        """)
        main_layout.addWidget(self.pbar)

        # Space between progress bar and buttons
        main_layout.addSpacing(5)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(6)
        self.btn_details = QPushButton("Details >>")
        self.btn_details.setCheckable(True)
        self.btn_details.setFixedWidth(100)
        self.btn_details.setFixedHeight(30)
        self.btn_details.setToolTip("Show or hide multi-connection segment metrics panel")
        self.btn_details.clicked.connect(self.toggle_details)
        btn_layout.addWidget(self.btn_details)

        self.btn_hide = QPushButton("Hide")
        self.btn_hide.setFixedWidth(80)
        self.btn_hide.setFixedHeight(30)
        self.btn_hide.setToolTip("Hide progress window and continue downloading in the background")
        self.btn_hide.clicked.connect(self.hide)
        btn_layout.addWidget(self.btn_hide)
        
        btn_layout.addStretch()
        
        self.btn_pause = QPushButton("Pause")
        self.btn_pause.setFixedWidth(80)
        self.btn_pause.setFixedHeight(30)
        self.btn_pause.setToolTip("Pause or resume this download")
        self.btn_pause.clicked.connect(self.toggle_pause) 
        btn_layout.addWidget(self.btn_pause)

        self.btn_cancel = QPushButton("Cancel")
        self.btn_cancel.setFixedWidth(80)
        self.btn_cancel.setFixedHeight(30)
        self.btn_cancel.setToolTip("Cancel download and stop worker thread")
        self.btn_cancel.clicked.connect(self.cancel_download)
        btn_layout.addWidget(self.btn_cancel)
        
        main_layout.addLayout(btn_layout)


        # Details frame (placed at the bottom)
        self.details_frame = QFrame()
        details_layout = QVBoxLayout(self.details_frame)
        details_layout.setContentsMargins(0, 5, 0, 0)
        details_layout.setSpacing(2)
        
        lbl_conn = QLabel("Start positions and download progress by connections")
        lbl_conn.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_conn.setStyleSheet("font-weight: bold; font-size: 8pt; margin: 0px; padding: 0px;")
        details_layout.addWidget(lbl_conn)

        self.segments_container = QWidget()
        self.segments_container.setFixedHeight(18)
        self.segments_layout = QHBoxLayout(self.segments_container)
        self.segments_layout.setSpacing(1)
        self.segments_layout.setContentsMargins(0, 0, 0, 0)
        details_layout.addWidget(self.segments_container)
        
        self.seg_table = QTableWidget()
        tnum_tag = QFont.Tag.fromString('tnum')
        f_seg = QFont(self.seg_table.font())
        f_seg.setFeature(tnum_tag, 1)
        self.seg_table.setFont(f_seg)
        self.seg_table.setColumnCount(4)
        seg_headers = [("N.", "Connection thread index"), ("Downloaded", "Bytes downloaded by thread"), ("Rate", "Current speed of thread"), ("Status", "Thread state")]
        self.seg_table.setHorizontalHeaderLabels([h[0] for h in seg_headers])
        for col_idx, (_, tt) in enumerate(seg_headers):
            h_item = self.seg_table.horizontalHeaderItem(col_idx)
            if h_item: h_item.setToolTip(tt)
        self.seg_table.verticalHeader().setVisible(False)
        self.seg_table.setShowGrid(False)
        self.seg_table.setStyleSheet("QTableWidget { border: 1px solid #aaa; font-size: 8pt; font-weight: bold; }")

        header = self.seg_table.horizontalHeader()
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setHighlightSections(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.seg_table.setColumnWidth(0, 25)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.seg_table.setColumnWidth(1, 80) 
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.seg_table.setColumnWidth(2, 100)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch) 
        
        self.seg_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.seg_table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.seg_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        
        details_layout.addWidget(self.seg_table)
        self.details_frame.hide()
        main_layout.addWidget(self.details_frame)

    def apply_speed_limit(self):
        is_enabled = self.chk_limit.isChecked()
        self.spin_limit.setEnabled(is_enabled)
        
        if is_enabled:
            limit_kb = self.spin_limit.value()
            limit_bytes = limit_kb * 1024
            self.worker.set_global_speed_limit(limit_bytes)
        else:
            self.worker.set_global_speed_limit(0)

    def toggle_pause(self):
        if self.btn_pause.text() == "Pause":
            self.worker.pause()
            self.btn_pause.setText(self.tr("Resume"))
            self.lbl_main_status.setText(self.tr("Paused"))
            self.btn_cancel.setText(self.tr("Close")) 
            self.lbl_speed.setText("0.00 B/s")
            self.lbl_time.setText("-")
            if hasattr(self.worker, "main_progress_signal"):
                data = (self.worker.filename, self.worker.format_bytes(self.total_bytes, precision=2, pad=False) if self.total_bytes > 0 else "Unknown", "Paused", "", "0.00 B/s", self.current_bytes, self.total_bytes, 0)
                self.worker.main_progress_signal.emit(self.worker.row_index, data)
        elif self.btn_pause.text() == "Resume":
            self.worker.resume()
            self.btn_pause.setText(self.tr("Pause"))
            self.lbl_main_status.setText(self.tr("Resuming"))
            self.btn_cancel.setText(self.tr("Cancel")) 
            if hasattr(self.worker, "main_progress_signal"):
                data = (self.worker.filename, self.worker.format_bytes(self.total_bytes, precision=2, pad=False) if self.total_bytes > 0 else "Unknown", "Resuming", "", "0.00 B/s", self.current_bytes, self.total_bytes, 0)
                self.worker.main_progress_signal.emit(self.worker.row_index, data)
        elif self.btn_pause.text() == "Open Folder":
            import os
            show_in_folder(self.worker.target_path)

    def toggle_details(self, checked):
        self.is_expanded = bool(checked)
        if self.is_expanded:
            self.details_frame.show()
            self.btn_details.setText("Details <<")
            row_height = 20
            self.seg_table.verticalHeader().setDefaultSectionSize(row_height)
            header_height = 25
            visible_rows = min(8, self.seg_table.rowCount())
            table_height = header_height + (row_height * visible_rows) + 2
            self.seg_table.setFixedHeight(table_height)
            
            # Expand window vertically while keeping width 520
            self._details_height = table_height + 42
        else:
            self.details_frame.hide()
            self.btn_details.setText("Details >>")

        self.update_window_size()

    def init_segment_table(self, num_segments):
        # Aria2 backend (which has 'gid') or workers with supports_resume support resume
        if num_segments > 1 or hasattr(self.worker, 'gid') or getattr(self.worker, 'supports_resume', False):
            self.lbl_resume.setText("Yes")
        else:
            self.lbl_resume.setText("No/Unknown")

        for i in reversed(range(self.segments_layout.count())): 
            self.segments_layout.itemAt(i).widget().setParent(None)
        self.segment_bars = []

        total_display = max(8, num_segments)

        for i in range(total_display):
            bar = QProgressBar()
            bar.setTextVisible(False)
            bar.setStyleSheet("""
                QProgressBar { 
                    border: 1px solid palette(mid); 
                    background-color: palette(base); 
                    border-radius: 0px; 
                }
                QProgressBar::chunk { 
                    background-color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #4a90e2, stop:1 #0056b3); 
                }
            """)
            self.segments_layout.addWidget(bar)
            self.segment_bars.append(bar)

        self.seg_table.setRowCount(total_display)
        for i in range(total_display):
            self.seg_table.setItem(i, 0, QTableWidgetItem(str(i + 1)))
            if i < num_segments:
                self.seg_table.setItem(i, 1, QTableWidgetItem(self.worker.format_bytes(0, precision=2, pad=False))) 
                self.seg_table.setItem(i, 2, QTableWidgetItem(f"{self.worker.format_bytes(0, precision=2, pad=False)}/s"))
                self.seg_table.setItem(i, 3, QTableWidgetItem("Pending..."))
            else:
                self.seg_table.setItem(i, 1, QTableWidgetItem("-")) 
                self.seg_table.setItem(i, 2, QTableWidgetItem("-"))
                self.seg_table.setItem(i, 3, QTableWidgetItem("Unused"))

        if self.is_expanded:
            row_height = 20
            header_height = 25
            visible_rows = min(8, self.seg_table.rowCount())
            table_height = header_height + (row_height * visible_rows) + 2
            self.seg_table.setFixedHeight(table_height)
            self._details_height = table_height + 42
            self.update_window_size()

    def update_segment_row(self, index, dl, total, speed, status):
        if index < len(self.segment_bars):
            if total > 0:
                self.segment_bars[index].setMaximum(10000)
                self.segment_bars[index].setValue(int((dl / total) * 10000))
            else:
                self.segment_bars[index].setMaximum(0)
                self.segment_bars[index].setValue(0)
            
            dl_str = self.worker.format_bytes(dl, precision=2, pad=False)
            self.seg_table.setItem(index, 1, QTableWidgetItem(dl_str))
            
            speed_str = f"{self.worker.format_bytes(speed, precision=2, pad=False)}/s"
            self.seg_table.setItem(index, 2, QTableWidgetItem(speed_str))
            
            if status == "Receiving data...":
                 display_status = "Downloading"
            elif status == "Complete":
                 display_status = "Complete"
            else:
                 display_status = status
            self.seg_table.setItem(index, 3, QTableWidgetItem(display_status))

    def append_log(self, text):
        if not text:
            return
        clean_text = text.strip()
        LOG_TO_STATUS = {
            "Resuming download...": "Resuming",
            "Resuming...": "Resuming",
            "Resume GET...": "Resuming",
            "Pausing download...": "Paused",
            "Paused": "Paused",
            "Download paused.": "Paused",
            "Connecting to server...": "Starting",
            "Connecting to Aria2 engine...": "Starting",
            "Connecting...": "Starting",
            "Download completed.": "Complete",
            "Aria2 download completed successfully.": "Complete",
        }
        TERMINAL_STATUSES = {"Complete", "Error", "Cancelled"}
        IMMEDIATE_STATUSES = TERMINAL_STATUSES | {"Merging", "Processing", "Finalizing"}

        raw_display = None
        if clean_text in LOG_TO_STATUS:
            raw_display = LOG_TO_STATUS[clean_text]
        elif clean_text.startswith("Critical Error:") or clean_text.startswith("Error"):
            raw_display = "Error"
            self.lbl_main_status.setStyleSheet("font-weight: bold; color: red;")
        else:
            return

        display_status = self.tr(raw_display)

        # Dwell-time guard: non-terminal status changes require minimum dwell
        now_mono = time.monotonic()
        if raw_display not in IMMEDIATE_STATUSES:
            if now_mono - self._status_dwell_time < (STATUS_DWELL_MS / 1000.0):
                return
            self._status_dwell_time = now_mono
        else:
            self._status_dwell_time = now_mono

        self.lbl_main_status.setText(display_status)

    def update_progress(self, current, total):
        self.current_bytes = current
        self.total_bytes = total
        
        # Scale for QProgressBar since it takes 32-bit int
        if total > 0:
            self.pbar.setMaximum(10000)
            self.pbar.setValue(int((current / total) * 10000))
        else:
            self.pbar.setMaximum(0)
            self.pbar.setValue(0)

    def update_stats(self, row, data):
        # Only update size if it's not "Unknown" or if current is "Calculating..."
        new_size_text = data[1]
        if new_size_text != "Unknown" or self.lbl_size.text() == "Calculating...":
            self.lbl_size.setText(new_size_text)
            
        self.lbl_speed.setText(data[4])
        self.lbl_time.setText(data[3])
        
        # Canonical one-word worker status -> display status mapping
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
            "Preparing": "Preparing",
            "Analyzing": "Analyzing",
            "Starting": "Starting",
            "Downloading": "Downloading",
            "Merging": "Merging",
            "Processing": "Processing",
            "Finalizing": "Finalizing",
            "Queued": "Queued",
        }
        TERMINAL_STATUSES = {"Complete", "Error", "Cancelled"}
        IMMEDIATE_STATUSES = TERMINAL_STATUSES | {"Merging", "Processing", "Finalizing"}
        ACTIVE_STATUSES = {"Downloading", "Preparing", "Analyzing", "Starting", "Merging", "Processing", "Finalizing", "Resuming"}

        # Map worker status to canonical display status
        worker_status = data[2] if len(data) > 2 else ""
        raw_display = CANONICAL_STATUS.get(worker_status, worker_status if worker_status else "Downloading")
        display_status = self.tr(raw_display)

        # Dwell-time guard: non-terminal status changes require minimum dwell
        now_mono = time.monotonic()
        if raw_display not in IMMEDIATE_STATUSES:
            if now_mono - self._status_dwell_time < (STATUS_DWELL_MS / 1000.0):
                # Skip status text update; still update progress/speed/time below.
                pass
            else:
                self._status_dwell_time = now_mono
                self.lbl_main_status.setText(display_status)
        else:
            self._status_dwell_time = now_mono
            self.lbl_main_status.setText(display_status)

        # Update internal byte counts if high-precision data is available (indices 5 and 6)
        if len(data) > 6:
            new_current = int(data[5]) if isinstance(data[5], (int, float)) else 0
            new_total = int(data[6]) if isinstance(data[6], (int, float)) else 0
            self.current_bytes = new_current
            if new_total > 0:
                self.total_bytes = new_total

        current_bytes = self.current_bytes
        total_bytes = self.total_bytes

        # Calculate percentage properly based on progress bar values
        if total_bytes > 0 and current_bytes > 0:
            pct_val = min(100.0, max(0.0, (current_bytes / total_bytes) * 100))
            percent = f"{pct_val:.2f}%"
        elif total_bytes > 0:
            percent = "0.00%"
        else:
            percent = "Unknown %" if current_bytes > 0 else "0.00%"

        self.lbl_downloaded.setText(f"{self.worker.format_bytes(current_bytes, precision=2, pad=False)} ({percent})")

        # Button state based on canonical display status (untranslated for comparison)
        cmp_status = raw_display
        if cmp_status in ACTIVE_STATUSES:
            self.btn_pause.setText(self.tr("Pause"))
            self.btn_cancel.setText(self.tr("Cancel"))
            self.btn_pause.setEnabled(True)
            self.btn_cancel.setEnabled(True)
        elif cmp_status == "Paused":
            self.btn_pause.setText(self.tr("Resume"))
            self.btn_cancel.setText(self.tr("Close"))
            self.btn_pause.setEnabled(True)
            self.btn_cancel.setEnabled(True)
        elif cmp_status in ["Cancelled", "Error"]:
            self.btn_pause.setText(self.tr("Resume"))
            self.btn_cancel.setText(self.tr("Close"))
            self.btn_pause.setEnabled(True)
            self.btn_cancel.setEnabled(True)


    def cancel_download(self):
        if self.btn_cancel.text() == "Cancel":
            self.worker.stop()
            self.worker.finished_signal.emit(self.worker.row_index, "Cancelled")
            self.btn_cancel.setText("Close")
        
        self.reject() 

    def on_finished(self, row, status):
        import os
        is_path_complete = isinstance(status, str) and bool(status) and (os.path.isabs(status) and os.path.exists(status))
        TERMINAL_STATUSES = {"Complete", "Error", "Cancelled"}
        IMMEDIATE_STATUSES = TERMINAL_STATUSES | {"Merging", "Processing", "Finalizing"}

        if status == "Complete" or is_path_complete:
            self.is_completed = True
            raw_display = "Complete"
            if is_path_complete and hasattr(self, "worker") and self.worker:
                self.worker.target_path = status
        elif status == "Cancelled":
            raw_display = "Cancelled"
        elif status == "Error":
            raw_display = "Error"
            self.lbl_main_status.setStyleSheet("font-weight: bold; color: red;")
        elif status == "Paused":
            raw_display = "Paused"
        else:
            raw_display = status

        display_status = self.tr(raw_display)

        # Terminal states always apply immediately
        now_mono = time.monotonic()
        if raw_display not in IMMEDIATE_STATUSES:
            if now_mono - self._status_dwell_time < (STATUS_DWELL_MS / 1000.0):
                return
        self._status_dwell_time = now_mono

        self.lbl_main_status.setText(display_status)
        
        if display_status == "Complete":
            if self.total_bytes > 0:
                self.current_bytes = self.total_bytes
                self.pbar.setMaximum(10000)
                self.pbar.setValue(10000)
                self.lbl_downloaded.setText(f"{self.worker.format_bytes(self.total_bytes, precision=2, pad=False)} (100.00%)")
            else:
                self.pbar.setMaximum(10000)
                self.pbar.setValue(10000)
                self.lbl_downloaded.setText(f"{self.worker.format_bytes(self.current_bytes, precision=2, pad=False)} (100.00%)")
                
            self.lbl_time.setText("0 sec")
            self.lbl_speed.setText("0.00 B/s")

            for i in range(len(self.segment_bars)):
                self.segment_bars[i].setMaximum(10000)
                self.segment_bars[i].setValue(10000)
                status_item = self.seg_table.item(i, 3)
                if status_item and status_item.text() not in ("Unused", "-"):
                    status_item.setText("Complete")
                    rate_item = self.seg_table.item(i, 2)
                    if rate_item and rate_item.text() != "-":
                        rate_item.setText("0.00 B/s")
            
            self.btn_cancel.setText("Close")
            self.btn_pause.setText("Open Folder")
            self.btn_pause.setEnabled(True)
            try: self.btn_pause.clicked.disconnect() 
            except: pass
            
            def open_target_folder():
                show_in_folder(self.worker.target_path)
            
            self.btn_pause.clicked.connect(open_target_folder)
        elif display_status in ["Cancelled", "Paused", "Error"]:
            self.btn_cancel.setText("Close")
            self.btn_pause.setText("Resume")
            self.btn_pause.setEnabled(True)
            
            
    def closeEvent(self, event):
        if not getattr(self, "is_completed", False):
            if hasattr(self, "worker") and self.worker:
                # If cancel was already clicked, worker.stop() was already called
                # and finished_signal already emitted with "Cancelled".
                # Don't override with "Paused".
                if getattr(self, "btn_cancel", None) and self.btn_cancel.text() == "Close":
                    event.accept()
                    return
                # Closing the dialog pauses (not cancels) so the row stays
                # "Paused" and the user can resume from the main window later.
                if hasattr(self.worker, "pause") and callable(self.worker.pause):
                    self.worker.pause()
                elif hasattr(self.worker, "stop") and callable(self.worker.stop):
                    self.worker.stop()
                if hasattr(self.worker, "finished_signal"):
                    self.worker.finished_signal.emit(getattr(self.worker, "row_index", 0), "Paused")
        self.reject()
