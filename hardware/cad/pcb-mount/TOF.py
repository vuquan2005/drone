"""TOF sensor mount for the F450 bottom plate. Dimensions are in millimetres."""

import argparse
from math import radians, tan
from pathlib import Path

from build123d import (
    Box,
    Cylinder,
    Edge,
    Location,
    Part,
    Plane,
    Polygon,
    Pos,
    RectangleRounded,
    Rot,
    export_step,
    export_stl,
    extrude,
    fillet,
    loft,
)

# X spans the two arms, Y runs from their tips to the bridge, and Z is the print axis.
PART_HEIGHT = 6.0
ARM_OUTSIDE_WIDTH = 32.0
WALL = 2.0
HALF_LENGTH = 10.136157
TAB_OVERHANG = 1.2
HOOK_EXTENSION_Z = 0.8  # Toward the build plate in the mouth-up orientation.
HOOK_EXTENSION_END_SCALE = 0.75
ARM_ROOT_RADIUS = 0.8
PLATE_GAP = 1.69
PLATE_CENTER_Y = -HALF_LENGTH + WALL + PLATE_GAP / 2
PLATE_THICKNESS = 1.602
# Through-hole dimensions from the STEP, measured in the plate's XZ plane.
FRAME_HOLE_WIDTH = 32.0
FRAME_HOLE_HEIGHT = 12.0
FRAME_HOLE_RADIUS = 3.0
LOCATOR_CLEARANCE = 0.20  # Offset inward from the hole boundary, per side.

# Breakout-board envelope estimated from the photos. Measure at the PCB edges.
PCB_WIDTH = 25.5  # Across the two mounting ears.
PCB_BODY_WIDTH = 16.0  # Between the ears.
PCB_DEPTH = 13.0  # From the header edge to the opposite PCB edge.
PCB_THICKNESS = 1.6
PCB_EAR_RADIUS = 2.6
PCB_EAR_X = PCB_WIDTH / 2 - PCB_EAR_RADIUS
PCB_SIDE_CLEARANCE = 0.15
PCB_THICKNESS_CLEARANCE = 0.15
PCB_SEAT_Y = HALF_LENGTH + 2.9  # Keeps the board at the established optical height.
PCB_REAR_CLEARANCE = 1.5
# Cantilevers in the back of the slot catch the two ears as the board seats.
SNAP_WIDTH = 2.6
SNAP_THICKNESS = 0.9
SNAP_SIDE_GAP = 0.6
SNAP_FLEX_CLEARANCE = 0.75
SNAP_ROOT_RADIUS = 0.35
SNAP_ROOT_OFFSET = 3.6  # From the ear centre toward the blind end.
SNAP_HEIGHT = 0.45  # From the rear surface of the slot toward the PCB.
SNAP_INSERTION_RAMP = 1.8
SNAP_RELEASE_RAMP = 0.6
SNAP_PEAK_OFFSET = 0.25  # Beyond the mouth-side edge of the nominal ear.
WIRE_EXIT_DEPTH = 3.0  # Inward from the insertion mouth along tray Z.
SENSOR_HEIGHT = 1.0
SENSOR_WIDTH = 4.4
SENSOR_DEPTH = 2.4
SENSOR_OFFSET_Z = -1.6  # From the PCB centre toward the edge opposite the header.
TRAY_SHIFT_TOWARD_MOUTH = 0.8  # Centres the optical path closer to the F450 opening.
OPTIC_LOCAL_Y = PCB_SEAT_Y + PCB_THICKNESS + SENSOR_HEIGHT
OPTICAL_PANEL_THICKNESS = 1.2
COMPONENT_CHANNEL_WIDTH = PCB_BODY_WIDTH + 1.0
INSERTION_COMPONENT_CLEARANCE = 0.25
OPTICAL_PANEL_INSIDE_Y = OPTIC_LOCAL_Y + INSERTION_COMPONENT_CLEARANCE
OPTICAL_PANEL_OUTSIDE_Y = OPTICAL_PANEL_INSIDE_Y + OPTICAL_PANEL_THICKNESS
HOUSING_BOTTOM_Y = 2 * HALF_LENGTH - OPTICAL_PANEL_OUTSIDE_Y
# VL53L0X datasheet DS11555 specifies a full system field of view of 25 degrees.
# Project from the entire package face to cover the emitter and receiver.
OPTICAL_FOV_DEG = 25.0
OPTICAL_EDGE_CLEARANCE = 1.0  # Per side, for placement and print variation.
OPTICAL_OPENING_MARGIN = OPTICAL_EDGE_CLEARANCE + (OPTICAL_PANEL_OUTSIDE_Y - OPTIC_LOCAL_Y) * tan(
    radians(OPTICAL_FOV_DEG / 2)
)
OPTICAL_OPENING_WIDTH = SENSOR_WIDTH + 2 * OPTICAL_OPENING_MARGIN
OPTICAL_OPENING_DEPTH = SENSOR_DEPTH + 2 * OPTICAL_OPENING_MARGIN
HOUSING_WIDTH = ARM_OUTSIDE_WIDTH
HOUSING_DEPTH = PCB_DEPTH + 2 * (PCB_SIDE_CLEARANCE + WALL)
SHROUD_WALL = 1.3
SHROUD_PLATE_CLEARANCE = 0.5
SHROUD_ARM_CLEARANCE = 0.4

FRAME_STEP = (
    Path(__file__).resolve().parents[1] / "frame" / "exports" / "FlameWheel_F450_Base_Bottom.stp"
)
# Centre of the front rounded rectangular through-hole in the STEP axes.
FRAME_HOLE_Z = -558.318598982979


def build_yoke() -> Part:
    """Build the two snap arms and their connecting bridge."""
    outer_arm = ARM_OUTSIDE_WIDTH / 2
    inner_arm = outer_arm - WALL
    tip = -HALF_LENGTH
    tip_shoulder = tip + WALL
    inner_shoulder = tip_shoulder + PLATE_GAP
    inner_tab_end = inner_shoulder + WALL

    left_hook = [
        (-inner_arm, tip),
        (-outer_arm, tip),
        (-outer_arm - TAB_OVERHANG, tip + WALL / 2),
        (-outer_arm - TAB_OVERHANG, tip_shoulder),
        (-outer_arm, tip_shoulder),
    ]
    left_outline = [
        *left_hook,
        (-outer_arm, inner_shoulder),
        (-outer_arm - TAB_OVERHANG, inner_shoulder),
        (-outer_arm - TAB_OVERHANG, inner_tab_end),
        (-outer_arm, inner_tab_end),
        (-outer_arm, HALF_LENGTH),
    ]
    right_outline = [(-x, y) for x, y in reversed(left_outline)]
    bridge_inside = [(inner_arm, HALF_LENGTH - WALL), (-inner_arm, HALF_LENGTH - WALL)]
    outline = Polygon(*left_outline, *right_outline, *bridge_inside, align=None)
    part = extrude(outline, amount=PART_HEIGHT, dir=(0, 0, 1))

    # Taper the added thickness on the print-bed side of the hook. Leave the
    # original shoulder and the arm section passing through the plate intact.
    hook_outline = [*left_hook, (-inner_arm, tip_shoulder)]
    hook_center_x = -(inner_arm + outer_arm + TAB_OVERHANG) / 2
    hook_center_y = (tip + tip_shoulder) / 2
    for side in (-1, 1):
        base = Polygon(*((side * x, y) for x, y in hook_outline), align=None)
        end = Polygon(
            *(
                (
                    side * (hook_center_x + (x - hook_center_x) * HOOK_EXTENSION_END_SCALE),
                    hook_center_y + (y - hook_center_y) * HOOK_EXTENSION_END_SCALE,
                )
                for x, y in hook_outline
            ),
            align=None,
        )
        part += loft(
            [Pos(0, 0, PART_HEIGHT) * base, Pos(0, 0, PART_HEIGHT + HOOK_EXTENSION_Z) * end],
            ruled=True,
        )

    # Replace the straight arm sections between the shoulders with the sides
    # of the rounded through-hole profile, inset for assembly clearance.
    fit_profile = RectangleRounded(
        FRAME_HOLE_WIDTH - 2 * LOCATOR_CLEARANCE,
        FRAME_HOLE_HEIGHT - 2 * LOCATOR_CLEARANCE,
        FRAME_HOLE_RADIUS - LOCATOR_CLEARANCE,
    )
    fit_profile = Pos(0, inner_shoulder, PART_HEIGHT / 2) * (Plane.XZ * fit_profile)
    fit_solid = extrude(fit_profile, amount=PLATE_GAP, dir=(0, -1, 0))
    arm_center = (outer_arm + inner_arm) / 2
    gap_center = (tip_shoulder + inner_shoulder) / 2
    for x in (-arm_center, arm_center):
        arm_section = Pos(x, gap_center, PART_HEIGHT / 2) * Box(WALL, PLATE_GAP, FRAME_HOLE_HEIGHT)
        part = (part - arm_section) + (fit_solid & arm_section)

    return part


def build_tray(yoke: Part) -> Part:
    """Cut the board slot, component channels, wire exit and optical window."""
    slot_width = PCB_WIDTH + 2 * PCB_SIDE_CLEARANCE
    slot_depth = PCB_DEPTH + 2 * PCB_SIDE_CLEARANCE
    tray_center_z = PART_HEIGHT / 2
    cut_depth = slot_depth + WALL
    cut_center_z = tray_center_z + WALL / 2
    retainer_y = PCB_SEAT_Y - PCB_THICKNESS_CLEARANCE
    rear_channel_bottom = PCB_SEAT_Y - PCB_REAR_CLEARANCE
    rear_channel_height = retainer_y - rear_channel_bottom
    seat_top = PCB_SEAT_Y + PCB_THICKNESS
    board_slot_height = seat_top - retainer_y
    channel_height = OPTICAL_PANEL_INSIDE_Y - seat_top
    outer_height = OPTICAL_PANEL_OUTSIDE_Y - HALF_LENGTH
    wire_end_z = tray_center_z + HOUSING_DEPTH / 2
    wire_width = 2 * (PCB_EAR_X - SNAP_WIDTH / 2 - SNAP_SIDE_GAP)

    tray = yoke + Pos(0, HALF_LENGTH + outer_height / 2, tray_center_z) * Box(
        HOUSING_WIDTH, outer_height, HOUSING_DEPTH
    )
    tray -= Pos(0, retainer_y + board_slot_height / 2, cut_center_z) * Box(
        slot_width, board_slot_height, cut_depth
    )
    tray -= Pos(0, rear_channel_bottom + rear_channel_height / 2, cut_center_z) * Box(
        COMPONENT_CHANNEL_WIDTH, rear_channel_height, cut_depth
    )
    # Thin wires turn toward the mouth in the rear channel before exiting.
    # Carry the outer cut to both spring reliefs to avoid thin webs.
    tray -= Pos(0, (HALF_LENGTH + retainer_y) / 2, wire_end_z - WIRE_EXIT_DEPTH / 2) * Box(
        wire_width, retainer_y - HALF_LENGTH, WIRE_EXIT_DEPTH
    )
    tray -= Pos(0, seat_top + channel_height / 2, cut_center_z) * Box(
        COMPONENT_CHANNEL_WIDTH, channel_height, cut_depth
    )
    tray -= Pos(
        0, OPTICAL_PANEL_INSIDE_Y + OPTICAL_PANEL_THICKNESS / 2, tray_center_z + SENSOR_OFFSET_Z
    ) * Box(OPTICAL_OPENING_WIDTH, OPTICAL_PANEL_THICKNESS, OPTICAL_OPENING_DEPTH)
    return add_pcb_snaps(tray, retainer_y, tray_center_z, wire_end_z)


def add_pcb_snaps(tray: Part, slot_back_y: float, ear_z: float, mouth_z: float) -> Part:
    """Free a spring tongue over each ear and add the ramp that catches it."""
    root_z = ear_z - SNAP_ROOT_OFFSET
    relief_depth = mouth_z - root_z
    relief_z = (root_z + mouth_z) / 2
    tongue_back_y = slot_back_y - SNAP_THICKNESS
    relief_bottom_y = tongue_back_y - SNAP_FLEX_CLEARANCE
    peak_z = ear_z + PCB_EAR_RADIUS + SNAP_PEAK_OFFSET
    back_gap = Box(SNAP_WIDTH + 2 * SNAP_SIDE_GAP, SNAP_FLEX_CLEARANCE, relief_depth)
    # Round the re-entrant corner where the rear clearance meets the spring root.
    root_edge = [
        edge
        for edge in back_gap.edges()
        if abs(edge.center().Y - SNAP_FLEX_CLEARANCE / 2) < 1e-6
        and abs(edge.center().Z + relief_depth / 2) < 1e-6
    ]
    back_gap = fillet(root_edge, radius=SNAP_ROOT_RADIUS)
    side_height = slot_back_y - relief_bottom_y
    side_gap = Box(SNAP_SIDE_GAP, side_height, relief_depth)
    ramp = Polygon(
        (slot_back_y, peak_z - SNAP_RELEASE_RAMP),
        (slot_back_y + SNAP_HEIGHT, peak_z),
        (slot_back_y, peak_z + SNAP_INSERTION_RAMP),
        align=None,
    )
    catch = extrude(Plane.YZ * ramp, amount=SNAP_WIDTH, dir=(1, 0, 0))
    for x in (-PCB_EAR_X, PCB_EAR_X):
        tray -= Pos(x, (relief_bottom_y + tongue_back_y) / 2, relief_z) * back_gap
        for side in (-1, 1):
            gap_x = x + side * (SNAP_WIDTH + SNAP_SIDE_GAP) / 2
            tray -= Pos(gap_x, (relief_bottom_y + slot_back_y) / 2, relief_z) * side_gap
        tray += Pos(x - SNAP_WIDTH / 2, 0, 0) * catch
    return tray


def tray_position() -> Location:
    """Put the sleeve against the bridge, facing down with its long side along X."""
    return Pos(0, 2 * HALF_LENGTH, PART_HEIGHT - TRAY_SHIFT_TOWARD_MOUTH) * Rot(180, 0, 0)


def build_shroud() -> Part:
    """Shield the optical path from the closed end and clear both snap arms."""
    shroud_bottom = PLATE_CENTER_Y + PLATE_THICKNESS / 2 + SHROUD_PLATE_CLEARANCE
    height = HOUSING_BOTTOM_Y - shroud_bottom
    center = Pos(0, shroud_bottom + height / 2, PART_HEIGHT / 2 - TRAY_SHIFT_TOWARD_MOUTH)
    # Leave the mouth side (-Z) open to eliminate its overhang when printed mouth-up.
    # The shortened shroud meets the optical panel below the PCB rails.
    opening_width = HOUSING_WIDTH - 2 * SHROUD_WALL
    opening_depth = HOUSING_DEPTH - 2 * SHROUD_WALL
    shroud = Pos(0, 0, SHROUD_WALL / 2) * Box(HOUSING_WIDTH, height, HOUSING_DEPTH - SHROUD_WALL)
    shroud -= Box(opening_width, height, opening_depth)
    # The arms stay centred on the frame opening as the housing moves.
    shroud -= Pos(0, 0, TRAY_SHIFT_TOWARD_MOUTH) * Box(
        HOUSING_WIDTH, height, PART_HEIGHT + 2 * SHROUD_ARM_CLEARANCE
    )
    return center * shroud


def build_mount() -> Part:
    """Merge the enclosure, yoke bridge and lower shroud."""
    position = tray_position()
    yoke_in_tray_coordinates = position.inverse() * build_yoke()
    mount = position * build_tray(yoke_in_tray_coordinates) + build_shroud()
    inner_arm = ARM_OUTSIDE_WIDTH / 2 - WALL
    # The enclosure forms the effective root of each arm after the union.
    root_edges = [
        edge
        for edge in mount.edges()
        if abs(abs(edge.center().X) - inner_arm) < 1e-6
        and abs(edge.center().Y - HOUSING_BOTTOM_Y) < 1e-6
        and abs(edge.bounding_box().size.Z - PART_HEIGHT) < 1e-6
    ]
    mount = fillet(root_edges, radius=ARM_ROOT_RADIUS)
    mount.label = "TOF housing with F450 clips"
    return mount


def frame_in_part_coordinates() -> Part:
    """Translate the STEP plate while preserving the F450 assembly axes."""
    from build123d import import_step

    offset = Pos(0, PLATE_CENTER_Y, PART_HEIGHT / 2 - FRAME_HOLE_Z)
    frame = offset * import_step(FRAME_STEP)
    frame.label = "F450 bottom plate"
    return frame


def tray_preview(mount: Part) -> tuple:
    """Show the estimated PCB above the plate and a sightline through the slot."""
    center_z = PART_HEIGHT / 2
    center_y = PCB_SEAT_Y + PCB_THICKNESS / 2
    pcb = Pos(0, center_y, center_z) * Box(PCB_BODY_WIDTH, PCB_THICKNESS, PCB_DEPTH)
    for x in (-PCB_EAR_X, PCB_EAR_X):
        pcb += Pos(x, center_y, center_z) * Rot(90, 0, 0) * Cylinder(PCB_EAR_RADIUS, PCB_THICKNESS)
    pcb.label = "TOF PCB (reference)"

    # VL53L0X package envelope. The optic faces away from the PCB and tray floor.
    chip_base_y = PCB_SEAT_Y + PCB_THICKNESS
    sensor_z = center_z + SENSOR_OFFSET_Z
    sensor = Pos(0, chip_base_y + SENSOR_HEIGHT / 2, sensor_z) * Box(
        SENSOR_WIDTH, SENSOR_HEIGHT, SENSOR_DEPTH
    )
    sensor.label = "VL53L0X optical face (reference)"
    axis = Edge.make_line((0, OPTIC_LOCAL_Y, sensor_z), (0, OPTIC_LOCAL_Y + 25, sensor_z))
    axis.label = "Downward ranging axis"

    position = tray_position()
    return (
        frame_in_part_coordinates(),
        mount,
        *(position * item for item in (pcb, sensor, axis)),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--show", action="store_true", help="Preview the seated part in OCP Viewer")
    parser.add_argument(
        "--export",
        type=Path,
        nargs="?",
        const=Path(__file__).resolve().with_name("exports"),
        metavar="DIR",
        help="Export the housing as STEP and STL (default directory: exports/ next to this script)",
    )
    args = parser.parse_args()
    if not (args.show or args.export):
        parser.error("choose --show, --export, or both")

    mount = build_mount()
    if args.export:
        args.export.mkdir(parents=True, exist_ok=True)
        name = Path(__file__).stem
        export_step(mount, args.export / f"{name}.step")
        export_stl(mount, args.export / f"{name}.stl")
    if args.show:
        from ocp_vscode import show

        show(
            *tray_preview(mount),
            colors=[None, "orange", "green", "gray", "red"],
        )


if __name__ == "__main__":
    main()
