"""
Step 6b - Trained model integration: the toll booth controller ("software PLC")
Toll booth project

Works like a PLC scan cycle. Every call of tick(dt):
    1. read the INPUTS   (sensors, payment, operator, emergency stop)
    2. run the state machine (uses the AI predictor when a vehicle arrives)
    3. write the OUTPUTS (barrier motor, barrier angle, traffic light, display, lane)

INPUTS                          OUTPUTS
  entry_sensor   (bool)           barrier_motor   "UP" / "DOWN" / "STOP"
  camera_image   (PIL image)      barrier_angle   0 (closed) ... 90 (open)  <- motion element
  payment_ok     (bool)           traffic_light   "RED" / "GREEN"
  exit_sensor    (bool)           display_text    vehicle type + fee
  operator_class (str or None)    lane_signal     "NORMAL" / "HEAVY" / ""
  emergency_stop (bool)           alarm           bool

The SCADA windows read the same inputs / outputs, and the OPC UA bonus
can mirror them to a real S7-1500.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from toll_config import CATEGORY, CATEGORY_NAME, FEE_EUR, HEAVY_CATEGORIES, SHORT_NAME


class State(Enum):
    IDLE = "IDLE"
    CLASSIFYING = "CLASSIFYING"
    MANUAL_CHECK = "MANUAL CHECK"
    AWAITING_PAYMENT = "AWAITING PAYMENT"
    BARRIER_OPENING = "BARRIER OPENING"
    VEHICLE_PASSING = "VEHICLE PASSING"
    BARRIER_CLOSING = "BARRIER CLOSING"
    EMERGENCY_STOP = "EMERGENCY STOP"


@dataclass
class Inputs:
    entry_sensor: bool = False
    camera_image: object = None
    payment_ok: bool = False
    exit_sensor: bool = False
    operator_class: str = None
    emergency_stop: bool = False


@dataclass
class Outputs:
    barrier_motor: str = "STOP"
    barrier_angle: float = 0.0
    traffic_light: str = "RED"
    display_text: str = "Welcome"
    lane_signal: str = ""
    alarm: bool = False


@dataclass
class Transaction:
    time: str
    class_name: str
    confidence: float
    category: int
    fee: float
    lane: str
    manual: bool
    inference_ms: float


@dataclass
class Statistics:
    vehicles: int = 0
    revenue: float = 0.0
    manual_checks: int = 0
    per_class: dict = field(default_factory=dict)
    per_category: dict = field(default_factory=dict)
    confidences: list = field(default_factory=list)
    inference_ms: list = field(default_factory=list)


class TollController:
    BARRIER_SPEED_DEG_S = 60.0          # 0 -> 90 degrees in 1.5 s

    def __init__(self, predictor):
        self.predictor = predictor
        self.inputs = Inputs()
        self.outputs = Outputs()
        self.state = State.IDLE
        self.clock = 0.0
        self.current = None              # Prediction of the vehicle in the booth
        self.ai_class = None             # raw AI answer (kept even if the operator corrects it)
        self.ai_confidence = 0.0
        self.transactions = []
        self.stats = Statistics()
        self.log = []
        self._prev = Inputs()            # for rising / falling edge detection
        self._seen_exit = False

    # ---------- helpers ----------
    def _event(self, text):
        self.log.append((datetime.now().strftime("%H:%M:%S"), round(self.clock, 1), text))

    def _go(self, new_state):
        if new_state != self.state:
            self._event(f"{self.state.value} -> {new_state.value}")
            self.state = new_state

    def _rising(self, name):
        return getattr(self.inputs, name) and not getattr(self._prev, name)

    def _falling(self, name):
        return not getattr(self.inputs, name) and getattr(self._prev, name)

    def _apply_operator_class(self, class_name):
        cat = CATEGORY[class_name]
        c = self.current
        c.class_name, c.short_name = class_name, SHORT_NAME.get(class_name, class_name)
        c.category, c.category_name, c.fee = cat, CATEGORY_NAME[cat], FEE_EUR[cat]
        c.lane = "HEAVY" if cat in HEAVY_CATEGORIES else "NORMAL"
        c.needs_manual_check = True

    def _record_transaction(self):
        c = self.current
        self.transactions.append(Transaction(
            time=datetime.now().strftime("%H:%M:%S"), class_name=c.class_name,
            confidence=c.confidence, category=c.category, fee=c.fee, lane=c.lane,
            manual=c.needs_manual_check, inference_ms=c.inference_ms))
        s = self.stats
        s.vehicles += 1
        s.revenue += c.fee
        s.manual_checks += int(c.needs_manual_check)
        s.per_class[c.class_name] = s.per_class.get(c.class_name, 0) + 1
        s.per_category[c.category] = s.per_category.get(c.category, 0) + 1
        s.confidences.append(c.confidence)
        s.inference_ms.append(c.inference_ms)

    # ---------- one PLC scan ----------
    def tick(self, dt=0.1):
        self.clock += dt
        i, o = self.inputs, self.outputs

        # safety first: emergency stop overrides everything
        if i.emergency_stop:
            if self.state != State.EMERGENCY_STOP:
                self._go(State.EMERGENCY_STOP)
            o.barrier_motor, o.traffic_light, o.alarm = "STOP", "RED", True
            o.display_text = "EMERGENCY STOP"
            self._prev = Inputs(**vars(i))
            return
        if self.state == State.EMERGENCY_STOP:
            o.alarm = False
            self._go(State.BARRIER_CLOSING if o.barrier_angle > 0 else State.IDLE)

        st = self.state
        if st == State.IDLE:
            o.barrier_motor, o.traffic_light, o.lane_signal = "STOP", "RED", ""
            o.display_text = "Welcome - drive to the barrier"
            if self._rising("entry_sensor") and i.camera_image is not None:
                self._go(State.CLASSIFYING)

        elif st == State.CLASSIFYING:
            o.display_text = "Identifying vehicle ..."
            self.current = self.predictor.predict(i.camera_image)
            self.ai_class = self.current.class_name           # AI answer before any operator fix
            self.ai_confidence = self.current.confidence
            self._event("AI: " + self.current.summary())
            o.lane_signal = self.current.lane
            if self.current.needs_manual_check:
                i.operator_class = None
                o.display_text = "Please wait - operator check"
                self._go(State.MANUAL_CHECK)
            else:
                c = self.current
                o.display_text = f"{c.short_name} | {c.category_name} | {c.fee:.2f} EUR"
                self._go(State.AWAITING_PAYMENT)

        elif st == State.MANUAL_CHECK:
            o.display_text = "Please wait - operator check"
            if i.operator_class:
                self._apply_operator_class(i.operator_class)
                self._event(f"Operator set class: {i.operator_class}")
                i.operator_class = None
                o.lane_signal = self.current.lane
                self._go(State.AWAITING_PAYMENT)

        elif st == State.AWAITING_PAYMENT:
            c = self.current
            o.display_text = f"{c.short_name} | {c.category_name} | {c.fee:.2f} EUR"
            if self._rising("payment_ok"):
                self._record_transaction()
                self._event(f"Payment received: {c.fee:.2f} EUR")
                self._go(State.BARRIER_OPENING)

        elif st == State.BARRIER_OPENING:
            o.barrier_motor, o.display_text = "UP", "Thank you - have a safe trip"
            if o.barrier_angle >= 90.0:                   # upper limit switch
                o.barrier_motor = "STOP"
                self._seen_exit = False
                self._go(State.VEHICLE_PASSING)

        elif st == State.VEHICLE_PASSING:
            o.traffic_light = "GREEN"
            if self._rising("exit_sensor"):
                self._seen_exit = True
            if self._seen_exit and self._falling("exit_sensor"):   # vehicle has left
                o.traffic_light = "RED"
                self._go(State.BARRIER_CLOSING)

        elif st == State.BARRIER_CLOSING:
            o.barrier_motor, o.traffic_light = "DOWN", "RED"
            if i.exit_sensor:                              # safety: something under the barrier
                self._event("Obstacle under barrier - reopening")
                self._go(State.BARRIER_OPENING)
            elif o.barrier_angle <= 0.0:                   # lower limit switch
                o.barrier_motor = "STOP"
                self.current = None
                i.payment_ok = False
                self._go(State.IDLE)

        # motion element: barrier arm
        if o.barrier_motor == "UP":
            o.barrier_angle = min(90.0, o.barrier_angle + self.BARRIER_SPEED_DEG_S * dt)
        elif o.barrier_motor == "DOWN":
            o.barrier_angle = max(0.0, o.barrier_angle - self.BARRIER_SPEED_DEG_S * dt)

        self._prev = Inputs(**vars(i))