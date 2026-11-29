"""Reusable SCADA widgets: LED, KPI card, image conversion and the animated toll lane."""

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QFont, QImage, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

import engine as eng

C_BG = "#1e2329"
C_PANEL = "#272d35"
C_TEXT = "#e6e6e6"
C_MUTED = "#9aa4b1"
C_GREEN = "#3ecf6a"
C_RED = "#e5484d"
C_AMBER = "#f5a524"
C_BLUE = "#3b8bd4"


def pil_to_pixmap(image):
    rgb = image.convert("RGB")
    data = rgb.tobytes()
    qimg = QImage(data, rgb.width, rgb.height, 3 * rgb.width, QImage.Format.Format_RGB888)
    return QPixmap.fromImage(qimg.copy())


class Led(QWidget):
    def __init__(self, color_on=C_GREEN, size=16, parent=None):
        super().__init__(parent)
        self.on = False
        self.color_on = QColor(color_on)
        self.setFixedSize(size, size)

    def set(self, on, color=None):
        if color:
            self.color_on = QColor(color)
        if on != self.on or color:
            self.on = on
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor("#111"), 1))
        p.setBrush(self.color_on if self.on else QColor("#3a3f47"))
        p.drawEllipse(1, 1, self.width() - 2, self.height() - 2)


class KpiCard(QFrame):
    def __init__(self, title, value="-", parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        self.title = QLabel(title)
        self.title.setStyleSheet(f"color:{C_MUTED}; font-size:12px;")
        self.value = QLabel(value)
        self.value.setStyleSheet(f"color:{C_TEXT}; font-size:22px; font-weight:600;")
        lay.addWidget(self.title)
        lay.addWidget(self.value)

    def set(self, text, color=None):
        self.value.setText(text)
        if color:
            self.value.setStyleSheet(f"color:{color}; font-size:22px; font-weight:600;")


class LaneView(QWidget):
    """Side view of the toll lane: vehicle, sensors, camera, barrier, traffic light, booth."""

    def __init__(self, engine, compact=False, parent=None):
        super().__init__(parent)
        self.engine = engine
        self.compact = compact
        self.setMinimumHeight(220 if compact else 420)
        self._pix_cache = (None, None)

    def _vehicle_pixmap(self, image, height):
        if self._pix_cache[0] is not image:
            self._pix_cache = (image, pil_to_pixmap(image))
        return self._pix_cache[1].scaledToHeight(height, Qt.TransformationMode.SmoothTransformation)

    def paintEvent(self, _):
        e = self.engine
        c, i, o = e.ctrl, e.ctrl.inputs, e.ctrl.outputs
        W, H = self.width(), self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(0, 0, W, H, QColor("#20262e"))

        def X(frac):
            return frac * W

        ground = H * 0.78
        # sky / road
        p.fillRect(QRectF(0, ground, W, H - ground), QColor("#3a3f47"))
        p.setPen(QPen(QColor("#d9d9d9"), 2, Qt.PenStyle.DashLine))
        p.drawLine(QPointF(0, ground + (H - ground) / 2), QPointF(W, ground + (H - ground) / 2))

        # induction loops
        for frac, active, name in ((eng.X_STOP, i.entry_sensor, "Entry loop"),
                                   ((eng.X_EXIT_ON + eng.X_EXIT_OFF) / 2, i.exit_sensor,
                                    "Exit loop")):
            col = QColor(C_AMBER) if active else QColor("#5a606a")
            p.setPen(QPen(col, 3))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(QRectF(X(frac) - 30, ground + 4, 60, 10))
            if not self.compact:
                p.setPen(QColor(C_MUTED))
                p.setFont(QFont("Segoe UI", 8))
                p.drawText(QRectF(X(frac) - 40, ground + 16, 80, 16),
                           Qt.AlignmentFlag.AlignCenter, name)

        # booth with display
        bx, bw, bh = X(0.67), W * 0.16, H * 0.42
        p.setPen(QPen(QColor("#555"), 1))
        p.setBrush(QColor("#4b5563"))
        p.drawRect(QRectF(bx, ground - bh, bw, bh))
        p.setBrush(QColor("#0b1d12"))
        disp = QRectF(bx + 6, ground - bh + 8, bw - 12, bh * 0.38)
        p.drawRect(disp)
        p.setPen(QColor("#7CFC9A"))
        p.setFont(QFont("Consolas", 8 if self.compact else 9))
        p.drawText(disp.adjusted(4, 2, -4, -2),
                   Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                   o.display_text.replace(" | ", "\n"))

        # camera pole and view cone
        cx, cy = X(eng.X_STOP) - 70, ground - H * 0.62
        p.setPen(QPen(QColor("#8b95a1"), 4))
        p.drawLine(QPointF(cx, ground), QPointF(cx, cy))
        p.setBrush(QColor("#cfd6de"))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRect(QRectF(cx - 4, cy - 8, 26, 14))
        if c.state in (eng.State.CLASSIFYING, eng.State.MANUAL_CHECK,
                       eng.State.AWAITING_PAYMENT):
            p.setBrush(QColor(59, 139, 212, 60))
            p.drawPolygon([QPointF(cx + 22, cy), QPointF(X(eng.X_STOP) + 60, ground),
                           QPointF(X(eng.X_STOP) - 40, ground)])

        # vehicle
        if e.vehicle is not None:
            vh = int(H * (0.30 if self.compact else 0.34))
            pix = self._vehicle_pixmap(e.vehicle["image"], vh)
            vx = X(e.vehicle["x"]) - pix.width() / 2
            p.drawPixmap(int(vx), int(ground - vh), pix)
            if c.current is not None and e.vehicle["phase"] != "APPROACH":
                tag = f"{c.current.short_name}  {c.current.fee:.0f} EUR"
                p.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
                p.setPen(QColor(C_TEXT))
                p.drawText(QRectF(vx - 20, ground - vh - 22, pix.width() + 40, 18),
                           Qt.AlignmentFlag.AlignCenter, tag)

        # barrier post and arm (motion element)
        px, py = X(eng.X_BARRIER), ground - H * 0.20
        p.setBrush(QColor("#d1d5db"))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRect(QRectF(px - 8, py, 16, ground - py))
        p.save()
        p.translate(px, py + 6)
        p.rotate(-o.barrier_angle)               # 0 deg = closed (horizontal), 90 deg = open
        arm = W * 0.13
        p.setBrush(QColor("#f2f2f2"))
        p.drawRect(QRectF(0, -5, arm, 10))
        p.setBrush(QColor(C_RED))
        for k in range(1, 6, 2):
            p.drawRect(QRectF(arm * k / 6, -5, arm / 6, 10))
        p.restore()

        # traffic light
        tx, ty = bx + bw - 32, ground - bh - 54
        p.setPen(QPen(QColor("#8b95a1"), 4))
        p.drawLine(QPointF(tx + 11, ground - bh), QPointF(tx + 11, ty + 48))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#111"))
        p.drawRoundedRect(QRectF(tx, ty, 22, 48), 4, 4)
        p.setBrush(QColor(C_RED) if o.traffic_light == "RED" else QColor("#3a1416"))
        p.drawEllipse(QRectF(tx + 4, ty + 4, 14, 14))
        p.setBrush(QColor(C_GREEN) if o.traffic_light == "GREEN" else QColor("#12301c"))
        p.drawEllipse(QRectF(tx + 4, ty + 28, 14, 14))

        # lane signal and state banner
        p.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        if o.lane_signal:
            col = C_AMBER if o.lane_signal == "HEAVY" else C_BLUE
            p.setPen(QColor(col))
            p.drawText(QRectF(X(0.75), ground - H * 0.62, W * 0.24, 20),
                       Qt.AlignmentFlag.AlignRight, f"LANE: {o.lane_signal}  >>")
        p.setPen(QColor(C_RED if c.state == eng.State.EMERGENCY_STOP else C_TEXT))
        p.drawText(QRectF(10, 8, W - 20, 20), Qt.AlignmentFlag.AlignLeft,
                   f"State: {c.state.value}")
        p.setPen(QColor(C_MUTED))
        p.setFont(QFont("Segoe UI", 9))
        p.drawText(QRectF(10, 8, W - 20, 20), Qt.AlignmentFlag.AlignRight,
                   f"Barrier {o.barrier_angle:4.0f} deg | motor {o.barrier_motor}")
