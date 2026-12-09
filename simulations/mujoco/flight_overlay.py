"""Set up the F450 view and display simulation state."""

from math import asin, atan2, degrees, hypot

import mujoco


def set_initial_camera(window, model, data):
    camera_id = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_CAMERA, "F450 tracking")
    with window.lock():
        # Keep the free view framed for custom models and for switching cameras.
        window.cam.lookat[:] = data.qpos[:3]
        window.cam.lookat[2] *= 0.5
        window.cam.distance = 1.7
        window.cam.azimuth = 135
        window.cam.elevation = -40
        if camera_id >= 0:
            window.cam.fixedcamid = camera_id
            window.cam.type = mujoco.mjtCamera.mjCAMERA_FIXED


def update_flight_overlay(window, data, running):
    set_texts = getattr(window, "set_texts", None)
    if set_texts is None:
        return

    # The F450 has one free joint. Translation is world-frame and rotation is body-frame.
    x, y, z = data.qpos[:3]
    qw, qx, qy, qz = data.qpos[3:7]
    vx, vy, vz, wx, wy, wz = data.qvel
    roll = atan2(2 * (qw * qx + qy * qz), 1 - 2 * (qx * qx + qy * qy))
    pitch = asin(max(-1.0, min(1.0, 2 * (qw * qy - qz * qx))))
    yaw = atan2(2 * (qw * qz + qx * qy), 1 - 2 * (qy * qy + qz * qz))
    labels = (
        "Sim time\nPosition XYZ (world)\nVelocity XYZ (world)\nSpeed\n"
        "Roll / pitch / yaw (FLU)\nAngular rate XYZ (body FLU)\nContacts"
    )
    values = (
        f"{data.time:.3f} s  {'RUNNING' if running else 'PAUSED'}\n"
        f"{x:+.3f} / {y:+.3f} / {z:+.3f} m\n"
        f"{vx:+.3f} / {vy:+.3f} / {vz:+.3f} m/s\n"
        f"{hypot(vx, vy, vz):.3f} m/s\n"
        f"{degrees(roll):+.1f} / {degrees(pitch):+.1f} / {degrees(yaw):+.1f} deg\n"
        f"{degrees(wx):+.1f} / {degrees(wy):+.1f} / {degrees(wz):+.1f} deg/s\n"
        f"{data.ncon}"
    )
    set_texts((mujoco.mjtFont.mjFONT_NORMAL, mujoco.mjtGridPos.mjGRID_TOPRIGHT, labels, values))
