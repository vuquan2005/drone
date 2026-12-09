"""Send commands to the local MuJoCo simulator from two virtual sticks."""

import argparse
from dataclasses import asdict
import json
import socket
import tkinter as tk

from simulations.mujoco.commands import Command, DISABLED, MAX_TILT_RAD

RADIUS = 92
LEFT = (160, 173)
RIGHT = (460, 173)
ARROWS = ("Left", "Right", "Up", "Down")
BACKGROUND = "#121a24"
TRACK = "#293849"
TEXT = "#edf3f9"
ACTIVE = "#62d9aa"


def stick_position(center, x, y):
    return tuple(
        max(-1, min(1, (value - origin) / RADIUS)) for value, origin in zip((x, y), center)
    )


def draw_stick(canvas, center):
    x, y = center
    canvas.create_rectangle(
        x - RADIUS, y - RADIUS, x + RADIUS, y + RADIUS, fill="#1c2734", outline=TRACK
    )
    canvas.create_line(x - RADIUS, y, x + RADIUS, y, fill=TRACK)
    canvas.create_line(x, y - RADIUS, x, y + RADIUS, fill=TRACK)
    return canvas.create_oval(0, 0, 0, 0, outline="")


def run(root, send):
    root.title("F450 Virtual Joysticks")
    root.resizable(False, False)
    canvas = tk.Canvas(root, width=620, height=370, bg=BACKGROUND, highlightthickness=0)
    canvas.pack()
    enabled = False
    attitude = False
    mouse_stick = None
    left = (0, 1)
    right = (0, 0)
    pressed_arrows = set()

    def label(x, y, text):
        return canvas.create_text(x, y, text=text, anchor="w", fill=TEXT, font="TkDefaultFont")

    canvas.create_rectangle(32, 19, 194, 53, fill=TRACK, outline="")
    canvas.create_rectangle(461, 19, 588, 53, fill=TRACK, outline="")
    output_label = label(51, 36, "Output off")
    mode_label = label(481, 36, "Rate")
    left_knob = draw_stick(canvas, LEFT)
    right_knob = draw_stick(canvas, RIGHT)
    throttle_label = label(68, 289, "")
    label(368, 289, "Roll / Pitch")
    label(32, 325, "Click Output to enable or stop. Drag either stick.")
    label(32, 349, "Use arrow keys for roll/pitch while dragging the left stick.")

    def release(_event=None):
        nonlocal mouse_stick, left, right
        mouse_stick = None
        left = (0, left[1])
        right = (0, 0)
        pressed_arrows.clear()

    def disable():
        nonlocal enabled, left
        enabled = False
        release()
        left = (0, 1)

    def drag(event):
        nonlocal left, right
        if mouse_stick is LEFT:
            left = stick_position(LEFT, event.x, event.y)
        elif mouse_stick is RIGHT:
            right = stick_position(RIGHT, event.x, event.y)

    def click(event):
        nonlocal enabled, attitude, mouse_stick
        canvas.focus_set()
        if 32 <= event.x <= 194 and 19 <= event.y <= 53:
            if enabled:
                disable()
            else:
                enabled = True
        elif 461 <= event.x <= 588 and 19 <= event.y <= 53:
            attitude = not attitude
        elif enabled:
            for center in (LEFT, RIGHT):
                if abs(event.x - center[0]) <= RADIUS and abs(event.y - center[1]) <= RADIUS:
                    mouse_stick = center
                    drag(event)
                    break

    def key_down(event):
        if event.keysym == "Escape":
            root.destroy()
        elif mouse_stick is LEFT and event.keysym in ARROWS:
            pressed_arrows.add(event.keysym)

    def key_up(event):
        pressed_arrows.discard(event.keysym)

    def tick():
        throttle = (1 - left[1]) / 2
        yaw = 1.5 * left[0]
        roll, pitch = right
        if mouse_stick is LEFT:
            roll = int("Right" in pressed_arrows) - int("Left" in pressed_arrows)
            pitch = int("Down" in pressed_arrows) - int("Up" in pressed_arrows)
        if not enabled:
            command = DISABLED
        elif attitude:
            command = Command(
                True, throttle, (0, 0, yaw), (roll * MAX_TILT_RAD, pitch * MAX_TILT_RAD)
            )
        else:
            command = Command(True, throttle, (1.5 * roll, 1.5 * pitch, yaw))
        send(command)

        color = ACTIVE if enabled else "#8fa6bb"
        canvas.itemconfigure(
            output_label,
            text="Output on" if enabled else "Output off",
            fill=ACTIVE if enabled else TEXT,
        )
        canvas.itemconfigure(mode_label, text="Attitude" if attitude else "Rate")
        canvas.itemconfigure(throttle_label, text=f"Throttle {throttle:.0%}  /  Yaw")
        for knob, center, position in ((left_knob, LEFT, left), (right_knob, RIGHT, (roll, pitch))):
            x, y = (origin + axis * (RADIUS - 13) for origin, axis in zip(center, position))
            canvas.coords(knob, x - 12, y - 12, x + 12, y + 12)
            canvas.itemconfigure(knob, fill=color)
        root.after(20, tick)

    canvas.bind("<ButtonPress-1>", click)
    canvas.bind("<B1-Motion>", drag)
    canvas.bind("<ButtonRelease-1>", release)
    canvas.bind("<FocusOut>", lambda _event: disable())
    root.bind("<KeyPress>", key_down)
    root.bind("<KeyRelease>", key_up)
    tick()
    root.mainloop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=9000)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be in [1, 65535]")

    try:
        root = tk.Tk()
    except tk.TclError as error:
        parser.exit(1, f"Could not open the virtual joystick window: {error}\n")
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:

        def send(command):
            sock.sendto(json.dumps(asdict(command)).encode("utf-8"), ("127.0.0.1", args.port))

        try:
            run(root, send)
        finally:
            send(DISABLED)


if __name__ == "__main__":
    main()
