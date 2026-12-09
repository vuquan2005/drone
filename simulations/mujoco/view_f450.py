"""Open the F450 scene paused for inspection."""

import argparse
from pathlib import Path
from queue import SimpleQueue
from time import sleep

import mujoco
from mujoco import viewer

if __package__:
    from .flight_overlay import set_initial_camera, update_flight_overlay
else:
    from flight_overlay import set_initial_camera, update_flight_overlay


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=Path(__file__).parent / "models" / "f450.xml")
    args = parser.parse_args()
    model = mujoco.MjModel.from_xml_path(str(args.model))
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)

    keys: SimpleQueue[int] = SimpleQueue()
    running = False
    refresh_period = 1 / 60
    steps_per_frame = round(refresh_period / model.opt.timestep)
    print("P: run or pause | R: reset and pause", flush=True)

    with viewer.launch_passive(model, data, key_callback=keys.put) as window:
        set_initial_camera(window, model, data)

        while window.is_running():
            while not keys.empty():
                key = keys.get_nowait()
                if key == ord("P"):
                    running = not running
                elif key == ord("R"):
                    running = False
                    mujoco.mj_resetData(model, data)
                    mujoco.mj_forward(model, data)

            if running:
                mujoco.mj_step(model, data, nstep=steps_per_frame)

            update_flight_overlay(window, data, running)
            window.sync()
            sleep(refresh_period)


if __name__ == "__main__":
    main()
