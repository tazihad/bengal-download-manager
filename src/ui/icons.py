"""
Monochromatic Minimalist Vector Stroke Icons for Bengal Download Manager.
Provides high-DPI resolution-independent vector icons that automatically adapt to light/dark themes.
"""

import math
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QIcon, QPixmap, QPainter, QColor, QPen, QPainterPath, QPalette, QLinearGradient
from PyQt6.QtCore import Qt, QSize, QPointF, QRectF


def draw_icon_path(painter: QPainter, name: str, size: int):
    s = float(size)
    
    if name in ("add_url", "add"):
        # Hexagon + Plus
        cx, cy, r = s / 2.0, s / 2.0, s * 0.38
        poly = QPainterPath()
        for i in range(6):
            angle = math.radians(60 * i - 30)
            x = cx + r * math.cos(angle)
            y = cy + r * math.sin(angle)
            if i == 0: poly.moveTo(x, y)
            else: poly.lineTo(x, y)
        poly.closeSubpath()
        painter.drawPath(poly)
        # Plus inside
        arm = s * 0.14
        painter.drawLine(QPointF(cx - arm, cy), QPointF(cx + arm, cy))
        painter.drawLine(QPointF(cx, cy - arm), QPointF(cx, cy + arm))

    elif name == "resume":
        # Play Triangle
        path = QPainterPath()
        path.moveTo(s * 0.32, s * 0.22)
        path.lineTo(s * 0.76, s * 0.50)
        path.lineTo(s * 0.32, s * 0.78)
        path.closeSubpath()
        painter.drawPath(path)

    elif name in ("stop", "pause"):
        # Rounded Square Stop
        rect = QRectF(s * 0.26, s * 0.26, s * 0.48, s * 0.48)
        painter.drawRoundedRect(rect, 3, 3)

    elif name in ("stop_all", "stop_all_queues"):
        # Double Square Stop
        r1 = QRectF(s * 0.20, s * 0.20, s * 0.38, s * 0.38)
        r2 = QRectF(s * 0.42, s * 0.42, s * 0.38, s * 0.38)
        painter.drawRoundedRect(r1, 2, 2)
        painter.drawRoundedRect(r2, 2, 2)

    elif name in ("delete", "trash"):
        # Trash Can
        # Lid
        painter.drawLine(QPointF(s * 0.20, s * 0.30), QPointF(s * 0.80, s * 0.30))
        painter.drawLine(QPointF(s * 0.40, s * 0.30), QPointF(s * 0.40, s * 0.22))
        painter.drawLine(QPointF(s * 0.40, s * 0.22), QPointF(s * 0.60, s * 0.22))
        painter.drawLine(QPointF(s * 0.60, s * 0.22), QPointF(s * 0.60, s * 0.30))
        # Body
        body = QPainterPath()
        body.moveTo(s * 0.26, s * 0.30)
        body.lineTo(s * 0.30, s * 0.78)
        body.lineTo(s * 0.70, s * 0.78)
        body.lineTo(s * 0.74, s * 0.30)
        painter.drawPath(body)
        # Inner vertical lines
        painter.drawLine(QPointF(s * 0.42, s * 0.40), QPointF(s * 0.42, s * 0.68))
        painter.drawLine(QPointF(s * 0.58, s * 0.40), QPointF(s * 0.58, s * 0.68))

    elif name in ("clear", "clear_completed"):
        # Circle + Checkmark
        painter.drawEllipse(QRectF(s * 0.16, s * 0.16, s * 0.68, s * 0.68))
        chk = QPainterPath()
        chk.moveTo(s * 0.32, s * 0.50)
        chk.lineTo(s * 0.44, s * 0.62)
        chk.lineTo(s * 0.68, s * 0.38)
        painter.drawPath(chk)

    elif name in ("options", "settings", "configure"):
        # Gear Cog
        cx, cy, r_out, r_in = s / 2.0, s / 2.0, s * 0.36, s * 0.24
        gear = QPainterPath()
        teeth = 8
        for i in range(teeth * 2):
            angle = math.radians(i * (360 / (teeth * 2)))
            r = r_out if i % 2 == 0 else r_in
            x = cx + r * math.cos(angle)
            y = cy + r * math.sin(angle)
            if i == 0: gear.moveTo(x, y)
            else: gear.lineTo(x, y)
        gear.closeSubpath()
        painter.drawPath(gear)
        painter.drawEllipse(QRectF(cx - s * 0.12, cy - s * 0.12, s * 0.24, s * 0.24))

    elif name in ("media_downloader", "media", "video"):
        # Display Screen + Play Triangle
        rect = QRectF(s * 0.18, s * 0.22, s * 0.64, s * 0.44)
        painter.drawRoundedRect(rect, 3, 3)
        # Stand
        painter.drawLine(QPointF(s * 0.40, s * 0.76), QPointF(s * 0.60, s * 0.76))
        painter.drawLine(QPointF(s * 0.50, s * 0.66), QPointF(s * 0.50, s * 0.76))
        # Play Triangle inside screen
        play = QPainterPath()
        play.moveTo(s * 0.42, s * 0.34)
        play.lineTo(s * 0.62, s * 0.44)
        play.lineTo(s * 0.42, s * 0.54)
        play.closeSubpath()
        painter.drawPath(play)

    elif name in ("open_folder", "folder", "folder_download"):
        # Folder Outline
        f = QPainterPath()
        f.moveTo(s * 0.18, s * 0.30)
        f.lineTo(s * 0.40, s * 0.30)
        f.lineTo(s * 0.48, s * 0.38)
        f.lineTo(s * 0.82, s * 0.38)
        f.lineTo(s * 0.82, s * 0.74)
        f.lineTo(s * 0.18, s * 0.74)
        f.closeSubpath()
        painter.drawPath(f)

    elif name == "all_downloads":
        # Inbox Tray + Arrow
        t = QPainterPath()
        t.moveTo(s * 0.18, s * 0.40)
        t.lineTo(s * 0.18, s * 0.74)
        t.lineTo(s * 0.82, s * 0.74)
        t.lineTo(s * 0.82, s * 0.40)
        painter.drawPath(t)
        painter.drawLine(QPointF(s * 0.50, s * 0.20), QPointF(s * 0.50, s * 0.54))
        arr = QPainterPath()
        arr.moveTo(s * 0.38, s * 0.44)
        arr.lineTo(s * 0.50, s * 0.56)
        arr.lineTo(s * 0.62, s * 0.44)
        painter.drawPath(arr)

    elif name == "compressed":
        # Zip Box
        r = QRectF(s * 0.22, s * 0.22, s * 0.56, s * 0.56)
        painter.drawRoundedRect(r, 4, 4)
        painter.drawLine(QPointF(s * 0.36, s * 0.36), QPointF(s * 0.64, s * 0.36))
        painter.drawLine(QPointF(s * 0.36, s * 0.50), QPointF(s * 0.64, s * 0.50))
        painter.drawLine(QPointF(s * 0.36, s * 0.64), QPointF(s * 0.64, s * 0.64))

    elif name == "documents":
        # Document Page
        doc = QPainterPath()
        doc.moveTo(s * 0.24, s * 0.20)
        doc.lineTo(s * 0.58, s * 0.20)
        doc.lineTo(s * 0.76, s * 0.38)
        doc.lineTo(s * 0.76, s * 0.80)
        doc.lineTo(s * 0.24, s * 0.80)
        doc.closeSubpath()
        painter.drawPath(doc)
        # Folded corner
        fold = QPainterPath()
        fold.moveTo(s * 0.58, s * 0.20)
        fold.lineTo(s * 0.58, s * 0.38)
        fold.lineTo(s * 0.76, s * 0.38)
        painter.drawPath(fold)

    elif name == "music":
        # Musical Note
        painter.drawEllipse(QRectF(s * 0.24, s * 0.58, s * 0.24, s * 0.20))
        painter.drawLine(QPointF(s * 0.48, s * 0.68), QPointF(s * 0.48, s * 0.24))
        painter.drawLine(QPointF(s * 0.48, s * 0.24), QPointF(s * 0.72, s * 0.32))
        painter.drawLine(QPointF(s * 0.72, s * 0.32), QPointF(s * 0.72, s * 0.50))

    elif name == "programs":
        # App Window
        w = QRectF(s * 0.20, s * 0.24, s * 0.60, s * 0.52)
        painter.drawRoundedRect(w, 3, 3)
        painter.drawLine(QPointF(s * 0.20, s * 0.40), QPointF(s * 0.80, s * 0.40))
        painter.drawEllipse(QRectF(s * 0.28, s * 0.30, s * 0.04, s * 0.04))
        painter.drawEllipse(QRectF(s * 0.36, s * 0.30, s * 0.04, s * 0.04))

    elif name in ("exe", "msi"):
        # Windows Executable / MSI Installer Icon
        w = QRectF(s * 0.20, s * 0.22, s * 0.60, s * 0.56)
        painter.drawRoundedRect(w, 3, 3)
        painter.drawLine(QPointF(s * 0.20, s * 0.38), QPointF(s * 0.80, s * 0.38))
        # Gear / Run emblem inside
        cx, cy = s * 0.50, s * 0.56
        painter.drawEllipse(QRectF(cx - s * 0.10, cy - s * 0.10, s * 0.20, s * 0.20))
        painter.drawLine(QPointF(cx, cy - s * 0.14), QPointF(cx, cy + s * 0.14))
        painter.drawLine(QPointF(cx - s * 0.14, cy), QPointF(cx + s * 0.14, cy))

    elif name == "appimage":
        # Linux AppImage Package Icon
        b = QRectF(s * 0.20, s * 0.22, s * 0.60, s * 0.56)
        painter.drawRoundedRect(b, 4, 4)
        # Upward diagonal launcher arrow
        arr = QPainterPath()
        arr.moveTo(s * 0.36, s * 0.62)
        arr.lineTo(s * 0.64, s * 0.34)
        arr.moveTo(s * 0.44, s * 0.34)
        arr.lineTo(s * 0.64, s * 0.34)
        arr.lineTo(s * 0.64, s * 0.54)
        painter.drawPath(arr)

    elif name == "flatpak":
        # Flatpak Cube / Box Container Icon
        cube = QPainterPath()
        # Top diamond
        cube.moveTo(s * 0.50, s * 0.20)
        cube.lineTo(s * 0.80, s * 0.35)
        cube.lineTo(s * 0.50, s * 0.50)
        cube.lineTo(s * 0.20, s * 0.35)
        cube.closeSubpath()
        # Vertical sides down
        cube.moveTo(s * 0.20, s * 0.35)
        cube.lineTo(s * 0.20, s * 0.68)
        cube.lineTo(s * 0.50, s * 0.82)
        cube.lineTo(s * 0.80, s * 0.68)
        cube.lineTo(s * 0.80, s * 0.35)
        # Center vertical line
        cube.moveTo(s * 0.50, s * 0.50)
        cube.lineTo(s * 0.50, s * 0.82)
        painter.drawPath(cube)

    elif name == "video":
        # Video Play Box
        v = QRectF(s * 0.18, s * 0.26, s * 0.64, s * 0.48)
        painter.drawRoundedRect(v, 4, 4)
        vp = QPainterPath()
        vp.moveTo(s * 0.42, s * 0.38)
        vp.lineTo(s * 0.60, s * 0.50)
        vp.lineTo(s * 0.42, s * 0.62)
        vp.closeSubpath()
        painter.drawPath(vp)

    elif name == "unfinished":
        # Clock Circle + Hands
        painter.drawEllipse(QRectF(s * 0.18, s * 0.18, s * 0.64, s * 0.64))
        painter.drawLine(QPointF(s * 0.50, s * 0.50), QPointF(s * 0.50, s * 0.32))
        painter.drawLine(QPointF(s * 0.50, s * 0.50), QPointF(s * 0.64, s * 0.50))

    elif name == "finished":
        # Checkmark Badge
        painter.drawEllipse(QRectF(s * 0.18, s * 0.18, s * 0.64, s * 0.64))
        chk = QPainterPath()
        chk.moveTo(s * 0.34, s * 0.50)
        chk.lineTo(s * 0.46, s * 0.62)
        chk.lineTo(s * 0.66, s * 0.38)
        painter.drawPath(chk)

    elif name in ("exit", "quit"):
        # Power Button
        painter.drawArc(QRectF(s * 0.20, s * 0.20, s * 0.60, s * 0.60), 45 * 16, 270 * 16)
        painter.drawLine(QPointF(s * 0.50, s * 0.18), QPointF(s * 0.50, s * 0.48))

    elif name in ("show_hide", "window_toggle"):
        # Window Layout Toggle
        r = QRectF(s * 0.20, s * 0.20, s * 0.60, s * 0.60)
        painter.drawRoundedRect(r, 3, 3)
        painter.drawLine(QPointF(s * 0.20, s * 0.38), QPointF(s * 0.80, s * 0.38))

    elif name == "github":
        # GitHub icon
        painter.drawEllipse(QRectF(s * 0.20, s * 0.20, s * 0.60, s * 0.60))
        cat = QPainterPath()
        cat.moveTo(s * 0.35, s * 0.45)
        cat.lineTo(s * 0.42, s * 0.68)
        cat.lineTo(s * 0.58, s * 0.68)
        cat.lineTo(s * 0.65, s * 0.45)
        painter.drawPath(cat)

    elif name == "firefox":
        # Firefox icon
        painter.drawEllipse(QRectF(s * 0.20, s * 0.20, s * 0.60, s * 0.60))
        painter.drawArc(QRectF(s * 0.15, s * 0.35, s * 0.70, s * 0.30), 0, 360 * 16)
        painter.drawLine(QPointF(s * 0.50, s * 0.20), QPointF(s * 0.50, s * 0.80))

    elif name == "chrome":
        # Chrome icon
        painter.drawEllipse(QRectF(s * 0.20, s * 0.20, s * 0.60, s * 0.60))
        painter.drawEllipse(QRectF(s * 0.36, s * 0.36, s * 0.28, s * 0.28))
        painter.drawLine(QPointF(s * 0.50, s * 0.20), QPointF(s * 0.65, s * 0.40))
        painter.drawLine(QPointF(s * 0.65, s * 0.58), QPointF(s * 0.38, s * 0.72))
        painter.drawLine(QPointF(s * 0.35, s * 0.40), QPointF(s * 0.20, s * 0.58))

    elif name == "edge":
        # Microsoft Edge icon (circle + swirl)
        painter.drawEllipse(QRectF(s * 0.20, s * 0.20, s * 0.60, s * 0.60))
        swirl = QPainterPath()
        swirl.moveTo(s * 0.26, s * 0.56)
        swirl.cubicTo(s * 0.34, s * 0.34, s * 0.72, s * 0.30, s * 0.74, s * 0.52)
        swirl.cubicTo(s * 0.76, s * 0.70, s * 0.56, s * 0.76, s * 0.42, s * 0.68)
        painter.drawPath(swirl)

    elif name in ("scheduler", "queues", "alarm"):
        # Alarm Clock / Scheduler
        cx, cy = s * 0.50, s * 0.52
        r = s * 0.28
        # Clock face
        painter.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))
        # Bell ears (two small arcs on top)
        painter.drawLine(QPointF(cx - r * 0.70, cy - r * 0.90), QPointF(cx - r * 0.30, cy - r * 1.10))
        painter.drawLine(QPointF(cx + r * 0.70, cy - r * 0.90), QPointF(cx + r * 0.30, cy - r * 1.10))
        # Small knob on top
        painter.drawLine(QPointF(cx - s * 0.03, cy - r - s * 0.04), QPointF(cx + s * 0.03, cy - r - s * 0.04))
        # Hour hand (~10 o'clock position)
        painter.drawLine(QPointF(cx, cy), QPointF(cx - r * 0.40, cy - r * 0.50))
        # Minute hand (~12 o'clock position)
        painter.drawLine(QPointF(cx, cy), QPointF(cx, cy - r * 0.65))
        # Stand legs at bottom
        painter.drawLine(QPointF(cx - r * 0.55, cy + r + s * 0.02), QPointF(cx - r * 0.80, cy + r + s * 0.10))
        painter.drawLine(QPointF(cx + r * 0.55, cy + r + s * 0.02), QPointF(cx + r * 0.80, cy + r + s * 0.10))

    elif name in ("grabber", "site_grabber"):
        # Globe with crawl / download arrow
        cx, cy, r = s * 0.42, s * 0.46, s * 0.30
        painter.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))
        painter.drawEllipse(QRectF(cx - r * 0.48, cy - r, r * 0.96, r * 2))
        painter.drawLine(QPointF(cx - r, cy), QPointF(cx + r, cy))
        arr_x, arr_y = s * 0.76, s * 0.68
        painter.drawLine(QPointF(arr_x, arr_y - s * 0.22), QPointF(arr_x, arr_y + s * 0.10))
        painter.drawLine(QPointF(arr_x - s * 0.10, arr_y + s * 0.00), QPointF(arr_x, arr_y + s * 0.10))
        painter.drawLine(QPointF(arr_x + s * 0.10, arr_y + s * 0.00), QPointF(arr_x, arr_y + s * 0.10))

    else:
        # Generic stroke circle dot fallback
        painter.drawEllipse(QRectF(s * 0.25, s * 0.25, s * 0.50, s * 0.50))



def get_monochrome_icon(name: str, color: QColor = None, selected_color: QColor = None, size: int = 24, disabled_color: QColor = None, glow: bool = False, glow_color: QColor = None, active_color: QColor = None) -> QIcon:
    """
    Renders a clean, high-DPI vector stroke icon for the given symbol name.
    Dynamically renders Normal state using WindowText color, Active state (used for menu item hover)
    using pure black (#000000), Selected state using theme color, and Disabled state using a low-opacity faded pixmap.
    If glow=True, renders a luminous bold glow halo around the vector icon for toolbar hover.
    """
    app = QApplication.instance()
    if color is None:
        color = app.palette().color(QPalette.ColorRole.WindowText) if app else QColor("#333333")

    if selected_color is None:
        selected_color = QColor("#000000")

    if active_color is None:
        active_color = QColor("#000000")

    if glow_color is None:
        if app:
            # Link carries the raw accent; Highlight is the *selection*
            # background and is darkened for selected-text readability, which
            # makes it a poor (low-contrast) glow colour on dark surfaces.
            glow_color = app.palette().color(QPalette.ColorRole.Link)
            try:
                from core.services.theme_service import (
                    ensure_control_contrast,
                    ensure_hover_surface,
                )

                hover_bg = ensure_hover_surface(
                    app.palette().color(QPalette.ColorRole.Window)
                )
                glow_color = ensure_control_contrast(glow_color, hover_bg)
            except Exception:
                pass
        else:
            glow_color = QColor("#3daee9")

    def _render_pixmap(c: QColor, is_glow: bool = False) -> QPixmap:
        pixmap = QPixmap(size * 2, size * 2)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        if is_glow:
            # 1. Subtle accent glow halo pass (thin enough to highlight the
            #    stroke instead of blurring it)
            gc = QColor(glow_color)
            gc.setAlpha(95)
            glow_pen = QPen(gc, 3.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            painter.setPen(glow_pen)
            draw_icon_path(painter, name, size * 2)
            # 2. Main bold stroke pass
            pen = QPen(c, 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            draw_icon_path(painter, name, size * 2)
        else:
            pen = QPen(c, 2.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            draw_icon_path(painter, name, size * 2)
        painter.end()
        return pixmap

    normal_pixmap = _render_pixmap(color, is_glow=glow)
    active_pixmap = _render_pixmap(active_color, is_glow=glow if active_color == color else False)
    selected_pixmap = _render_pixmap(selected_color, is_glow=glow if selected_color == color else False)

    if disabled_color is not None:
        disabled_pixmap = _render_pixmap(disabled_color, is_glow=False)
    else:
        disabled_pixmap = QPixmap(normal_pixmap.size())
        disabled_pixmap.fill(Qt.GlobalColor.transparent)
        p = QPainter(disabled_pixmap)
        p.setOpacity(0.35)
        p.drawPixmap(0, 0, normal_pixmap)
        p.end()

    icon = QIcon()
    icon.addPixmap(normal_pixmap, QIcon.Mode.Normal, QIcon.State.Off)
    icon.addPixmap(normal_pixmap, QIcon.Mode.Normal, QIcon.State.On)
    icon.addPixmap(active_pixmap, QIcon.Mode.Active, QIcon.State.Off)
    icon.addPixmap(active_pixmap, QIcon.Mode.Active, QIcon.State.On)
    icon.addPixmap(selected_pixmap, QIcon.Mode.Selected, QIcon.State.Off)
    icon.addPixmap(selected_pixmap, QIcon.Mode.Selected, QIcon.State.On)
    icon.addPixmap(disabled_pixmap, QIcon.Mode.Disabled, QIcon.State.Off)
    icon.addPixmap(disabled_pixmap, QIcon.Mode.Disabled, QIcon.State.On)
    return icon


def draw_colorful_icon_path(painter: QPainter, name: str, size: int):
    """
    Renders vibrant, modern color-filled vector icons with gradient depth and crisp outlines.
    """
    s = float(size)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    
    if name in ("add_url", "add"):
        # Vibrant Blue-Indigo gradient circle + white plus
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#6366f1"))
        grad.setColorAt(1.0, QColor("#8b5cf6"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(s * 0.12, s * 0.12, s * 0.76, s * 0.76), s * 0.22, s * 0.22)
        
        painter.setPen(QPen(QColor("#ffffff"), s * 0.08, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        cx, cy, arm = s * 0.50, s * 0.50, s * 0.18
        painter.drawLine(QPointF(cx - arm, cy), QPointF(cx + arm, cy))
        painter.drawLine(QPointF(cx, cy - arm), QPointF(cx, cy + arm))

    elif name == "resume":
        # Vibrant Emerald gradient circle + white play triangle
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#10b981"))
        grad.setColorAt(1.0, QColor("#059669"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(s * 0.12, s * 0.12, s * 0.76, s * 0.76), s * 0.22, s * 0.22)
        
        path = QPainterPath()
        path.moveTo(s * 0.40, s * 0.32)
        path.lineTo(s * 0.68, s * 0.50)
        path.lineTo(s * 0.40, s * 0.68)
        path.closeSubpath()
        painter.setBrush(QColor("#ffffff"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(path)

    elif name in ("stop", "pause"):
        # Vibrant Amber gradient circle + white pause bars
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#f59e0b"))
        grad.setColorAt(1.0, QColor("#d97706"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(s * 0.12, s * 0.12, s * 0.76, s * 0.76), s * 0.22, s * 0.22)
        
        painter.setPen(QPen(QColor("#ffffff"), s * 0.08, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.40, s * 0.34), QPointF(s * 0.40, s * 0.66))
        painter.drawLine(QPointF(s * 0.60, s * 0.34), QPointF(s * 0.60, s * 0.66))

    elif name in ("stop_all", "stop_all_queues"):
        # Vibrant Rose gradient circle + white stop square
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#f43f5e"))
        grad.setColorAt(1.0, QColor("#e11d48"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(s * 0.12, s * 0.12, s * 0.76, s * 0.76), s * 0.22, s * 0.22)
        
        painter.setBrush(QColor("#ffffff"))
        painter.drawRoundedRect(QRectF(s * 0.35, s * 0.35, s * 0.30, s * 0.30), s * 0.06, s * 0.06)

    elif name in ("delete", "trash"):
        # Vibrant Crimson Red Trash Can
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#ef4444"))
        grad.setColorAt(1.0, QColor("#dc2626"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(s * 0.12, s * 0.12, s * 0.76, s * 0.76), s * 0.22, s * 0.22)

        painter.setPen(QPen(QColor("#ffffff"), s * 0.06, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawLine(QPointF(s * 0.30, s * 0.36), QPointF(s * 0.70, s * 0.36))
        painter.drawLine(QPointF(s * 0.44, s * 0.36), QPointF(s * 0.44, s * 0.28))
        painter.drawLine(QPointF(s * 0.44, s * 0.28), QPointF(s * 0.56, s * 0.28))
        painter.drawLine(QPointF(s * 0.56, s * 0.28), QPointF(s * 0.56, s * 0.36))
        
        body = QPainterPath()
        body.moveTo(s * 0.34, s * 0.36)
        body.lineTo(s * 0.38, s * 0.72)
        body.lineTo(s * 0.62, s * 0.72)
        body.lineTo(s * 0.66, s * 0.36)
        painter.drawPath(body)
        painter.drawLine(QPointF(s * 0.46, s * 0.44), QPointF(s * 0.46, s * 0.64))
        painter.drawLine(QPointF(s * 0.54, s * 0.44), QPointF(s * 0.54, s * 0.64))

    elif name in ("clear", "clear_completed"):
        # Vibrant Teal-Cyan Circle + Checkmark
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#14b8a6"))
        grad.setColorAt(1.0, QColor("#0d9488"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(s * 0.12, s * 0.12, s * 0.76, s * 0.76), s * 0.22, s * 0.22)
        
        painter.setPen(QPen(QColor("#ffffff"), s * 0.08, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        chk = QPainterPath()
        chk.moveTo(s * 0.32, s * 0.52)
        chk.lineTo(s * 0.46, s * 0.66)
        chk.lineTo(s * 0.70, s * 0.38)
        painter.drawPath(chk)

    elif name in ("options", "settings", "configure"):
        # Vibrant Purple Cog
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#8b5cf6"))
        grad.setColorAt(1.0, QColor("#6d28d9"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(s * 0.12, s * 0.12, s * 0.76, s * 0.76), s * 0.22, s * 0.22)
        
        painter.setPen(QPen(QColor("#ffffff"), s * 0.06, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        cx, cy, r_out, r_in = s * 0.50, s * 0.50, s * 0.22, s * 0.15
        gear = QPainterPath()
        teeth = 6
        for i in range(teeth * 2):
            angle = math.radians(i * (360 / (teeth * 2)))
            r = r_out if i % 2 == 0 else r_in
            x = cx + r * math.cos(angle)
            y = cy + r * math.sin(angle)
            if i == 0: gear.moveTo(x, y)
            else: gear.lineTo(x, y)
        gear.closeSubpath()
        painter.drawPath(gear)
        painter.drawEllipse(QRectF(cx - s * 0.07, cy - s * 0.07, s * 0.14, s * 0.14))

    elif name in ("media_downloader", "media", "video"):
        # Vibrant Magenta/Pink Screen + Play Button
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#ec4899"))
        grad.setColorAt(1.0, QColor("#be185d"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(s * 0.12, s * 0.12, s * 0.76, s * 0.76), s * 0.22, s * 0.22)
        
        painter.setPen(QPen(QColor("#ffffff"), s * 0.06, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        rect = QRectF(s * 0.26, s * 0.28, s * 0.48, s * 0.34)
        painter.drawRoundedRect(rect, 2, 2)
        painter.drawLine(QPointF(s * 0.40, s * 0.70), QPointF(s * 0.60, s * 0.70))
        painter.drawLine(QPointF(s * 0.50, s * 0.62), QPointF(s * 0.50, s * 0.70))
        
        play = QPainterPath()
        play.moveTo(s * 0.45, s * 0.38)
        play.lineTo(s * 0.57, s * 0.45)
        play.lineTo(s * 0.45, s * 0.52)
        play.closeSubpath()
        painter.setBrush(QColor("#ffffff"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(play)

    elif name in ("open_folder", "folder", "folder_download"):
        # Vibrant Amber Folder
        painter.setBrush(QColor("#f59e0b"))
        painter.setPen(Qt.PenStyle.NoPen)
        f_back = QPainterPath()
        f_back.moveTo(s * 0.18, s * 0.30)
        f_back.lineTo(s * 0.42, s * 0.30)
        f_back.lineTo(s * 0.50, s * 0.38)
        f_back.lineTo(s * 0.82, s * 0.38)
        f_back.lineTo(s * 0.82, s * 0.74)
        f_back.lineTo(s * 0.18, s * 0.74)
        f_back.closeSubpath()
        painter.drawPath(f_back)

        painter.setBrush(QColor("#fbbf24"))
        f_front = QPainterPath()
        f_front.moveTo(s * 0.18, s * 0.42)
        f_front.lineTo(s * 0.82, s * 0.42)
        f_front.lineTo(s * 0.78, s * 0.74)
        f_front.lineTo(s * 0.18, s * 0.74)
        f_front.closeSubpath()
        painter.drawPath(f_front)

    elif name == "all_downloads":
        # Vibrant Blue Tray + Arrow
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#3b82f6"))
        grad.setColorAt(1.0, QColor("#1d4ed8"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(s * 0.12, s * 0.12, s * 0.76, s * 0.76), s * 0.22, s * 0.22)
        
        painter.setPen(QPen(QColor("#ffffff"), s * 0.07, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        t = QPainterPath()
        t.moveTo(s * 0.28, s * 0.54)
        t.lineTo(s * 0.28, s * 0.70)
        t.lineTo(s * 0.72, s * 0.70)
        t.lineTo(s * 0.72, s * 0.54)
        painter.drawPath(t)
        
        painter.drawLine(QPointF(s * 0.50, s * 0.28), QPointF(s * 0.50, s * 0.54))
        arr = QPainterPath()
        arr.moveTo(s * 0.38, s * 0.46)
        arr.lineTo(s * 0.50, s * 0.56)
        arr.lineTo(s * 0.62, s * 0.46)
        painter.drawPath(arr)

    elif name == "compressed":
        # Vibrant Orange Archive Box
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#f97316"))
        grad.setColorAt(1.0, QColor("#c2410c"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(s * 0.18, s * 0.18, s * 0.64, s * 0.64), 5, 5)
        
        painter.setPen(QPen(QColor("#ffffff"), s * 0.05, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.32, s * 0.36), QPointF(s * 0.68, s * 0.36))
        painter.drawLine(QPointF(s * 0.32, s * 0.50), QPointF(s * 0.68, s * 0.50))
        painter.drawLine(QPointF(s * 0.32, s * 0.64), QPointF(s * 0.68, s * 0.64))

    elif name == "documents":
        # Vibrant Sky Blue Document
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#0ea5e9"))
        grad.setColorAt(1.0, QColor("#0284c7"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        
        doc = QPainterPath()
        doc.moveTo(s * 0.22, s * 0.16)
        doc.lineTo(s * 0.58, s * 0.16)
        doc.lineTo(s * 0.78, s * 0.36)
        doc.lineTo(s * 0.78, s * 0.84)
        doc.lineTo(s * 0.22, s * 0.84)
        doc.closeSubpath()
        painter.drawPath(doc)
        
        painter.setBrush(QColor("#e0f2fe"))
        fold = QPainterPath()
        fold.moveTo(s * 0.58, s * 0.16)
        fold.lineTo(s * 0.58, s * 0.36)
        fold.lineTo(s * 0.78, s * 0.36)
        fold.closeSubpath()
        painter.drawPath(fold)
        
        painter.setPen(QPen(QColor("#ffffff"), s * 0.05, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.34, s * 0.48), QPointF(s * 0.66, s * 0.48))
        painter.drawLine(QPointF(s * 0.34, s * 0.60), QPointF(s * 0.66, s * 0.60))
        painter.drawLine(QPointF(s * 0.34, s * 0.72), QPointF(s * 0.54, s * 0.72))

    elif name == "music":
        # Vibrant Pink Musical Note
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#ec4899"))
        grad.setColorAt(1.0, QColor("#db2777"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(s * 0.12, s * 0.12, s * 0.76, s * 0.76), s * 0.22, s * 0.22)
        
        painter.setBrush(QColor("#ffffff"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(s * 0.28, s * 0.58, s * 0.20, s * 0.16))
        
        painter.setPen(QPen(QColor("#ffffff"), s * 0.06, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.48, s * 0.66), QPointF(s * 0.48, s * 0.30))
        painter.drawLine(QPointF(s * 0.48, s * 0.30), QPointF(s * 0.72, s * 0.38))
        painter.drawLine(QPointF(s * 0.72, s * 0.38), QPointF(s * 0.72, s * 0.54))

    elif name == "programs":
        # Vibrant Purple Application Window
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#a855f7"))
        grad.setColorAt(1.0, QColor("#7e22ce"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(s * 0.18, s * 0.20, s * 0.64, s * 0.60), 4, 4)
        
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(QRectF(s * 0.26, s * 0.28, s * 0.06, s * 0.06))
        painter.drawEllipse(QRectF(s * 0.36, s * 0.28, s * 0.06, s * 0.06))
        painter.drawEllipse(QRectF(s * 0.46, s * 0.28, s * 0.06, s * 0.06))
        
        painter.setPen(QPen(QColor("#ffffff"), s * 0.05, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.18, s * 0.38), QPointF(s * 0.82, s * 0.38))

    elif name in ("exe", "msi"):
        # Vibrant Indigo Installer Icon
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#6366f1"))
        grad.setColorAt(1.0, QColor("#4338ca"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(s * 0.18, s * 0.20, s * 0.64, s * 0.60), 4, 4)
        
        painter.setPen(QPen(QColor("#ffffff"), s * 0.05, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.18, s * 0.38), QPointF(s * 0.82, s * 0.38))
        cx, cy = s * 0.50, s * 0.58
        painter.drawEllipse(QRectF(cx - s * 0.10, cy - s * 0.10, s * 0.20, s * 0.20))
        painter.drawLine(QPointF(cx, cy - s * 0.14), QPointF(cx, cy + s * 0.14))
        painter.drawLine(QPointF(cx - s * 0.14, cy), QPointF(cx + s * 0.14, cy))

    elif name == "appimage":
        # Vibrant Cyan-Blue Container
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#0284c7"))
        grad.setColorAt(1.0, QColor("#0369a1"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(s * 0.18, s * 0.20, s * 0.64, s * 0.60), 4, 4)
        
        painter.setPen(QPen(QColor("#ffffff"), s * 0.06, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        arr = QPainterPath()
        arr.moveTo(s * 0.34, s * 0.66)
        arr.lineTo(s * 0.66, s * 0.34)
        arr.moveTo(s * 0.44, s * 0.34)
        arr.lineTo(s * 0.66, s * 0.34)
        arr.lineTo(s * 0.66, s * 0.56)
        painter.drawPath(arr)

    elif name == "flatpak":
        # Vibrant Blue Isometric Cube
        painter.setBrush(QColor("#3b82f6"))
        painter.setPen(Qt.PenStyle.NoPen)
        top = QPainterPath()
        top.moveTo(s * 0.50, s * 0.20)
        top.lineTo(s * 0.80, s * 0.36)
        top.lineTo(s * 0.50, s * 0.52)
        top.lineTo(s * 0.20, s * 0.36)
        top.closeSubpath()
        painter.drawPath(top)
        
        painter.setBrush(QColor("#1d4ed8"))
        left = QPainterPath()
        left.moveTo(s * 0.20, s * 0.36)
        left.lineTo(s * 0.50, s * 0.52)
        left.lineTo(s * 0.50, s * 0.82)
        left.lineTo(s * 0.20, s * 0.66)
        left.closeSubpath()
        painter.drawPath(left)
        
        painter.setBrush(QColor("#2563eb"))
        right = QPainterPath()
        right.moveTo(s * 0.50, s * 0.52)
        right.lineTo(s * 0.80, s * 0.36)
        right.lineTo(s * 0.80, s * 0.66)
        right.lineTo(s * 0.50, s * 0.82)
        right.closeSubpath()
        painter.drawPath(right)

    elif name == "unfinished":
        # Vibrant Amber Clock
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#f59e0b"))
        grad.setColorAt(1.0, QColor("#d97706"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72))
        
        painter.setPen(QPen(QColor("#ffffff"), s * 0.07, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.50, s * 0.50), QPointF(s * 0.50, s * 0.30))
        painter.drawLine(QPointF(s * 0.50, s * 0.50), QPointF(s * 0.66, s * 0.50))

    elif name == "finished":
        # Vibrant Emerald Checkmark Badge
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#10b981"))
        grad.setColorAt(1.0, QColor("#047857"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72))
        
        painter.setPen(QPen(QColor("#ffffff"), s * 0.08, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        chk = QPainterPath()
        chk.moveTo(s * 0.32, s * 0.50)
        chk.lineTo(s * 0.46, s * 0.64)
        chk.lineTo(s * 0.68, s * 0.38)
        painter.drawPath(chk)

    elif name in ("scheduler", "queues", "alarm"):
        # Vibrant Violet Alarm Clock
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#8b5cf6"))
        grad.setColorAt(1.0, QColor("#6d28d9"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        cx, cy, r = s * 0.50, s * 0.54, s * 0.28
        painter.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))
        
        painter.setPen(QPen(QColor("#ffffff"), s * 0.06, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(cx - r * 0.70, cy - r * 0.90), QPointF(cx - r * 0.30, cy - r * 1.10))
        painter.drawLine(QPointF(cx + r * 0.70, cy - r * 0.90), QPointF(cx + r * 0.30, cy - r * 1.10))
        painter.drawLine(QPointF(cx, cy), QPointF(cx - r * 0.40, cy - r * 0.50))
        painter.drawLine(QPointF(cx, cy), QPointF(cx, cy - r * 0.65))

    elif name in ("grabber", "site_grabber"):
        # Vibrant Cyan/Blue Web Globe with download arrow
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#06b6d4"))
        grad.setColorAt(1.0, QColor("#0284c7"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        cx, cy, r = s * 0.42, s * 0.46, s * 0.30
        painter.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))

        painter.setPen(QPen(QColor("#ffffff"), s * 0.05, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QRectF(cx - r * 0.48, cy - r, r * 0.96, r * 2))
        painter.drawLine(QPointF(cx - r, cy), QPointF(cx + r, cy))

        # Down arrow badge
        arr_x, arr_y = s * 0.76, s * 0.68
        painter.setPen(QPen(QColor("#ffffff"), s * 0.07, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(arr_x, arr_y - s * 0.20), QPointF(arr_x, arr_y + s * 0.10))
        painter.drawLine(QPointF(arr_x - s * 0.10, arr_y + s * 0.00), QPointF(arr_x, arr_y + s * 0.10))
        painter.drawLine(QPointF(arr_x + s * 0.10, arr_y + s * 0.00), QPointF(arr_x, arr_y + s * 0.10))

    elif name in ("exit", "quit"):
        # Vibrant Ruby Red Power Button
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#ef4444"))
        grad.setColorAt(1.0, QColor("#b91c1c"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(s * 0.12, s * 0.12, s * 0.76, s * 0.76), s * 0.22, s * 0.22)
        
        painter.setPen(QPen(QColor("#ffffff"), s * 0.07, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(QRectF(s * 0.28, s * 0.28, s * 0.44, s * 0.44), 45 * 16, 270 * 16)
        painter.drawLine(QPointF(s * 0.50, s * 0.26), QPointF(s * 0.50, s * 0.48))

    elif name in ("show_hide", "window_toggle"):
        # Vibrant Slate Indigo Tile
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#64748b"))
        grad.setColorAt(1.0, QColor("#475569"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(s * 0.16, s * 0.16, s * 0.68, s * 0.68), 4, 4)
        
        painter.setPen(QPen(QColor("#ffffff"), s * 0.06, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.16, s * 0.36), QPointF(s * 0.84, s * 0.36))

    elif name == "github":
        painter.setBrush(QColor("#24292e"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72))
        painter.setPen(QPen(QColor("#ffffff"), s * 0.06, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        cat = QPainterPath()
        cat.moveTo(s * 0.35, s * 0.45)
        cat.lineTo(s * 0.42, s * 0.68)
        cat.lineTo(s * 0.58, s * 0.68)
        cat.lineTo(s * 0.65, s * 0.45)
        painter.drawPath(cat)

    elif name == "firefox":
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#ff7139"))
        grad.setColorAt(1.0, QColor("#e22d4c"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72))
        painter.setBrush(QColor("#0060df"))
        painter.drawEllipse(QRectF(s * 0.30, s * 0.30, s * 0.40, s * 0.40))

    elif name == "chrome":
        painter.setBrush(QColor("#ea4335"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72))
        painter.setBrush(QColor("#fbbc05"))
        painter.drawPie(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72), 0, 120 * 16)
        painter.setBrush(QColor("#34a853"))
        painter.drawPie(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72), 120 * 16, 120 * 16)
        painter.setBrush(QColor("#4285f4"))
        painter.drawEllipse(QRectF(s * 0.34, s * 0.34, s * 0.32, s * 0.32))

    elif name == "edge":
        grad = QLinearGradient(s * 0.14, s * 0.14, s * 0.86, s * 0.86)
        grad.setColorAt(0.0, QColor("#0f9d58"))
        grad.setColorAt(0.45, QColor("#0078d7"))
        grad.setColorAt(1.0, QColor("#005a9e"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72))
        painter.setPen(QPen(QColor("#ffffff"), s * 0.07, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        swirl = QPainterPath()
        swirl.moveTo(s * 0.24, s * 0.56)
        swirl.cubicTo(s * 0.32, s * 0.32, s * 0.72, s * 0.28, s * 0.76, s * 0.52)
        swirl.cubicTo(s * 0.78, s * 0.72, s * 0.56, s * 0.80, s * 0.40, s * 0.70)
        painter.drawPath(swirl)

    else:
        # Generic vibrant fallback
        grad = QLinearGradient(0, 0, s, s)
        grad.setColorAt(0.0, QColor("#8b5cf6"))
        grad.setColorAt(1.0, QColor("#6366f1"))
        painter.setBrush(grad)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(s * 0.25, s * 0.25, s * 0.50, s * 0.50))


def get_colorful_icon(name: str, size: int = 24) -> QIcon:
    """
    Renders a vibrant, modern colorful vector icon for Bengal Download Manager.
    Includes high-DPI crisp antialiasing and automatic faded disabled states.
    """
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    draw_colorful_icon_path(painter, name, size * 2)
    painter.end()

    disabled_pixmap = QPixmap(pixmap.size())
    disabled_pixmap.fill(Qt.GlobalColor.transparent)
    p = QPainter(disabled_pixmap)
    p.setOpacity(0.35)
    p.drawPixmap(0, 0, pixmap)
    p.end()

    icon = QIcon()
    icon.addPixmap(pixmap, QIcon.Mode.Normal, QIcon.State.Off)
    icon.addPixmap(pixmap, QIcon.Mode.Normal, QIcon.State.On)
    icon.addPixmap(pixmap, QIcon.Mode.Active, QIcon.State.Off)
    icon.addPixmap(pixmap, QIcon.Mode.Active, QIcon.State.On)
    icon.addPixmap(pixmap, QIcon.Mode.Selected, QIcon.State.Off)
    icon.addPixmap(pixmap, QIcon.Mode.Selected, QIcon.State.On)
    icon.addPixmap(disabled_pixmap, QIcon.Mode.Disabled, QIcon.State.Off)
    icon.addPixmap(disabled_pixmap, QIcon.Mode.Disabled, QIcon.State.On)
    return icon


def draw_yaru_icon_path(painter: QPainter, name: str, size: int):
    """
    Renders Ubuntu Yaru style full-color vector icons featuring authentic Aubergine,
    Orange, Green, and Red squircle tiles with clean geometry.
    """
    s = float(size)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    def _draw_squircle(bg_color: str, r_pct: float = 0.22):
        painter.setBrush(QColor(bg_color))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(s * 0.12, s * 0.12, s * 0.76, s * 0.76), s * r_pct, s * r_pct)

    if name in ("add_url", "add"):
        # Yaru Ubuntu Orange Squircle + Crisp White Plus
        _draw_squircle("#e95420")
        painter.setPen(QPen(QColor("#ffffff"), s * 0.08, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        cx, cy, arm = s * 0.50, s * 0.50, s * 0.18
        painter.drawLine(QPointF(cx - arm, cy), QPointF(cx + arm, cy))
        painter.drawLine(QPointF(cx, cy - arm), QPointF(cx, cy + arm))

    elif name == "resume":
        # Yaru Green Squircle + Play Triangle
        _draw_squircle("#38b44a")
        path = QPainterPath()
        path.moveTo(s * 0.40, s * 0.32)
        path.lineTo(s * 0.68, s * 0.50)
        path.lineTo(s * 0.40, s * 0.68)
        path.closeSubpath()
        painter.setBrush(QColor("#ffffff"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(path)

    elif name in ("stop", "pause"):
        # Yaru Orange Squircle + Dual Pause Bars
        _draw_squircle("#ef7c00")
        painter.setPen(QPen(QColor("#ffffff"), s * 0.08, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.40, s * 0.34), QPointF(s * 0.40, s * 0.66))
        painter.drawLine(QPointF(s * 0.60, s * 0.34), QPointF(s * 0.60, s * 0.66))

    elif name in ("stop_all", "stop_all_queues"):
        # Yaru Red Squircle + Stop Square
        _draw_squircle("#c7162b")
        painter.setBrush(QColor("#ffffff"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(s * 0.35, s * 0.35, s * 0.30, s * 0.30), s * 0.06, s * 0.06)

    elif name in ("delete", "trash"):
        # Yaru Red Squircle + White Trash Bin
        _draw_squircle("#c7162b")
        painter.setPen(QPen(QColor("#ffffff"), s * 0.06, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawLine(QPointF(s * 0.30, s * 0.36), QPointF(s * 0.70, s * 0.36))
        painter.drawLine(QPointF(s * 0.44, s * 0.36), QPointF(s * 0.44, s * 0.28))
        painter.drawLine(QPointF(s * 0.44, s * 0.28), QPointF(s * 0.56, s * 0.28))
        painter.drawLine(QPointF(s * 0.56, s * 0.28), QPointF(s * 0.56, s * 0.36))
        body = QPainterPath()
        body.moveTo(s * 0.34, s * 0.36)
        body.lineTo(s * 0.38, s * 0.72)
        body.lineTo(s * 0.62, s * 0.72)
        body.lineTo(s * 0.66, s * 0.36)
        painter.drawPath(body)
        painter.drawLine(QPointF(s * 0.46, s * 0.44), QPointF(s * 0.46, s * 0.64))
        painter.drawLine(QPointF(s * 0.54, s * 0.44), QPointF(s * 0.54, s * 0.64))

    elif name in ("clear", "clear_completed"):
        # Yaru Green Squircle + White Checkmark
        _draw_squircle("#38b44a")
        painter.setPen(QPen(QColor("#ffffff"), s * 0.08, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        chk = QPainterPath()
        chk.moveTo(s * 0.32, s * 0.52)
        chk.lineTo(s * 0.46, s * 0.66)
        chk.lineTo(s * 0.70, s * 0.38)
        painter.drawPath(chk)

    elif name in ("options", "settings", "configure"):
        # Yaru Aubergine Squircle + Cog
        _draw_squircle("#77216f")
        painter.setPen(QPen(QColor("#ffffff"), s * 0.06, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        cx, cy, r_out, r_in = s * 0.50, s * 0.50, s * 0.22, s * 0.15
        gear = QPainterPath()
        teeth = 6
        for i in range(teeth * 2):
            angle = math.radians(i * (360 / (teeth * 2)))
            r = r_out if i % 2 == 0 else r_in
            x = cx + r * math.cos(angle)
            y = cy + r * math.sin(angle)
            if i == 0: gear.moveTo(x, y)
            else: gear.lineTo(x, y)
        gear.closeSubpath()
        painter.drawPath(gear)
        painter.drawEllipse(QRectF(cx - s * 0.07, cy - s * 0.07, s * 0.14, s * 0.14))

    elif name in ("media_downloader", "media", "video"):
        # Yaru Aubergine Squircle + Video Screen
        _draw_squircle("#5e2750")
        painter.setPen(QPen(QColor("#ffffff"), s * 0.06, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        rect = QRectF(s * 0.26, s * 0.28, s * 0.48, s * 0.34)
        painter.drawRoundedRect(rect, 2, 2)
        painter.drawLine(QPointF(s * 0.40, s * 0.70), QPointF(s * 0.60, s * 0.70))
        painter.drawLine(QPointF(s * 0.50, s * 0.62), QPointF(s * 0.50, s * 0.70))
        play = QPainterPath()
        play.moveTo(s * 0.45, s * 0.38)
        play.lineTo(s * 0.57, s * 0.45)
        play.lineTo(s * 0.45, s * 0.52)
        play.closeSubpath()
        painter.setBrush(QColor("#e95420"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPath(play)

    elif name in ("open_folder", "folder", "folder_download"):
        # Authentic Yaru Orange Folder
        painter.setBrush(QColor("#e95420"))
        painter.setPen(Qt.PenStyle.NoPen)
        f_back = QPainterPath()
        f_back.moveTo(s * 0.18, s * 0.30)
        f_back.lineTo(s * 0.42, s * 0.30)
        f_back.lineTo(s * 0.50, s * 0.38)
        f_back.lineTo(s * 0.82, s * 0.38)
        f_back.lineTo(s * 0.82, s * 0.74)
        f_back.lineTo(s * 0.18, s * 0.74)
        f_back.closeSubpath()
        painter.drawPath(f_back)

        painter.setBrush(QColor("#f07f45"))
        f_front = QPainterPath()
        f_front.moveTo(s * 0.18, s * 0.42)
        f_front.lineTo(s * 0.82, s * 0.42)
        f_front.lineTo(s * 0.78, s * 0.74)
        f_front.lineTo(s * 0.18, s * 0.74)
        f_front.closeSubpath()
        painter.drawPath(f_front)

    elif name == "all_downloads":
        # Yaru Blue Squircle + Arrow Tray
        _draw_squircle("#19b6ee")
        painter.setPen(QPen(QColor("#ffffff"), s * 0.07, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        t = QPainterPath()
        t.moveTo(s * 0.28, s * 0.54)
        t.lineTo(s * 0.28, s * 0.70)
        t.lineTo(s * 0.72, s * 0.70)
        t.lineTo(s * 0.72, s * 0.54)
        painter.drawPath(t)
        painter.drawLine(QPointF(s * 0.50, s * 0.28), QPointF(s * 0.50, s * 0.54))
        arr = QPainterPath()
        arr.moveTo(s * 0.38, s * 0.46)
        arr.lineTo(s * 0.50, s * 0.56)
        arr.lineTo(s * 0.62, s * 0.46)
        painter.drawPath(arr)

    elif name == "compressed":
        # Yaru Orange Archive Box
        _draw_squircle("#ef7c00")
        painter.setPen(QPen(QColor("#ffffff"), s * 0.05, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.32, s * 0.36), QPointF(s * 0.68, s * 0.36))
        painter.drawLine(QPointF(s * 0.32, s * 0.50), QPointF(s * 0.68, s * 0.50))
        painter.drawLine(QPointF(s * 0.32, s * 0.64), QPointF(s * 0.68, s * 0.64))

    elif name == "documents":
        # Yaru Document Page Tile
        painter.setBrush(QColor("#ffffff"))
        painter.setPen(QPen(QColor("#aea79f"), 1.0))
        doc = QPainterPath()
        doc.moveTo(s * 0.22, s * 0.16)
        doc.lineTo(s * 0.58, s * 0.16)
        doc.lineTo(s * 0.78, s * 0.36)
        doc.lineTo(s * 0.78, s * 0.84)
        doc.lineTo(s * 0.22, s * 0.84)
        doc.closeSubpath()
        painter.drawPath(doc)

        painter.setBrush(QColor("#e95420"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRect(QRectF(s * 0.22, s * 0.16, s * 0.36, s * 0.08))

        painter.setPen(QPen(QColor("#77216f"), s * 0.05, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.34, s * 0.48), QPointF(s * 0.66, s * 0.48))
        painter.drawLine(QPointF(s * 0.34, s * 0.60), QPointF(s * 0.66, s * 0.60))
        painter.drawLine(QPointF(s * 0.34, s * 0.72), QPointF(s * 0.54, s * 0.72))

    elif name == "music":
        # Yaru Aubergine Squircle + Music Note
        _draw_squircle("#77216f")
        painter.setBrush(QColor("#e95420"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(s * 0.28, s * 0.58, s * 0.20, s * 0.16))
        painter.setPen(QPen(QColor("#ffffff"), s * 0.06, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.48, s * 0.66), QPointF(s * 0.48, s * 0.30))
        painter.drawLine(QPointF(s * 0.48, s * 0.30), QPointF(s * 0.72, s * 0.38))
        painter.drawLine(QPointF(s * 0.72, s * 0.38), QPointF(s * 0.72, s * 0.54))

    elif name in ("programs", "exe", "msi", "appimage", "flatpak"):
        # Yaru Aubergine/Orange App Squircle
        _draw_squircle("#e95420")
        painter.setBrush(QColor("#ffffff"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(s * 0.28, s * 0.28, s * 0.09, s * 0.09))
        painter.drawEllipse(QRectF(s * 0.45, s * 0.28, s * 0.09, s * 0.09))
        painter.drawEllipse(QRectF(s * 0.62, s * 0.28, s * 0.09, s * 0.09))
        painter.drawEllipse(QRectF(s * 0.28, s * 0.45, s * 0.09, s * 0.09))
        painter.drawEllipse(QRectF(s * 0.45, s * 0.45, s * 0.09, s * 0.09))
        painter.drawEllipse(QRectF(s * 0.62, s * 0.45, s * 0.09, s * 0.09))
        painter.drawEllipse(QRectF(s * 0.28, s * 0.62, s * 0.09, s * 0.09))
        painter.drawEllipse(QRectF(s * 0.45, s * 0.62, s * 0.09, s * 0.09))
        painter.drawEllipse(QRectF(s * 0.62, s * 0.62, s * 0.09, s * 0.09))

    elif name == "unfinished":
        _draw_squircle("#ef7c00")
        painter.setPen(QPen(QColor("#ffffff"), s * 0.07, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.50, s * 0.50), QPointF(s * 0.50, s * 0.30))
        painter.drawLine(QPointF(s * 0.50, s * 0.50), QPointF(s * 0.66, s * 0.50))

    elif name == "finished":
        _draw_squircle("#38b44a")
        painter.setPen(QPen(QColor("#ffffff"), s * 0.08, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        chk = QPainterPath()
        chk.moveTo(s * 0.32, s * 0.50)
        chk.lineTo(s * 0.46, s * 0.64)
        chk.lineTo(s * 0.68, s * 0.38)
        painter.drawPath(chk)

    elif name in ("scheduler", "queues", "alarm"):
        _draw_squircle("#77216f")
        cx, cy, r = s * 0.50, s * 0.54, s * 0.22
        painter.setPen(QPen(QColor("#ffffff"), s * 0.06, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))
        painter.drawLine(QPointF(cx - r * 0.70, cy - r * 0.90), QPointF(cx - r * 0.30, cy - r * 1.10))
        painter.drawLine(QPointF(cx + r * 0.70, cy - r * 0.90), QPointF(cx + r * 0.30, cy - r * 1.10))
        painter.drawLine(QPointF(cx, cy), QPointF(cx - r * 0.40, cy - r * 0.50))
        painter.drawLine(QPointF(cx, cy), QPointF(cx, cy - r * 0.65))

    elif name in ("grabber", "site_grabber"):
        _draw_squircle("#0073e6")
        cx, cy, r = s * 0.44, s * 0.46, s * 0.25
        painter.setPen(QPen(QColor("#ffffff"), s * 0.05, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))
        painter.drawEllipse(QRectF(cx - r * 0.45, cy - r, r * 0.90, r * 2))
        painter.drawLine(QPointF(cx - r, cy), QPointF(cx + r, cy))

        arr_x, arr_y = s * 0.72, s * 0.68
        painter.setPen(QPen(QColor("#ffffff"), s * 0.07, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(arr_x, arr_y - s * 0.18), QPointF(arr_x, arr_y + s * 0.08))
        painter.drawLine(QPointF(arr_x - s * 0.09, arr_y - s * 0.01), QPointF(arr_x, arr_y + s * 0.08))
        painter.drawLine(QPointF(arr_x + s * 0.09, arr_y - s * 0.01), QPointF(arr_x, arr_y + s * 0.08))

    elif name in ("exit", "quit"):
        _draw_squircle("#c7162b")
        painter.setPen(QPen(QColor("#ffffff"), s * 0.07, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawArc(QRectF(s * 0.28, s * 0.28, s * 0.44, s * 0.44), 45 * 16, 270 * 16)
        painter.drawLine(QPointF(s * 0.50, s * 0.26), QPointF(s * 0.50, s * 0.48))

    elif name in ("show_hide", "window_toggle"):
        _draw_squircle("#5e2750")
        painter.setPen(QPen(QColor("#ffffff"), s * 0.06, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.16, s * 0.36), QPointF(s * 0.84, s * 0.36))

    elif name == "github":
        painter.setBrush(QColor("#24292e"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(s * 0.14, s * 0.14, s * 0.72, s * 0.72))
        painter.setPen(QPen(QColor("#ffffff"), s * 0.06, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        cat = QPainterPath()
        cat.moveTo(s * 0.35, s * 0.45)
        cat.lineTo(s * 0.42, s * 0.68)
        cat.lineTo(s * 0.58, s * 0.68)
        cat.lineTo(s * 0.65, s * 0.45)
        painter.drawPath(cat)

    elif name == "firefox":
        _draw_squircle("#e95420")
        painter.setBrush(QColor("#ffbd2e"))
        painter.drawEllipse(QRectF(s * 0.24, s * 0.24, s * 0.52, s * 0.52))
        painter.setBrush(QColor("#19b6ee"))
        painter.drawEllipse(QRectF(s * 0.36, s * 0.36, s * 0.28, s * 0.28))

    elif name == "chrome":
        _draw_squircle("#ffffff")
        painter.setBrush(QColor("#ea4335"))
        painter.drawPie(QRectF(s * 0.22, s * 0.22, s * 0.56, s * 0.56), 0, 120 * 16)
        painter.setBrush(QColor("#fbbc05"))
        painter.drawPie(QRectF(s * 0.22, s * 0.22, s * 0.56, s * 0.56), 120 * 16, 120 * 16)
        painter.setBrush(QColor("#34a853"))
        painter.drawPie(QRectF(s * 0.22, s * 0.22, s * 0.56, s * 0.56), 240 * 16, 120 * 16)
        painter.setBrush(QColor("#4285f4"))
        painter.drawEllipse(QRectF(s * 0.36, s * 0.36, s * 0.28, s * 0.28))

    elif name == "edge":
        _draw_squircle("#0078d7")
        painter.setPen(QPen(QColor("#ffffff"), s * 0.07, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        swirl = QPainterPath()
        swirl.moveTo(s * 0.26, s * 0.56)
        swirl.cubicTo(s * 0.34, s * 0.32, s * 0.72, s * 0.30, s * 0.74, s * 0.52)
        swirl.cubicTo(s * 0.76, s * 0.72, s * 0.56, s * 0.78, s * 0.42, s * 0.68)
        painter.drawPath(swirl)

    else:
        _draw_squircle("#e95420")
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(QRectF(s * 0.35, s * 0.35, s * 0.30, s * 0.30))


def get_yaru_icon(name: str, size: int = 24) -> QIcon:
    """
    Renders an authentic Ubuntu Yaru style full-color vector icon for Bengal Download Manager.
    Includes high-DPI crisp antialiasing and automatic faded disabled states.
    """
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    draw_yaru_icon_path(painter, name, size * 2)
    painter.end()

    disabled_pixmap = QPixmap(pixmap.size())
    disabled_pixmap.fill(Qt.GlobalColor.transparent)
    p = QPainter(disabled_pixmap)
    p.setOpacity(0.35)
    p.drawPixmap(0, 0, pixmap)
    p.end()

    icon = QIcon()
    icon.addPixmap(pixmap, QIcon.Mode.Normal, QIcon.State.Off)
    icon.addPixmap(pixmap, QIcon.Mode.Normal, QIcon.State.On)
    icon.addPixmap(pixmap, QIcon.Mode.Active, QIcon.State.Off)
    icon.addPixmap(pixmap, QIcon.Mode.Active, QIcon.State.On)
    icon.addPixmap(pixmap, QIcon.Mode.Selected, QIcon.State.Off)
    icon.addPixmap(pixmap, QIcon.Mode.Selected, QIcon.State.On)
    icon.addPixmap(disabled_pixmap, QIcon.Mode.Disabled, QIcon.State.Off)
    icon.addPixmap(disabled_pixmap, QIcon.Mode.Disabled, QIcon.State.On)
    return icon


def get_stellar_icon(name: str, size: int = 24) -> QIcon:
    """
    Renders a modern, styled SVG icon from the Stellar icon set for Bengal Download Manager.
    Includes high-DPI crisp antialiasing and automatic faded disabled states.
    """
    import os
    from core.services.theme_service import resolve_asset
    path = resolve_asset(f"icons/stellar/{name}.svg")
    if not path or not os.path.exists(path):
        aliases = {
            "stop": "pause",
            "clear_completed": "delete_done",
            "options": "tools",
            "site_grabber": "grabber",
            "music": "note",
            "add": "add_url",
            "delete": "wastebasket",
            "trash": "wastebasket",
            "clear": "delete_done",
            "settings": "tools",
            "configure": "tools",
            "all": "all_downloads",
            "media_downloader": "video",
        }
        alt = aliases.get(name)
        if alt:
            path = resolve_asset(f"icons/stellar/{alt}.svg")

    if path and os.path.exists(path):
        from PyQt6.QtSvg import QSvgRenderer
        renderer = QSvgRenderer(path)
        if renderer.isValid():
            pixmap = QPixmap(size * 2, size * 2)
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            renderer.render(painter)
            painter.end()

            disabled_pixmap = QPixmap(pixmap.size())
            disabled_pixmap.fill(Qt.GlobalColor.transparent)
            p = QPainter(disabled_pixmap)
            p.setOpacity(0.35)
            p.drawPixmap(0, 0, pixmap)
            p.end()

            icon = QIcon()
            icon.addPixmap(pixmap, QIcon.Mode.Normal, QIcon.State.Off)
            icon.addPixmap(pixmap, QIcon.Mode.Normal, QIcon.State.On)
            icon.addPixmap(pixmap, QIcon.Mode.Active, QIcon.State.Off)
            icon.addPixmap(pixmap, QIcon.Mode.Active, QIcon.State.On)
            icon.addPixmap(pixmap, QIcon.Mode.Selected, QIcon.State.Off)
            icon.addPixmap(pixmap, QIcon.Mode.Selected, QIcon.State.On)
            icon.addPixmap(disabled_pixmap, QIcon.Mode.Disabled, QIcon.State.Off)
            icon.addPixmap(disabled_pixmap, QIcon.Mode.Disabled, QIcon.State.On)
            return icon
        return QIcon(path)

    return get_monochrome_icon(name, size=size)


def draw_tmog_icon_path(painter: QPainter, name: str, size: int):
    """
    Renders high-tech, cyber-styled neon vector icons inspired by TMOG (Task Manager) telemetry UI.
    Features vibrant electric cyan, emerald green, amber, crimson, and cyber violet glowing geometry.
    """
    s = float(size)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    c_cyan = QColor("#00e5ff")      # Electric Neon Cyan
    c_emerald = QColor("#00e676")   # Neon Emerald Green
    c_amber = QColor("#ffb703")     # Neon Amber / Gold
    c_crimson = QColor("#ff4d6d")   # Neon Crimson / Coral
    c_violet = QColor("#c084fc")    # Cyber Violet / Purple
    c_blue = QColor("#38bdf8")      # Sky / Sapphire Blue
    c_white = QColor("#f0f6fc")

    pen_w = max(1.5, s * 0.075)

    if name in ("add_url", "add"):
        # Hexagonal cyber node + center plus
        cx, cy, r = s * 0.50, s * 0.50, s * 0.38
        poly = QPainterPath()
        for i in range(6):
            angle = math.radians(60 * i - 30)
            x = cx + r * math.cos(angle)
            y = cy + r * math.sin(angle)
            if i == 0: poly.moveTo(x, y)
            else: poly.lineTo(x, y)
        poly.closeSubpath()
        painter.setPen(QPen(c_cyan, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)
        painter.drawPath(poly)

        # Center Plus
        painter.setPen(QPen(c_white, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        arm = s * 0.16
        painter.drawLine(QPointF(cx - arm, cy), QPointF(cx + arm, cy))
        painter.drawLine(QPointF(cx, cy - arm), QPointF(cx, cy + arm))

    elif name == "resume":
        # Neon Emerald Play Chevron + Velocity Ticks
        path = QPainterPath()
        path.moveTo(s * 0.34, s * 0.24)
        path.lineTo(s * 0.74, s * 0.50)
        path.lineTo(s * 0.34, s * 0.76)
        path.closeSubpath()
        painter.setPen(QPen(c_emerald, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(QColor(0, 230, 118, 35))
        painter.drawPath(path)

        # Velocity tick on left
        painter.setPen(QPen(c_emerald, pen_w * 0.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.22, s * 0.36), QPointF(s * 0.22, s * 0.64))

    elif name in ("stop", "pause"):
        # Neon Amber Dual Cyber Pillars
        painter.setPen(QPen(c_amber, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(QColor(255, 183, 3, 40))
        r1 = QRectF(s * 0.28, s * 0.24, s * 0.16, s * 0.52)
        r2 = QRectF(s * 0.56, s * 0.24, s * 0.16, s * 0.52)
        painter.drawRoundedRect(r1, s * 0.05, s * 0.05)
        painter.drawRoundedRect(r2, s * 0.05, s * 0.05)

    elif name in ("stop_all", "stop_all_queues"):
        # Neon Crimson Nested Cyber Stop Blocks
        painter.setPen(QPen(c_crimson, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)
        r_outer = QRectF(s * 0.22, s * 0.22, s * 0.56, s * 0.56)
        painter.drawRoundedRect(r_outer, s * 0.08, s * 0.08)

        painter.setBrush(c_crimson)
        painter.setPen(Qt.PenStyle.NoPen)
        r_inner = QRectF(s * 0.38, s * 0.38, s * 0.24, s * 0.24)
        painter.drawRoundedRect(r_inner, s * 0.04, s * 0.04)

    elif name in ("delete", "trash"):
        # Neon Crimson Angular Laser Trash Enclosure
        painter.setPen(QPen(c_crimson, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)
        # Top Laser Beam & Handle
        painter.drawLine(QPointF(s * 0.20, s * 0.28), QPointF(s * 0.80, s * 0.28))
        handle = QPainterPath()
        handle.moveTo(s * 0.40, s * 0.28)
        handle.lineTo(s * 0.40, s * 0.20)
        handle.lineTo(s * 0.60, s * 0.20)
        handle.lineTo(s * 0.60, s * 0.28)
        painter.drawPath(handle)
        # Tapered Body
        body = QPainterPath()
        body.moveTo(s * 0.26, s * 0.28)
        body.lineTo(s * 0.32, s * 0.80)
        body.lineTo(s * 0.68, s * 0.80)
        body.lineTo(s * 0.74, s * 0.28)
        painter.drawPath(body)
        # Interior laser sensor beams
        painter.setPen(QPen(c_crimson, pen_w * 0.75, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.42, s * 0.38), QPointF(s * 0.44, s * 0.70))
        painter.drawLine(QPointF(s * 0.58, s * 0.38), QPointF(s * 0.56, s * 0.70))

    elif name in ("clear", "clear_completed"):
        # Circular Target + Neon Emerald Checkmark
        painter.setPen(QPen(c_cyan, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(QColor(0, 229, 255, 20))
        painter.drawEllipse(QRectF(s * 0.16, s * 0.16, s * 0.68, s * 0.68))

        chk = QPainterPath()
        chk.moveTo(s * 0.32, s * 0.50)
        chk.lineTo(s * 0.45, s * 0.63)
        chk.lineTo(s * 0.68, s * 0.37)
        painter.setPen(QPen(c_emerald, pen_w * 1.15, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)
        painter.drawPath(chk)

    elif name in ("options", "settings", "configure"):
        # Precision 8-tooth Mechanical Cyber Gear
        cx, cy = s * 0.50, s * 0.50
        r_out, r_in = s * 0.37, s * 0.26
        gear = QPainterPath()
        teeth = 8
        for i in range(teeth * 2):
            angle = math.radians(i * (360.0 / (teeth * 2)))
            r = r_out if i % 2 == 0 else r_in
            x = cx + r * math.cos(angle)
            y = cy + r * math.sin(angle)
            if i == 0: gear.moveTo(x, y)
            else: gear.lineTo(x, y)
        gear.closeSubpath()
        painter.setPen(QPen(c_cyan, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(QColor(0, 229, 255, 25))
        painter.drawPath(gear)

        # Center hub
        painter.setPen(QPen(c_white, pen_w * 0.8, Qt.PenStyle.SolidLine))
        painter.drawEllipse(QRectF(cx - s * 0.11, cy - s * 0.11, s * 0.22, s * 0.22))

    elif name in ("media_downloader", "media"):
        # Cyber Widescreen Monitor + Play Waveform
        rect = QRectF(s * 0.16, s * 0.20, s * 0.68, s * 0.46)
        painter.setPen(QPen(c_blue, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(QColor(56, 189, 248, 25))
        painter.drawRoundedRect(rect, s * 0.06, s * 0.06)

        # Stand
        painter.drawLine(QPointF(s * 0.50, s * 0.66), QPointF(s * 0.50, s * 0.78))
        painter.drawLine(QPointF(s * 0.35, s * 0.78), QPointF(s * 0.65, s * 0.78))

        # Center Play Notch
        vp = QPainterPath()
        vp.moveTo(s * 0.44, s * 0.33)
        vp.lineTo(s * 0.60, s * 0.43)
        vp.lineTo(s * 0.44, s * 0.53)
        vp.closeSubpath()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(c_cyan)
        painter.drawPath(vp)

    elif name in ("scheduler", "clock"):
        # Telemetry Clock Dial + Cyan / Amber Hands
        painter.setPen(QPen(c_cyan, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(QColor(0, 229, 255, 20))
        painter.drawEllipse(QRectF(s * 0.18, s * 0.18, s * 0.64, s * 0.64))

        # Hands
        painter.setPen(QPen(c_cyan, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.50, s * 0.50), QPointF(s * 0.50, s * 0.32))
        painter.setPen(QPen(c_amber, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.50, s * 0.50), QPointF(s * 0.65, s * 0.50))

        # Center dot
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(c_white)
        painter.drawEllipse(QRectF(s * 0.46, s * 0.46, s * 0.08, s * 0.08))

    elif name in ("grabber", "site_grabber"):
        # Wireframe Global Sphere with Radar Grid
        painter.setPen(QPen(c_cyan, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(QColor(0, 229, 255, 15))
        painter.drawEllipse(QRectF(s * 0.18, s * 0.18, s * 0.64, s * 0.64))

        # Latitude & Longitude
        painter.setBrush(Qt.GlobalColor.transparent)
        painter.drawEllipse(QRectF(s * 0.32, s * 0.18, s * 0.36, s * 0.64))
        painter.drawLine(QPointF(s * 0.18, s * 0.50), QPointF(s * 0.82, s * 0.50))

        # Radar node in upper quadrant
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(c_amber)
        painter.drawEllipse(QRectF(s * 0.58, s * 0.30, s * 0.08, s * 0.08))

    elif name in ("open_folder", "folder"):
        # Cyber Folder with Upward Data Arrow
        f = QPainterPath()
        f.moveTo(s * 0.18, s * 0.28)
        f.lineTo(s * 0.42, s * 0.28)
        f.lineTo(s * 0.48, s * 0.36)
        f.lineTo(s * 0.82, s * 0.36)
        f.lineTo(s * 0.82, s * 0.74)
        f.lineTo(s * 0.18, s * 0.74)
        f.closeSubpath()
        painter.setPen(QPen(c_blue, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(QColor(56, 189, 248, 25))
        painter.drawPath(f)

        # Bottom cyber status line
        painter.setPen(QPen(c_cyan, pen_w * 0.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.26, s * 0.58), QPointF(s * 0.74, s * 0.58))

    elif name in ("all_downloads", "all"):
        # Multi-layer Storage Rack + Neon Downward Download Arrow
        painter.setPen(QPen(c_cyan, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)
        # Server drive base
        tray = QPainterPath()
        tray.moveTo(s * 0.18, s * 0.58)
        tray.lineTo(s * 0.18, s * 0.76)
        tray.lineTo(s * 0.82, s * 0.76)
        tray.lineTo(s * 0.82, s * 0.58)
        tray.lineTo(s * 0.66, s * 0.58)
        tray.lineTo(s * 0.58, s * 0.66)
        tray.lineTo(s * 0.42, s * 0.66)
        tray.lineTo(s * 0.34, s * 0.58)
        tray.closeSubpath()
        painter.setBrush(QColor(0, 229, 255, 20))
        painter.drawPath(tray)

        # Downward neon data arrow
        arr = QPainterPath()
        arr.moveTo(s * 0.50, s * 0.20)
        arr.lineTo(s * 0.50, s * 0.50)
        painter.setPen(QPen(c_emerald, pen_w * 1.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawPath(arr)
        arr_head = QPainterPath()
        arr_head.moveTo(s * 0.38, s * 0.40)
        arr_head.lineTo(s * 0.50, s * 0.52)
        arr_head.lineTo(s * 0.62, s * 0.40)
        painter.setPen(QPen(c_emerald, pen_w * 1.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.drawPath(arr_head)

    elif name in ("compressed", "zip", "rar", "tar"):
        # TMOG Style RAM / Memory DIMM Chip Package
        painter.setPen(QPen(c_violet, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(QColor(192, 132, 252, 25))
        r_mod = QRectF(s * 0.20, s * 0.28, s * 0.60, s * 0.44)
        painter.drawRoundedRect(r_mod, s * 0.05, s * 0.05)

        # Memory chip block rectangles
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(c_violet)
        painter.drawRoundedRect(QRectF(s * 0.26, s * 0.34, s * 0.12, s * 0.20), 2, 2)
        painter.drawRoundedRect(QRectF(s * 0.44, s * 0.34, s * 0.12, s * 0.20), 2, 2)
        painter.drawRoundedRect(QRectF(s * 0.62, s * 0.34, s * 0.12, s * 0.20), 2, 2)

        # Bottom gold pin contacts
        painter.setPen(QPen(c_amber, pen_w * 0.7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        for px in [0.28, 0.36, 0.44, 0.56, 0.64, 0.72]:
            painter.drawLine(QPointF(s * px, s * 0.72), QPointF(s * px, s * 0.77))

    elif name in ("documents", "doc", "pdf", "txt"):
        # High-tech Data Sheet with Fold & Code Pulses
        doc = QPainterPath()
        doc.moveTo(s * 0.24, s * 0.20)
        doc.lineTo(s * 0.58, s * 0.20)
        doc.lineTo(s * 0.76, s * 0.38)
        doc.lineTo(s * 0.76, s * 0.80)
        doc.lineTo(s * 0.24, s * 0.80)
        doc.closeSubpath()
        painter.setPen(QPen(c_blue, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(QColor(56, 189, 248, 20))
        painter.drawPath(doc)

        # Corner Fold
        fold = QPainterPath()
        fold.moveTo(s * 0.58, s * 0.20)
        fold.lineTo(s * 0.58, s * 0.38)
        fold.lineTo(s * 0.76, s * 0.38)
        painter.setBrush(QColor(56, 189, 248, 40))
        painter.drawPath(fold)

        # Glowing telemetry code lines
        painter.setPen(QPen(c_cyan, pen_w * 0.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.34, s * 0.48), QPointF(s * 0.64, s * 0.48))
        painter.drawLine(QPointF(s * 0.34, s * 0.58), QPointF(s * 0.56, s * 0.58))
        painter.drawLine(QPointF(s * 0.34, s * 0.68), QPointF(s * 0.66, s * 0.68))

    elif name in ("music", "audio", "mp3"):
        # TMOG Style Real-Time Performance Audio Equalizer Waveform
        painter.setPen(QPen(c_amber, pen_w * 1.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        # 4 dynamic equalizer bars
        bars = [(0.26, 0.45, 0.75), (0.42, 0.25, 0.75), (0.58, 0.38, 0.75), (0.74, 0.20, 0.75)]
        for x_pct, y_top, y_bot in bars:
            painter.drawLine(QPointF(s * x_pct, s * y_top), QPointF(s * x_pct, s * y_bot))
        # Top glowing peak indicator dots
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(c_white)
        for x_pct, y_top, _ in bars:
            painter.drawEllipse(QRectF(s * (x_pct - 0.04), s * (y_top - 0.08), s * 0.08, s * 0.08))

    elif name in ("programs", "system", "exe", "msi", "appimage", "flatpak"):
        # TMOG Style Microprocessor CPU Die with Radiating Contact Pins
        cx, cy, side = s * 0.50, s * 0.50, s * 0.38
        r_die = QRectF(cx - side / 2, cy - side / 2, side, side)
        painter.setPen(QPen(c_cyan, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(QColor(0, 229, 255, 30))
        painter.drawRoundedRect(r_die, s * 0.04, s * 0.04)

        # Radiating pins (2 per side = 8 pins)
        painter.setPen(QPen(c_cyan, pen_w * 0.75, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        for p in [-0.09, 0.09]:
            # Top & Bottom
            painter.drawLine(QPointF(cx + s * p, cy - side / 2), QPointF(cx + s * p, cy - side / 2 - s * 0.10))
            painter.drawLine(QPointF(cx + s * p, cy + side / 2), QPointF(cx + s * p, cy + side / 2 + s * 0.10))
            # Left & Right
            painter.drawLine(QPointF(cx - side / 2, cy + s * p), QPointF(cx - side / 2 - s * 0.10, cy + s * p))
            painter.drawLine(QPointF(cx + side / 2, cy + s * p), QPointF(cx + side / 2 + s * 0.10, cy + s * p))

        # Core silicon circuit emblem inside
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(c_white)
        painter.drawRoundedRect(QRectF(cx - s * 0.07, cy - s * 0.07, s * 0.14, s * 0.14), 2, 2)

    elif name in ("video", "mp4", "mkv", "webm"):
        # Cyber 16:9 Cinema Box + Emerald Play
        v = QRectF(s * 0.16, s * 0.24, s * 0.68, s * 0.52)
        painter.setPen(QPen(c_blue, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(QColor(56, 189, 248, 20))
        painter.drawRoundedRect(v, s * 0.06, s * 0.06)

        # Sprocket lines top and bottom
        painter.setPen(QPen(c_blue, pen_w * 0.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.16, s * 0.32), QPointF(s * 0.84, s * 0.32))
        painter.drawLine(QPointF(s * 0.16, s * 0.68), QPointF(s * 0.84, s * 0.68))

        # Play Triangle
        vp = QPainterPath()
        vp.moveTo(s * 0.44, s * 0.40)
        vp.lineTo(s * 0.60, s * 0.50)
        vp.lineTo(s * 0.44, s * 0.60)
        vp.closeSubpath()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(c_emerald)
        painter.drawPath(vp)

    elif name == "unfinished":
        # Rotating Cyber Telemetry Arrows
        painter.setPen(QPen(c_cyan, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.GlobalColor.transparent)
        painter.drawArc(QRectF(s * 0.20, s * 0.20, s * 0.60, s * 0.60), 30 * 16, 120 * 16)
        painter.drawArc(QRectF(s * 0.20, s * 0.20, s * 0.60, s * 0.60), 210 * 16, 120 * 16)

        # Arrowheads
        a1 = QPainterPath()
        a1.moveTo(s * 0.64, s * 0.22)
        a1.lineTo(s * 0.74, s * 0.28)
        a1.lineTo(s * 0.64, s * 0.34)
        painter.drawPath(a1)

        a2 = QPainterPath()
        a2.moveTo(s * 0.36, s * 0.78)
        a2.lineTo(s * 0.26, s * 0.72)
        a2.lineTo(s * 0.36, s * 0.66)
        painter.drawPath(a2)

    elif name == "finished":
        # Neon Emerald Check Badge
        painter.setPen(QPen(c_emerald, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(QColor(0, 230, 118, 25))
        painter.drawEllipse(QRectF(s * 0.18, s * 0.18, s * 0.64, s * 0.64))

        chk = QPainterPath()
        chk.moveTo(s * 0.34, s * 0.50)
        chk.lineTo(s * 0.46, s * 0.62)
        chk.lineTo(s * 0.66, s * 0.38)
        painter.setPen(QPen(c_white, pen_w * 1.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)
        painter.drawPath(chk)

    elif name in ("show_hide", "window"):
        # Dual Overlapping Cyber Window Viewports
        w1 = QRectF(s * 0.18, s * 0.28, s * 0.48, s * 0.48)
        w2 = QRectF(s * 0.34, s * 0.20, s * 0.48, s * 0.48)
        painter.setPen(QPen(c_blue, pen_w * 0.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(QColor(56, 189, 248, 15))
        painter.drawRoundedRect(w2, s * 0.05, s * 0.05)

        painter.setPen(QPen(c_cyan, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(QColor(0, 229, 255, 30))
        painter.drawRoundedRect(w1, s * 0.05, s * 0.05)

    elif name in ("exit", "quit"):
        # Neon Crimson Power Circle Arc + Switch
        painter.setPen(QPen(c_crimson, pen_w * 1.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.GlobalColor.transparent)
        painter.drawArc(QRectF(s * 0.20, s * 0.20, s * 0.60, s * 0.60), 45 * 16, 270 * 16)
        painter.drawLine(QPointF(s * 0.50, s * 0.16), QPointF(s * 0.50, s * 0.48))

    elif name in ("tray", "app_icon"):
        # TMOG Real-Time Pulse Waveform
        wave = QPainterPath()
        wave.moveTo(s * 0.12, s * 0.52)
        wave.lineTo(s * 0.28, s * 0.52)
        wave.lineTo(s * 0.38, s * 0.24)
        wave.lineTo(s * 0.50, s * 0.78)
        wave.lineTo(s * 0.62, s * 0.36)
        wave.lineTo(s * 0.72, s * 0.52)
        wave.lineTo(s * 0.88, s * 0.52)
        painter.setPen(QPen(c_cyan, pen_w * 1.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)
        painter.drawPath(wave)

    else:
        # Generic Cyber Pulse Bullet
        painter.setPen(QPen(c_cyan, pen_w, Qt.PenStyle.SolidLine))
        painter.setBrush(c_cyan)
        painter.drawEllipse(QRectF(s * 0.38, s * 0.38, s * 0.24, s * 0.24))


def get_tmog_icon(name: str, size: int = 24) -> QIcon:
    """
    Renders a crisp, high-DPI TMOG Neon cyber vector icon for Bengal Download Manager.
    Includes active glowing states and automatic faded disabled states.
    """
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    draw_tmog_icon_path(painter, name, size * 2)
    painter.end()

    disabled_pixmap = QPixmap(pixmap.size())
    disabled_pixmap.fill(Qt.GlobalColor.transparent)
    p = QPainter(disabled_pixmap)
    p.setOpacity(0.30)
    p.drawPixmap(0, 0, pixmap)
    p.end()

    icon = QIcon()
    icon.addPixmap(pixmap, QIcon.Mode.Normal, QIcon.State.Off)
    icon.addPixmap(pixmap, QIcon.Mode.Normal, QIcon.State.On)
    icon.addPixmap(pixmap, QIcon.Mode.Active, QIcon.State.Off)
    icon.addPixmap(pixmap, QIcon.Mode.Active, QIcon.State.On)
    icon.addPixmap(pixmap, QIcon.Mode.Selected, QIcon.State.Off)
    icon.addPixmap(pixmap, QIcon.Mode.Selected, QIcon.State.On)
    icon.addPixmap(disabled_pixmap, QIcon.Mode.Disabled, QIcon.State.Off)
    icon.addPixmap(disabled_pixmap, QIcon.Mode.Disabled, QIcon.State.On)
    return icon


def draw_chroma_icon_path(painter: QPainter, name: str, size: int):
    """
    Renders crisp, high-DPI vector stroke icons with vibrant dual-stop linear gradients,
    styled after the modern toolbar icon set.
    """
    s = float(size)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    pen_w = max(1.8, s * 0.08)
    cx, cy = s * 0.50, s * 0.50

    if name in ("add_url", "add", "paste_url", "batch_download", "import_links"):
        # Rounded Plus sign with Green -> Cyan gradient
        grad = QLinearGradient(s * 0.20, cy, s * 0.80, cy)
        grad.setColorAt(0.0, QColor("#34d399"))  # Mint green
        grad.setColorAt(1.0, QColor("#22d3ee"))  # Cyan
        painter.setPen(QPen(grad, pen_w * 1.15, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        arm = s * 0.22
        painter.drawLine(QPointF(cx - arm, cy), QPointF(cx + arm, cy))
        painter.drawLine(QPointF(cx, cy - arm), QPointF(cx, cy + arm))

    elif name in ("resume", "download_now"):
        # Circular ring + centered downward arrow with Emerald -> Cyan gradient
        grad = QLinearGradient(cx, s * 0.16, cx, s * 0.84)
        grad.setColorAt(0.0, QColor("#10b981"))  # Emerald
        grad.setColorAt(1.0, QColor("#06b6d4"))  # Cyan
        painter.setPen(QPen(grad, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)
        painter.drawEllipse(QRectF(s * 0.16, s * 0.16, s * 0.68, s * 0.68))

        # Downward arrow inside
        painter.drawLine(QPointF(cx, s * 0.34), QPointF(cx, s * 0.64))
        head = QPainterPath()
        head.moveTo(s * 0.38, s * 0.52)
        head.lineTo(cx, s * 0.64)
        head.lineTo(s * 0.62, s * 0.52)
        painter.drawPath(head)

    elif name in ("stop", "pause"):
        # Circular ring + centered rounded square with Amber -> Coral gradient
        grad = QLinearGradient(cx, s * 0.16, cx, s * 0.84)
        grad.setColorAt(0.0, QColor("#f59e0b"))  # Amber
        grad.setColorAt(1.0, QColor("#ef4444"))  # Coral red
        painter.setPen(QPen(grad, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)
        painter.drawEllipse(QRectF(s * 0.16, s * 0.16, s * 0.68, s * 0.68))

        # Inner rounded square
        sq = QRectF(s * 0.36, s * 0.36, s * 0.28, s * 0.28)
        painter.drawRoundedRect(sq, s * 0.05, s * 0.05)

    elif name in ("stop_all", "stop_all_queues"):
        # Open flat hand outline with Coral -> Crimson gradient
        grad = QLinearGradient(s * 0.20, s * 0.20, s * 0.80, s * 0.80)
        grad.setColorAt(0.0, QColor("#fb7185"))  # Coral
        grad.setColorAt(1.0, QColor("#e11d48"))  # Crimson
        painter.setPen(QPen(grad, pen_w * 0.95, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)

        hand = QPainterPath()
        # Wrist bottom
        hand.moveTo(s * 0.34, s * 0.82)
        # Left wrist up to thumb base
        hand.lineTo(s * 0.28, s * 0.70)
        # Thumb sticking out left
        hand.lineTo(s * 0.20, s * 0.54)
        hand.arcTo(QRectF(s * 0.16, s * 0.46, s * 0.12, s * 0.12), 180, 180)
        hand.lineTo(s * 0.34, s * 0.54)
        # Index finger
        hand.lineTo(s * 0.34, s * 0.24)
        hand.arcTo(QRectF(s * 0.34, s * 0.18, s * 0.09, s * 0.12), 180, 180)
        hand.lineTo(s * 0.43, s * 0.36)
        # Middle finger (tallest)
        hand.lineTo(s * 0.44, s * 0.20)
        hand.arcTo(QRectF(s * 0.44, s * 0.14, s * 0.09, s * 0.12), 180, 180)
        hand.lineTo(s * 0.53, s * 0.36)
        # Ring finger
        hand.lineTo(s * 0.54, s * 0.23)
        hand.arcTo(QRectF(s * 0.54, s * 0.17, s * 0.09, s * 0.12), 180, 180)
        hand.lineTo(s * 0.63, s * 0.40)
        # Pinky finger
        hand.lineTo(s * 0.64, s * 0.32)
        hand.arcTo(QRectF(s * 0.64, s * 0.26, s * 0.09, s * 0.12), 180, 180)
        hand.lineTo(s * 0.73, s * 0.64)
        # Right wrist edge
        hand.lineTo(s * 0.66, s * 0.82)
        hand.closeSubpath()
        painter.drawPath(hand)

    elif name in ("delete", "trash"):
        # Wastebasket outline with Crimson -> Rose gradient
        grad = QLinearGradient(cx, s * 0.20, cx, s * 0.80)
        grad.setColorAt(0.0, QColor("#f43f5e"))  # Crimson
        grad.setColorAt(1.0, QColor("#be123c"))  # Rose
        painter.setPen(QPen(grad, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)

        # Top lid bar
        painter.drawLine(QPointF(s * 0.22, s * 0.32), QPointF(s * 0.78, s * 0.32))
        # Lid handle
        h = QPainterPath()
        h.moveTo(s * 0.40, s * 0.32)
        h.lineTo(s * 0.40, s * 0.22)
        h.lineTo(s * 0.60, s * 0.22)
        h.lineTo(s * 0.60, s * 0.32)
        painter.drawPath(h)
        # Body
        body = QPainterPath()
        body.moveTo(s * 0.28, s * 0.32)
        body.lineTo(s * 0.33, s * 0.78)
        body.lineTo(s * 0.67, s * 0.78)
        body.lineTo(s * 0.72, s * 0.32)
        painter.drawPath(body)
        # Two inner ribs
        painter.drawLine(QPointF(s * 0.43, s * 0.42), QPointF(s * 0.43, s * 0.68))
        painter.drawLine(QPointF(s * 0.57, s * 0.42), QPointF(s * 0.57, s * 0.68))

    elif name in ("clear_completed", "clear"):
        # Wastebasket with checkmark across front with Orchid -> Violet gradient
        grad = QLinearGradient(cx, s * 0.18, cx, s * 0.80)
        grad.setColorAt(0.0, QColor("#d946ef"))  # Orchid
        grad.setColorAt(1.0, QColor("#8b5cf6"))  # Violet
        painter.setPen(QPen(grad, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)

        # Top lid bar
        painter.drawLine(QPointF(s * 0.22, s * 0.32), QPointF(s * 0.78, s * 0.32))
        # Lid handle
        h = QPainterPath()
        h.moveTo(s * 0.40, s * 0.32)
        h.lineTo(s * 0.40, s * 0.22)
        h.lineTo(s * 0.60, s * 0.22)
        h.lineTo(s * 0.60, s * 0.32)
        painter.drawPath(h)
        # Body
        body = QPainterPath()
        body.moveTo(s * 0.28, s * 0.32)
        body.lineTo(s * 0.33, s * 0.78)
        body.lineTo(s * 0.67, s * 0.78)
        body.lineTo(s * 0.72, s * 0.32)
        painter.drawPath(body)
        # Checkmark across body
        chk = QPainterPath()
        chk.moveTo(s * 0.32, s * 0.46)
        chk.lineTo(s * 0.46, s * 0.62)
        chk.lineTo(s * 0.70, s * 0.38)
        painter.drawPath(chk)

    elif name in ("options", "settings", "configure"):
        # 8-pointed gear/cog with round inner hole with Peach/Coral -> Soft Purple gradient
        grad = QLinearGradient(cx, s * 0.14, cx, s * 0.86)
        grad.setColorAt(0.0, QColor("#fb923c"))  # Coral/Peach
        grad.setColorAt(1.0, QColor("#a855f7"))  # Soft Purple
        painter.setPen(QPen(grad, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)

        gear = QPainterPath()
        teeth = 8
        r_out, r_in = s * 0.36, s * 0.26
        for i in range(teeth * 2):
            angle = math.radians(i * (360 / (teeth * 2)) - 22.5)
            r = r_out if i % 2 == 0 else r_in
            x = cx + r * math.cos(angle)
            y = cy + r * math.sin(angle)
            if i == 0: gear.moveTo(x, y)
            else: gear.lineTo(x, y)
        gear.closeSubpath()
        painter.drawPath(gear)
        # Center circle hole
        painter.drawEllipse(QRectF(cx - s * 0.12, cy - s * 0.12, s * 0.24, s * 0.24))

    elif name in ("extensions", "extension"):
        # Puzzle piece with top and right connector tabs with Royal Blue -> Indigo gradient
        grad = QLinearGradient(s * 0.20, s * 0.20, s * 0.80, s * 0.80)
        grad.setColorAt(0.0, QColor("#3b82f6"))  # Royal Blue
        grad.setColorAt(1.0, QColor("#818cf8"))  # Indigo
        painter.setPen(QPen(grad, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)

        pz = QPainterPath()
        # Top-left corner
        pz.moveTo(s * 0.24, s * 0.32)
        # Top edge with tab
        pz.lineTo(s * 0.42, s * 0.32)
        pz.lineTo(s * 0.42, s * 0.20)
        pz.lineTo(s * 0.58, s * 0.20)
        pz.lineTo(s * 0.58, s * 0.32)
        pz.lineTo(s * 0.72, s * 0.32)
        # Right edge with tab
        pz.lineTo(s * 0.72, s * 0.44)
        pz.lineTo(s * 0.84, s * 0.44)
        pz.lineTo(s * 0.84, s * 0.60)
        pz.lineTo(s * 0.72, s * 0.60)
        pz.lineTo(s * 0.72, s * 0.76)
        # Bottom edge
        pz.lineTo(s * 0.24, s * 0.76)
        # Left edge
        pz.closeSubpath()
        painter.drawPath(pz)

    elif name == "scheduler":
        # Twin-bell alarm clock with bells and clock hands with Coral-pink -> Amber-orange gradient
        grad = QLinearGradient(s * 0.20, s * 0.16, s * 0.80, s * 0.84)
        grad.setColorAt(0.0, QColor("#f43f5e"))  # Coral-pink
        grad.setColorAt(1.0, QColor("#f97316"))  # Amber-orange
        painter.setPen(QPen(grad, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)

        # Clock dial
        painter.drawEllipse(QRectF(s * 0.22, s * 0.24, s * 0.56, s * 0.56))

        # Twin bells at top
        painter.drawLine(QPointF(s * 0.24, s * 0.28), QPointF(s * 0.33, s * 0.18))
        painter.drawLine(QPointF(s * 0.76, s * 0.28), QPointF(s * 0.67, s * 0.18))

        # Clock hands at 12:20 (vertical hour hand, down-right minute hand)
        clock_cx, clock_cy = s * 0.50, s * 0.52
        painter.drawLine(QPointF(clock_cx, clock_cy), QPointF(clock_cx, clock_cy - s * 0.17))
        painter.drawLine(QPointF(clock_cx, clock_cy), QPointF(clock_cx + s * 0.13, clock_cy + s * 0.09))

    elif name == "start_queue":
        # Stacked tray card with downward arrow with Sky Blue -> Mint Teal gradient
        grad = QLinearGradient(s * 0.20, s * 0.20, s * 0.80, s * 0.80)
        grad.setColorAt(0.0, QColor("#38bdf8"))  # Sky Blue
        grad.setColorAt(1.0, QColor("#14b8a6"))  # Mint Teal
        painter.setPen(QPen(grad, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)

        # Back stacked card outline
        back = QPainterPath()
        back.moveTo(s * 0.68, s * 0.30)
        back.lineTo(s * 0.80, s * 0.30)
        back.lineTo(s * 0.80, s * 0.74)
        back.lineTo(s * 0.36, s * 0.74)
        back.lineTo(s * 0.36, s * 0.64)
        painter.drawPath(back)

        # Front card
        front = QRectF(s * 0.20, s * 0.20, s * 0.48, s * 0.44)
        painter.drawRoundedRect(front, s * 0.08, s * 0.08)

        # Down arrow inside front card
        f_cx = front.center().x()
        painter.drawLine(QPointF(f_cx, s * 0.28), QPointF(f_cx, s * 0.52))
        arr = QPainterPath()
        arr.moveTo(f_cx - s * 0.10, s * 0.44)
        arr.lineTo(f_cx, s * 0.54)
        arr.lineTo(f_cx + s * 0.10, s * 0.44)
        painter.drawPath(arr)

    elif name in ("stop_queue", "pause_queue"):
        # Stacked queue tray card with stop square with Violet -> Magenta gradient
        grad = QLinearGradient(s * 0.20, s * 0.20, s * 0.80, s * 0.80)
        grad.setColorAt(0.0, QColor("#a855f7"))  # Violet
        grad.setColorAt(1.0, QColor("#ec4899"))  # Magenta
        painter.setPen(QPen(grad, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)

        # Back stacked card outline
        back = QPainterPath()
        back.moveTo(s * 0.68, s * 0.30)
        back.lineTo(s * 0.80, s * 0.30)
        back.lineTo(s * 0.80, s * 0.74)
        back.lineTo(s * 0.36, s * 0.74)
        back.lineTo(s * 0.36, s * 0.64)
        painter.drawPath(back)

        # Front card
        front = QRectF(s * 0.20, s * 0.20, s * 0.48, s * 0.44)
        painter.drawRoundedRect(front, s * 0.08, s * 0.08)

        # Stop square inside front card
        f_cx, f_cy = front.center().x(), front.center().y()
        painter.drawRoundedRect(QRectF(f_cx - s * 0.09, f_cy - s * 0.09, s * 0.18, s * 0.18), 2, 2)

    elif name in ("speed_limit", "bandwidth", "connections"):
        # Speedometer dial gauge with tick marks with Emerald -> Sky Blue gradient
        grad = QLinearGradient(s * 0.20, cy, s * 0.80, cy)
        grad.setColorAt(0.0, QColor("#34d399"))  # Emerald
        grad.setColorAt(1.0, QColor("#38bdf8"))  # Sky Blue
        painter.setPen(QPen(grad, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)

        # Gauge arc
        dial = QRectF(s * 0.20, s * 0.22, s * 0.60, s * 0.60)
        painter.drawArc(dial, 0 * 16, 180 * 16)

        # Center hub
        hub_y = cy + s * 0.08
        painter.drawEllipse(QRectF(cx - s * 0.06, hub_y - s * 0.06, s * 0.12, s * 0.12))

        # Needle pointing up-right (~10-11 o'clock)
        painter.drawLine(QPointF(cx, hub_y), QPointF(cx + s * 0.16, hub_y - s * 0.18))

        # Radial ticks
        painter.drawLine(QPointF(cx, s * 0.22), QPointF(cx, s * 0.29))
        painter.drawLine(QPointF(s * 0.26, s * 0.34), QPointF(s * 0.32, s * 0.39))
        painter.drawLine(QPointF(s * 0.74, s * 0.34), QPointF(s * 0.68, s * 0.39))

    elif name in ("media_downloader", "media"):
        # Display monitor screen + play triangle with Cyan -> Violet gradient
        grad = QLinearGradient(s * 0.20, s * 0.20, s * 0.80, s * 0.80)
        grad.setColorAt(0.0, QColor("#06b6d4"))  # Cyan
        grad.setColorAt(1.0, QColor("#8b5cf6"))  # Violet
        painter.setPen(QPen(grad, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)

        # Screen
        rect = QRectF(s * 0.18, s * 0.22, s * 0.64, s * 0.44)
        painter.drawRoundedRect(rect, 4, 4)
        # Stand
        painter.drawLine(QPointF(s * 0.40, s * 0.76), QPointF(s * 0.60, s * 0.76))
        painter.drawLine(QPointF(s * 0.50, s * 0.66), QPointF(s * 0.50, s * 0.76))
        # Play Triangle inside screen
        play = QPainterPath()
        play.moveTo(s * 0.44, s * 0.34)
        play.lineTo(s * 0.60, s * 0.44)
        play.lineTo(s * 0.44, s * 0.54)
        play.closeSubpath()
        painter.drawPath(play)

    elif name in ("grabber", "site_grabber"):
        # Web globe with download chevron with Sky Blue -> Violet gradient
        grad = QLinearGradient(s * 0.20, s * 0.20, s * 0.80, s * 0.80)
        grad.setColorAt(0.0, QColor("#38bdf8"))  # Sky Blue
        grad.setColorAt(1.0, QColor("#a855f7"))  # Violet
        painter.setPen(QPen(grad, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)

        # Globe outer circle
        painter.drawEllipse(QRectF(s * 0.18, s * 0.18, s * 0.64, s * 0.64))
        # Equator
        painter.drawLine(QPointF(s * 0.18, cy), QPointF(s * 0.82, cy))
        # Central meridian ellipse
        painter.drawEllipse(QRectF(s * 0.34, s * 0.18, s * 0.32, s * 0.64))

    elif name in ("open_folder", "folder"):
        # Tabbed folder outline with Amber -> Gold gradient
        grad = QLinearGradient(s * 0.18, s * 0.26, s * 0.82, s * 0.76)
        grad.setColorAt(0.0, QColor("#f59e0b"))  # Amber
        grad.setColorAt(1.0, QColor("#fbbf24"))  # Gold
        painter.setPen(QPen(grad, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)

        f = QPainterPath()
        f.moveTo(s * 0.18, s * 0.30)
        f.lineTo(s * 0.40, s * 0.30)
        f.lineTo(s * 0.48, s * 0.38)
        f.lineTo(s * 0.82, s * 0.38)
        f.lineTo(s * 0.82, s * 0.74)
        f.lineTo(s * 0.18, s * 0.74)
        f.closeSubpath()
        painter.drawPath(f)

    elif name in ("exit", "quit"):
        # Power arc + vertical switch line with Coral -> Crimson gradient
        grad = QLinearGradient(cx, s * 0.16, cx, s * 0.84)
        grad.setColorAt(0.0, QColor("#f87171"))  # Coral
        grad.setColorAt(1.0, QColor("#ef4444"))  # Crimson
        painter.setPen(QPen(grad, pen_w * 1.1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.GlobalColor.transparent)

        painter.drawArc(QRectF(s * 0.20, s * 0.20, s * 0.60, s * 0.60), 45 * 16, 270 * 16)
        painter.drawLine(QPointF(cx, s * 0.16), QPointF(cx, s * 0.48))

    elif name in ("redownload", "refresh"):
        # Refresh arrows with Emerald -> Cyan gradient
        grad = QLinearGradient(s * 0.20, s * 0.20, s * 0.80, s * 0.80)
        grad.setColorAt(0.0, QColor("#10b981"))
        grad.setColorAt(1.0, QColor("#06b6d4"))
        painter.setPen(QPen(grad, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.GlobalColor.transparent)

        painter.drawArc(QRectF(s * 0.20, s * 0.20, s * 0.60, s * 0.60), 30 * 16, 120 * 16)
        painter.drawArc(QRectF(s * 0.20, s * 0.20, s * 0.60, s * 0.60), 210 * 16, 120 * 16)
        # Arrowheads
        a1 = QPainterPath()
        a1.moveTo(s * 0.64, s * 0.22)
        a1.lineTo(s * 0.74, s * 0.28)
        a1.lineTo(s * 0.64, s * 0.34)
        painter.drawPath(a1)
        a2 = QPainterPath()
        a2.moveTo(s * 0.36, s * 0.78)
        a2.lineTo(s * 0.26, s * 0.72)
        a2.lineTo(s * 0.36, s * 0.66)
        painter.drawPath(a2)

    elif name in ("show_hide", "window"):
        # Dual overlapping windows with Sky Blue -> Teal gradient
        grad = QLinearGradient(s * 0.18, s * 0.20, s * 0.82, s * 0.76)
        grad.setColorAt(0.0, QColor("#38bdf8"))
        grad.setColorAt(1.0, QColor("#2dd4bf"))
        painter.setPen(QPen(grad, pen_w * 0.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.setBrush(Qt.GlobalColor.transparent)

        w1 = QRectF(s * 0.18, s * 0.28, s * 0.48, s * 0.48)
        w2 = QRectF(s * 0.34, s * 0.20, s * 0.48, s * 0.48)
        painter.drawRoundedRect(w2, 3, 3)
        painter.drawRoundedRect(w1, 3, 3)

    elif name == "all_downloads":
        # Inbox / download tray + downward arrow with Sky Blue -> Mint Teal gradient
        grad = QLinearGradient(s * 0.20, s * 0.20, s * 0.80, s * 0.80)
        grad.setColorAt(0.0, QColor("#38bdf8"))  # Sky Blue
        grad.setColorAt(1.0, QColor("#2dd4bf"))  # Mint Teal
        painter.setPen(QPen(grad, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)

        # Tray path
        tray = QPainterPath()
        tray.moveTo(s * 0.18, s * 0.42)
        tray.lineTo(s * 0.18, s * 0.76)
        tray.lineTo(s * 0.82, s * 0.76)
        tray.lineTo(s * 0.82, s * 0.42)
        painter.drawPath(tray)

        # Center arrow down
        painter.drawLine(QPointF(cx, s * 0.20), QPointF(cx, s * 0.54))
        arr = QPainterPath()
        arr.moveTo(cx - s * 0.13, s * 0.43)
        arr.lineTo(cx, s * 0.56)
        arr.lineTo(cx + s * 0.13, s * 0.43)
        painter.drawPath(arr)

    elif name in ("compressed", "zip", "rar", "tar", "7z"):
        # Archive container box with zipper teeth in Amber -> Coral gradient
        grad = QLinearGradient(s * 0.20, s * 0.20, s * 0.80, s * 0.80)
        grad.setColorAt(0.0, QColor("#f59e0b"))  # Amber
        grad.setColorAt(1.0, QColor("#fb923c"))  # Coral orange
        painter.setPen(QPen(grad, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)

        box = QRectF(s * 0.20, s * 0.20, s * 0.60, s * 0.60)
        painter.drawRoundedRect(box, s * 0.08, s * 0.08)

        # Center zip teeth
        painter.drawLine(QPointF(cx, s * 0.20), QPointF(cx, s * 0.54))
        painter.setPen(QPen(grad, pen_w * 0.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for yp in [0.28, 0.36, 0.44]:
            painter.drawLine(QPointF(cx - s * 0.07, s * yp), QPointF(cx + s * 0.07, s * yp))
        # Zip pull tag
        painter.setBrush(QColor(245, 158, 11, 40))
        painter.drawRoundedRect(QRectF(cx - s * 0.06, s * 0.54, s * 0.12, s * 0.16), 2, 2)

    elif name in ("documents", "doc", "pdf", "txt"):
        # Document sheet with folded corner in Sky Blue -> Cyan gradient
        grad = QLinearGradient(s * 0.20, s * 0.18, s * 0.80, s * 0.82)
        grad.setColorAt(0.0, QColor("#38bdf8"))  # Sky Blue
        grad.setColorAt(1.0, QColor("#06b6d4"))  # Cyan
        painter.setPen(QPen(grad, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)

        doc = QPainterPath()
        doc.moveTo(s * 0.24, s * 0.18)
        doc.lineTo(s * 0.56, s * 0.18)
        doc.lineTo(s * 0.76, s * 0.38)
        doc.lineTo(s * 0.76, s * 0.82)
        doc.lineTo(s * 0.24, s * 0.82)
        doc.closeSubpath()
        painter.drawPath(doc)

        # Corner fold
        fold = QPainterPath()
        fold.moveTo(s * 0.56, s * 0.18)
        fold.lineTo(s * 0.56, s * 0.38)
        fold.lineTo(s * 0.76, s * 0.38)
        painter.drawPath(fold)

        # Horizontal text lines
        painter.setPen(QPen(grad, pen_w * 0.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.34, s * 0.52), QPointF(s * 0.66, s * 0.52))
        painter.drawLine(QPointF(s * 0.34, s * 0.64), QPointF(s * 0.56, s * 0.64))

    elif name in ("music", "audio", "mp3", "flac"):
        # Dual beamed musical eighth notes in Violet -> Magenta gradient
        grad = QLinearGradient(s * 0.20, s * 0.20, s * 0.80, s * 0.80)
        grad.setColorAt(0.0, QColor("#a855f7"))  # Violet
        grad.setColorAt(1.0, QColor("#ec4899"))  # Magenta
        painter.setPen(QPen(grad, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)

        # Note heads
        painter.drawEllipse(QRectF(s * 0.22, s * 0.58, s * 0.22, s * 0.18))
        painter.drawEllipse(QRectF(s * 0.56, s * 0.48, s * 0.22, s * 0.18))

        # Vertical stems
        painter.drawLine(QPointF(s * 0.44, s * 0.66), QPointF(s * 0.44, s * 0.24))
        painter.drawLine(QPointF(s * 0.78, s * 0.56), QPointF(s * 0.78, s * 0.18))

        # Top connecting beam
        painter.setPen(QPen(grad, pen_w * 1.3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.44, s * 0.24), QPointF(s * 0.78, s * 0.18))

    elif name in ("programs", "app", "exe", "msi", "appimage", "flatpak"):
        # App window container in Emerald -> Teal gradient
        grad = QLinearGradient(s * 0.20, s * 0.20, s * 0.80, s * 0.80)
        grad.setColorAt(0.0, QColor("#10b981"))  # Emerald
        grad.setColorAt(1.0, QColor("#14b8a6"))  # Teal
        painter.setPen(QPen(grad, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)

        app_w = QRectF(s * 0.20, s * 0.22, s * 0.60, s * 0.56)
        painter.drawRoundedRect(app_w, s * 0.08, s * 0.08)

        # Title bar line
        painter.drawLine(QPointF(s * 0.20, s * 0.38), QPointF(s * 0.80, s * 0.38))

        # Window dots
        painter.drawEllipse(QRectF(s * 0.28, s * 0.28, s * 0.04, s * 0.04))
        painter.drawEllipse(QRectF(s * 0.36, s * 0.28, s * 0.04, s * 0.04))

        # Terminal prompt chevron inside
        chv = QPainterPath()
        chv.moveTo(s * 0.32, s * 0.48)
        chv.lineTo(s * 0.42, s * 0.56)
        chv.lineTo(s * 0.32, s * 0.64)
        painter.drawPath(chv)
        painter.drawLine(QPointF(s * 0.46, s * 0.64), QPointF(s * 0.62, s * 0.64))

    elif name in ("video", "movie", "mp4", "mkv", "webm"):
        # Cinema display frame with play triangle in Cyan -> Indigo gradient
        grad = QLinearGradient(s * 0.20, s * 0.20, s * 0.80, s * 0.80)
        grad.setColorAt(0.0, QColor("#06b6d4"))  # Cyan
        grad.setColorAt(1.0, QColor("#6366f1"))  # Indigo
        painter.setPen(QPen(grad, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)

        v_rect = QRectF(s * 0.18, s * 0.24, s * 0.64, s * 0.52)
        painter.drawRoundedRect(v_rect, s * 0.08, s * 0.08)

        # Play triangle
        vp = QPainterPath()
        vp.moveTo(s * 0.44, s * 0.38)
        vp.lineTo(s * 0.62, s * 0.50)
        vp.lineTo(s * 0.44, s * 0.62)
        vp.closeSubpath()
        painter.drawPath(vp)

    elif name == "unfinished":
        # In-progress circular clock dial in Amber -> Coral-orange gradient
        grad = QLinearGradient(s * 0.20, s * 0.20, s * 0.80, s * 0.80)
        grad.setColorAt(0.0, QColor("#f59e0b"))  # Amber
        grad.setColorAt(1.0, QColor("#f97316"))  # Coral orange
        painter.setPen(QPen(grad, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)

        painter.drawEllipse(QRectF(s * 0.20, s * 0.20, s * 0.60, s * 0.60))
        # Clock hands at 3:00 / in progress
        painter.drawLine(QPointF(cx, cy), QPointF(cx, cy - s * 0.18))
        painter.drawLine(QPointF(cx, cy), QPointF(cx + s * 0.16, cy))

    elif name == "finished":
        # Checkmark badge circle in Emerald -> Mint gradient
        grad = QLinearGradient(s * 0.20, s * 0.20, s * 0.80, s * 0.80)
        grad.setColorAt(0.0, QColor("#10b981"))  # Emerald
        grad.setColorAt(1.0, QColor("#34d399"))  # Mint
        painter.setPen(QPen(grad, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)

        painter.drawEllipse(QRectF(s * 0.18, s * 0.18, s * 0.64, s * 0.64))
        chk = QPainterPath()
        chk.moveTo(s * 0.34, s * 0.50)
        chk.lineTo(s * 0.46, s * 0.62)
        chk.lineTo(s * 0.68, s * 0.38)
        painter.drawPath(chk)

    elif name in ("queues", "queue"):
        # Stacked queue cards in Violet -> Indigo gradient
        grad = QLinearGradient(s * 0.20, s * 0.20, s * 0.80, s * 0.80)
        grad.setColorAt(0.0, QColor("#8b5cf6"))  # Violet
        grad.setColorAt(1.0, QColor("#6366f1"))  # Indigo
        painter.setPen(QPen(grad, pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(Qt.GlobalColor.transparent)

        # Back card
        back = QPainterPath()
        back.moveTo(s * 0.32, s * 0.24)
        back.lineTo(s * 0.78, s * 0.24)
        back.lineTo(s * 0.78, s * 0.68)
        painter.drawPath(back)

        # Front card
        front = QRectF(s * 0.22, s * 0.32, s * 0.56, s * 0.48)
        painter.drawRoundedRect(front, s * 0.08, s * 0.08)

        # Inner horizontal queue lines
        painter.setPen(QPen(grad, pen_w * 0.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(s * 0.32, s * 0.48), QPointF(s * 0.68, s * 0.48))
        painter.drawLine(QPointF(s * 0.32, s * 0.62), QPointF(s * 0.56, s * 0.62))

    else:
        # Fallback to standard monochrome vector drawing
        from ui.icons import draw_icon_path
        painter.setPen(QPen(QColor("#d4d4d4"), pen_w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        draw_icon_path(painter, name, int(size))


def get_chroma_icon(name: str, size: int = 24) -> QIcon:
    """
    Renders a crisp, high-DPI Chroma vector stroke icon with vibrant linear gradients.
    Toolbar actions feature glowing gradient geometry; disabled actions render in muted gray.
    """
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    draw_chroma_icon_path(painter, name, size * 2)
    painter.end()

    # Muted disabled state matching screenshot
    disabled_pixmap = QPixmap(pixmap.size())
    disabled_pixmap.fill(Qt.GlobalColor.transparent)
    p = QPainter(disabled_pixmap)
    p.setOpacity(0.35)
    p.drawPixmap(0, 0, pixmap)
    p.end()

    icon = QIcon()
    icon.addPixmap(pixmap, QIcon.Mode.Normal, QIcon.State.Off)
    icon.addPixmap(pixmap, QIcon.Mode.Normal, QIcon.State.On)
    icon.addPixmap(pixmap, QIcon.Mode.Active, QIcon.State.Off)
    icon.addPixmap(pixmap, QIcon.Mode.Active, QIcon.State.On)
    icon.addPixmap(pixmap, QIcon.Mode.Selected, QIcon.State.Off)
    icon.addPixmap(pixmap, QIcon.Mode.Selected, QIcon.State.On)
    icon.addPixmap(disabled_pixmap, QIcon.Mode.Disabled, QIcon.State.Off)
    icon.addPixmap(disabled_pixmap, QIcon.Mode.Disabled, QIcon.State.On)
    return icon




