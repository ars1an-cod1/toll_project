"""
SCADA visualization for the AI toll booth (PyQt6).

Run from the project folder:
    python scada\\scada_app.py

Windows (left menu):
    1 Main window              - overview, mode, start/stop, E-STOP
    2 Process 1: Toll lane     - animated barrier, sensors, light, booth display
    3 Process 2: AI camera     - camera image, top-3 probabilities, operator check
    4 Statistics               - KPIs and live charts
    5 PLC simulation           - I/O table with LEDs, state machine, force inputs
    6 Alarms and event log     - additional window
    7 AI model report          - additional window (test metrics)
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from PyQt6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QListWidget,  # noqa: E402
                             QMainWindow, QStackedWidget, QWidget)

from engine import ScadaEngine                                                 # noqa: E402
from pages import (CameraPage, LanePage, LogPage, MainPage, ModelPage,          # noqa: E402
                   PlcPage, StatsPage)

STYLE = """
QWidget { background:#1e2329; color:#e6e6e6; font-family:'Segoe UI'; font-size:13px; }
QListWidget#menu { background:#151a1f; border:none; font-size:14px; }
QListWidget#menu::item { padding:12px 10px; }
QListWidget#menu::item:selected { background:#2f6f3e; color:white; }
QFrame#card { background:#272d35; border:1px solid #333a44; border-radius:8px; }
QGroupBox { border:1px solid #3a414b; border-radius:6px; margin-top:14px; padding:8px; }
QGroupBox::title { subcontrol-origin: margin; left:10px; color:#9aa4b1; }
QPushButton { background:#2d3540; border:1px solid #46505c; border-radius:5px; padding:6px 14px; }
QPushButton:hover { background:#38424f; }
QPushButton:disabled { color:#5f6873; }
QPushButton#estop { background:#b3261e; border:2px solid #ff6b6b; font-weight:700; padding:8px 22px; }
QProgressBar { background:#272d35; border:1px solid #3a414b; border-radius:4px; height:16px;
               text-align:center; }
QProgressBar::chunk { background:#3b8bd4; border-radius:4px; }
QTableWidget { background:#20262e; gridline-color:#333a44; }
QHeaderView::section { background:#272d35; color:#9aa4b1; border:none; padding:4px; }
QComboBox { background:#2d3540; border:1px solid #46505c; padding:4px; }
"""

MENU = ["1  Main window", "2  Process: Toll lane", "3  Process: AI camera", "4  Statistics",
        "5  PLC simulation", "6  Alarms & event log", "7  AI model report"]


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AI Toll Booth - SCADA")
        self.resize(1400, 860)

        self.engine = ScadaEngine()
        self.pages = [MainPage(self.engine), LanePage(self.engine), CameraPage(self.engine),
                      StatsPage(self.engine), PlcPage(self.engine), LogPage(self.engine),
                      ModelPage(self.engine)]

        central = QWidget()
        lay = QHBoxLayout(central)
        lay.setContentsMargins(0, 0, 0, 0)
        self.menu = QListWidget()
        self.menu.setObjectName("menu")
        self.menu.addItems(MENU)
        self.menu.setFixedWidth(230)
        self.stack = QStackedWidget()
        for p in self.pages:
            self.stack.addWidget(p)
        self.menu.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.menu.setCurrentRow(0)
        lay.addWidget(self.menu)
        lay.addWidget(self.stack, 1)
        self.setCentralWidget(central)

        self.status = QLabel()
        self.statusBar().addWidget(self.status)
        self.engine.updated.connect(self.refresh)

    def refresh(self):
        self.stack.currentWidget().refresh()        # only the visible window is redrawn
        e = self.engine
        self.status.setText(
            f"PLC: {e.ctrl.state.value}  |  mode {e.mode}  |  scan {e.scan_ms:.1f} ms  |  "
            f"vehicles {e.ctrl.stats.vehicles}  |  model on {e.predictor.device}")


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
