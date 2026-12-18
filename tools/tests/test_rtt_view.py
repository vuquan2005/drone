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
    from PySide6 import QtCore, QtWidgets
    import pyqtgraph as pg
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
        self.assertEqual(
            [plot.titleLabel.text for plot in panel.plots],
            [
                "Roll angle",
                "Pitch angle",
                "Roll rate",
                "Pitch rate",
                "Yaw rate",
                "Motor thrust command",
            ],
        )
        self.assertEqual(len(panel.rate_curves), 10)
        self.assertEqual(len(panel.attitude_curves), 6)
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

    def test_mixer_plots_use_receiver_throttle_on_the_live_control_clock(self):
        from records import RATE, RC_COMPACT

        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        viewer = Viewer(SimpleNamespace(host="127.0.0.1", log_port=9090, data_port=9091))
        self.addCleanup(app.processEvents)
        self.addCleanup(viewer.close)
        viewer.pause_streams()
        viewer.on_data((1, 8, RC_COMPACT.pack(1, 990, 990, 992, 992, 100, 992, 1)))
        viewer.on_data((1, 5, RATE.pack(1, 1000000, 2000, 3, *([0.0] * 16))))
        viewer.on_data((1, 8, RC_COMPACT.pack(2, 1010, 1010, 992, 992, 1900, 992, 1)))
        self.assertGreaterEqual(viewer.tabs.indexOf(viewer.imu_panel), 0)
        for panel in (viewer.rate_panel, viewer.attitude_control_panel):
            self.assertEqual(viewer.tabs.indexOf(panel), -1)
        viewer.tabs.setCurrentWidget(viewer.control_tab)
        for panel in (viewer.rate_panel, viewer.control_response_panel):
            viewer.control_view_selector.setCurrentIndex(viewer.control_views.indexOf(panel))
            self.assertIs(viewer.control_views.currentWidget(), panel)
            x, y = panel.throttle_curve.getOriginalDataset()
            self.assertAlmostEqual(x[0], -0.01)
            self.assertAlmostEqual(x[1], 0.01)
            self.assertEqual(y.tolist(), [0, 1])

        viewer.new_session()
        viewer.refresh()
        self.assertEqual(viewer.control_response_panel.throttle_curve.getData(), (None, None))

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

    def test_control_response_setpoint_holds_without_extending_into_gaps(self):
        from panels import ControlResponsePanel

        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        panel = ControlResponsePanel()
        self.addCleanup(panel.close)
        state = SimpleNamespace(
            config={"source": "mujoco"},
            latest_rate=True,
            rate_points=[
                (0, *([1] * 16)),
                (1, *([2] * 16)),
                (3, *([math.nan] * 16)),
                (4, *([3] * 16)),
                (5, *([4] * 16)),
            ],
            attitude_control_points=[],
            rate_received_at=20,
            attitude_control_received_at=None,
        )
        panel.update_response(state)
        setpoint, gyro = (curve for curve, _ in panel.rate_curves[:2])
        path = setpoint.curve.getPath()
        points = [path.elementAt(index) for index in range(path.elementCount())]
        self.assertEqual(
            {(point.x, point.y) for point in points if point.x <= 1},
            {(0, 1), (1, 1), (1, 2)},
        )
        self.assertTrue(next(point for point in points if point.x == 4).isMoveTo())
        self.assertFalse(any(1 < point.x < 4 for point in points))
        self.assertEqual(gyro.getOriginalDataset()[0].tolist(), [0, 1, 3, 4, 5])
        self.assertEqual(panel.time_axis_label.text, "Simulation time (s)")

    def test_viewer_plot_menus_omit_export(self):
        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        viewer = Viewer(SimpleNamespace(host="127.0.0.1", log_port=9090, data_port=9091))
        self.addCleanup(app.processEvents)
        self.addCleanup(viewer.close)
        viewer.pause_streams()

        graphs = viewer.tabs.findChildren(pg.GraphicsView)
        self.assertTrue(graphs)
        for graph in graphs:
            self.assertEqual(graph.scene().contextMenu, [])
        self.assertTrue(viewer.control_response_panel.plots[0].getViewBox().menuEnabled())

    def test_rate_units(self):
        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        from panels import RatePanel

        rate = RatePanel()
        self.assertTrue(all(not plot.getAxis("left").autoSIPrefix for plot in rate.plots))
        rate.close()


if __name__ == "__main__":
    unittest.main()
