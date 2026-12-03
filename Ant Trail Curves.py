# SPDX-License-Identifier: GPL-3.0-or-later
"""This script adds editable animated ant trails to Blender curves."""

import math
import traceback
from pathlib import Path
from typing import Any

import bpy
from bpy.props import (
    BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty,
    IntProperty, PointerProperty,
)

bl_info = {
    "name": "Ant Trail Curves",
    "author": "Onri Benally",
    "version": (1, 0, 0),
    "blender": (5, 3, 0),
    "location": "3D View > Sidebar > Ant Trail; Add > Curve",
    "description": (
        'Animated shaped ants, surface trails, fillets, and Fog Glow'
    ),
    "category": "Add Curve",
}

MAX_SPLINES_PER_OBJECT = 256
MAX_GENERATED_PATH_POINTS = 300000
SPLINE_COUNT_KEY = "ant_trail_spline_count"
BATCH_TEXT_NAME = "Ant Trail | Batch Report"
DEFAULT_PRESET = "STRAIGHT"
ADDON_VERSION_TEXT = "1.0.0"
PULSE_COLOR = (0.015, 0.25, 1.0, 1.0)
PULSE_STRENGTH = 50.0
ALT_PULSE_COLOR = (1.0, 0.055, 0.012, 1.0)
ALT_PULSE_STRENGTH = 50.0
TUBE_COLOR = (0.012, 0.024, 0.06, 1.0)
TUBE_STRENGTH = 0.6
MAX_PULSES = 5000
MIN_LENGTH = 1.0e-6
GROUP_NAME = "Ant Trail Curves | Geometry"
GROUP_TAG = "ant_trail_schema"
GROUP_SCHEMA = 3
SUPPORTED_GROUP_TAGS = (1, 2, GROUP_SCHEMA)
GRAPH_REVISION_KEY = "ant_trail_graph_revision"
GRAPH_REVISION = "corner_follow_1"
MATERIAL_INPUTS = (
    "Tube Material", "Pulse Material", "Alternate Pulse Material", "Surface Material"
)
REPAIR_TEXT_NAME = "Ant Trail | Repair Report"
BACKUP_KEY = "ant_trail_original_settings"
GLOW_TAG = "ant_trail_glow"
ERROR_TEXT_NAME = "Ant Trail | Last Error"
GLOW_ERRORS: dict[str, str] = {}
FOG_GLOW_DEFAULTS = {"Threshold": 1.0, "Strength": 1.0, "Size": 0.5}
EMITTER_GROUP_NODE = "Ant Trail Source"
MASK_ATTRIBUTE = "ant_trail_mask"
ALT_MASK_ATTRIBUTE = "ant_trail_alt_mask"
BACKGROUND_ATTRIBUTE = "ant_trail_background"
GENERATED_PRESET_KEY = "ant_trail_generated_preset"
LIVE_PRESET_UPDATE_GUARD = False
DEFAULTS = {
    "Fit Spacing": True, "Pulse Count": 32, "Target Spacing": 0.45,
    "Animate": True, "Reverse": False, "Use Loop Period": False,
    "Frames per Lap": 240, "Speed": 0.9, "Phase": 0.0,
    "Show Tube": True, "Tube Radius": 0.025, "Show Pulses": True,
    "Pulse Shape": 0, "Pulse Radius": 0.065, "Pulse Length": 0.25,
    "Pulse Stretch": 1.0, "Width Scale": 1.0, "Height Scale": 1.0,
    "Arrow Shaft Factor": 1.0, "Arrow Head Factor": 0.45,
    "Arrow Joint Overlap": 0.04, "Arrow Reverse": False,
    "Arrow Alternate": False, "Alternate Ant Colors": False,
    "Bend Ants": False, "Surface Mode": False,
    "Blur Surface Edges": True, "Blur Iterations": 15,
    "Surface Width": 0.09, "Surface Angle": 0.0, "Wrap Surface": False,
    "Surface Samples": 2048, "Fillet Corners": False,
    "Fillet Radius": 0.15, "Fillet Subdivisions": 16,
    "Curve Resolution": 64,
    "Tube Sides": 48, "Pulse Detail": 3, "Realize Instances": False,
}
PRESET_DEFAULTS = {
    "length": 8.0, "width": 8.0, "height": 4.0, "radius": 3.0,
    "inner_ratio": 0.4, "turns": 6, "coil_radius": 0.45,
    "waves": 3, "amplitude": 0.4, "samples_per_turn": 32,
    "star_points": 5, "fillet": False, "fillet_radius": 0.15,
    "fillet_subdivisions": 16,
    "multi_lines": False, "multi_line_count": 3,
    "multi_line_spacing": 0.0, "multi_line_vertical_spacing": 0.0,
    "fractal_size": 8.0, "hilbert_iterations": 4,
    "hilbert_3d_iterations": 3, "fibonacci_iterations": 10,
    "lorenz_sigma": 10.0, "lorenz_rho": 28.0,
    "lorenz_beta": 8.0 / 3.0, "lorenz_dt": 0.005,
    "lorenz_steps": 4000, "lorenz_warmup": 1000,
    "lorenz_stride": 2, "lorenz_size": 8.0,
    "lorenz_x0": 0.1, "lorenz_y0": 0.0, "lorenz_z0": 0.0,
    "mobius_width": 1.75, "mobius_lines": 7, "mobius_samples": 96,
    "mobius_half_twists": 1,
}

ARROW_DIRECTION_ITEMS = (
    ("FORWARD", "Forward", "Arrow head follows the ant travel direction", 0),
    ("REVERSE", "Reverse", "Arrow head faces opposite the ant travel direction", 1),
    (
        "ALTERNATING",
        "Alternating",
        "Successive arrows alternate between forward and reverse headings",
        2,
    ),
)

SHAPE_ITEMS = (
    ("CYLINDER", "Cylinder", "Cylinder with its axis along travel", 0),
    ("ARROW", "3D Arrow", "Cone head and cylindrical shaft, facing travel", 1),
    (
        "SPHERE",
        "Sphere / Ellipsoid",
        "Set length to twice the radius for a sphere",
        2,
    ),
    (
        "BOX",
        "Cube / Block",
        "Adjust length, width, and height independently",
        3,
    ),
    ("CONE", "Cone", "Cone tip faces the travel direction", 4),
    ("ICO", "Icosahedron", "Faceted 20-face solid", 5),
    (
        "STAR5",
        "5-Point Star",
        "Extruded five-point star, one point forward",
        6,
    ),
    (
        "STAR4",
        "4-Point Star",
        "Extruded four-point star, one point forward",
        7,
    ),
    ("DISC", "Disc", "Thin circular coin, its plane along the path", 8),
)
PRESET_ITEMS = (
    ("STRAIGHT", "Straight Open Bezier", "Editable straight two-point Bezier"),
    (
        "STRAIGHT_PATH",
        "Straight Open Path Curve",
        "Straight open NURBS path with evenly spaced control points",
    ),
    ("CIRCLE", "Round Loop", "Planar circular loop"),
    ("SQUARE", "Square Loop", "Four equal sides with optional fillets"),
    ("RECTANGLE", "Rectangle Loop", "Independent width and height"),
    (
        "TRIANGLE",
        "Triangle Loop",
        "Equilateral triangle with optional fillets",
    ),
    ("STAR", "Star Loop", "Alternating outer and inner radii"),
    (
        "SPIRAL_LOOP",
        "Spiral Loop",
        "Planar spiral with an elevated return arc",
    ),
    ("SPIRAL_OPEN", "Spiral Open Curve", "Planar Archimedean spiral"),
    (
        "CIRCULAR_SPRING_LOOP",
        "Circular Spring Loop",
        "Toroidal circular helix",
    ),
    (
        "CIRCULAR_SPRING_OPEN",
        "Circular Spring Open Curve",
        "Circular helix along X",
    ),
    (
        "MOBIUS_LOOP",
        "Möbius Multi-Line Loop",
        "Open longitudinal Möbius line family with selectable 180-degree rotations",
    ),
    (
        "HILBERT_OPEN",
        "Hilbert Open Curve",
        "Planar Hilbert space-filling curve with selectable iteration order",
    ),
    (
        "HILBERT_3D_OPEN",
        "3D Hilbert Open Curve",
        "Spatial Hilbert curve with selectable iteration order",
    ),
    (
        "FIBONACCI_WORD_OPEN",
        "Fibonacci Word Fractal Open Curve",
        "Planar Fibonacci word curve using the odd-even drawing rule",
    ),
    (
        "LORENZ_OPEN",
        "Lorenz Attractor Open Curve",
        "Open trajectory of the Lorenz equations with adjustable parameters",
    ),
    (
        "SQUARE_SPRING_OPEN",
        "Square Spring Open Curve",
        "Square-section helix along X",
    ),
    (
        "SINUSOID_OPEN",
        "Sinusoidal Open Curve",
        "Sinusoidal displacement along X",
    ),
    (
        "SINUSOID_LOOP",
        "Sinusoidal Loop",
        "Closed circle with sinusoidal radial displacement",
    ),
)


SOCKET_KINDS = {bool: "NodeSocketBool", int: "NodeSocketInt", float: "NodeSocketFloat"}
INPUT_TYPES = {
    "Geometry": "NodeSocketGeometry",
    **{name: SOCKET_KINDS[type(value)] for name, value in DEFAULTS.items()},
    **dict.fromkeys(MATERIAL_INPUTS, "NodeSocketMaterial"),
}
INPUT_NAMES = (*DEFAULTS, *MATERIAL_INPUTS)


def _node(tree, kind, label, x=0, y=0):
    node = tree.nodes.new(kind)
    node.name = node.label = label
    node.location = (x, y)
    node.width = 180
    return node


def input_binding(modifier, name):
    for item in modifier.node_group.interface.items_tree:
        if item.item_type == "SOCKET" and item.in_out == "INPUT" and item.name == name:
            binding = getattr(modifier.properties.inputs, item.identifier, None)
            if binding is not None and hasattr(binding, "value"):
                return binding
            break
    raise RuntimeError(f"Missing Ant Trail input {name!r}. Use Repair Trail Inputs.")


get_value = lambda modifier, name: input_binding(modifier, name).value


def set_value(modifier, name, value):
    input_binding(modifier, name).value = value
    modifier.id_data.update_tag()


def require_modifier_bindings(modifier):
    for name in INPUT_NAMES:
        input_binding(modifier, name)


def _saved_input_values(modifier):
    values, warnings = {}, []
    if modifier is not None and modifier.node_group is not None:
        for name in INPUT_NAMES:
            try:
                values[name] = get_value(modifier, name)
            except (RuntimeError, AttributeError, TypeError, ValueError) as error:
                warnings.append(f"{name}: {error}")
    return values, warnings


def _report_text(name, message):
    print(message)
    try:
        text = bpy.data.texts.get(name) or bpy.data.texts.new(name)
        text.clear()
        text.write(message)
    except (AttributeError, RuntimeError) as error:
        print(f"Could not write {name}: {error}")


def _record_repair(obj, source_group, restored, warnings):
    reset = ", ".join(name for name in DEFAULTS if name not in restored) or "none"
    lines = [
        f"Ant Trail Curves {ADDON_VERSION_TEXT}",
        f"Object: {obj.name}",
        f"Source group: {source_group}",
        f"Controls initialized from defaults: {reset}",
        "Source curve control points were kept.",
        *warnings,
    ]
    _report_text(REPAIR_TEXT_NAME, "\n".join(lines) + "\n")


def log_error(stage, error):
    trace = "".join(traceback.format_exception(error))
    _report_text(ERROR_TEXT_NAME, f"Blender {bpy.app.version_string}\n{stage}\n\n{trace}")
    return f"{stage}: {error}. Details: {ERROR_TEXT_NAME}."


def _check_source(obj: Any) -> None:
    if obj is None or obj.type != "CURVE":
        raise ValueError("Select a Bezier, NURBS, or poly curve object.")
    if obj.library is not None or obj.data.library is not None:
        raise ValueError("Create a local editable copy of this linked curve first.")
    count = len(obj.data.splines)
    if count < 1 or count > MAX_SPLINES_PER_OBJECT:
        raise ValueError(
            f"Use between 1 and {MAX_SPLINES_PER_OBJECT} splines per object."
        )
    for index, spline in enumerate(obj.data.splines, 1):
        if spline.type not in {"BEZIER", "NURBS", "POLY"}:
            raise ValueError(f"Spline {index} uses unsupported type {spline.type}.")
        points = spline.bezier_points if spline.type == "BEZIER" else spline.points
        if len(points) < 2 or spline.calc_length(resolution=64) < MIN_LENGTH:
            raise ValueError(
                f"Spline {index} needs at least two points and positive length."
            )
    if obj.data.bevel_object is not None or obj.data.taper_object is not None:
        raise ValueError(
            "Clear custom bevel/taper objects before attaching this effect."
        )


def enable_preview(context: Any) -> int:
    changed = 0
    for window in context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                shading = area.spaces.active.shading
                if shading.type in {"SOLID", "WIREFRAME"}:
                    shading.type = "MATERIAL"
                if hasattr(shading, "use_compositor"):
                    shading.use_compositor = "ALWAYS"
                area.tag_redraw()
                changed += 1
    return changed


def group_is_current(tree):
    if (tree is None or tree.bl_idname != "GeometryNodeTree"
            or tree.get(GROUP_TAG) != GROUP_SCHEMA
            or tree.get(GRAPH_REVISION_KEY) != GRAPH_REVISION):
        return False

    sockets = [item for item in tree.interface.items_tree if item.item_type == "SOCKET"]
    inputs = {item.name: item.socket_type for item in sockets if item.in_out == "INPUT"}
    outputs = [(item.name, item.socket_type) for item in sockets if item.in_out == "OUTPUT"]
    if (inputs != INPUT_TYPES or outputs != [("Geometry", "NodeSocketGeometry")]
            or len(sockets) != len(INPUT_TYPES) + 1
            or len({item.identifier for item in sockets}) != len(sockets)):
        return False

    controls = tree.nodes.get("Trail Controls")
    output = tree.nodes.get("Ant Trail Output")
    if (controls is None or controls.bl_idname != "NodeGroupInput"
            or output is None or output.bl_idname != "NodeGroupOutput"
            or not output.is_active_output or not output.inputs["Geometry"].is_linked):
        return False
    if any(not controls.outputs[name].is_linked for name in INPUT_TYPES):
        return False

    count = tree.get(SPLINE_COUNT_KEY, 1)
    if not isinstance(count, int) or not 1 <= count <= MAX_SPLINES_PER_OBJECT:
        return False
    if count == 1:
        return True

    checked_cores = set()
    for index in range(1, count + 1):
        child = tree.nodes.get(f"Trail for Spline {index}")
        if child is None or child.bl_idname != "GeometryNodeGroup":
            return False
        core = child.node_tree
        if core is None or core.get(SPLINE_COUNT_KEY, 1) != 1:
            return False
        if core not in checked_cores:
            if not group_is_current(core):
                return False
            checked_cores.add(core)
        if not child.outputs["Geometry"].is_linked or any(
            not child.inputs[name].is_linked for name in INPUT_TYPES
        ):
            return False
    return True


def build_object_node_group(spline_count, *, force_rebuild=False):
    core = None
    if not force_rebuild:
        for tree in bpy.data.node_groups:
            count = tree.get(SPLINE_COUNT_KEY, 1)
            if count in (1, spline_count) and group_is_current(tree):
                if count == spline_count:
                    return tree
                core = tree

    loaded_core = core is None
    if loaded_core:
        asset = Path(__file__).with_name("ant_trail_geometry.blend")
        space = bpy.context.space_data
        if not asset.is_file() and space and space.type == "TEXT_EDITOR" and space.text:
            asset = Path(bpy.path.abspath(space.text.filepath)).with_name(asset.name)
        if not asset.is_file():
            raise FileNotFoundError("Keep ant_trail_geometry.blend next to __init__.py.")
        with bpy.data.libraries.load(str(asset)) as (available, loaded):
            if GROUP_NAME not in available.node_groups:
                raise RuntimeError("The Ant Trail Geometry Nodes asset is incomplete.")
            loaded.node_groups = [GROUP_NAME]
        core = loaded.node_groups[0]
        if not group_is_current(core):
            if core is not None:
                bpy.data.node_groups.remove(core)
            raise RuntimeError("The bundled Ant Trail graph has missing inputs or links.")
        core.use_fake_user = False
    if spline_count == 1:
        return core

    tree = core.copy()
    try:
        tree.name = f"{GROUP_NAME} | {spline_count} Splines"
        tree[SPLINE_COUNT_KEY] = spline_count
        tree.nodes.clear()
        controls = _node(tree, "NodeGroupInput", "Trail Controls", 0, 0)
        index = _node(tree, "GeometryNodeInputIndex", "Source Spline Index", 0, -420)
        join = _node(tree, "GeometryNodeJoinGeometry", "All Spline Trails", 1040, 0)
        output = _node(tree, "NodeGroupOutput", "Ant Trail Output", 1290, 0)
        links = tree.links
        for number in range(spline_count):
            label = number + 1
            y = -360 * number
            test = _node(tree, "ShaderNodeMath", f"Select Spline {label}", 240, y)
            test.operation = "COMPARE"
            test.inputs[1].default_value = number
            links.new(index.outputs[0], test.inputs[0])
            separate = _node(
                tree, "GeometryNodeSeparateGeometry", f"Isolate Spline {label}", 490, y
            )
            separate.domain = "CURVE"
            links.new(controls.outputs["Geometry"], separate.inputs["Geometry"])
            links.new(test.outputs[0], separate.inputs["Selection"])
            child = _node(tree, "GeometryNodeGroup", f"Trail for Spline {label}", 750, y)
            child.node_tree = core
            links.new(separate.outputs["Selection"], child.inputs["Geometry"])
            for name in INPUT_NAMES:
                links.new(controls.outputs[name], child.inputs[name])
            links.new(child.outputs["Geometry"], join.inputs["Geometry"])
        links.new(join.outputs["Geometry"], output.inputs["Geometry"])
        output.is_active_output = True
        tree.interface_update(bpy.context)
        if not group_is_current(tree):
            raise RuntimeError("The multi-spline trail graph has missing inputs or links.")
    except Exception:
        bpy.data.node_groups.remove(tree)
        if loaded_core and not core.users:
            bpy.data.node_groups.remove(core)
        raise
    return tree


def emission_node(material):
    if material is None or material.node_tree is None:
        return None
    nodes = material.node_tree.nodes
    direct = nodes.get("Ant Trail Emission")
    if direct is not None:
        return direct
    group = nodes.get(EMITTER_GROUP_NODE)
    if group is not None and group.node_tree is not None:
        return group.node_tree.nodes.get("Ant Trail Emission")
    return None


def ensure_emitter_group(material):
    material_tree = material.node_tree
    source = material_tree.nodes.get(EMITTER_GROUP_NODE)
    if source is not None and source.node_tree is not None:
        return source.node_tree
    emission = emission_node(material)
    if emission is None:
        raise ValueError("Use a managed Ant Trail emission material.")
    tree = bpy.data.node_groups.new(f"{material.name} | Emitter", "ShaderNodeTree")
    tree.interface.new_socket(name="Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
    emit = _node(tree, "ShaderNodeEmission", "Ant Trail Emission")
    for name in ("Color", "Strength"):
        emit.inputs[name].default_value = emission.inputs[name].default_value
    output = _node(tree, "NodeGroupOutput", "Emission Output", 260, 0)
    tree.links.new(emit.outputs["Emission"], output.inputs["Shader"])

    if source is None:
        source = _node(material_tree, "ShaderNodeGroup", EMITTER_GROUP_NODE)
    source.node_tree = tree
    for link in tuple(emission.outputs["Emission"].links):
        material_tree.links.new(source.outputs["Shader"], link.to_socket)
    material_tree.nodes.remove(emission)
    return tree


def make_material(name, color, strength):
    material = bpy.data.materials.new(name)
    material.diffuse_color = color
    tree = material.node_tree
    tree.nodes.clear()
    emission = _node(tree, "ShaderNodeEmission", "Ant Trail Emission")
    emission.inputs["Color"].default_value = color
    emission.inputs["Strength"].default_value = strength
    output = _node(tree, "ShaderNodeOutputMaterial", "Material Output", 280, 0)
    tree.links.new(emission.outputs["Emission"], output.inputs["Surface"])
    ensure_emitter_group(material)
    return material


def make_surface_material(pulse, alternate_pulse, tube, name):
    layers = (
        (BACKGROUND_ATTRIBUTE, tube, "Tube"),
        (MASK_ATTRIBUTE, pulse, "Primary Ants"),
        (ALT_MASK_ATTRIBUTE, alternate_pulse, "Alternate Ants"),
    )
    emitters = [ensure_emitter_group(material) for _, material, _ in layers]
    material = bpy.data.materials.new(name)
    material.surface_render_method = "DITHERED"
    tree = material.node_tree
    tree.nodes.clear()
    transparent = _node(tree, "ShaderNodeBsdfTransparent", "Hidden Tube", -260, 0)
    surface = transparent.outputs["BSDF"]
    for index, ((attribute, _, label), emitter) in enumerate(zip(layers, emitters)):
        x = index * 480
        mask = _node(tree, "ShaderNodeAttribute", f"{label} Mask", x, 330)
        mask.attribute_name = attribute
        source = _node(tree, "ShaderNodeGroup", f"{label} Emission", x, -230)
        source.node_tree = emitter
        mix = _node(tree, "ShaderNodeMixShader", f"Mix {label}", x + 240, 0)
        for value, socket in zip((mask.outputs["Fac"], surface, source.outputs["Shader"]),
                                 mix.inputs):
            tree.links.new(value, socket)
        surface = mix.outputs["Shader"]
    output = _node(tree, "ShaderNodeOutputMaterial", "Surface Output", 1440, 0)
    tree.links.new(surface, output.inputs["Surface"])
    return material


def find_modifier(obj: Any) -> Any:
    if obj is None:
        return None
    for modifier in obj.modifiers:
        if modifier.type == "NODES" and modifier.node_group is not None:
            if modifier.node_group.get(GROUP_TAG) in SUPPORTED_GROUP_TAGS:
                return modifier
    return None


def refresh_surface_material(modifier: Any) -> None:
    pulse = get_value(modifier, "Pulse Material")
    alternate = get_value(modifier, "Alternate Pulse Material")
    tube = get_value(modifier, "Tube Material")
    if pulse is None or alternate is None or tube is None:
        raise ValueError("Assign both pulse materials and the tube material first.")
    existing = get_value(modifier, "Surface Material")
    name = f"{modifier.id_data.name} | Surface"
    surface = make_surface_material(pulse, alternate, tube, name)
    set_value(modifier, "Surface Material", surface)
    if existing is not None and existing.users == 0:
        bpy.data.materials.remove(existing)


def normalized_input_values(
    saved_values: dict, source_revision: str
) -> tuple[dict, list[str]]:
    values = dict(saved_values)
    messages = []
    if source_revision == GRAPH_REVISION:
        return values, messages
    if values.get("Bend Ants", False):
        values["Bend Ants"] = False
        messages.append("Bend Ants was disabled for rigid path-following.")
    spacing_defaults = (
        not values.get("Fit Spacing", False)
        and int(values.get("Pulse Count", 32)) == 32
        and math.isclose(
            float(values.get("Target Spacing", 0.45)),
            0.45,
            rel_tol=0.0,
            abs_tol=1.0e-9,
        )
    )
    if spacing_defaults:
        values["Fit Spacing"] = True
        messages.append("Fit Spacing was enabled.")
    length = values.get("Pulse Length")
    if (isinstance(length, (int, float))
            and math.isclose(length, 0.16, rel_tol=0.0, abs_tol=1.0e-6)):
        values["Pulse Length"] = DEFAULTS["Pulse Length"]
        messages.append("Pulse Length was initialized to 0.25.")
    return values, messages


def attach_trail(obj: Any, *, force_rebuild: bool = False) -> Any:
    _check_source(obj)
    modifier = find_modifier(obj)
    spline_count = len(obj.data.splines)
    if (modifier is not None and group_is_current(modifier.node_group)
            and int(modifier.node_group.get(SPLINE_COUNT_KEY, 1)) == spline_count):
        if not force_rebuild:
            try:
                require_modifier_bindings(modifier)
            except RuntimeError:
                force_rebuild = True
            else:
                return modifier
    source_group = modifier.node_group if modifier is not None else None
    saved_values, recovery_warnings = _saved_input_values(modifier)
    source_revision = source_group.get(GRAPH_REVISION_KEY, "") if source_group else ""
    restored_values, changes = normalized_input_values(saved_values, source_revision)
    recovery_warnings.extend(changes)
    group = build_object_node_group(spline_count, force_rebuild=force_rebuild)
    if obj.data.users > 1:
        obj.data = obj.data.copy()
    curve = obj.data
    backup = obj.get(BACKUP_KEY)
    had_backup = backup is not None
    if backup is None:
        backup = {name: getattr(curve, name) for name in (
            "dimensions", "bevel_depth", "bevel_resolution", "bevel_mode",
            "extrude", "fill_mode", "use_fill_caps",
        )}
        obj[BACKUP_KEY] = backup
    created = modifier is None
    materials = []
    try:
        curve.dimensions = "3D"
        curve.bevel_mode = "ROUND"
        curve.bevel_depth = 0.0
        curve.extrude = 0.0
        curve.fill_mode = "FULL"
        if created:
            modifier = obj.modifiers.new("Ant Trail Curves", "NODES")
        modifier.node_group = group
        group.interface_update(bpy.context)
        require_modifier_bindings(modifier)
        modifier.show_in_editmode = True
        modifier.show_on_cage = False
        for name, default in DEFAULTS.items():
            set_value(modifier, name, restored_values.get(name, default))
        if created and backup["bevel_depth"] > 0.0:
            set_value(modifier, "Tube Radius", backup["bevel_depth"])
            set_value(modifier, "Pulse Radius", 2.6 * backup["bevel_depth"])
        for key, label, color, strength in (
            ("Pulse Material", "Ants", PULSE_COLOR, PULSE_STRENGTH),
            (
                "Alternate Pulse Material",
                "Alternate Ants",
                ALT_PULSE_COLOR,
                ALT_PULSE_STRENGTH,
            ),
            ("Tube Material", "Tube", TUBE_COLOR, TUBE_STRENGTH),
        ):
            material = saved_values.get(key)
            if material is None:
                material = make_material(
                    f"{obj.name} | {label}",
                    color,
                    strength,
                )
                materials.append(material)
            else:
                ensure_emitter_group(material)
            set_value(modifier, key, material)
        surface = make_surface_material(
            get_value(modifier, "Pulse Material"),
            get_value(modifier, "Alternate Pulse Material"),
            get_value(modifier, "Tube Material"),
            f"{obj.name} | Surface",
        )
        materials.append(surface)
        set_value(modifier, "Surface Material", surface)
        if len(obj.modifiers) > 1 and obj.modifiers[0] != modifier:
            with bpy.context.temp_override(object=obj, active_object=obj):
                result = bpy.ops.object.modifier_move_to_index(
                    modifier=modifier.name,
                    index=0,
                )
            if "FINISHED" not in result:
                raise RuntimeError(
                    "Move the Ant Trail modifier to the top of its stack."
                )
        if source_group is not None:
            _record_repair(obj, source_group.name, restored_values, recovery_warnings)
        return modifier
    except Exception:
        if created and modifier is not None:
            obj.modifiers.remove(modifier)
            curve.dimensions = backup["dimensions"]
            for name, value in backup.items():
                if name != "dimensions":
                    setattr(curve, name, value)
        elif modifier is not None:
            modifier.node_group = source_group
            for name, value in saved_values.items():
                try:
                    set_value(modifier, name, value)
                except Exception as restore_error:
                    print(
                        f"Ant Trail rollback failed for {name}: {restore_error}"
                    )
        if created and not had_backup and BACKUP_KEY in obj:
            del obj[BACKUP_KEY]
        for material in materials:
            if material.users == 0:
                bpy.data.materials.remove(material)
        raise


def lorenz_derivative(state: tuple[float, float, float], sigma: float,
                      rho: float, beta: float) -> tuple[float, float, float]:
    x, y, z = state
    return sigma * (y - x), x * (rho - z) - y, x * y - beta * z


def lorenz_rk4_step(state: tuple[float, float, float], dt: float,
                    sigma: float, rho: float,
                    beta: float) -> tuple[float, float, float]:
    k1 = lorenz_derivative(state, sigma, rho, beta)
    k2 = lorenz_derivative(
        tuple(a + 0.5 * dt * b for a, b in zip(state, k1)), sigma, rho, beta
    )
    k3 = lorenz_derivative(
        tuple(a + 0.5 * dt * b for a, b in zip(state, k2)), sigma, rho, beta
    )
    k4 = lorenz_derivative(
        tuple(a + dt * b for a, b in zip(state, k3)), sigma, rho, beta
    )
    return tuple(a + dt * (b + 2.0 * c + 2.0 * d + e) / 6.0
                 for a, b, c, d, e in zip(state, k1, k2, k3, k4))


def lorenz_points(values: dict) -> list[tuple[float, float, float]]:
    p = {**PRESET_DEFAULTS, **values}
    bounds = {
        "lorenz_sigma": (0.01, 100.0), "lorenz_rho": (0.01, 200.0),
        "lorenz_beta": (0.01, 30.0), "lorenz_dt": (0.00001, 0.02),
        "lorenz_size": (0.001, 10000.0),
        "lorenz_x0": (-100.0, 100.0), "lorenz_y0": (-100.0, 100.0),
        "lorenz_z0": (-100.0, 100.0),
    }
    for key, (lower, upper) in bounds.items():
        value = float(p[key])
        if not math.isfinite(value) or not lower <= value <= upper:
            raise ValueError(f"{key} must be finite and in [{lower}, {upper}].")
        p[key] = value
    for key, lower, upper in (("lorenz_steps", 100, 100000),
                              ("lorenz_warmup", 0, 20000),
                              ("lorenz_stride", 1, 50)):
        value = float(p[key])
        if not math.isfinite(value) or not value.is_integer():
            raise ValueError(f"{key} requires an integer.")
        if not lower <= value <= upper:
            raise ValueError(f"{key} must be in [{lower}, {upper}].")
        p[key] = int(value)
    retained_count = 1 + (p["lorenz_steps"] + p["lorenz_stride"] - 1) // p["lorenz_stride"]
    if retained_count > 20000:
        raise ValueError("Increase Keep Every N Steps to limit the path to 20000 points.")
    state = (p["lorenz_x0"], p["lorenz_y0"], p["lorenz_z0"])
    result = []
    total = p["lorenz_warmup"] + p["lorenz_steps"]
    for step in range(total + 1):
        if step >= p["lorenz_warmup"]:
            index = step - p["lorenz_warmup"]
            if index % p["lorenz_stride"] == 0 or step == total:
                result.append(state)
        if step == total:
            break
        state = lorenz_rk4_step(
            state, p["lorenz_dt"], p["lorenz_sigma"], p["lorenz_rho"],
            p["lorenz_beta"],
        )
        if any(not math.isfinite(v) or abs(v) > 1.0e6 for v in state):
            raise ValueError("Lorenz integration diverged; lower Time Step or parameters.")
    lower = tuple(min(point[i] for point in result) for i in range(3))
    upper = tuple(max(point[i] for point in result) for i in range(3))
    extent = max(b - a for a, b in zip(lower, upper))
    if extent < 1.0e-9:
        raise ValueError("The selected Lorenz state has negligible motion; change its seed.")
    center = tuple(0.5 * (a + b) for a, b in zip(lower, upper))
    scale = p["lorenz_size"] / extent
    fitted = [tuple((value - origin) * scale for value, origin in zip(point, center))
              for point in result]
    filtered = [fitted[0]]
    for point in fitted[1:]:
        if math.dist(point, filtered[-1]) > 1.0e-9:
            filtered.append(point)
    if len(filtered) < 2:
        raise ValueError("The Lorenz path needs two distinct retained points.")
    return filtered


def _mobius_point(
    radius: float,
    offset: float,
    parameter: float,
    half_twists: int,
) -> tuple[float, float, float]:
    twist_angle = 0.5 * half_twists * parameter
    radial = radius + offset * math.cos(twist_angle)
    return (
        radial * math.cos(parameter),
        radial * math.sin(parameter),
        offset * math.sin(twist_angle),
    )


def _mobius_offsets(width: float, line_count: int) -> list[float]:
    if line_count == 1:
        return [0.5 * width]
    return [
        width * (index / (line_count - 1) - 0.5)
        for index in range(line_count)
    ]


def mobius_curve_specs(
    values: dict,
) -> list[tuple[list[tuple[float, float, float]], bool, str]]:
    p = {**PRESET_DEFAULTS, **values}
    radius = float(p["radius"])
    width = float(p["mobius_width"])
    line_count = int(p["mobius_lines"])
    samples = int(p["mobius_samples"])
    half_twists = int(p["mobius_half_twists"])
    max_lines = min(64, MAX_SPLINES_PER_OBJECT)

    if not math.isfinite(radius) or radius <= 0.0:
        raise ValueError("Loop Radius needs a finite positive value.")
    if not math.isfinite(width) or width <= 0.0:
        raise ValueError("Möbius Band Width needs a finite positive value.")
    if line_count < 1 or line_count > max_lines:
        raise ValueError(f"Möbius Line Count must be in [1, {max_lines}].")
    if samples < 24 or samples > 512:
        raise ValueError("Möbius Samples per Revolution must be in [24, 512].")
    if half_twists < 1 or half_twists > 64:
        raise ValueError("Möbius 180-Degree Rotations must be in [1, 64].")

    spline_specs = []
    for offset in _mobius_offsets(width, line_count):
        coords = [
            _mobius_point(
                radius,
                offset,
                math.tau * sample_index / samples,
                half_twists,
            )
            for sample_index in range(samples + 1)
        ]
        spline_specs.append((coords, False, "POLY"))
    return spline_specs


def _hilbert_integer_to_transpose(
    distance: int,
    iterations: int,
    dimensions: int,
) -> list[int]:
    bit_count = iterations * dimensions
    bits = bin(distance)[2:].zfill(bit_count)
    return [
        int(bits[axis::dimensions], 2)
        for axis in range(dimensions)
    ]


def _hilbert_lattice_point(
    distance: int,
    iterations: int,
    dimensions: int,
) -> list[int]:
    coordinates = _hilbert_integer_to_transpose(
        distance,
        iterations,
        dimensions,
    )
    stop = 2 << (iterations - 1)
    transfer = coordinates[dimensions - 1] >> 1

    for axis in range(dimensions - 1, 0, -1):
        coordinates[axis] ^= coordinates[axis - 1]
    coordinates[0] ^= transfer

    mask = 2
    while mask != stop:
        inversion = mask - 1
        for axis in range(dimensions - 1, -1, -1):
            if coordinates[axis] & mask:
                coordinates[0] ^= inversion
            else:
                transfer = (
                    coordinates[0] ^ coordinates[axis]
                ) & inversion
                coordinates[0] ^= transfer
                coordinates[axis] ^= transfer
        mask <<= 1
    return coordinates


def hilbert_points(
    values: dict,
    *,
    dimensions: int,
) -> list[tuple[float, float, float]]:
    p = {**PRESET_DEFAULTS, **values}
    if dimensions not in {2, 3}:
        raise ValueError("Hilbert dimensions must be 2 or 3.")

    key = "hilbert_iterations" if dimensions == 2 else "hilbert_3d_iterations"
    iterations = int(p[key])
    maximum = 7 if dimensions == 2 else 5
    if iterations < 1 or iterations > maximum:
        raise ValueError(
            f"{dimensions}D Hilbert Iterations must be in [1, {maximum}]."
        )

    size = float(p["fractal_size"])
    if not math.isfinite(size) or size <= 0.0:
        raise ValueError("Fractal Size needs a finite positive value.")

    side = 1 << iterations
    denominator = max(1, side - 1)
    point_count = 1 << (iterations * dimensions)
    result = []

    for distance in range(point_count):
        lattice = _hilbert_lattice_point(
            distance,
            iterations,
            dimensions,
        )
        normalized = [
            size * (coordinate / denominator - 0.5)
            for coordinate in lattice
        ]
        if dimensions == 2:
            result.append((normalized[0], normalized[1], 0.0))
        else:
            result.append(tuple(normalized))
    return result


def fibonacci_word(iterations: int) -> str:
    if iterations < 1 or iterations > 20:
        raise ValueError("Fibonacci Word Iterations must be in [1, 20].")
    if iterations == 1:
        return "0"
    first = "0"
    second = "01"
    if iterations == 2:
        return second
    for _ in range(3, iterations + 1):
        first, second = second, second + first
    return second


def fibonacci_word_points(values: dict) -> list[tuple[float, float, float]]:
    p = {**PRESET_DEFAULTS, **values}
    iterations = int(p["fibonacci_iterations"])
    word = fibonacci_word(iterations)
    size = float(p["fractal_size"])
    if not math.isfinite(size) or size <= 0.0:
        raise ValueError("Fractal Size needs a finite positive value.")

    x = 0
    y = 0
    direction = 1
    directions = ((1, 0), (0, 1), (-1, 0), (0, -1))
    points = [(0.0, 0.0, 0.0)]

    for position, digit in enumerate(word, start=1):
        dx, dy = directions[direction]
        x += dx
        y += dy
        points.append((float(x), float(y), 0.0))
        if digit == "0":
            direction = (
                direction + 1
                if position % 2 == 0
                else direction - 1
            ) % 4

    lower_x = min(point[0] for point in points)
    upper_x = max(point[0] for point in points)
    lower_y = min(point[1] for point in points)
    upper_y = max(point[1] for point in points)
    extent = max(upper_x - lower_x, upper_y - lower_y, 1.0)
    center_x = 0.5 * (lower_x + upper_x)
    center_y = 0.5 * (lower_y + upper_y)
    scale = size / extent

    return [
        (
            (point[0] - center_x) * scale,
            (point[1] - center_y) * scale,
            0.0,
        )
        for point in points
    ]


def _translated_spline_specs(
    spline_specs: list[tuple[list[tuple], bool, str]],
    values: dict,
) -> list[tuple[list[tuple], bool, str]]:
    p = {**PRESET_DEFAULTS, **values}
    if not bool(p["multi_lines"]):
        return spline_specs

    line_count = int(p["multi_line_count"])
    spacing = float(p["multi_line_spacing"])
    vertical_spacing = float(p["multi_line_vertical_spacing"])
    max_lines = min(64, MAX_SPLINES_PER_OBJECT)

    if line_count < 1 or line_count > max_lines:
        raise ValueError(f"Multi-Line Count must be in [1, {max_lines}].")
    if not math.isfinite(spacing) or spacing < 0.0:
        raise ValueError("Multi-Line Lateral Spacing needs a finite nonnegative value.")
    if not math.isfinite(vertical_spacing) or vertical_spacing < 0.0:
        raise ValueError(
            "Multi-Line Vertical Spacing needs a finite nonnegative value."
        )
    if len(spline_specs) * line_count > MAX_SPLINES_PER_OBJECT:
        raise ValueError(
            f"Generated spline count exceeds {MAX_SPLINES_PER_OBJECT}."
        )
    point_count = sum(len(coordinates) for coordinates, _cyclic, _policy in spline_specs)
    if point_count * line_count > MAX_GENERATED_PATH_POINTS:
        raise ValueError(
            "Multi-line path exceeds the generated point budget; lower the "
            "line count or fractal iteration count."
        )

    result = []
    center = 0.5 * (line_count - 1)
    for line_index in range(line_count):
        centered_index = line_index - center
        y_offset = centered_index * spacing
        z_offset = centered_index * vertical_spacing
        for coordinates, cyclic, policy in spline_specs:
            shifted = [
                (x, y + y_offset, z + z_offset)
                for x, y, z in coordinates
            ]
            result.append((shifted, cyclic, policy))
    return result


def square_perimeter(t: float) -> tuple[float, float]:
    phase = (t % 1.0) * 4.0
    edge = int(math.floor(phase))
    local = phase - edge
    return ((1.0, -1.0 + 2.0 * local),
            (1.0 - 2.0 * local, 1.0),
            (-1.0, 1.0 - 2.0 * local),
            (-1.0 + 2.0 * local, -1.0))[edge]


def preset_points(preset: str, values: dict) -> tuple[list[tuple], bool, str]:
    p = {**PRESET_DEFAULTS, **values}
    if preset not in {item[0] for item in PRESET_ITEMS}:
        raise ValueError(f"Unknown curve preset: {preset}")
    if preset == "LORENZ_OPEN":
        return lorenz_points(p), False, "POLY"
    if preset == "MOBIUS_LOOP":
        return mobius_curve_specs(p)[0]
    if preset == "HILBERT_OPEN":
        return hilbert_points(p, dimensions=2), False, "POLY"
    if preset == "HILBERT_3D_OPEN":
        return hilbert_points(p, dimensions=3), False, "POLY"
    if preset == "FIBONACCI_WORD_OPEN":
        return fibonacci_word_points(p), False, "POLY"
    for key in ("length", "width", "height", "radius", "coil_radius"):
        if not math.isfinite(float(p[key])) or float(p[key]) <= 0.0:
            raise ValueError(f"{key} needs a finite positive value.")
    length, width, height, radius = (float(p[key]) for key in
                                      ("length", "width", "height", "radius"))
    turns = max(1, min(100, int(p["turns"])))
    samples = max(8, min(128, int(p["samples_per_turn"])))
    amplitude = max(0.0, float(p["amplitude"]))
    coil = float(p["coil_radius"])
    ratio = max(0.05, min(0.9, float(p["inner_ratio"])))
    if preset == "STRAIGHT":
        return [
            (-length / 2, 0.0, 0.0),
            (length / 2, 0.0, 0.0),
        ], False, "VECTOR"
    if preset == "STRAIGHT_PATH":
        return [
            (length * (i / 4.0 - 0.5), 0.0, 0.0)
            for i in range(5)
        ], False, "NURBS"
    if preset == "CIRCLE":
        points = [(radius * math.cos(math.tau * i / 8),
                   radius * math.sin(math.tau * i / 8), 0.0) for i in range(8)]
        return points, True, "CIRCLE"
    if preset in {"SQUARE", "RECTANGLE"}:
        h = width if preset == "SQUARE" else height
        return [(-width / 2, -h / 2, 0.0), (width / 2, -h / 2, 0.0),
                (
                    width / 2,
                    h / 2,
                    0.0,
                ), (-width / 2, h / 2, 0.0)], True, "POLY"
    if preset in {"TRIANGLE", "STAR"}:
        n = 3 if preset == "TRIANGLE" else max(
            3,
            min(16, int(p["star_points"])),
        )
        total = n if preset == "TRIANGLE" else 2 * n
        points = []
        for i in range(total):
            r = radius * (ratio if preset == "STAR" and i % 2 else 1.0)
            theta = math.pi / 2 + math.tau * i / total
            points.append((r * math.cos(theta), r * math.sin(theta), 0.0))
        return points, True, "POLY"
    if preset in {"SPIRAL_OPEN", "SPIRAL_LOOP"}:
        n = turns * samples
        inner = radius * ratio
        points = []
        for i in range(n + 1):
            u = i / n
            theta = math.tau * turns * u
            r = inner + (radius - inner) * u
            points.append((r * math.cos(theta), r * math.sin(theta), 0.0))
        if preset == "SPIRAL_LOOP":
            for i in range(1, samples):
                u = i / samples
                x = (radius + inner) / 2 + (radius - inner) * math.cos(math.pi * u) / 2
                points.append((x, 0.0, height * math.sin(math.pi * u)))
        return points, preset == "SPIRAL_LOOP", "AUTO"
    if preset in {"CIRCULAR_SPRING_OPEN", "SQUARE_SPRING_OPEN"}:
        square = preset.startswith("SQUARE")
        n = turns * (4 if square else samples)
        points = []
        for i in range(n + 1):
            u = i / n
            if square:
                a, b = square_perimeter(turns * u)
            else:
                a, b = math.cos(math.tau * turns * u), math.sin(math.tau * turns * u)
            points.append((length * (u - 0.5), coil * a, coil * b))
        return points, False, "POLY" if square else "AUTO"
    if preset == "CIRCULAR_SPRING_LOOP":
        if coil >= 0.8 * radius:
            raise ValueError(
                "For spring loops, Coil Radius must be below "
                "0.8 times Loop Radius."
            )
        n = 4 * turns * max(2, samples // 4)
        points = []
        for i in range(n):
            theta = math.tau * i / n
            a, b = math.cos(turns * theta), math.sin(turns * theta)
            x = (radius + coil * a) * math.cos(theta)
            y = (radius + coil * a) * math.sin(theta)
            points.append((x, y, coil * b))
        return points, True, "AUTO"
    waves = max(1, min(100, int(p["waves"])))
    n = waves * samples
    if preset == "SINUSOID_OPEN":
        points = [
            (
                length * (i / n - 0.5),
                amplitude * math.sin(math.tau * waves * i / n),
                0.0,
            )
            for i in range(n + 1)
        ]
        return points, False, "AUTO"
    if amplitude >= 0.9 * radius:
        raise ValueError(
            "For a sinusoidal loop, Amplitude must be below "
            "0.9 times Loop Radius."
        )
    points = []
    for i in range(n):
        theta = math.tau * i / n
        r = radius + amplitude * math.sin(waves * theta)
        points.append((r * math.cos(theta), r * math.sin(theta), 0.0))
    return points, True, "AUTO"


def make_curve_data(preset: str, values: dict, name: str) -> Any:
    if preset == "MOBIUS_LOOP":
        spline_specs = mobius_curve_specs(values)
    else:
        coords, cyclic, policy = preset_points(preset, values)
        spline_specs = _translated_spline_specs(
            [(coords, cyclic, policy)],
            values,
        )

    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.resolution_u = DEFAULTS["Curve Resolution"]
    data.twist_mode = "MINIMUM"
    try:
        for coords, cyclic, policy in spline_specs:
            spline_type = (
                "POLY" if policy == "POLY"
                else "NURBS" if policy == "NURBS"
                else "BEZIER"
            )
            spline = data.splines.new(spline_type)
            spline.use_cyclic_u = cyclic
            if policy in {"POLY", "NURBS"}:
                spline.points.add(len(coords) - 1)
                for point, coordinate in zip(spline.points, coords):
                    point.co = (*coordinate, 1.0)
                if policy == "NURBS":
                    spline.order_u = min(5, len(coords))
                    spline.use_endpoint_u = True
            else:
                spline.bezier_points.add(len(coords) - 1)
                for point, coordinate in zip(spline.bezier_points, coords):
                    point.co = coordinate
                    point.handle_left_type = (
                        "AUTO" if policy == "AUTO" else "VECTOR"
                    )
                    point.handle_right_type = point.handle_left_type
                if policy == "CIRCLE":
                    k = 4.0 / 3.0 * math.tan(math.pi / (2 * len(coords)))
                    center_x = sum(x for x, _y, _z in coords) / len(coords)
                    center_y = sum(y for _x, y, _z in coords) / len(coords)
                    for point, (x, y, z) in zip(spline.bezier_points, coords):
                        local_x = x - center_x
                        local_y = y - center_y
                        point.handle_left_type = "FREE"
                        point.handle_right_type = "FREE"
                        point.handle_left = (
                            x + k * local_y,
                            y - k * local_x,
                            z,
                        )
                        point.handle_right = (
                            x - k * local_y,
                            y + k * local_x,
                            z,
                        )
        return data
    except Exception:
        bpy.data.curves.remove(data)
        raise


def creation_values(scene: Any) -> dict:
    options = scene.ant_trail_create
    return {name: getattr(options, name) for name in PRESET_DEFAULTS}


def create_curve(context: Any, preset: str = DEFAULT_PRESET) -> Any:
    values = creation_values(context.scene)
    label = next(item[1] for item in PRESET_ITEMS if item[0] == preset)
    name = f"Ant Trail | {label}"
    data = make_curve_data(preset, values, name)
    obj = bpy.data.objects.new(name, data)
    context.collection.objects.link(obj)
    obj.location = context.scene.cursor.location
    for selected in context.selected_objects:
        selected.select_set(False)
    obj.select_set(True)
    context.view_layer.objects.active = obj
    try:
        modifier = attach_trail(obj)
        if hasattr(context.scene, "ant_trail_ant_defaults"):
            apply_snapshot_to_modifier(modifier, ant_template_snapshot(context.scene))
        set_value(modifier, "Fillet Corners", values["fillet"])
        set_value(modifier, "Fillet Radius", values["fillet_radius"])
        set_value(modifier, "Fillet Subdivisions", values["fillet_subdivisions"])
        obj["ant_trail_preset"] = preset
        obj["ant_trail_preset_settings"] = values
        obj[GENERATED_PRESET_KEY] = True
    except Exception:
        bpy.data.objects.remove(obj, do_unlink=True)
        if data.users == 0:
            bpy.data.curves.remove(data)
        raise
    return obj


GLOW_NAME = "Ant Trail | Fog Glow"


def _glow_in_stack(scene):
    existing = (None, None)
    for effect in reversed(tuple(scene.compositor_effects)):
        tree = effect.node_group
        if tree is None:
            continue
        outputs = [
            node for node in tree.nodes
            if node.bl_idname == "NodeGroupOutput" and node.is_active_output
        ]
        if not outputs:
            continue
        pending = [link.from_node for link in outputs[0].inputs[0].links]
        visited = set()
        while pending:
            node = pending.pop()
            if node in visited:
                continue
            visited.add(node)
            if node.bl_idname == "CompositorNodeGlare":
                mode = node.inputs["Type"]
                if node.get(GLOW_TAG):
                    return effect, node
                if existing[1] is None and not mode.is_linked and mode.default_value == "Fog Glow":
                    existing = effect, node
            for socket in node.inputs:
                pending.extend(link.from_node for link in socket.links)
    return existing


find_glow = lambda scene: _glow_in_stack(scene)[1]


def setup_glow(scene, enabled=True):
    effect, glow = _glow_in_stack(scene)
    if glow is None:
        if not enabled:
            return None
        tree = bpy.data.node_groups.new(GLOW_NAME, "CompositorNodeTree")
        effect = None
        try:
            for direction in ("INPUT", "OUTPUT"):
                tree.interface.new_socket(name="Image", in_out=direction, socket_type="NodeSocketColor")
            source = _node(tree, "NodeGroupInput", "Previous Effect", 0, 0)
            glow = _node(tree, "CompositorNodeGlare", GLOW_NAME, 250, 0)
            output = _node(tree, "NodeGroupOutput", "Compositor Output", 550, 0)
            glow.inputs["Type"].default_value = "Fog Glow"
            glow.inputs["Quality"].default_value = "Medium"
            for name, value in FOG_GLOW_DEFAULTS.items():
                glow.inputs[name].default_value = value
            glow[GLOW_TAG] = True
            tree[GLOW_TAG] = True
            tree.links.new(source.outputs["Image"], glow.inputs["Image"])
            tree.links.new(glow.outputs["Image"], output.inputs["Image"])
            effect = scene.compositor_effects.new(GLOW_NAME)
            effect.node_group = tree
        except Exception:
            if effect is not None:
                scene.compositor_effects.remove(effect)
            bpy.data.node_groups.remove(tree)
            raise
    else:
        tree = effect.node_group
        if tree.users - int(tree.use_fake_user) > 1:
            name = glow.name
            tree = tree.copy()
            effect.node_group = tree
            glow = tree.nodes[name]
        if enabled and glow.get(GLOW_TAG) and not glow.inputs["Type"].is_linked:
            glow.inputs["Type"].default_value = "Fog Glow"

    glow.mute = not enabled
    if enabled:
        scene.render.use_compositing = True
        if tree.get(GLOW_TAG):
            effect.enable_for_render = True
            effect.enable_for_preview = True
    tree.update_tag()
    scene.update_tag()
    GLOW_ERRORS.pop(scene.name_full, None)
    return glow


def _get_fog_glow(scene):
    effect, glow = _glow_in_stack(scene)
    return bool(
        glow is not None and not glow.mute and scene.render.use_compositing
        and glow.inputs["Type"].default_value == "Fog Glow"
        and (effect.enable_for_render or effect.enable_for_preview)
    )


def _set_fog_glow(scene, value):
    try:
        setup_glow(scene, value)
        if value and bpy.context.scene == scene:
            enable_preview(bpy.context)
    except Exception as error:
        GLOW_ERRORS[scene.name_full] = str(error)
        log_error("Fog Glow toggle failed", error)


def _object_trail(obj):
    modifier = find_modifier(obj)
    if modifier is not None and group_is_current(modifier.node_group):
        return modifier
    return None


def _get_shape(obj):
    modifier = _object_trail(obj)
    return max(0, min(8, int(get_value(modifier, "Pulse Shape")))) if modifier else 0


def _set_shape(obj, value):
    modifier = _object_trail(obj)
    if modifier is not None:
        set_value(modifier, "Pulse Shape", value)


def _get_arrow_direction(obj):
    modifier = _object_trail(obj)
    if modifier is None:
        return 0
    if get_value(modifier, "Arrow Alternate"):
        return 2
    return int(get_value(modifier, "Arrow Reverse"))


def _set_arrow_direction(obj, value):
    modifier = _object_trail(obj)
    if modifier is not None:
        set_value(modifier, "Arrow Alternate", value == 2)
        set_value(modifier, "Arrow Reverse", value == 1)


def _is_generated_preset_object(obj: Any) -> bool:
    if obj is None or getattr(obj, "type", None) != "CURVE":
        return False
    generated = bool(obj.get(GENERATED_PRESET_KEY, False))
    stored_generated = "ant_trail_preset" in obj and "ant_trail_preset_settings" in obj
    return (generated or stored_generated) and find_modifier(obj) is not None


def _replace_generated_preset_path(
    obj: Any, preset: str, values: dict[str, Any]
) -> Any:
    if obj is None or getattr(obj, "type", None) != "CURVE":
        raise ValueError("Select a generated Ant Trail curve before updating its preset.")
    data = make_curve_data(preset, values, f"{obj.name} | Path")
    source_data = obj.data
    try:
        obj.data = data
        modifier = attach_trail(obj)
        set_value(modifier, "Fillet Corners", values["fillet"])
        set_value(modifier, "Fillet Radius", values["fillet_radius"])
        set_value(modifier, "Fillet Subdivisions", values["fillet_subdivisions"])
        obj["ant_trail_preset"] = preset
        obj["ant_trail_preset_settings"] = values
        obj[GENERATED_PRESET_KEY] = True
        obj.update_tag()
    except Exception:
        obj.data = source_data
        if data.users == 0:
            bpy.data.curves.remove(data)
        raise
    if source_data.users == 0:
        bpy.data.curves.remove(source_data)
    return modifier


def _live_update_preset(self: Any, context: Any) -> None:
    global LIVE_PRESET_UPDATE_GUARD
    if LIVE_PRESET_UPDATE_GUARD or not getattr(self, "live_update", True):
        return
    context = context or getattr(bpy, "context", None)
    obj = getattr(context, "object", None)
    if (context is None or getattr(context, "mode", "OBJECT") != "OBJECT"
            or not _is_generated_preset_object(obj)):
        return
    LIVE_PRESET_UPDATE_GUARD = True
    try:
        values = {name: getattr(self, name) for name in PRESET_DEFAULTS}
        _replace_generated_preset_path(obj, self.preset, values)
    except Exception as error:
        log_error("Live preset path update failed", error)
    finally:
        LIVE_PRESET_UPDATE_GUARD = False


class ANTTRAIL_PG_creation(bpy.types.PropertyGroup):
    __annotations__ = {
        'live_update': BoolProperty(name='Live Update Selected Preset Path', default=True, description='Update the selected Ant Trail preset path immediately as dimensions change; attached custom curves keep their original control points', update=_live_update_preset),
        'preset': EnumProperty(name='Path Preset', items=PRESET_ITEMS, default=DEFAULT_PRESET, update=_live_update_preset),
    }
    for key, label, *spec in (
            ('length', 'Length', 0.001, 10000.0),
            ('width', 'Width / Square Side', 0.001, 10000.0),
            ('height', 'Height / Return Lift', 0.001, 10000.0),
            ('radius', 'Loop Radius', 0.001, 10000.0),
            ('inner_ratio', 'Inner / Outer Radius', 0.05, 0.9),
            ('turns', 'Spring / Spiral Turns', 1, 100),
            ('coil_radius', 'Coil Radius', 0.001, 1000.0),
            ('waves', 'Sinusoid Cycles', 1, 100),
            ('amplitude', 'Sinusoid Amplitude', 0.0, 1000.0),
            ('samples_per_turn', 'Samples per Turn', 8, 128),
            ('star_points', 'Loop Star Points', 3, 16),
            ('multi_lines', 'Multi-Lines', dict(description='Create a translated family of the selected path')),
            ('multi_line_count', 'Multi-Line Count', 1, min(64, MAX_SPLINES_PER_OBJECT)),
            ('multi_line_spacing', 'Multi-Line Lateral Spacing', 0.0, 10000.0, dict(description='Object-local Y spacing between successive path lines')),
            ('multi_line_vertical_spacing', 'Multi-Line Vertical Spacing', 0.0, 10000.0, dict(description='Object-local Z spacing between successive path lines')),
            ('fractal_size', 'Fractal Size', 0.001, 10000.0),
            ('hilbert_iterations', 'Hilbert Iterations', 1, 7),
            ('hilbert_3d_iterations', '3D Hilbert Iterations', 1, 5),
            ('fibonacci_iterations', 'Fibonacci Word Iterations', 1, 20),
            ('mobius_width', 'Möbius Band Width', 0.001, 10000.0),
            ('mobius_lines', 'Möbius Line Count', 1, min(64, MAX_SPLINES_PER_OBJECT)),
            ('mobius_samples', 'Möbius Samples per Revolution', 24, 512),
            ('mobius_half_twists', '180° Rotations', 1, 64, dict(description='Number of 180-degree rotations around one orbital revolution')),
            ('lorenz_sigma', 'Sigma', 0.01, 100.0),
            ('lorenz_rho', 'Rho', 0.01, 200.0),
            ('lorenz_beta', 'Beta', 0.01, 30.0, dict(precision=6)),
            ('lorenz_dt', 'Time Step', 1e-05, 0.02, dict(precision=5, description='Dimensionless integration step; independent of animation FPS')),
            ('lorenz_steps', 'Integration Steps', 100, 100000),
            ('lorenz_warmup', 'Discard Initial Steps', 0, 20000),
            ('lorenz_stride', 'Keep Every N Steps', 1, 50),
            ('lorenz_size', 'Attractor Size', 0.001, 10000.0, dict(description='Largest bounding-box extent in object-local units')),
            ('lorenz_x0', 'Initial X', -100.0, 100.0, dict(precision=5)),
            ('lorenz_y0', 'Initial Y', -100.0, 100.0, dict(precision=5)),
            ('lorenz_z0', 'Initial Z', -100.0, 100.0, dict(precision=5)),
            ('fillet_subdivisions', 'Fillet Subdivisions', 4, 128, dict(description='Extra generated points per rounded corner')),
            ('fillet', 'Fillet Corners'),
            ('fillet_radius', 'Fillet Radius', 1e-05, 1000.0),
    ):
        property_name = key
        default = PRESET_DEFAULTS[key]
        if isinstance(default, bool):
            factory = BoolProperty
            options = spec[0] if spec else {}
        else:
            factory = IntProperty if isinstance(default, int) else FloatProperty
            low, high, *details = spec
            options = dict(min=low, max=high, **(details[0] if details else {}))
        __annotations__[property_name] = factory(
            name=label, default=default, update=_live_update_preset,
            **options,
        )


class ANTTRAIL_PG_ant_defaults(bpy.types.PropertyGroup):
    __annotations__ = {
        'shape': EnumProperty(name='Ant Shape', items=SHAPE_ITEMS, default='CYLINDER'),
        'arrow_direction': EnumProperty(name='Arrow Direction', items=ARROW_DIRECTION_ITEMS, default='FORWARD'),
        'pulse_color': FloatVectorProperty(name='Ant Color', subtype='COLOR', size=4, default=PULSE_COLOR, min=0.0, max=1.0),
        'pulse_emission_strength': FloatProperty(name='Ant Emission Strength', default=PULSE_STRENGTH, min=0.0, max=100000.0),
        'alternate_pulse_color': FloatVectorProperty(name='Alternate Ant Color', subtype='COLOR', size=4, default=ALT_PULSE_COLOR, min=0.0, max=1.0),
        'alternate_pulse_emission_strength': FloatProperty(name='Alternate Ant Emission Strength', default=ALT_PULSE_STRENGTH, min=0.0, max=100000.0),
        'tube_color': FloatVectorProperty(name='Tube Color', subtype='COLOR', size=4, default=TUBE_COLOR, min=0.0, max=1.0),
        'tube_emission_strength': FloatProperty(name='Tube Emission Strength', default=TUBE_STRENGTH, min=0.0, max=100000.0),
    }
    for key, label, *spec in (
            ('Fit Spacing', 'Fit Spacing'),
            ('Pulse Count', 'Pulse Count', 1, MAX_PULSES),
            ('Target Spacing', 'Target Spacing', MIN_LENGTH, 10000.0),
            ('Animate', 'Animate'),
            ('Reverse', 'Reverse'),
            ('Use Loop Period', 'Use Loop Period'),
            ('Frames per Lap', 'Frames per Lap', 1, 1000000),
            ('Speed', 'Speed', 0.0, 10000.0),
            ('Phase', 'Phase', 0.0, 1.0),
            ('Show Tube', 'Show Tube'),
            ('Tube Radius', 'Tube Radius', MIN_LENGTH, 1000.0),
            ('Show Pulses', 'Show Pulses'),
            ('Pulse Radius', 'Pulse Radius', MIN_LENGTH, 1000.0),
            ('Pulse Length', 'Pulse Length', MIN_LENGTH, 10000.0),
            ('Pulse Stretch', 'Pulse Stretch', 0.02, 30.0),
            ('Width Scale', 'Width Scale', 0.02, 30.0),
            ('Height Scale', 'Height Scale', 0.02, 30.0),
            ('Arrow Shaft Factor', 'Arrow Shaft Factor', 0.05, 10.0),
            ('Arrow Head Factor', 'Arrow Head Factor', 0.05, 10.0),
            ('Arrow Joint Overlap', 'Arrow Joint Overlap', 0.001, 1.0),
            ('Alternate Ant Colors', 'Alternate Ant Colors'),
            ('Bend Ants', 'Deform Ant Geometry', dict(description='Off keeps each solid ant rigid and tangent-aligned to the path')),
            ('Surface Mode', 'Apply to Tube Surface'),
            ('Blur Surface Edges', 'Blur Surface Edges'),
            ('Blur Iterations', 'Blur Iterations', 0, 200),
            ('Surface Width', 'Surface Width', MIN_LENGTH, 10000.0),
            ('Surface Angle', 'Surface Angle', -math.tau, math.tau, dict(subtype='ANGLE')),
            ('Wrap Surface', 'Wrap Surface'),
            ('Surface Samples', 'Surface Samples', 64, 16384),
            ('Fillet Corners', 'Fillet Corners'),
            ('Fillet Radius', 'Fillet Radius', MIN_LENGTH, 1000.0),
            ('Fillet Subdivisions', 'Fillet Subdivisions', 4, 128),
            ('Curve Resolution', 'Curve Resolution', 4, 256),
            ('Tube Sides', 'Tube Sides', 8, 128),
            ('Pulse Detail', 'Pulse Detail', 1, 4),
            ('Realize Instances', 'Realize Instances'),
    ):
        property_name = key.lower().replace(' ', '_')
        default = DEFAULTS[key]
        if isinstance(default, bool):
            factory = BoolProperty
            options = spec[0] if spec else {}
        else:
            factory = IntProperty if isinstance(default, int) else FloatProperty
            low, high, *details = spec
            options = dict(min=low, max=high, **(details[0] if details else {}))
        __annotations__[property_name] = factory(
            name=label, default=default,
            **options,
        )


ANT_TEMPLATE_INPUT_MAP = {
    name: name.lower().replace(" ", "_")
    for name in DEFAULTS
    if name not in {"Pulse Shape", "Arrow Reverse", "Arrow Alternate"}
}
SHAPE_BY_INDEX = {index: identifier for identifier, _, _, index in SHAPE_ITEMS}
INDEX_BY_SHAPE = {identifier: index for index, identifier in SHAPE_BY_INDEX.items()}
EMISSION_FIELDS = (
    ("Pulse Material", "pulse", PULSE_COLOR, PULSE_STRENGTH),
    ("Alternate Pulse Material", "alternate_pulse", ALT_PULSE_COLOR, ALT_PULSE_STRENGTH),
    ("Tube Material", "tube", TUBE_COLOR, TUBE_STRENGTH),
)


def ant_template_snapshot(scene):
    options = scene.ant_trail_ant_defaults
    inputs = {
        name: getattr(options, field) for name, field in ANT_TEMPLATE_INPUT_MAP.items()
    }
    inputs["Pulse Shape"] = INDEX_BY_SHAPE[options.shape]
    inputs["Arrow Reverse"] = options.arrow_direction == "REVERSE"
    inputs["Arrow Alternate"] = options.arrow_direction == "ALTERNATING"
    emission = {
        prefix: (tuple(getattr(options, f"{prefix}_color")),
                 getattr(options, f"{prefix}_emission_strength"))
        for _, prefix, _, _ in EMISSION_FIELDS
    }
    return dict(inputs=inputs, emission=emission, source="Ant Trail tool-menu defaults")


def modifier_snapshot(modifier):
    inputs = {name: get_value(modifier, name) for name in DEFAULTS}
    emission = {}
    for material, prefix, color, strength in EMISSION_FIELDS:
        node = emission_node(get_value(modifier, material))
        if node is not None:
            color = tuple(node.inputs["Color"].default_value)
            strength = node.inputs["Strength"].default_value
        emission[prefix] = color, strength
    return dict(inputs=inputs, emission=emission, source=modifier.id_data.name)


def apply_snapshot_to_modifier(modifier, snapshot):
    for name, value in snapshot["inputs"].items():
        set_value(modifier, name, value)
    for material, prefix, _, _ in EMISSION_FIELDS:
        node = emission_node(get_value(modifier, material))
        if node is not None:
            color, strength = snapshot["emission"][prefix]
            node.inputs["Color"].default_value = color
            node.inputs["Strength"].default_value = strength
    refresh_surface_material(modifier)


def load_active_trail_into_defaults(scene, modifier):
    options = scene.ant_trail_ant_defaults
    snapshot = modifier_snapshot(modifier)
    inputs = snapshot["inputs"]
    for name, field in ANT_TEMPLATE_INPUT_MAP.items():
        setattr(options, field, inputs[name])
    options.shape = SHAPE_BY_INDEX.get(inputs["Pulse Shape"], "CYLINDER")
    options.arrow_direction = ARROW_DIRECTION_ITEMS[_get_arrow_direction(modifier.id_data)][0]
    for prefix, (color, strength) in snapshot["emission"].items():
        setattr(options, f"{prefix}_color", color)
        setattr(options, f"{prefix}_emission_strength", strength)


_poll_object_mode = classmethod(lambda cls, context: context.mode == "OBJECT")
_poll_current_trail = classmethod(lambda cls, context: _current_modifier(context) is not None)
_poll_managed_trail = classmethod(lambda cls, context: _object_trail(context.object) is not None)
_poll_edit_trail = classmethod(
    lambda cls, context: context.mode == "OBJECT" and context.object is not None
    and context.object.type == "CURVE" and find_modifier(context.object) is not None
)


class ANTTRAIL_OT_create(bpy.types.Operator):

    bl_idname = "ant_trail.create"
    bl_label = "Add Selected Preset"
    bl_options = {"REGISTER", "UNDO"}

    poll = _poll_object_mode
    def execute(self, context: Any) -> set[str]:
        try:
            obj = create_curve(context, context.scene.ant_trail_create.preset)
        except Exception as error:
            self.report({"ERROR"}, log_error("Curve creation failed", error))
            return {"CANCELLED"}
        try:
            if find_glow(context.scene) is None:
                setup_glow(context.scene)
            enable_preview(context)
        except Exception as error:
            self.report(
                {"WARNING"},
                log_error("Trail created; preview setup failed", error),
            )
        self.report(
            {"INFO"},
            f"Created {obj.name}. Space plays the animation.",
        )
        return {"FINISHED"}


def apply_to_curve_objects(
    objects: Any,
    snapshot: dict[str, Any] | None = None,
) -> dict[str, list]:
    result = {"applied": [], "skipped": [], "failed": []}
    seen = set()
    for obj in tuple(objects):
        identity = obj.as_pointer() if hasattr(obj, "as_pointer") else id(obj)
        if identity in seen:
            continue
        seen.add(identity)
        if getattr(obj, "type", None) != "CURVE":
            result["skipped"].append((obj.name, "Object type is outside CURVE."))
            continue
        try:
            modifier = attach_trail(obj)
            if snapshot is not None:
                apply_snapshot_to_modifier(modifier, snapshot)
        except ValueError as error:
            result["skipped"].append((obj.name, str(error)))
        except Exception as error:
            message = log_error(f"Attach failed on {obj.name}", error)
            result["failed"].append((obj.name, message))
        else:
            result["applied"].append(obj.name)
    return result


def record_batch_result(result: dict[str, list], source: str = "") -> None:
    lines = [f"Ant Trail Curves {ADDON_VERSION_TEXT}", "Apply to Selected Curves", ""]
    if source:
        lines.append(f"Settings source: {source}")
        lines.append("")
    lines.extend(f"Applied: {name}" for name in result["applied"])
    for status in ("skipped", "failed"):
        lines.extend(
            f"{status.title()}: {name}: {reason}"
            for name, reason in result[status]
        )
    _report_text(BATCH_TEXT_NAME, "\n".join(lines) + "\n")


class ANTTRAIL_OT_attach_selected_curve(bpy.types.Operator):

    bl_idname = "ant_trail.attach_selected_curve"
    bl_label = "Attach to Selected Curve"
    bl_description = (
        "Attach the Ant Trail effect to the active curve and use the Ant Trail "
        "tool-menu defaults for a plain curve"
    )
    bl_options = {"REGISTER", "UNDO"}
    @classmethod
    def poll(cls, context: Any) -> bool:
        return (
            context.mode == "OBJECT"
            and context.object is not None
            and context.object.type == "CURVE"
        )
    def execute(self, context: Any) -> set[str]:
        obj = context.object
        existing = find_modifier(obj)
        try:
            modifier = attach_trail(obj)
            if existing is None:
                apply_snapshot_to_modifier(
                    modifier, ant_template_snapshot(context.scene)
                )
            enable_preview(context)
        except Exception as error:
            self.report({"ERROR"}, log_error("Attach trail failed", error))
            return {"CANCELLED"}
        self.report({"INFO"}, f"Attached Ant Trail to {obj.name}.")
        return {"FINISHED"}


class ANTTRAIL_OT_attach(bpy.types.Operator):

    bl_idname = "ant_trail.attach"
    bl_label = "Apply Ant Trail to Selected Curves"
    bl_description = (
        "Apply the active trail's settings to all selected curves. If the active "
        "object is a plain curve, use the Ant Geometry and Parameters defaults"
    )
    bl_options = {"REGISTER", "UNDO"}

    poll = _poll_object_mode
    def execute(self, context: Any) -> set[str]:
        curves = [obj for obj in context.selected_objects if obj.type == "CURVE"]
        if not curves:
            self.report({"WARNING"}, "Select at least one editable curve object.")
            return {"CANCELLED"}
        active_modifier = _current_modifier(context)
        if active_modifier is not None and context.object in curves:
            snapshot = modifier_snapshot(active_modifier)
        else:
            snapshot = ant_template_snapshot(context.scene)
        result = apply_to_curve_objects(curves, snapshot=snapshot)
        record_batch_result(result, source=snapshot.get("source", ""))
        applied = len(result["applied"])
        skipped = len(result["skipped"])
        failed = len(result["failed"])
        message = (
            f"Applied to {applied} curve object(s); "
            f"skipped {skipped}; failed {failed}."
        )
        if skipped or failed:
            message += f" Details: {BATCH_TEXT_NAME}."
        if applied:
            self.report({"WARNING"} if skipped or failed else {"INFO"}, message)
            return {"FINISHED"}
        self.report({"WARNING"}, message)
        return {"CANCELLED"}


class ANTTRAIL_OT_load_active_defaults(bpy.types.Operator):

    bl_idname = "ant_trail.load_active_defaults"
    bl_label = "Load Active Trail into Defaults"
    bl_description = (
        "Copy the active trail's shape, size, motion, surface, fillet, and emission "
        "settings into the Ant Trail tool-menu defaults"
    )
    bl_options = {"REGISTER", "UNDO"}

    poll = _poll_current_trail
    def execute(self, context: Any) -> set[str]:
        modifier = _current_modifier(context)
        load_active_trail_into_defaults(context.scene, modifier)
        self.report({"INFO"}, "Loaded active Ant Trail settings into tool-menu defaults.")
        return {"FINISHED"}


class ANTTRAIL_OT_repair(bpy.types.Operator):

    bl_idname = "ant_trail.repair"
    bl_label = "Repair Trail Inputs"
    bl_description = (
        "Build a fresh complete node group, preserve readable settings, "
        "and retain the selected curve's control points"
    )
    bl_options = {"REGISTER", "UNDO"}

    poll = _poll_edit_trail
    def execute(self, context: Any) -> set[str]:
        try:
            attach_trail(context.object, force_rebuild=True)
        except Exception as error:
            self.report({"ERROR"}, log_error("Trail input repair failed", error))
            return {"CANCELLED"}
        self.report({"INFO"}, "Trail inputs repaired. Source curve points were kept.")
        return {"FINISHED"}


class ANTTRAIL_OT_rebuild(bpy.types.Operator):

    bl_idname = "ant_trail.rebuild"
    bl_label = "Force Refresh Selected Preset Path"
    bl_description = (
        "Force one source-path refresh if live preset updating is disabled"
    )
    bl_options = {"REGISTER", "UNDO"}

    poll = _poll_edit_trail
    def invoke(self, context: Any, event: Any) -> set[str]:
        return context.window_manager.invoke_confirm(self, event)
    def execute(self, context: Any) -> set[str]:
        obj = context.object
        try:
            preset = context.scene.ant_trail_create.preset
            values = creation_values(context.scene)
            _replace_generated_preset_path(obj, preset, values)
        except Exception as error:
            self.report({"ERROR"}, log_error("Path refresh failed", error))
            return {"CANCELLED"}
        return {"FINISHED"}


class ANTTRAIL_OT_load_preset(bpy.types.Operator):

    bl_idname = "ant_trail.load_preset"
    bl_label = "Load Selected Preset Settings"
    bl_options = {"REGISTER", "UNDO"}
    @classmethod
    def poll(cls, context: Any) -> bool:
        return (
            context.object is not None
            and "ant_trail_preset_settings" in context.object
        )
    def execute(self, context: Any) -> set[str]:
        global LIVE_PRESET_UPDATE_GUARD
        options = context.scene.ant_trail_create
        stored = context.object["ant_trail_preset"]
        aliases = {
            "SQUARE_SPRING_LOOP": "LORENZ_OPEN",
        }
        preset = aliases.get(stored, stored)
        values = dict(PRESET_DEFAULTS)
        values.update(context.object["ant_trail_preset_settings"].items())
        saved_guard = LIVE_PRESET_UPDATE_GUARD
        LIVE_PRESET_UPDATE_GUARD = True
        try:
            options.preset = preset
            for key, value in values.items():
                if hasattr(options, key):
                    setattr(options, key, value)
        finally:
            LIVE_PRESET_UPDATE_GUARD = saved_guard
        if options.live_update:
            _live_update_preset(options, context)
        return {"FINISHED"}


class ANTTRAIL_OT_glow(bpy.types.Operator):

    bl_idname = "ant_trail.setup_glow"
    bl_label = "Enable Glow / Material Preview"
    bl_options = {"REGISTER", "UNDO"}
    def execute(self, context: Any) -> set[str]:
        try:
            setup_glow(context.scene)
            enable_preview(context)
        except Exception as error:
            self.report({"ERROR"}, log_error("Glow preview failed", error))
            return {"CANCELLED"}
        return {"FINISHED"}


class ANTTRAIL_OT_unique_materials(bpy.types.Operator):

    bl_idname = "ant_trail.unique_materials"
    bl_label = "Make Materials Independent"
    bl_options = {"REGISTER", "UNDO"}

    poll = _poll_managed_trail
    def execute(self, context: Any) -> set[str]:
        modifier = find_modifier(context.object)
        try:
            for key in ("Pulse Material", "Alternate Pulse Material", "Tube Material"):
                material = get_value(modifier, key)
                if material is None:
                    continue
                independent = material.copy()
                source = independent.node_tree.nodes.get(EMITTER_GROUP_NODE)
                if source is not None:
                    source.node_tree = source.node_tree.copy()
                set_value(modifier, key, independent)
            refresh_surface_material(modifier)
        except Exception as error:
            self.report({"ERROR"}, log_error("Material copy failed", error))
            return {"CANCELLED"}
        return {"FINISHED"}


class ANTTRAIL_OT_refresh_surface(bpy.types.Operator):

    bl_idname = "ant_trail.refresh_surface"
    bl_label = "Reconnect Surface Materials"
    bl_options = {"REGISTER", "UNDO"}

    poll = _poll_current_trail
    def execute(self, context: Any) -> set[str]:
        try:
            refresh_surface_material(find_modifier(context.object))
        except Exception as error:
            self.report(
                {"ERROR"},
                log_error("Surface material reconnect failed", error),
            )
            return {"CANCELLED"}
        return {"FINISHED"}


class ANTTRAIL_OT_remove(bpy.types.Operator):

    bl_idname = "ant_trail.remove"
    bl_label = "Remove Trail Effect"
    bl_options = {"REGISTER", "UNDO"}
    @classmethod
    def poll(cls, context: Any) -> bool:
        return context.mode == "OBJECT" and find_modifier(context.object) is not None
    def execute(self, context: Any) -> set[str]:
        obj = context.object
        obj.modifiers.remove(find_modifier(obj))
        backup = obj.get(BACKUP_KEY)
        if backup is not None and obj.type == "CURVE":
            obj.data.dimensions = backup["dimensions"]
            for name, value in backup.items():
                if name != "dimensions":
                    setattr(obj.data, name, value)
            del obj[BACKUP_KEY]
        return {"FINISHED"}


class ANTTRAIL_OT_match_timeline(bpy.types.Operator):

    bl_idname = "ant_trail.match_timeline"
    bl_label = "Match Timeline to One Lap"
    bl_options = {"REGISTER", "UNDO"}
    @classmethod
    def poll(cls, context: Any) -> bool:
        modifier = find_modifier(context.object)
        return (modifier is not None
                and bool(get_value(modifier, "Use Loop Period")))
    def execute(self, context: Any) -> set[str]:
        modifier = find_modifier(context.object)
        frames = int(get_value(modifier, "Frames per Lap"))
        context.scene.frame_start = 1
        context.scene.frame_end = max(1, frames)
        context.scene.use_preview_range = False
        context.scene.frame_set(1)
        return {"FINISHED"}


class ANTTRAIL_OT_demo(bpy.types.Operator):

    bl_idname = "ant_trail.demo_scene"
    bl_label = "Create Separate Demo Scene"
    bl_options = {"REGISTER", "UNDO"}
    @classmethod
    def poll(cls, context: Any) -> bool:
        return context.window is not None and context.mode == "OBJECT"
    def execute(self, context: Any) -> set[str]:
        source_scene = context.window.scene
        scene = bpy.data.scenes.new("Ant Trail | Demo")
        context.window.scene = scene
        try:
            scene.render.engine = "CYCLES"
            scene.cycles.samples = 32
            scene.render.resolution_x = 1280
            scene.render.resolution_y = 720
            scene.render.resolution_percentage = 100
            scene.render.fps = 30
            scene.frame_end = DEFAULTS["Frames per Lap"]
            world = bpy.data.worlds.new("Ant Trail | Dark World")
            world.node_tree.nodes.get("Background").inputs["Color"].default_value = (
                0.001, 0.002, 0.005, 1.0,
            )
            scene.world = world
            create_curve(context, DEFAULT_PRESET)
            data = bpy.data.cameras.new("Ant Trail | Camera")
            camera = bpy.data.objects.new("Ant Trail | Camera", data)
            scene.collection.objects.link(camera)
            camera.location = (3.0, -8.0, 7.0)
            rotation = (-camera.location).to_track_quat("-Z", "Y")
            camera.rotation_euler = rotation.to_euler()
            data.type = "ORTHO"
            data.ortho_scale = 10.0
            scene.camera = camera
            setup_glow(scene)
            enable_preview(context)
        except Exception as error:
            context.window.scene = source_scene
            self.report(
                {"ERROR"},
                log_error("Demo stopped; partial scene retained", error),
            )
            return {"CANCELLED"}
        return {"FINISHED"}


def _draw_input(layout: Any, modifier: Any, name: str, text: str = "") -> None:
    layout.prop(input_binding(modifier, name), "value", text=text or name)


def _draw_material(
    layout: Any,
    modifier: Any,
    name: str,
    *,
    color_text: str = "Color",
    strength_text: str = "Emission Strength",
) -> None:
    emission = emission_node(get_value(modifier, name))
    if emission is None:
        layout.label(text="Assign a managed emission material.")
        return
    layout.prop(emission.inputs["Color"], "default_value", text=color_text)
    layout.prop(
        emission.inputs["Strength"],
        "default_value",
        text=strength_text,
    )


def _current_modifier(context: Any) -> Any:
    modifier = find_modifier(context.object)
    if (modifier is not None and group_is_current(modifier.node_group)
            and context.object.type == "CURVE"
            and int(modifier.node_group.get(SPLINE_COUNT_KEY, 1))
            == len(context.object.data.splines)):
        return modifier
    return None


class ANTTRAIL_PT_main(bpy.types.Panel):

    bl_label = "Ant Trail Curves 1.0.0"
    bl_idname = "ANTTRAIL_PT_main"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Ant Trail"
    def draw(self, context: Any) -> None:
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        layout.prop(context.scene.ant_trail_create, "preset")
        layout.operator("ant_trail.create", icon="CURVE_BEZCURVE")
        attach_row = layout.row()
        attach_row.scale_y = 1.15
        attach_row.operator(
            "ant_trail.attach_selected_curve", icon="CURVE_DATA"
        )
        apply_row = layout.row()
        apply_row.scale_y = 1.15
        apply_row.operator("ant_trail.attach", icon="MOD_NODES")

        modifier = _current_modifier(context)
        if modifier is None:
            existing = find_modifier(context.object)
            if existing is not None:
                box = layout.box()
                box.alert = True
                box.label(text="This trail needs its tool-menu inputs refreshed.")
                box.operator("ant_trail.repair", icon="FILE_REFRESH")
            else:
                layout.label(text="Select one or more curve objects, then Apply.")
            layout.label(text="Ant Geometry and Parameters stays available below.")
            return

        obj = context.object
        layout.label(text=obj.name, icon="CURVE_DATA")
        scale = [abs(float(value)) for value in obj.matrix_world.to_scale()]
        if max(scale) - min(scale) > 1.0e-5:
            box = layout.box()
            box.alert = True
            box.label(text="Unequal scale changes spacing and ant proportions.")
        if len(obj.data.splines) > 1:
            layout.label(text=f"{len(obj.data.splines)} independent spline trains.")

        box = layout.box()
        box.label(text="Spacing and Motion")
        _draw_input(box, modifier, "Fit Spacing")
        _draw_input(
            box,
            modifier,
            "Target Spacing" if get_value(modifier, "Fit Spacing") else "Pulse Count",
        )
        row = box.row(align=True)
        _draw_input(row, modifier, "Animate")
        _draw_input(row, modifier, "Reverse")
        _draw_input(box, modifier, "Use Loop Period")
        _draw_input(
            box,
            modifier,
            "Frames per Lap" if get_value(modifier, "Use Loop Period") else "Speed",
        )
        _draw_input(box, modifier, "Phase")
        box.operator("ant_trail.match_timeline")
        if (
            get_value(modifier, "Use Loop Period")
            and not get_value(modifier, "Fit Spacing")
        ):
            ratio = get_value(modifier, "Pulse Count") / max(
                1, get_value(modifier, "Frames per Lap")
            )
            if get_value(modifier, "Animate") and ratio >= 0.5:
                warning = box.column()
                warning.alert = True
                warning.label(text="Fast frame steps can appear reversed.")
                warning.label(text="Increase Frames per Lap.")


class ANTTRAIL_PT_ant_parameters(bpy.types.Panel):

    bl_label = "Ant Geometry and Parameters"
    bl_idname = "ANTTRAIL_PT_ant_parameters"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Ant Trail"
    bl_parent_id = "ANTTRAIL_PT_main"
    def draw(self, context: Any) -> None:
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        modifier = _current_modifier(context)

        if modifier is None:
            p = context.scene.ant_trail_ant_defaults
            layout.label(text="Defaults for new or selected plain curves.")
            spacing = layout.box()
            spacing.label(text="Spacing and Motion Defaults")
            spacing.prop(p, "fit_spacing")
            spacing.prop(p, "target_spacing" if p.fit_spacing else "pulse_count")
            row = spacing.row(align=True)
            row.prop(p, "animate")
            row.prop(p, "reverse")
            spacing.prop(p, "use_loop_period")
            spacing.prop(p, "frames_per_lap" if p.use_loop_period else "speed")
            spacing.prop(p, "phase")
            layout.prop(p, "shape")
            layout.prop(p, "show_pulses")
            layout.prop(p, "pulse_length")
            layout.prop(p, "pulse_radius")
            layout.prop(p, "pulse_stretch")
            layout.prop(p, "width_scale")
            layout.prop(p, "height_scale")
            layout.prop(p, "pulse_detail")
            layout.prop(p, "bend_ants")
            if p.shape == "ARROW":
                box = layout.box()
                box.label(text="3D Arrow Proportions")
                box.prop(p, "arrow_direction")
                box.prop(p, "arrow_shaft_factor")
                box.prop(p, "arrow_head_factor")
                box.prop(p, "arrow_joint_overlap")
            material = layout.box()
            material.label(text="Ant Emission")
            material.prop(p, "alternate_ant_colors")
            material.prop(p, "pulse_color", text="Primary Ant Color")
            material.prop(
                p, "pulse_emission_strength", text="Primary Emission"
            )
            if p.alternate_ant_colors:
                material.prop(
                    p, "alternate_pulse_color", text="Alternate Ant Color"
                )
                material.prop(
                    p,
                    "alternate_pulse_emission_strength",
                    text="Alternate Emission",
                )
            surface = layout.box()
            surface.label(text="Surface Trail")
            surface.prop(p, "surface_mode")
            if p.surface_mode:
                surface.prop(p, "surface_width")
                surface.prop(p, "surface_angle")
                surface.prop(p, "wrap_surface")
                surface.prop(p, "blur_surface_edges")
                column = surface.column()
                column.enabled = p.blur_surface_edges
                column.prop(p, "blur_iterations")
                surface.prop(p, "surface_samples")
            layout.operator(
                "ant_trail.attach_selected_curve", icon="CURVE_DATA"
            )
            layout.operator("ant_trail.attach", icon="MOD_NODES")
            layout.label(text="Active trail settings are copied if one is active.")
            return

        obj = context.object

        spacing = layout.box()
        spacing.label(text="Spacing and Motion")
        _draw_input(spacing, modifier, "Fit Spacing")
        _draw_input(spacing, modifier, "Pulse Count")
        _draw_input(spacing, modifier, "Target Spacing")
        row = spacing.row(align=True)
        _draw_input(row, modifier, "Animate")
        _draw_input(row, modifier, "Reverse")
        _draw_input(spacing, modifier, "Use Loop Period")
        _draw_input(spacing, modifier, "Frames per Lap")
        _draw_input(spacing, modifier, "Speed")
        _draw_input(spacing, modifier, "Phase")

        geometry = layout.box()
        geometry.label(text="Ant Geometry")
        geometry.prop(obj, "ant_trail_shape", text="Ant Shape")
        for name in (
            "Show Pulses",
            "Pulse Length",
            "Pulse Radius",
            "Pulse Stretch",
            "Width Scale",
            "Height Scale",
            "Pulse Detail",
        ):
            _draw_input(geometry, modifier, name)
        _draw_input(geometry, modifier, "Bend Ants", text="Deform Ant Geometry")
        geometry.label(text="Rigid ants follow the path tangent by default.")

        if int(get_value(modifier, "Pulse Shape")) == 1:
            box = geometry.box()
            box.label(text="3D Arrow Proportions")
            box.prop(obj, "ant_trail_arrow_direction", text="Arrow Direction")
            for name in (
                "Arrow Shaft Factor",
                "Arrow Head Factor",
                "Arrow Joint Overlap",
            ):
                _draw_input(box, modifier, name)
            box.label(text="Factors multiply Pulse Length and Stretch.")

        emission = layout.box()
        emission.label(text="Ant Emission")
        _draw_input(
            emission, modifier, "Alternate Ant Colors", text="Alternate Ant Colors"
        )
        _draw_material(
            emission,
            modifier,
            "Pulse Material",
            color_text="Primary Ant Color",
            strength_text="Primary Emission",
        )
        if bool(get_value(modifier, "Alternate Ant Colors")):
            _draw_material(
                emission,
                modifier,
                "Alternate Pulse Material",
                color_text="Alternate Ant Color",
                strength_text="Alternate Emission",
            )

        surface = layout.box()
        surface.label(text="Surface Trail")
        _draw_input(
            surface,
            modifier,
            "Surface Mode",
            text="Apply to Tube Surface",
        )
        if get_value(modifier, "Surface Mode"):
            for name in (
                "Surface Width",
                "Surface Angle",
                "Wrap Surface",
                "Blur Surface Edges",
                "Surface Samples",
            ):
                _draw_input(surface, modifier, name)
            row = surface.row()
            row.enabled = bool(get_value(modifier, "Blur Surface Edges"))
            _draw_input(row, modifier, "Blur Iterations")
            surface.label(text="Surface footprints conform to the beveled tube.")
        materials = layout.box()
        materials.label(text="Material Datablocks")
        for name in (
            "Pulse Material", "Alternate Pulse Material", "Tube Material", "Surface Material"
        ):
            _draw_input(materials, modifier, name)
        layout.operator("ant_trail.load_active_defaults", icon="IMPORT")
        layout.operator(
            "ant_trail.attach_selected_curve", icon="CURVE_DATA"
        )
        layout.operator("ant_trail.attach", icon="MOD_NODES")
        layout.label(text="Apply copies this active trail to all selected curves.")


class ANTTRAIL_PT_curve_parameters(bpy.types.Panel):

    bl_label = "Beveled Curve and Corners"
    bl_idname = "ANTTRAIL_PT_curve_parameters"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Ant Trail"
    bl_parent_id = "ANTTRAIL_PT_main"
    def draw(self, context: Any) -> None:
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        modifier = _current_modifier(context)
        if modifier is None:
            p = context.scene.ant_trail_ant_defaults
            layout.prop(p, "show_tube")
            layout.prop(p, "tube_radius")
            layout.prop(p, "tube_color")
            layout.prop(p, "tube_emission_strength")
            layout.prop(p, "fillet_corners")
            layout.prop(p, "curve_resolution")
            layout.prop(p, "tube_sides")
            column = layout.column()
            column.enabled = p.fillet_corners
            column.prop(p, "fillet_radius")
            column.prop(p, "fillet_subdivisions")
            if p.fillet_corners:
                column.label(text="Subdivisions are generated near each corner.")
            return
        for name in (
            "Show Tube", "Tube Radius", "Fillet Corners",
            "Curve Resolution", "Tube Sides",
        ):
            _draw_input(layout, modifier, name)
        column = layout.column()
        column.enabled = bool(get_value(modifier, "Fillet Corners"))
        _draw_input(column, modifier, "Fillet Radius")
        _draw_input(column, modifier, "Fillet Subdivisions")
        if get_value(modifier, "Fillet Corners"):
            column.label(text="Corner points are generated automatically.")
        _draw_material(layout, modifier, "Tube Material")
        layout.label(text="Tab edits the path; Space plays the animation.")


PRESET_FIELDS = {
    "STRAIGHT": ("length",),
    "STRAIGHT_PATH": ("length",),
    "CIRCLE": ("radius",),
    "SQUARE": ("width",),
    "RECTANGLE": ("width", "height"),
    "TRIANGLE": ("radius",),
    "STAR": ("radius", "star_points", "inner_ratio"),
    "SPIRAL_LOOP": ("height", "radius", "inner_ratio", "turns", "samples_per_turn"),
    "SPIRAL_OPEN": ("radius", "inner_ratio", "turns", "samples_per_turn"),
    "CIRCULAR_SPRING_LOOP": ("radius", "turns", "coil_radius", "samples_per_turn"),
    "CIRCULAR_SPRING_OPEN": ("length", "turns", "coil_radius", "samples_per_turn"),
    "MOBIUS_LOOP": ("radius", "mobius_width", "mobius_lines", "mobius_half_twists", "mobius_samples"),
    "HILBERT_OPEN": ("fractal_size", "hilbert_iterations"),
    "HILBERT_3D_OPEN": ("fractal_size", "hilbert_3d_iterations"),
    "FIBONACCI_WORD_OPEN": ("fractal_size", "fibonacci_iterations"),
    "LORENZ_OPEN": (
        "lorenz_size", "lorenz_sigma", "lorenz_rho", "lorenz_beta", "lorenz_dt",
        "lorenz_steps", "lorenz_warmup", "lorenz_stride", "lorenz_x0", "lorenz_y0", "lorenz_z0",
    ),
    "SQUARE_SPRING_OPEN": ("length", "turns", "coil_radius", "samples_per_turn"),
    "SINUSOID_OPEN": ("length", "waves", "amplitude", "samples_per_turn"),
    "SINUSOID_LOOP": ("radius", "waves", "amplitude", "samples_per_turn"),
}


class ANTTRAIL_PT_paths(bpy.types.Panel):

    bl_label = "Path Presets and Dimensions"
    bl_idname = "ANTTRAIL_PT_paths"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Ant Trail"
    bl_parent_id = "ANTTRAIL_PT_main"
    bl_options = {"DEFAULT_CLOSED"}
    def draw(self, context: Any) -> None:
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        p = context.scene.ant_trail_create
        layout.prop(p, "preset")
        preset = p.preset
        for key in PRESET_FIELDS[preset]:
            layout.prop(p, key)

        if preset != "MOBIUS_LOOP":
            family = layout.box()
            family.label(text="Multi-Line Path")
            family.prop(p, "multi_lines")
            if p.multi_lines:
                family.prop(p, "multi_line_count")
                family.prop(p, "multi_line_spacing")
                family.prop(p, "multi_line_vertical_spacing")

        if preset == "MOBIUS_LOOP":
            layout.label(text="Each Möbius line is an independent open spline.")
            layout.label(text="Each spline receives its own animated ant train.")
        if preset in {"HILBERT_OPEN", "HILBERT_3D_OPEN"}:
            layout.label(text="Iteration order controls Hilbert path recursion depth.")
        if preset == "FIBONACCI_WORD_OPEN":
            layout.label(text="Iteration number selects the finite Fibonacci word.")
        if preset == "LORENZ_OPEN":
            layout.label(text="Open numerical path; ants use equal arc spacing.")
            layout.label(text="Lower Time Step to refine the trajectory.")
        layout.prop(p, "fillet")
        column = layout.column()
        column.enabled = p.fillet
        column.prop(p, "fillet_radius")
        column.prop(p, "fillet_subdivisions")
        layout.prop(p, "live_update")
        if p.live_update:
            if _is_generated_preset_object(context.object):
                layout.label(text="Dimension changes update this preset path immediately.")
            else:
                layout.label(text="Live update activates on a selected preset-generated path.")
            layout.label(text="Attached custom curves keep their control points.")
        else:
            layout.operator("ant_trail.rebuild", icon="FILE_REFRESH")
        layout.operator("ant_trail.create")
        layout.operator("ant_trail.load_preset")
        layout.label(text="Preset parameters control generated paths in real time.")


class ANTTRAIL_PT_glow(bpy.types.Panel):

    bl_label = "Scene Fog Glow"
    bl_idname = "ANTTRAIL_PT_glow"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Ant Trail"
    bl_parent_id = "ANTTRAIL_PT_main"
    def draw(self, context: Any) -> None:
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        layout.prop(context.scene, "ant_trail_fog_glow", text="Fog Glow")
        error = GLOW_ERRORS.get(context.scene.name_full)
        if error:
            box = layout.box()
            box.alert = True
            box.label(text="Glow setup failed. See Ant Trail | Last Error.")
        glow = find_glow(context.scene)
        if glow is not None:
            box = layout.column()
            box.enabled = context.scene.ant_trail_fog_glow
            for name in ("Threshold", "Strength", "Size"):
                socket = glow.inputs.get(name)
                if socket is not None:
                    box.prop(socket, "default_value", text=name)
        layout.operator("ant_trail.setup_glow", icon="SHADING_RENDERED")


class ANTTRAIL_PT_advanced(bpy.types.Panel):

    bl_label = "Quality and Utilities"
    bl_idname = "ANTTRAIL_PT_advanced"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Ant Trail"
    bl_parent_id = "ANTTRAIL_PT_main"
    bl_options = {"DEFAULT_CLOSED"}
    def draw(self, context: Any) -> None:
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        modifier = _current_modifier(context)
        if modifier is not None:
            for name in (
                "Curve Resolution",
                "Tube Sides",
                "Pulse Detail",
                "Surface Samples",
                "Realize Instances",
            ):
                _draw_input(layout, modifier, name)
            if get_value(modifier, "Surface Mode"):
                vertices = get_value(
                    modifier,
                    "Tube Sides",
                ) * get_value(modifier, "Surface Samples")
                layout.label(text=f"Surface side vertices: {vertices:,}")
                layout.label(text="Blur width also changes with mesh sampling.")
            for name in (
                "Pulse Material",
                "Alternate Pulse Material",
                "Tube Material",
                "Surface Material",
            ):
                _draw_input(layout, modifier, name)
            layout.operator("ant_trail.refresh_surface")
            layout.operator("ant_trail.unique_materials")
            layout.operator("ant_trail.remove")
        if find_modifier(context.object) is not None:
            layout.operator("ant_trail.repair", icon="FILE_REFRESH")
        options = context.scene.ant_trail_create
        if (not options.live_update and _is_generated_preset_object(context.object)):
            layout.operator("ant_trail.rebuild", icon="FILE_REFRESH")
        layout.operator("ant_trail.demo_scene")


CLASSES = (
    ANTTRAIL_PG_creation, ANTTRAIL_PG_ant_defaults,
    ANTTRAIL_OT_create, ANTTRAIL_OT_attach_selected_curve, ANTTRAIL_OT_attach,
    ANTTRAIL_OT_load_active_defaults, ANTTRAIL_OT_repair, ANTTRAIL_OT_rebuild,
    ANTTRAIL_OT_load_preset, ANTTRAIL_OT_remove, ANTTRAIL_OT_glow,
    ANTTRAIL_OT_unique_materials, ANTTRAIL_OT_refresh_surface,
    ANTTRAIL_OT_match_timeline, ANTTRAIL_OT_demo,
    ANTTRAIL_PT_main, ANTTRAIL_PT_ant_parameters, ANTTRAIL_PT_curve_parameters,
    ANTTRAIL_PT_paths, ANTTRAIL_PT_glow, ANTTRAIL_PT_advanced,
)
PROPERTY_NAMES = {
    bpy.types.Scene: ("ant_trail_create", "ant_trail_ant_defaults", "ant_trail_fog_glow"),
    bpy.types.Object: ("ant_trail_shape", "ant_trail_arrow_direction"),
}


def draw_add_menu(self, context):
    self.layout.separator()
    self.layout.operator("ant_trail.create", text="Ant Trail Curve", icon="CURVE_BEZCURVE")


def _registered_class(cls):
    if cls.is_registered:
        return cls
    base = cls.__bases__[0]
    name = cls.__name__
    if base is bpy.types.Operator:
        namespace, action = cls.bl_idname.split(".")
        name = f"{namespace.upper()}_OT_{action}"
    return base.bl_rna_get_subclass_py(name)


def _unregister():
    menu = bpy.types.VIEW3D_MT_curve_add
    for callback in tuple(getattr(menu.draw, "_draw_funcs", ())):
        if (callback.__name__ == "draw_add_menu"
                and getattr(callback, "__globals__", {}).get("GROUP_TAG") == GROUP_TAG):
            menu.remove(callback)
    for owner, names in PROPERTY_NAMES.items():
        for name in names:
            if hasattr(owner, name):
                delattr(owner, name)
    for cls in reversed(CLASSES):
        registered = _registered_class(cls)
        if registered is not None:
            bpy.utils.unregister_class(registered)


def register():
    if bpy.app.version < (5, 3, 0):
        raise RuntimeError("Ant Trail Curves requires Blender 5.3 or newer.")
    _unregister()
    try:
        for cls in CLASSES:
            bpy.utils.register_class(cls)
        bpy.types.Scene.ant_trail_create = PointerProperty(type=ANTTRAIL_PG_creation)
        bpy.types.Scene.ant_trail_ant_defaults = PointerProperty(type=ANTTRAIL_PG_ant_defaults)
        bpy.types.Scene.ant_trail_fog_glow = BoolProperty(
            name="Fog Glow", get=_get_fog_glow, set=_set_fog_glow,
        )
        bpy.types.Object.ant_trail_shape = EnumProperty(
            name="Ant Shape", items=SHAPE_ITEMS, get=_get_shape, set=_set_shape,
        )
        bpy.types.Object.ant_trail_arrow_direction = EnumProperty(
            name="Arrow Direction", items=ARROW_DIRECTION_ITEMS,
            get=_get_arrow_direction, set=_set_arrow_direction,
        )
        bpy.types.VIEW3D_MT_curve_add.append(draw_add_menu)
    except Exception:
        _unregister()
        raise


def unregister():
    if _registered_class(ANTTRAIL_PT_main) is ANTTRAIL_PT_main:
        _unregister()


if __name__ == "__main__":
    register()
    context = bpy.context
    if context.mode != "OBJECT":
        raise RuntimeError("Switch to Object Mode before running the script.")
    obj = context.object
    if find_modifier(obj) is not None:
        attach_trail(obj)
    else:
        obj = create_curve(context)
    try:
        glow = find_glow(context.scene)
        setup_glow(context.scene, enabled=glow is None or not glow.mute)
        enable_preview(context)
    except Exception as error:
        log_error("Trail created; preview setup failed", error)
    print(f"Ant Trail Curves ready. Open 3D View > N > Ant Trail to edit {obj.name}.")
