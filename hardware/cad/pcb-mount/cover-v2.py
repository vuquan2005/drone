"""Removable electronics cover for mount-top-v2. Dimensions are in mm."""

import argparse
from pathlib import Path

from build123d import (
    Align,
    Box,
    Compound,
    Cylinder,
    FontStyle,
    Plane,
    Polygon,
    Pos,
    RectangleRounded,
    Rot,
    Text,
    chamfer,
    export_step,
    export_stl,
    extrude,
    fillet,
    import_stl,
    Wire,
)

# Assembled coordinates: X across the board, +Y toward the IMU and cable loom,
# Z=0 on the upper surface of mount-top-v2. The STL is exported roof-down.
MOUNT_WIDTH = 81.0
MOUNT_LENGTH = 101.0
MOUNT_THICKNESS = 1.5
FIT_CLEARANCE = 0  # Per side of the printed mounting plate.
WALL = 1.6
ROOF = 1.0
HEIGHT = 30.0  # Leave room to bend the ESC leads above their ~21 mm plugs.
SKIRT_BOTTOM = -3.2
INNER_CORNER_RADIUS = 8.5
CORNER_RADIUS = INNER_CORNER_RADIUS + WALL
ROOF_BEVEL = 0.45
COVER_WIDTH = MOUNT_WIDTH + 2 * (FIT_CLEARANCE + WALL)
COVER_LENGTH = MOUNT_LENGTH + 2 * (FIT_CLEARANCE + WALL)
MARK_TEXT = "CODT03"
MARK_SIZE = 6.0
MARK_SUBTITLE = "HaUI · 2023–2026"
MARK_SUBTITLE_SIZE = 3.2
MARK_LEFT_X = -32.0
MARK_DEPTH = 0.2

# Corner hole locations measured from the two v2 STLs. The actual rubber
# dampers and their movement envelope are estimated from the assembly photo.
DAMPER_CLEARANCE_HEIGHT = 5.0  # Above the top surface of mount-top-v2.
DAMPER_TOP_RADIUS = 7.5
DAMPER_BOTTOM_RADIUS = 6.5

RAIL_ENGAGEMENT = 0.5
RAIL_AXIAL_CLEARANCE = 0.20
RAIL_TIP_HEIGHT = 0.4

# Estimated from two ruler photos using the 75 x 95 mm corner-hole pattern
# of mount-top-v2 as the XY reference. Heights are from the side-view photo.
PCB_WIDTH = 70.0
PCB_LENGTH = 90.0
PCB_THICKNESS = 1.6
PCB_BASE_Z = 3.0
PCB_TOP = PCB_BASE_Z + PCB_THICKNESS
LED_CENTERS = ((-21.0, 31.0), (-14.0, 31.0))
LED_SLOT_WIDTH = 3.5
LED_SLOT_LENGTH = 11.0
LED_SLOT_Y = 31.0
SWITCH_CENTER_Y = 9.5
SWITCH_OPENING_WIDTH = 18.0
SWITCH_OPENING_TOP = 21.0
USB_CENTER_Y = -15.0
# Reset button center estimated from the top-view assembly photo.
RESET_CENTER = (-24.0, -25.0)
RESET_HOLE_DIAMETER = 4.0
ESC_X = 32.5
# Pair each connector row with its route through the shared side notch.
ESC_ROUTES_Y = ((-20.0, -22.0), (-37.0, -34.0))
ESC_EXIT_Y = -31.0
ESC_EXIT_WIDTH = 26.0  # From Y=-18 to Y=-44, overlapping the rear damper cutout.
ESC_EXIT_TOP = 16.0
ESC_EXIT_Z = 12.0
ESC_CONNECTOR_TOP = 21.0
LOOM_EXIT_X = 27.5  # Share the end-wall clearance beside the upper-right damper.
LOOM_EXIT_WIDTH = 10.0
LOOM_EXIT_TOP = 14.0
CABLE_JUNCTION_RADIUS = 1.5

MOUNT_STL = Path(__file__).resolve().with_name("exports") / "mount-top-v2.stl"


def wall_opening(angle, half_extent, offset, width, top, radius=1.5):
    """Cut a rounded, open-bottom notch through one straight side wall."""
    bottom = SKIRT_BOTTOM - 2.0
    section = Plane.YZ * RectangleRounded(width, top - bottom, radius)
    section = Pos(half_extent - 3, offset, (top + bottom) / 2) * section
    return Rot(0, 0, angle) * extrude(section, amount=7, dir=(1, 0, 0))


def snap_rail(half_extent, length, angle):
    """Continuous tapered hook and seating stop along a straight mount edge."""
    inside = half_extent + FIT_CLEARANCE
    hook_tip = half_extent - RAIL_ENGAGEMENT
    hook_top = -MOUNT_THICKNESS - RAIL_AXIAL_CLEARANCE
    shoulder_width = 0.4
    ramp_start = hook_top + inside - hook_tip - shoulder_width
    # A short flat shoulder catches the plate. The preceding 45-degree
    # ramp limits the unsupported lip when the cover is printed roof-down.
    hook = Polygon(
        (inside + 0.4, ramp_start),
        (inside, ramp_start),
        (hook_tip + shoulder_width, hook_top),
        (hook_tip, hook_top),
        (hook_tip, hook_top - RAIL_TIP_HEIGHT),
        (inside, SKIRT_BOTTOM),
        (inside + 0.4, SKIRT_BOTTOM),
        align=None,
    )
    # The pad rests on the top plate, setting the cover height. Its upper
    # ramp also lets the pad print with the roof on the build plate.
    stop = Polygon(
        (inside + 0.4, 0),
        (inside - 1.7, 0),
        (inside - 1.7, 0.35),
        (inside, 2.05),
        (inside + 0.4, 2.05),
        align=None,
    )
    origin = Pos(0, -length / 2, 0)
    hook = extrude(origin * (Plane.XZ * hook), amount=length, dir=(0, 1, 0))
    stop = extrude(origin * (Plane.XZ * stop), amount=length, dir=(0, 1, 0))
    rotation = Rot(0, 0, angle)
    return rotation * hook, rotation * stop


def build_cover():
    """Build the shell, access openings and four retaining rails."""
    outer = Pos(0, 0, SKIRT_BOTTOM) * RectangleRounded(COVER_WIDTH, COVER_LENGTH, CORNER_RADIUS)
    cover = extrude(outer, amount=HEIGHT - SKIRT_BOTTOM)
    roof_edges = [edge for edge in cover.edges() if abs(edge.center().Z - HEIGHT) < 1e-6]
    cover = chamfer(roof_edges, length=ROOF_BEVEL)
    inside = Pos(0, 0, SKIRT_BOTTOM - 1) * RectangleRounded(
        COVER_WIDTH - 2 * WALL, COVER_LENGTH - 2 * WALL, INNER_CORNER_RADIUS
    )
    cover -= extrude(inside, amount=HEIGHT - ROOF - SKIRT_BOTTOM + 1)

    # Run the retaining rails along all four straight sides. The subsequent
    # damper and cable cutouts also trim the rails where clearance is needed.
    for angle, extent, length in (
        (0, MOUNT_WIDTH / 2, COVER_LENGTH - 2 * CORNER_RADIUS),
        (180, MOUNT_WIDTH / 2, COVER_LENGTH - 2 * CORNER_RADIUS),
        (90, MOUNT_LENGTH / 2, COVER_WIDTH - 2 * CORNER_RADIUS),
        (-90, MOUNT_LENGTH / 2, COVER_WIDTH - 2 * CORNER_RADIUS),
    ):
        hook, stop = snap_rail(extent, length, angle)
        cover = cover + hook + stop

    # Open the skirt around both ends of each vibration isolator. The roof
    # remains above this clearance so the electronics are still concealed.
    for sx in (-1, 1):
        for sy in (-1, 1):
            for x, y, radius in (
                (37.5, 47.5, DAMPER_TOP_RADIUS),
                (41.5, 51.5, DAMPER_BOTTOM_RADIUS),
            ):
                bottom = SKIRT_BOTTOM - 1
                height = DAMPER_CLEARANCE_HEIGHT - bottom
                cover -= Pos(sx * x, sy * y, bottom + height / 2) * Cylinder(radius, height)

    # The shared ESC notches open into the rear damper cutouts, just as the
    # sleeve outlet opens into the front cutout. VBAT uses the left notch.
    for side, angle in ((1, 0), (-1, 180)):
        cover -= wall_opening(
            angle, MOUNT_WIDTH / 2, side * ESC_EXIT_Y, ESC_EXIT_WIDTH, ESC_EXIT_TOP
        )
    cover -= wall_opening(90, MOUNT_LENGTH / 2, -LOOM_EXIT_X, LOOM_EXIT_WIDTH, LOOM_EXIT_TOP)

    # Round the three edges across the wall where a cable notch meets the
    # flat top of a damper cutout.
    esc_rear_y = ESC_EXIT_Y - ESC_EXIT_WIDTH / 2
    loom_right_x = LOOM_EXIT_X + LOOM_EXIT_WIDTH / 2
    junction_edges = []
    for edge in cover.edges():
        x, y, z = edge.center()
        if abs(z - DAMPER_CLEARANCE_HEIGHT) < 1e-6 and (
            abs(y - esc_rear_y) < 1e-6 or abs(x - loom_right_x) < 1e-6
        ):
            junction_edges.append(edge)
    cover = fillet(junction_edges, CABLE_JUNCTION_RADIUS)

    # Only the slide switch needs external access on the left.
    cover -= wall_opening(
        180, MOUNT_WIDTH / 2, -SWITCH_CENTER_Y, SWITCH_OPENING_WIDTH, SWITCH_OPENING_TOP, 2
    )
    # Recessed reset access for a narrow tool after the cover is fitted.
    cover -= Pos(*RESET_CENTER, HEIGHT - ROOF / 2) * Cylinder(RESET_HOLE_DIAMETER / 2, ROOF + 2)
    # Two matching rounded slots sit directly above the status LEDs.
    for x, _ in LED_CENTERS:
        slot = Pos(x, LED_SLOT_Y, HEIGHT - ROOF - 1) * RectangleRounded(
            LED_SLOT_WIDTH, LED_SLOT_LENGTH, 1.6
        )
        cover -= extrude(slot, amount=ROOF + 2)

    # Engrave only the outer face of the roof.
    for label, size, x, y, alignment in (
        (MARK_TEXT, MARK_SIZE, MARK_LEFT_X, 18, Align.MIN),
        (MARK_SUBTITLE, MARK_SUBTITLE_SIZE, MARK_LEFT_X, 12, Align.MIN),
        ("↑ FRONT", 3.5, 0, 40, Align.CENTER),  # +Y toward motors M1 and M4.
        ("RST", 3.5, RESET_CENTER[0], RESET_CENTER[1] - 5.5, Align.CENTER),
    ):
        mark = Pos(x, y, HEIGHT - MARK_DEPTH) * Text(
            label,
            font_size=size,
            font="DejaVu Sans",
            font_style=FontStyle.BOLD,
            align=(alignment, Align.CENTER),
        )
        cover -= extrude(mark, amount=MARK_DEPTH + 1)

    cover.label = "Perfboard cover v2"
    return cover


def assembly_preview(cover, exploded=False):
    """Show the existing mount and estimated component envelopes and wire routes."""
    mount = Pos(0, 0, -MOUNT_THICKNESS) * import_stl(MOUNT_STL)
    pcb = Pos(0, 0, PCB_BASE_Z + PCB_THICKNESS / 2) * Box(PCB_WIDTH, PCB_LENGTH, PCB_THICKNESS)
    mcu = Pos(2.5, -19.5, (PCB_TOP + 16.0) / 2) * Box(52, 42, 16.0 - PCB_TOP)
    usb = Pos(-22, USB_CENTER_Y, 17.0) * Box(6, 8, 3)
    imu = Pos(0, 24, PCB_TOP + 3) * Box(20, 12, 4)
    leds = Compound(
        children=[Pos(x, y, PCB_TOP + 5.0) * Cylinder(2.5, 10.0) for x, y in LED_CENTERS]
    )
    switch = Pos(-32, SWITCH_CENTER_Y, PCB_TOP + 2.5) * Box(5, 9, 5)
    switch += Pos(-32, SWITCH_CENTER_Y, PCB_TOP + 6.75) * Box(3, 4, 3.5)

    # Routes are indicative only. Reference components and wires are not
    # included in the exported cover and can be hidden in OCP CAD Viewer.
    esc_routes = []
    esc_connectors = []
    for side in (-1, 1):
        for connector_y, exit_y in ESC_ROUTES_Y:
            esc_connectors.append(
                Pos(side * ESC_X, connector_y, (PCB_TOP + ESC_CONNECTOR_TOP) / 2)
                * Box(4.5, 7, ESC_CONNECTOR_TOP - PCB_TOP)
            )
            esc_routes.append(
                Wire.make_polygon(
                    [
                        (side * ESC_X, connector_y, ESC_CONNECTOR_TOP),
                        (side * ESC_X, connector_y, HEIGHT - ROOF - 2),
                        (side * 38.5, exit_y, HEIGHT - ROOF - 2),
                        (side * 38.5, exit_y, ESC_EXIT_Z),
                        (side * 47, exit_y, ESC_EXIT_Z),
                        (side * 50, exit_y, SKIRT_BOTTOM),
                    ],
                    close=False,
                )
            )
    vbat_exit_y = ESC_ROUTES_Y[-1][1] + 2.5
    vbat = Wire.make_polygon(
        [
            (-10, -43, PCB_TOP + 2),
            (-27, -43, PCB_TOP + 2),
            (-37, vbat_exit_y, ESC_EXIT_Z),
            (-47, vbat_exit_y, ESC_EXIT_Z),
            (-50, vbat_exit_y, SKIRT_BOTTOM),
        ],
        close=False,
    )
    loom = Wire.make_polygon(
        [(24, 9, 9), (LOOM_EXIT_X, 28, 9), (LOOM_EXIT_X, 62, 9)],
        close=False,
    )
    if exploded:
        cover = Pos(0, 0, 35) * cover

    # Name and color are kept beside each object for the viewer's tree.
    return (
        (mount, "mount-top-v2 (STL)", "#b2b6bc"),
        (pcb, "Perfboard (reference)", "#187947"),
        (mcu, "STM32 board (reference)", "#303238"),
        (usb, "USB port (reference)", "#c0c4c8"),
        (imu, "IMU (reference)", "#804895"),
        (leds, "LEDs (reference)", "#f7e6a4"),
        (switch, "Slide switch (reference)", "#4b4b4b"),
        (Compound(children=esc_connectors), "ESC connectors (reference)", "#3d4148"),
        (Compound(children=esc_routes), "ESC leads (route)", "#eaa75a"),
        (vbat, "VBAT sense (route)", "#24b34b"),
        (loom, "Cable sleeve (route)", "#dddddd"),
        (cover, "Cover", "#33363a"),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--show", action="store_true", help="Preview the assembly in OCP CAD Viewer"
    )
    parser.add_argument(
        "--exploded", action="store_true", help="Lift the cover in the assembly preview"
    )
    parser.add_argument(
        "--port", type=int, help="OCP CAD Viewer port when several viewers are open"
    )
    parser.add_argument(
        "--export",
        type=Path,
        nargs="?",
        const=Path(__file__).resolve().with_name("exports"),
        metavar="DIR",
        help="Export STEP (assembled orientation) and STL (roof down)",
    )
    args = parser.parse_args()
    if not (args.show or args.export):
        parser.error("choose --show, --export, or both")

    cover = build_cover()
    if not cover.is_valid or len(cover.solids()) != 1:
        raise ValueError("Cover must be a single valid solid")
    if args.export:
        args.export.mkdir(parents=True, exist_ok=True)
        name = Path(__file__).stem
        export_step(cover, args.export / f"{name}.step")
        print_part = Pos(0, 0, HEIGHT) * Rot(180, 0, 0) * cover
        export_stl(print_part, args.export / f"{name}.stl")
        print(f"Volume: {cover.volume / 1000:.2f} cm³")
    if args.show:
        from ocp_vscode import Camera, show

        objects, names, colors = zip(*assembly_preview(cover, args.exploded))
        alphas = [1.0] * (len(objects) - 1) + [1.0 if args.exploded else 0.25]
        show(
            *objects,
            names=list(names),
            colors=list(colors),
            alphas=alphas,
            port=args.port,
            reset_camera=Camera.ISO,
        )


if __name__ == "__main__":
    main()
