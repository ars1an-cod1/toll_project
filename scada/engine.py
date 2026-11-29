"""
SCADA engine - runs the toll booth in real time for the GUI.

  - A QTimer calls the controller every 100 ms   (= PLC scan cycle)
  - A small "world" simulation moves the vehicle and drives the sensors:
        vehicle approaches -> stops on the entry loop -> camera picture
        barrier opens      -> vehicle drives over the exit loop -> leaves
  - AUTO mode:   vehicles arrive, pay and leave by themselves
    MANUAL mode: the operator presses "New vehicle" and "Pay"
  - Alarms and statistics are collected for the SCADA windows.
"""

import json
import random
import sys
import time
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

AI_DIR = Path(__file__).resolve().parent.parent / "ai"
sys.path.insert(0, str(AI_DIR))

from torchvision import datasets                      # noqa: E402

from data_prep import DATA_DIR, MODELS_DIR, REPORTS_DIR, SPLIT_FILE   # noqa: E402
from toll_controller import State, TollController     # noqa: E402
from toll_predictor import TollPredictor               # noqa: E402

SCAN_MS = 100

# vehicle position along the lane, 0.0 = far left, 1.0 = far right
X_STOP = 0.40            # entry induction loop / camera spot
X_BARRIER = 0.52
X_EXIT_ON, X_EXIT_OFF = 0.62, 0.80
SPEED = 0.50             # lane fractions per second


class ScadaEngine(QObject):
    updated = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.predictor = TollPredictor()
        self.ctrl = TollController(self.predictor)

        self.base = datasets.ImageFolder(DATA_DIR)
        self.test_idx = json.loads(SPLIT_FILE.read_text())["test"]
        metrics_file = MODELS_DIR / "test_metrics.json"
        self.test_metrics = json.loads(metrics_file.read_text()) if metrics_file.exists() else None
        self.models_dir, self.reports_dir = MODELS_DIR, REPORTS_DIR

        self.mode = "AUTO"
        self.running = False
        self.scan_count = 0
        self.scan_ms = 0.0
        self.max_scan_ms = 0.0

        # world simulation
        self.vehicle = None          # dict: image, true_class, x, phase
        self.last_vehicle = None     # for the overview window
        self._gap = 1.0
        self._wait = 0.0
        self._pay_pulse = 0

        # alarms + AI live check
        self.alarms = []             # (time, severity, message, active)
        self.live_results = []       # (true_class, ai_class)
        self._log_seen = 0
        self._prev_state = self.ctrl.state

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._scan)
        self.timer.start(SCAN_MS)

    # ---------------- operator commands ----------------
    def start(self):
        self.running = True

    def stop(self):
        self.running = False

    def set_mode(self, mode):
        self.mode = mode

    def new_vehicle(self):
        if self.vehicle is None and self.ctrl.state == State.IDLE:
            idx = random.choice(self.test_idx)
            path, label = self.base.samples[idx]
            self.vehicle = {"image": self.base.loader(path),
                            "true_class": self.base.classes[label],
                            "x": 0.0, "phase": "APPROACH"}
            return True
        return False

    def pay(self):
        if self.ctrl.state == State.AWAITING_PAYMENT:
            self._pay_pulse = 2

    def operator_set_class(self, class_name):
        if self.ctrl.state == State.MANUAL_CHECK:
            self.ctrl.inputs.operator_class = class_name

    def toggle_estop(self):
        self.ctrl.inputs.emergency_stop = not self.ctrl.inputs.emergency_stop

    def force_input(self, name, value):
        """PLC window: force an input (for testing the logic by hand)."""
        if name == "entry_sensor" and value and self.vehicle is None:
            self.new_vehicle()
            self.vehicle["x"] = X_STOP
            self.vehicle["phase"] = "WAITING"
            self.ctrl.inputs.camera_image = self.vehicle["image"]
        if name == "payment_ok" and value:
            self._pay_pulse = 2
            return
        setattr(self.ctrl.inputs, name, value)

    def acknowledge_alarms(self):
        self.alarms = [(t, s, m, False) for t, s, m, _ in self.alarms]

    # ---------------- one PLC scan ----------------
    def _scan(self):
        dt = SCAN_MS / 1000
        t0 = time.perf_counter()

        if not self.ctrl.inputs.emergency_stop:
            self._world(dt)
            if self.mode == "AUTO" and self.running:
                self._auto_operator(dt)

        if self._pay_pulse > 0:
            self.ctrl.inputs.payment_ok = self._pay_pulse == 2
            self._pay_pulse -= 1

        self.ctrl.tick(dt)
        self._watch_events()

        self.scan_ms = (time.perf_counter() - t0) * 1000
        self.max_scan_ms = max(self.max_scan_ms, self.scan_ms)
        self.scan_count += 1
        self.updated.emit()

    def _world(self, dt):
        v, i = self.vehicle, self.ctrl.inputs
        if v is None:
            return
        if v["phase"] == "APPROACH":
            v["x"] = min(X_STOP, v["x"] + SPEED * dt)
            if v["x"] >= X_STOP:
                v["phase"] = "WAITING"
                i.camera_image = v["image"]
                i.entry_sensor = True
        elif v["phase"] == "WAITING":
            if self.ctrl.state == State.VEHICLE_PASSING:
                v["phase"] = "LEAVING"
        elif v["phase"] == "LEAVING":
            v["x"] += SPEED * dt
            if v["x"] > X_STOP + 0.05:
                i.entry_sensor = False
            i.exit_sensor = X_EXIT_ON <= v["x"] <= X_EXIT_OFF
            if v["x"] > 1.15:
                i.exit_sensor = False
                i.camera_image = None
                self.vehicle = None

    def _auto_operator(self, dt):
        st = self.ctrl.state
        if self.vehicle is None and st == State.IDLE:
            self._gap -= dt
            if self._gap <= 0:
                self.new_vehicle()
                self._gap = random.uniform(0.5, 1.5)
        elif st == State.MANUAL_CHECK:
            self._wait += dt
            if self._wait > 1.5 and self.vehicle:          # simulated operator decision
                self.operator_set_class(self.vehicle["true_class"])
                self._wait = 0.0
        elif st == State.AWAITING_PAYMENT:
            self._wait += dt
            if self._wait > 1.0:                           # driver pays
                self.pay()
                self._wait = 0.0
        else:
            self._wait = 0.0

    def _alarm(self, severity, message):
        self.alarms.append((datetime.now().strftime("%H:%M:%S"), severity, message,
                            severity != "INFO"))

    def _watch_events(self):
        st = self.ctrl.state
        if st != self._prev_state:
            if st == State.EMERGENCY_STOP:
                self._alarm("HIGH", "Emergency stop pressed - barrier stopped")
            elif self._prev_state == State.EMERGENCY_STOP:
                self._alarm("INFO", "Emergency stop released")
            elif st == State.MANUAL_CHECK:
                c = self.ctrl.current
                self._alarm("MEDIUM", f"Low AI confidence ({c.confidence*100:.0f}%) - operator check")
            if self._prev_state == State.AWAITING_PAYMENT and st == State.BARRIER_OPENING:
                self._on_transaction()
            self._prev_state = st

        for _, _, text in self.ctrl.log[self._log_seen:]:
            if text.startswith("Obstacle"):
                self._alarm("HIGH", "Obstacle under barrier - barrier reopened")
        self._log_seen = len(self.ctrl.log)

    def _on_transaction(self):
        if not self.vehicle:
            return
        true_c, ai_c = self.vehicle["true_class"], self.ctrl.ai_class
        self.live_results.append((true_c, ai_c))
        tr = self.ctrl.transactions[-1]
        self.last_vehicle = {"image": self.vehicle["image"], "transaction": tr,
                             "true_class": true_c, "ai_class": ai_c,
                             "ai_confidence": self.ctrl.ai_confidence}
        if ai_c != true_c and not tr.manual:
            self._alarm("LOW", f"AI misclassification: true {true_c}, AI {ai_c}")

    # ---------------- helpers for the windows ----------------
    def live_accuracy(self):
        if not self.live_results:
            return None
        return sum(t == a for t, a in self.live_results) / len(self.live_results)

    def active_alarms(self):
        return [a for a in self.alarms if a[3]]
