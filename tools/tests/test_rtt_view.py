"""Optional offscreen RTT viewer tests."""

import importlib.util
import math
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rtt"))
HAS_GUI = all(importlib.util.find_spec(name) for name in ("PySide6", "pyqtgraph"))
if HAS_GUI:
    from PySide6 import QtWidgets
    from view import Viewer


@unittest.skipUnless(HAS_GUI, "Run inside the RTT viewer dependency environment")
class ViewerTests(unittest.TestCase):
    def test_battery_status_uses_data_stream_and_marks_stale(self):
        from records import BATTERY, BATTERY_TYPE

        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        viewer = Viewer(SimpleNamespace(host="127.0.0.1", log_port=9090, data_port=9091))
        try:
            viewer.pause_streams()
            viewer.states.update(LOG="disconnected", DATA="connected")
            viewer.on_data((1, BATTERY_TYPE, BATTERY.pack(1020, 12472)))
            viewer.refresh()
            self.assertEqual(viewer.battery_label.text(), "Battery: 12.47 V (avg)")

            viewer.tabs.setCurrentWidget(viewer.battery_panel)
            viewer.on_data((1, BATTERY_TYPE, BATTERY.pack(1120, 12100)))
            viewer.on_data((1, BATTERY_TYPE, BATTERY.pack(1420, 12000)))
            viewer.refresh()
            x, y = viewer.battery_panel.curve.getOriginalDataset()
            self.assertEqual(x.tolist(), [0, 0.1, 0.4, 0.4])
            self.assertEqual(y[:2].tolist(), [12.472, 12.1])
            self.assertTrue(math.isnan(y[2]))
            self.assertEqual(y[-1], 12)

            viewer.telemetry.battery_received_at -= 1
            viewer.on_data((1, BATTERY_TYPE, BATTERY.pack(1420, 0)))
            viewer.refresh()
            self.assertEqual(viewer.battery_label.text(), "Battery: 12.00 V (avg) · stale")
            viewer.new_session()
            viewer.refresh()
            self.assertEqual(viewer.battery_label.text(), "Battery: —")
            self.assertEqual(viewer.battery_panel.curve.getData(), (None, None))
        finally:
            viewer.close()
            app.processEvents()

    def test_rate_units(self):
        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        from panels import RatePanel

        rate = RatePanel()
        self.assertTrue(all(not plot.getAxis("left").autoSIPrefix for plot in rate.plots))
        rate.close()


if __name__ == "__main__":
    unittest.main()
