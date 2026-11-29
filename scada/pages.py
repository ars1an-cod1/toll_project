"""The SCADA windows (pages). Each page has refresh(), called after every PLC scan."""

import csv
from datetime import datetime

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPixmap
from PyQt6.QtWidgets import (QButtonGroup, QComboBox, QGridLayout, QGroupBox,
                             QHBoxLayout, QHeaderView, QLabel, QListWidget, QMessageBox,
                             QProgressBar, QPushButton, QRadioButton, QScrollArea,
                             QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

import engine as eng
from toll_config import CATEGORY_NAME, SHORT_NAME
from widgets import (C_AMBER, C_BLUE, C_GREEN, C_MUTED, C_RED, C_TEXT, KpiCard, LaneView,
                     Led, pil_to_pixmap)


def title(text):
    lbl = QLabel(text)
    lbl.setStyleSheet(f"color:{C_TEXT}; font-size:20px; font-weight:600; padding:4px 0 8px 0;")
    return lbl


def item(text, color=None, bold=False):
    it = QTableWidgetItem(str(text))
    it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
    if color:
        it.setForeground(QColor(color))
    if bold:
        f = it.font()
        f.setBold(True)
        it.setFont(f)
    return it


def table(headers):
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.verticalHeader().setVisible(False)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    t.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
    return t


# =====================================================================
# 1. MAIN WINDOW
# =====================================================================
class MainPage(QWidget):
    def __init__(self, engine):
        super().__init__()
        self.e = engine
        lay = QVBoxLayout(self)
        lay.addWidget(title("Toll Booth - Main Window"))

        # control panel
        ctl = QHBoxLayout()
        self.rb_auto, self.rb_manual = QRadioButton("AUTO"), QRadioButton("MANUAL")
        self.rb_auto.setChecked(True)
        grp = QButtonGroup(self)
        grp.addButton(self.rb_auto)
        grp.addButton(self.rb_manual)
        self.rb_auto.toggled.connect(lambda on: self.e.set_mode("AUTO" if on else "MANUAL"))
        self.btn_start = QPushButton("Start")
        self.btn_stop = QPushButton("Stop")
        self.btn_new = QPushButton("New vehicle")
        self.btn_pay = QPushButton("Pay")
        self.btn_estop = QPushButton("E-STOP")
        self.btn_estop.setObjectName("estop")
        self.btn_start.clicked.connect(self.e.start)
        self.btn_stop.clicked.connect(self.e.stop)
        self.btn_new.clicked.connect(self.e.new_vehicle)
        self.btn_pay.clicked.connect(self.e.pay)
        self.btn_estop.clicked.connect(self.e.toggle_estop)
        ctl.addWidget(QLabel("Mode:"))
        for w in (self.rb_auto, self.rb_manual, self.btn_start, self.btn_stop,
                  self.btn_new, self.btn_pay):
            ctl.addWidget(w)
        ctl.addStretch()
        ctl.addWidget(self.btn_estop)
        lay.addLayout(ctl)

        # KPI cards
        grid = QGridLayout()
        self.k_state = KpiCard("Booth state")
        self.k_run = KpiCard("System")
        self.k_veh = KpiCard("Vehicles today")
        self.k_rev = KpiCard("Revenue")
        self.k_acc = KpiCard("AI accuracy (live)")
        self.k_alarm = KpiCard("Active alarms")
        for n, k in enumerate((self.k_state, self.k_run, self.k_veh, self.k_rev,
                               self.k_acc, self.k_alarm)):
            grid.addWidget(k, 0, n)
        lay.addLayout(grid)

        # lane + last vehicle
        row = QHBoxLayout()
        self.lane = LaneView(engine, compact=True)
        row.addWidget(self.lane, 3)
        box = QGroupBox("Last vehicle")
        bl = QVBoxLayout(box)
        self.last_img = QLabel("-")
        self.last_img.setFixedHeight(130)
        self.last_img.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.last_txt = QLabel("No vehicle yet")
        self.last_txt.setWordWrap(True)
        bl.addWidget(self.last_img)
        bl.addWidget(self.last_txt)
        row.addWidget(box, 1)
        lay.addLayout(row, 1)

    def refresh(self):
        e, c = self.e, self.e.ctrl
        auto = e.mode == "AUTO"
        self.btn_new.setEnabled(not auto)
        self.btn_pay.setEnabled(not auto)
        self.btn_start.setEnabled(auto and not e.running)
        self.btn_stop.setEnabled(auto and e.running)
        self.btn_estop.setText("RELEASE E-STOP" if c.inputs.emergency_stop else "E-STOP")

        st_col = C_RED if c.state == eng.State.EMERGENCY_STOP else (
            C_AMBER if c.state == eng.State.MANUAL_CHECK else C_TEXT)
        self.k_state.set(c.state.value, st_col)
        self.k_run.set(f"{e.mode} - " + ("RUNNING" if e.running or not auto else "STOPPED"),
                       C_GREEN if (e.running or not auto) else C_MUTED)
        self.k_veh.set(str(c.stats.vehicles))
        self.k_rev.set(f"{c.stats.revenue:.2f} EUR")
        acc = e.live_accuracy()
        self.k_acc.set("-" if acc is None else f"{acc*100:.1f}%")
        n_al = len(e.active_alarms())
        self.k_alarm.set(str(n_al), C_RED if n_al else C_GREEN)
        self.lane.update()

        lv = e.last_vehicle
        if lv and getattr(self, "_last_tr", None) is not lv["transaction"]:
            self._last_tr = lv["transaction"]
            self.last_img.setPixmap(pil_to_pixmap(lv["image"]).scaledToHeight(
                120, Qt.TransformationMode.SmoothTransformation))
            tr = lv["transaction"]
            ok = "correct" if lv["ai_class"] == lv["true_class"] else "WRONG"
            self.last_txt.setText(
                f"<b>{SHORT_NAME[tr.class_name]}</b> - {CATEGORY_NAME[tr.category]}<br>"
                f"Fee: <b>{tr.fee:.2f} EUR</b> | Lane: {tr.lane}<br>"
                f"AI: {SHORT_NAME[lv['ai_class']]} ({lv['ai_confidence']*100:.1f}%) - {ok}<br>"
                f"{'Operator checked' if tr.manual else 'Automatic'} | {tr.time}")


# =====================================================================
# 2. PROCESS WINDOW 1 - TOLL LANE
# =====================================================================
class LanePage(QWidget):
    def __init__(self, engine):
        super().__init__()
        self.e = engine
        lay = QVBoxLayout(self)
        lay.addWidget(title("Process Window 1 - Toll Lane"))
        self.lane = LaneView(engine)
        lay.addWidget(self.lane, 1)

        info = QHBoxLayout()
        self.k_motor = KpiCard("Barrier motor")
        self.k_angle = KpiCard("Barrier angle")
        self.k_light = KpiCard("Traffic light")
        self.k_lane = KpiCard("Lane signal")
        self.k_disp = KpiCard("Booth display")
        for k in (self.k_motor, self.k_angle, self.k_light, self.k_lane):
            info.addWidget(k, 1)
        info.addWidget(self.k_disp, 3)
        lay.addLayout(info)

        self.angle_bar = QProgressBar()
        self.angle_bar.setRange(0, 90)
        self.angle_bar.setFormat("Barrier opening %v / 90 deg")
        lay.addWidget(self.angle_bar)

    def refresh(self):
        o = self.e.ctrl.outputs
        self.lane.update()
        self.k_motor.set(o.barrier_motor, C_AMBER if o.barrier_motor != "STOP" else C_TEXT)
        self.k_angle.set(f"{o.barrier_angle:.0f} deg")
        self.k_light.set(o.traffic_light, C_GREEN if o.traffic_light == "GREEN" else C_RED)
        self.k_lane.set(o.lane_signal or "-", C_AMBER if o.lane_signal == "HEAVY" else C_TEXT)
        self.k_disp.set(o.display_text)
        self.k_disp.value.setStyleSheet(f"color:{C_GREEN}; font-size:15px; font-family:Consolas;")
        self.angle_bar.setValue(int(o.barrier_angle))


# =====================================================================
# 3. PROCESS WINDOW 2 - AI CAMERA
# =====================================================================
class CameraPage(QWidget):
    def __init__(self, engine):
        super().__init__()
        self.e = engine
        self._shown = None
        lay = QVBoxLayout(self)
        lay.addWidget(title("Process Window 2 - AI Vehicle Recognition"))
        row = QHBoxLayout()

        cam = QGroupBox("Camera (entry loop)")
        cl = QVBoxLayout(cam)
        self.img = QLabel("Waiting for vehicle ...")
        self.img.setMinimumSize(360, 300)
        self.img.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.img.setStyleSheet("background:#111; border:1px solid #444;")
        cl.addWidget(self.img)
        row.addWidget(cam, 1)

        res = QGroupBox("Model output - TollNet CNN")
        rl = QVBoxLayout(res)
        self.big = QLabel("-")
        self.big.setStyleSheet(f"color:{C_TEXT}; font-size:26px; font-weight:700;")
        rl.addWidget(self.big)
        self.bars = []
        for _ in range(3):
            lbl = QLabel("-")
            bar = QProgressBar()
            bar.setRange(0, 1000)
            bar.setTextVisible(False)
            rl.addWidget(lbl)
            rl.addWidget(bar)
            self.bars.append((lbl, bar))
        self.details = QLabel("")
        self.details.setStyleSheet(f"color:{C_MUTED}; font-size:13px;")
        rl.addWidget(self.details)

        self.manual = QGroupBox("Operator check (confidence below 60%)")
        ml = QHBoxLayout(self.manual)
        self.combo = QComboBox()
        self.combo.addItems(self.e.base.classes)
        btn = QPushButton("Confirm class")
        btn.clicked.connect(lambda: self.e.operator_set_class(self.combo.currentText()))
        ml.addWidget(self.combo, 1)
        ml.addWidget(btn)
        rl.addWidget(self.manual)
        rl.addStretch()
        row.addWidget(res, 1)
        lay.addLayout(row, 1)

    def refresh(self):
        c = self.e.ctrl
        self.manual.setEnabled(c.state == eng.State.MANUAL_CHECK)
        self.manual.setStyleSheet(f"QGroupBox{{border:2px solid {C_AMBER};}}"
                                  if c.state == eng.State.MANUAL_CHECK else "")
        img = c.inputs.camera_image
        if img is None:
            if self._shown is not None:
                self._shown = None
                self.img.clear()
                self.img.setText("Waiting for vehicle ...")
            return
        if img is not self._shown:
            self._shown = img
            self.img.setPixmap(pil_to_pixmap(img).scaled(
                self.img.width() - 10, self.img.height() - 10,
                Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        p = c.current
        if p is None:
            return
        raw = c.ai_class
        self.big.setText(f"{SHORT_NAME[raw]}  {c.ai_confidence*100:.1f}%")
        self.big.setStyleSheet(f"color:{C_AMBER if p.needs_manual_check else C_GREEN};"
                               "font-size:26px; font-weight:700;")
        for (lbl, bar), (cls, prob) in zip(self.bars, p.top3):
            lbl.setText(f"{cls}: {prob*100:.1f}%")
            bar.setValue(int(prob * 1000))
        self.details.setText(
            f"Heavy-vehicle probability: {p.heavy_probability*100:.1f}% (threshold 50%)<br>"
            f"Decision: {p.category_name} | {p.fee:.2f} EUR | lane {p.lane}<br>"
            f"Inference time: {p.inference_ms:.1f} ms on {self.e.predictor.device}")


# =====================================================================
# 4. STATISTICS WINDOW
# =====================================================================
class StatsPage(QWidget):
    def __init__(self, engine):
        super().__init__()
        self.e = engine
        self._last_n = -1
        lay = QVBoxLayout(self)
        lay.addWidget(title("Statistics Window"))
        row = QHBoxLayout()
        self.k_veh = KpiCard("Vehicles")
        self.k_rev = KpiCard("Revenue")
        self.k_avg = KpiCard("Avg fee")
        self.k_conf = KpiCard("Avg AI confidence")
        self.k_man = KpiCard("Manual checks")
        self.k_inf = KpiCard("Avg inference")
        for k in (self.k_veh, self.k_rev, self.k_avg, self.k_conf, self.k_man, self.k_inf):
            row.addWidget(k)
        lay.addLayout(row)

        self.fig = Figure(figsize=(10, 6), dpi=85, facecolor="#1e2329")
        self.canvas = FigureCanvasQTAgg(self.fig)
        lay.addWidget(self.canvas, 1)

    def refresh(self):
        s = self.e.ctrl.stats
        if s.vehicles == self._last_n:
            return
        self._last_n = s.vehicles
        n = max(s.vehicles, 1)
        self.k_veh.set(str(s.vehicles))
        self.k_rev.set(f"{s.revenue:.2f} EUR")
        self.k_avg.set(f"{s.revenue / n:.2f} EUR")
        self.k_conf.set(f"{sum(s.confidences) / n * 100:.1f}%" if s.confidences else "-")
        self.k_man.set(f"{s.manual_checks} ({s.manual_checks / n * 100:.0f}%)")
        self.k_inf.set(f"{sum(s.inference_ms) / n:.1f} ms" if s.inference_ms else "-")
        self._plot()

    def _style(self, ax, t):
        ax.set_facecolor("#272d35")
        ax.set_title(t, color=C_TEXT, fontsize=10)
        ax.tick_params(colors=C_MUTED, labelsize=8)
        ax.yaxis.set_major_locator(MaxNLocator(integer=True))
        for sp in ax.spines.values():
            sp.set_color("#444")

    def _plot(self):
        s, classes = self.e.ctrl.stats, self.e.base.classes
        self.fig.clear()
        axs = self.fig.subplots(2, 2)

        ax = axs[0, 0]
        names = [SHORT_NAME[c] for c in classes]
        ax.bar(names, [s.per_class.get(c, 0) for c in classes], color=C_BLUE)
        self._style(ax, "Vehicles per class")
        ax.tick_params(axis="x", rotation=30)

        ax = axs[0, 1]
        cats = sorted(CATEGORY_NAME)
        from toll_config import FEE_EUR
        ax.bar([f"Cat {k}" for k in cats],
               [s.per_category.get(k, 0) * FEE_EUR[k] for k in cats], color=C_GREEN)
        self._style(ax, "Revenue per toll category (EUR)")

        ax = axs[1, 0]
        if s.confidences:
            ax.hist([v * 100 for v in s.confidences], bins=10, range=(0, 100), color=C_AMBER)
        ax.axvline(60, color=C_RED, ls="--", lw=1)
        self._style(ax, "AI confidence (%) - red line: operator threshold")

        ax = axs[1, 1]
        tx = self.e.ctrl.transactions
        if tx:
            ax.plot(range(1, len(tx) + 1), [t.inference_ms for t in tx], color=C_BLUE,
                    marker="o", ms=3)
        self._style(ax, "Inference time per vehicle (ms)")

        self.fig.tight_layout()
        self.canvas.draw_idle()


# =====================================================================
# 5. PLC SIMULATION WINDOW
# =====================================================================
class PlcPage(QWidget):
    INPUTS = [("I0.0", "entry_sensor", "Entry induction loop"),
              ("I0.1", "payment_ok", "Payment confirmed"),
              ("I0.2", "exit_sensor", "Exit induction loop"),
              ("I0.3", "emergency_stop", "Emergency stop button"),
              ("IW2", "camera_image", "Camera image present")]
    OUTPUTS = [("Q0.0", "motor_up", "Barrier motor UP"),
               ("Q0.1", "motor_down", "Barrier motor DOWN"),
               ("Q0.2", "light_red", "Traffic light RED"),
               ("Q0.3", "light_green", "Traffic light GREEN"),
               ("Q0.4", "lane_heavy", "Heavy-lane signal"),
               ("Q0.5", "alarm", "Alarm horn"),
               ("QW4", "barrier_angle", "Barrier position (deg)")]

    def __init__(self, engine):
        super().__init__()
        self.e = engine
        lay = QVBoxLayout(self)
        lay.addWidget(title("PLC Simulation Window"))
        row = QHBoxLayout()

        # inputs
        gi = QGroupBox("INPUTS")
        il = QGridLayout(gi)
        self.in_leds = {}
        for r, (addr, key, desc) in enumerate(self.INPUTS):
            led = Led(C_AMBER if key != "emergency_stop" else C_RED)
            il.addWidget(QLabel(addr), r, 0)
            il.addWidget(led, r, 1)
            il.addWidget(QLabel(desc), r, 2)
            if key != "camera_image":
                b = QPushButton("Force")
                b.clicked.connect(lambda _, k=key: self._force(k))
                il.addWidget(b, r, 3)
            self.in_leds[key] = led
        row.addWidget(gi, 1)

        # state machine
        gs = QGroupBox("PROGRAM - state machine")
        sl = QVBoxLayout(gs)
        self.states = QListWidget()
        for st in eng.State:
            self.states.addItem(st.value)
        sl.addWidget(self.states)
        self.scan = QLabel("")
        self.scan.setStyleSheet(f"color:{C_MUTED};")
        sl.addWidget(self.scan)
        row.addWidget(gs, 1)

        # outputs
        go = QGroupBox("OUTPUTS")
        ol = QGridLayout(go)
        self.out_leds, self.out_vals = {}, {}
        for r, (addr, key, desc) in enumerate(self.OUTPUTS):
            ol.addWidget(QLabel(addr), r, 0)
            if key == "barrier_angle":
                v = QLabel("0")
                v.setStyleSheet(f"color:{C_GREEN}; font-family:Consolas; font-size:14px;")
                ol.addWidget(v, r, 1)
                self.out_vals[key] = v
            else:
                color = {"light_red": C_RED, "alarm": C_RED, "lane_heavy": C_AMBER}.get(key, C_GREEN)
                led = Led(color)
                ol.addWidget(led, r, 1)
                self.out_leds[key] = led
            ol.addWidget(QLabel(desc), r, 2)
        row.addWidget(go, 1)
        lay.addLayout(row)

        note = QLabel("Force buttons set an input by hand, like forcing a tag in TIA Portal. "
                      "The same tags are mapped to the S7-1500 in the OPC UA option.")
        note.setWordWrap(True)
        note.setStyleSheet(f"color:{C_MUTED};")
        lay.addWidget(note)
        lay.addStretch()

    def _force(self, key):
        cur = getattr(self.e.ctrl.inputs, key)
        self.e.force_input(key, not cur)

    def refresh(self):
        c = self.e.ctrl
        i, o = c.inputs, c.outputs
        for key, led in self.in_leds.items():
            val = getattr(i, key)
            led.set(val is not None if key == "camera_image" else bool(val))
        self.out_leds["motor_up"].set(o.barrier_motor == "UP")
        self.out_leds["motor_down"].set(o.barrier_motor == "DOWN")
        self.out_leds["light_red"].set(o.traffic_light == "RED")
        self.out_leds["light_green"].set(o.traffic_light == "GREEN")
        self.out_leds["lane_heavy"].set(o.lane_signal == "HEAVY")
        self.out_leds["alarm"].set(o.alarm)
        self.out_vals["barrier_angle"].setText(f"{o.barrier_angle:5.1f}")
        for r, st in enumerate(eng.State):
            it = self.states.item(r)
            active = st == c.state
            it.setBackground(QColor("#2f6f3e" if active else "#272d35"))
            it.setForeground(QColor("#ffffff" if active else C_MUTED))
        self.scan.setText(f"Scan cycle: {eng.SCAN_MS} ms | last scan {self.e.scan_ms:.1f} ms | "
                          f"max {self.e.max_scan_ms:.1f} ms | scans {self.e.scan_count}")


# =====================================================================
# 6. ADDITIONAL - EVENT LOG AND ALARMS
# =====================================================================
class LogPage(QWidget):
    def __init__(self, engine):
        super().__init__()
        self.e = engine
        self._n_log = self._n_al = -1
        lay = QVBoxLayout(self)
        lay.addWidget(title("Additional Window - Alarms and Event Log"))

        top = QHBoxLayout()
        ack = QPushButton("Acknowledge alarms")
        ack.clicked.connect(self._ack)
        exp = QPushButton("Export log to CSV")
        exp.clicked.connect(self._export)
        top.addWidget(ack)
        top.addWidget(exp)
        top.addStretch()
        lay.addLayout(top)

        lay.addWidget(QLabel("Alarms"))
        self.t_al = table(["Time", "Severity", "Message", "Status"])
        self.t_al.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.t_al, 1)
        lay.addWidget(QLabel("Event log (controller)"))
        self.t_log = table(["Time", "PLC time (s)", "Event"])
        lay.addWidget(self.t_log, 2)

    def _ack(self):
        self.e.acknowledge_alarms()
        self._n_al = -1

    def _export(self):
        path = self.e.reports_dir / f"scada_log_{datetime.now():%Y%m%d_%H%M%S}.csv"
        with open(path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["time", "plc_time_s", "event"])
            w.writerows(self.e.ctrl.log)
        QMessageBox.information(self, "Export", f"Saved to\n{path}")

    def refresh(self):
        al = self.e.alarms
        if len(al) != self._n_al or self._n_al == -1:
            self._n_al = len(al)
            self.t_al.setRowCount(0)
            colors = {"HIGH": C_RED, "MEDIUM": C_AMBER, "LOW": C_BLUE, "INFO": C_MUTED}
            for t, sev, msg, active in reversed(al[-200:]):
                r = self.t_al.rowCount()
                self.t_al.insertRow(r)
                self.t_al.setItem(r, 0, item(t))
                self.t_al.setItem(r, 1, item(sev, colors[sev], bold=True))
                self.t_al.setItem(r, 2, item(msg))
                self.t_al.setItem(r, 3, item("ACTIVE" if active else "ack",
                                             C_RED if active else C_MUTED))
        log = self.e.ctrl.log
        if len(log) != self._n_log:
            self._n_log = len(log)
            self.t_log.setRowCount(0)
            for t, plc_t, text in reversed(log[-300:]):
                r = self.t_log.rowCount()
                self.t_log.insertRow(r)
                self.t_log.setItem(r, 0, item(t))
                self.t_log.setItem(r, 1, item(f"{plc_t:.1f}"))
                self.t_log.setItem(r, 2, item(text, C_GREEN if text.startswith("AI") else None))


# =====================================================================
# 7. ADDITIONAL - MODEL INFO
# =====================================================================
class ModelPage(QWidget):
    def __init__(self, engine):
        super().__init__()
        self.e = engine
        outer = QVBoxLayout(self)
        outer.addWidget(title("Additional Window - AI Model Report"))
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        scroll.setWidget(inner)
        outer.addWidget(scroll, 1)

        m = engine.test_metrics
        if m is None:
            lay.addWidget(QLabel("Run ai/evaluate.py first to create models/test_metrics.json"))
            return

        row = QHBoxLayout()
        for name, val in (("Test accuracy", f"{m['test_accuracy']*100:.2f}%"),
                          ("Macro F1", f"{m['macro_f1']:.3f}"),
                          ("Macro AUC", f"{m['macro_auc']:.3f}"),
                          ("Toll category accuracy", f"{m['toll_category_accuracy']*100:.2f}%"),
                          ("Test images", str(m["test_images"])),
                          ("Best epoch", str(m["best_epoch"]))):
            row.addWidget(KpiCard(name, val))
        lay.addLayout(row)

        t = table(["Class", "Precision", "Recall (TPR)", "FPR", "F1", "AUC", "Support"])
        for pc in m["per_class"]:
            r = t.rowCount()
            t.insertRow(r)
            vals = [SHORT_NAME[pc["class"]], f"{pc['precision']:.3f}", f"{pc['recall_TPR']:.3f}",
                    f"{pc['FPR']:.3f}", f"{pc['F1']:.3f}", f"{pc['AUC']:.3f}", pc["support"]]
            for col, v in enumerate(vals):
                t.setItem(r, col, item(v))
        t.setMinimumHeight(260)
        lay.addWidget(t)

        imgs = QHBoxLayout()
        for rel in ("evaluation/confusion_matrix.png", "training_curves.png"):
            path = engine.reports_dir / rel
            lbl = QLabel(f"{rel} not found")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            if path.exists():
                lbl.setPixmap(QPixmap(str(path)).scaledToWidth(
                    480, Qt.TransformationMode.SmoothTransformation))
            imgs.addWidget(lbl)
        lay.addLayout(imgs)

    def refresh(self):
        pass
