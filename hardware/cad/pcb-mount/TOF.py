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
)

# X spans the two arms, Y runs from their tips to the bridge, and Z is the print axis.
PART_HEIGHT = 6.0
ARM_OUTSIDE_WIDTH = 32.0
WALL = 2.0
HALF_LENGTH = 10.136157
TAB_OVERHANG = 1.2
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
PCB_SIDE_CLEARANCE = 0.15
PCB_THICKNESS_CLEARANCE = 0.15
PCB_SEAT_Y = HALF_LENGTH + 2.9  # Keeps the board at the established optical height.
PCB_REAR_CLEARANCE = 1.5
# The six through-holes face the insertion mouth (+Z in tray coordinates).
HEADER_PIN_COUNT = 6
HEADER_PITCH = 2.54
HEADER_EDGE_SETBACK = 1.5  # Approximate distance from the PCB edge to the hole centres.
WIRE_CLEARANCE = 1.5  # Beyond the outer pin centres and toward the PCB centre.
SENSOR_HEIGHT = 1.0
SENSOR_WIDTH = 4.4
SENSOR_DEPTH = 2.4
SENSOR_OFFSET_Z = -1.6  # From the PCB centre toward the edge opposite the header.
OPTIC_LOCAL_Y = PCB_SEAT_Y + PCB_THICKNESS + SENSOR_HEIGHT
OPTICAL_PANEL_THICKNESS = 1.2
COMPONENT_CHANNEL_WIDTH = PCB_BODY_WIDTH + 1.0
INSERTION_COMPONENT_CLEARANCE = 0.25
OPTICAL_PANEL_INSIDE_Y = OPTIC_LOCAL_Y + INSERTION_COMPONENT_CLEARANCE
OPTICAL_PANEL_OUTSIDE_Y = OPTICAL_PANEL_INSIDE_Y + OPTICAL_PANEL_THICKNESS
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

    left_outline = [
        (-inner_arm, tip),
        (-outer_arm, tip),
        (-outer_arm - TAB_OVERHANG, tip + WALL / 2),
        (-outer_arm - TAB_OVERHANG, tip_shoulder),
        (-outer_arm, tip_shoulder),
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
    header_z = tray_center_z + PCB_DEPTH / 2 - HEADER_EDGE_SETBACK
    wire_start_z = header_z - WIRE_CLEARANCE
    wire_end_z = tray_center_z + HOUSING_DEPTH / 2
    wire_width = (HEADER_PIN_COUNT - 1) * HEADER_PITCH + 2 * WIRE_CLEARANCE

    tray = yoke + Pos(0, HALF_LENGTH + outer_height / 2, tray_center_z) * Box(
        HOUSING_WIDTH, outer_height, HOUSING_DEPTH
    )
    tray -= Pos(0, retainer_y + board_slot_height / 2, cut_center_z) * Box(
        slot_width, board_slot_height, cut_depth
    )
    tray -= Pos(0, rear_channel_bottom + rear_channel_height / 2, cut_center_z) * Box(
        COMPONENT_CHANNEL_WIDTH, rear_channel_height, cut_depth
    )
    # The rear of the board faces up after assembly. Open the roof above the
    # header all the way to the mouth so soldered wires can slide in with the PCB.
    tray -= Pos(0, (HALF_LENGTH + retainer_y) / 2, (wire_start_z + wire_end_z) / 2) * Box(
        wire_width, retainer_y - HALF_LENGTH, wire_end_z - wire_start_z
    )
    tray -= Pos(0, seat_top + channel_height / 2, cut_center_z) * Box(
        COMPONENT_CHANNEL_WIDTH, channel_height, cut_depth
    )
    tray -= Pos(
        0, OPTICAL_PANEL_INSIDE_Y + OPTICAL_PANEL_THICKNESS / 2, tray_center_z + SENSOR_OFFSET_Z
    ) * Box(OPTICAL_OPENING_WIDTH, OPTICAL_PANEL_THICKNESS, OPTICAL_OPENING_DEPTH)
    return tray


def tray_position() -> Location:
    """Put the sleeve against the bridge, facing down with its long side along X."""
    return Pos(0, 2 * HALF_LENGTH, PART_HEIGHT) * Rot(180, 0, 0)


def build_shroud() -> Part:
    """Extend the enclosure toward the plate with a relief on each snap-arm side."""
    housing_bottom = 2 * HALF_LENGTH - OPTICAL_PANEL_OUTSIDE_Y
    shroud_bottom = PLATE_CENTER_Y + PLATE_THICKNESS / 2 + SHROUD_PLATE_CLEARANCE
    height = housing_bottom - shroud_bottom
    center = Pos(0, shroud_bottom + height / 2, PART_HEIGHT / 2)
    # The interior cut opens the light path and leaves open slots in both short
    # walls around the arms, while preserving the front and rear walls.
    opening_width = HOUSING_WIDTH - 2 * SHROUD_WALL
    opening_depth = HOUSING_DEPTH - 2 * SHROUD_WALL
    shroud = Box(HOUSING_WIDTH, height, HOUSING_DEPTH)
    shroud -= Box(opening_width, height, opening_depth)
    shroud -= Box(HOUSING_WIDTH, height, PART_HEIGHT + 2 * SHROUD_ARM_CLEARANCE)
    return center * shroud


def build_mount() -> Part:
    """Merge the enclosure, yoke bridge and lower shroud."""
    position = tray_position()
    yoke_in_tray_coordinates = position.inverse() * build_yoke()
    mount = position * build_tray(yoke_in_tray_coordinates) + build_shroud()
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
    ear_radius = 2.6
    for x in (ear_radius - PCB_WIDTH / 2, PCB_WIDTH / 2 - ear_radius):
        pcb += Pos(x, center_y, center_z) * Rot(90, 0, 0) * Cylinder(ear_radius, PCB_THICKNESS)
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
        metavar="DIR",
        help="Export the housing as STEP and STL",
    )
    args = parser.parse_args()
    if not (args.show or args.export):
        parser.error("choose --show, --export DIR, or both")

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
