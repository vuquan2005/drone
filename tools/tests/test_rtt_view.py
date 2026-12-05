"""Optional offscreen RTT viewer tests."""

import importlib.util
import math
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rtt"))
HAS_GUI = all(importlib.util.find_spec(name) for name in ("PySide6", "pyqtgraph"))
if HAS_GUI:
    from PySide6 import QtCore, QtGui, QtWidgets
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

    def test_control_response_preserves_stream_timestamps_and_shares_cursor(self):
        from panels import ControlResponsePanel

        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        panel = ControlResponsePanel()
        self.addCleanup(panel.close)
        panel.resize(1000, 700)
        panel.show()
        state = SimpleNamespace(
            segment=1,
            rate_points=[(1, *range(1, 17)), (3, *range(1, 17))],
            attitude_control_points=[(-1, *range(1, 9)), (5, *range(1, 9))],
            rate_received_at=10,
            attitude_control_received_at=10,
        )
        panel.update_response(state)
        app.processEvents()

        self.assertEqual(panel.data_bounds, (-1, 5))
        self.assertEqual(len(panel.rate_curves), 16)
        self.assertEqual(len(panel.attitude_curves), 8)
        for curves, times in ((panel.rate_curves, [1, 3]), (panel.attitude_curves, [-1, 5])):
            for curve, column in curves:
                x, y = curve.getOriginalDataset()
                self.assertEqual(x.tolist(), times)
                self.assertEqual(y.tolist(), [column, column])

        panel.plots[-1].setXRange(0, 4, padding=0)
        self.assertTrue(all(plot.viewRange()[0] == [0, 4] for plot in panel.plots))
        view = panel.plots[0].getViewBox()
        center_y = sum(view.viewRange()[1]) / 2
        panel.move_cursor(view.mapViewToScene(QtCore.QPointF(2, center_y)))
        for marker in panel.markers:
            self.assertTrue(marker.isVisible())
            self.assertAlmostEqual(marker.value(), 2)

        state.attitude_control_points = []
        state.attitude_control_received_at = None
        panel.update_response(state, now=11)
        self.assertIn("Attitude control · no data", panel.status.text())
        self.assertIn("Rate · stale", panel.status.text())
        self.assertTrue(all(curve.getData() == (None, None) for curve, _ in panel.attitude_curves))

    def test_control_response_manual_time_range_pauses_live_follow(self):
        from panels import ControlResponsePanel

        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        panel = ControlResponsePanel()
        self.addCleanup(panel.close)
        panel.show()
        state = SimpleNamespace(
            segment=1,
            rate_points=[(1, *range(1, 17)), (12, *range(1, 17))],
            attitude_control_points=[],
            rate_received_at=20,
            attitude_control_received_at=None,
        )
        panel.update_response(state, now=20)
        app.processEvents()
        view = panel.plots[0].getViewBox()
        view.setYRange(-2, 2, padding=0)
        self.assertTrue(panel.follow_time.isChecked())

        view.setXRange(3, 5, padding=0)
        self.assertFalse(panel.follow_time.isChecked())
        state.rate_points = [(21, *range(1, 17)), (26, *range(1, 17))]
        panel.update_response(state, now=21)
        self.assertEqual(panel.data_bounds, (1, 12))
        self.assertEqual(view.viewRange(), [[3, 5], [-2, 2]])

        panel.fit_button.click()
        self.assertTrue(view.autoRangeEnabled()[1])
        self.assertEqual(view.viewRange()[0], [0.78, 12.22])
        panel.follow_time.click()
        panel.update_response(state, now=21)
        self.assertEqual(panel.data_bounds, (21, 26))
        self.assertTrue(all(plot.viewRange()[0] == [16, 26] for plot in panel.plots))

    def test_control_response_exports_current_view_to_png(self):
        from panels import ControlResponsePanel

        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        panel = ControlResponsePanel()
        self.addCleanup(panel.close)
        panel.resize(1000, 700)
        panel.show()
        self.assertFalse(panel.export_button.isEnabled())
        state = SimpleNamespace(
            rate_points=[(1, *range(1, 17)), (12, *range(2, 18))],
            attitude_control_points=[],
            rate_received_at=20,
            attitude_control_received_at=None,
        )
        panel.update_response(state, saved_segment=7)
        app.processEvents()
        self.assertTrue(panel.export_button.isEnabled())
        plot = panel.plots[3]
        plot.setXRange(2, 5, padding=0)
        plot.setYRange(-2, 8, padding=0)
        frame = plot.viewRange()
        actions = panel.export_button.menu().actions()

        sizes = []
        with tempfile.TemporaryDirectory() as directory:
            for action in (actions[0], next(a for a in actions if a.text() == "Roll rate")):
                path = str(Path(directory) / f"{action.text()}.png")
                with (
                    patch.object(QtWidgets.QFileDialog, "exec", return_value=1),
                    patch.object(QtWidgets.QFileDialog, "selectedFiles", return_value=[path]),
                ):
                    action.trigger()
                image = QtGui.QImage(path)
                self.assertFalse(image.isNull())
                self.assertEqual(
                    image.text("Description"), "Segment 7  ·  MCU time 2.000 to 5.000 s"
                )
                sizes.append(image.width())
        self.assertGreater(sizes[0], sizes[1])
        self.assertEqual(plot.viewRange(), frame)

    def test_rate_units(self):
        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        from panels import RatePanel

        rate = RatePanel()
        self.assertTrue(all(not plot.getAxis("left").autoSIPrefix for plot in rate.plots))
        rate.close()


if __name__ == "__main__":
    unittest.main()
