"""This script builds and renders the Courtyard Megastructure in Blender.

Keep sunflowers_puresky_4k.hdr beside this file, then open the script in
Blender's Scripting workspace and choose Run Script. Set HDRI_PATH or open
another image in the World Environment Texture to use your own sky.

Onri Jay Benally (2026), CC BY 4.0.
Sky: Sunflowers (Pure Sky), Sergej Majboroda and Jarod Guest, Poly Haven, CC0.
https://polyhaven.com/a/sunflowers_puresky
"""

import json
import math
import os
from datetime import datetime
from pathlib import Path

import bpy
from mathutils import Vector

OUTPUT_ROOT = Path.home() / "Blender_Output"
RENDER_NOW = True
RESOLUTION = (2880, 1800)
SAMPLES = 50
RENDER_DEVICE = "AUTO"
HDRI_PATH = ""
FONT_PATH = ""

CAMPUS = "Courtyard Megastructure Energy Harvesting Campus"
STEM = "courtyard_megastructure_energy_harvesting_campus"
SKY_FILE = "sunflowers_puresky_4k.hdr"

NOTEBOOK_REFERENCE = {
    "file": "GPU_Accelerated_Monte_Carlo_Simulation_of_Tornado_Resilient_"
    "Courtyard_Concept.ipynb",
    "basis": "Saved outputs, code cells 2 and 4 (zero-based indices); "
    "executions 6 and 8. Calculations were inspected, without rerunning CUDA.",
    "selected_outer_width_m": 73.18,
    "selected_outer_depth_m": 69.79,
    "selected_height_m": 10.92,
    "selected_rc_shell_thickness_m": 1.55,
    "selected_courtyard_width_m": 52.22,
    "selected_courtyard_depth_m": 48.82,
    "final_monte_carlo_trials": 10000000,
    "conditional_survival_percent": 99.937510,
    "wind_distribution_mph": {"min": 201, "mode": 250, "max": 320},
    "mechanics_speed_mph": 320.0,
    "continuum_volume_m3": 7818.254414935456,
    "screened_max_displacement_mm": 6.881122424390285,
    "screened_max_principal_tension_mpa": 1.516123205701677,
    "structurally_solved_directions": 4,
    "listed_directions": 12,
    "mesh_convergence_established": False,
    "qualification": "Research screen of a smaller RC shell; results do "
    "not transfer to this 230 m tall campus or establish EF5 qualification. "
    "Pier-removal cracking screens exceeded; CFD remained transient and "
    "was excluded from structural pressures; external capacities missing.",
}

if RENDER_DEVICE not in {"AUTO", "CPU"}:
    raise ValueError('Set RENDER_DEVICE to "AUTO" or "CPU".')
if min(*RESOLUTION, SAMPLES) <= 0:
    raise ValueError("Use positive image dimensions and sample count.")
active_text = getattr(bpy.context.space_data, "text", None)
script_path = getattr(active_text, "filepath", "") or globals().get("__file__")
script_folder = (
    Path(bpy.path.abspath(script_path)).resolve().parent if script_path else Path.cwd()
)
bundled_sky = script_folder / SKY_FILE
if HDRI_PATH:
    hdri_file = Path(bpy.path.abspath(HDRI_PATH)).expanduser()
    if not hdri_file.is_file():
        raise FileNotFoundError(f"HDRI file unavailable: {hdri_file}")
else:
    hdri_file = bundled_sky if bundled_sky.is_file() else None

scene = bpy.data.scenes.new(CAMPUS)
if bpy.context.window:
    bpy.context.window.scene = scene

collection_names = {
    "civil": "01 | Terrain and hardscape",
    "shell": "02 | Air barriers and portals",
    "plants": "03 | Collector and flywheel arrays",
    "services": "04 | Utilities and service buildings",
    "stage": "05 | Camera and light",
    "labels": "06 | Site lettering",
    "bank": "Prototype | Subgrade flywheel bank",
    "collector": "Prototype | Storm collector",
}
collections = {}
for key, name in collection_names.items():
    collection = bpy.data.collections.new(name)
    collections[key] = collection
    if key not in {"bank", "collector"}:
        scene.collection.children.link(collection)

look = {
    "shell": ("Board-formed mineral concrete", (0.24, 0.21, 0.17),
              (0.46, 0.40, 0.31), 0.0, (0.64, 0.83), 2.0, 0.08, 0.0),
    "cast": ("Cast concrete", (0.24, 0.25, 0.23), (0.42, 0.41, 0.37),
             0.0, (0.62, 0.80), 2.5, 0.06, 0.0),
    "soil": ("Graded gravel", (0.18, 0.15, 0.12), (0.25, 0.21, 0.17),
             0.0, (0.75, 0.92), 3.0, 0.10, 0.0),
    "paving": ("Weathered ash-gray pavement", (0.20, 0.20, 0.18),
               (0.32, 0.30, 0.27), 0.0, (0.58, 0.76), 4.0, 0.04, 0.0),
    "road": ("Dense asphalt", (0.044, 0.044, 0.040), (0.084, 0.081, 0.070),
             0.0, (0.66, 0.82), 8.0, 0.035, 0.0),
    "stainless": ("Polished brushed stainless steel", (0.50, 0.55, 0.58),
                  (0.75, 0.79, 0.81), 1.0, (0.075, 0.15), 3.2, 0.006, 0.43),
    "aluminum": ("Satin aluminum", (0.36, 0.39, 0.40), (0.61, 0.61, 0.56),
                 1.0, (0.11, 0.21), 3.4, 0.006, 0.32),
    "zinc": ("Galvanized steel", (0.26, 0.29, 0.29), (0.47, 0.48, 0.45),
             0.95, (0.17, 0.28), 5.0, 0.010, 0.16),
    "oxide": ("Oxidized structural steel", (0.11, 0.040, 0.017),
              (0.30, 0.13, 0.045), 0.32, (0.34, 0.49), 1.8, 0.019, 0.11),
    "enamel": ("Graphite equipment enamel", (0.030, 0.043, 0.044),
               (0.065, 0.082, 0.077), 0.12, (0.31, 0.44), 2.8, 0.012, 0.0),
    "green": ("Muted green switchgear", (0.051, 0.095, 0.078),
              (0.12, 0.17, 0.13), 0.18, (0.34, 0.46), 2.8, 0.013, 0.0),
    "glass": ("Dark solar glazing", (0.014, 0.022, 0.035),
              (0.031, 0.050, 0.080), 0.25, (0.14, 0.23), 3.0, 0.002, 0.0),
    "yellow": ("Ochre safety paint", (0.41, 0.23, 0.023),
               (0.60, 0.37, 0.043), 0.09, (0.35, 0.52), 6.0, 0.012, 0.0),
    "line": ("Bone-white road paint", (0.52, 0.51, 0.42),
             (0.66, 0.65, 0.56), 0.0, (0.55, 0.71), 8.0, 0.015, 0.0),
}
materials = {}
for key, entry in look.items():
    name, low, high, metallic, roughness, scale, relief, anisotropy = entry
    mat = bpy.data.materials.new(name)
    materials[key] = mat
    mat.diffuse_color = (*high, 1.0)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    surface = nodes.get("Principled BSDF")
    surface.location = (500, 80)
    nodes.get("Material Output").location = (830, 80)
    surface.inputs["Metallic"].default_value = metallic
    direction = surface.inputs.get("Anisotropic IOR Level")
    if direction is not None:
        direction.default_value = anisotropy

    position = nodes.new("ShaderNodeNewGeometry")
    position.location = (-860, 120)
    coordinates = position.outputs["Position"]
    if anisotropy >= 0.30:
        brush = nodes.new("ShaderNodeVectorMath")
        brush.operation = "MULTIPLY"
        brush.inputs[1].default_value = (0.20, 6.0, 4.5)
        brush.location = (-650, 90)
        links.new(coordinates, brush.inputs[0])
        coordinates = brush.outputs["Vector"]

    mottling = nodes.new("ShaderNodeTexNoise")
    mottling.location = (-420, 160)
    mottling.inputs["Scale"].default_value = 0.009 if key == "soil" else scale
    mottling.inputs["Detail"].default_value = 3.0
    links.new(coordinates, mottling.inputs["Vector"])
    color = nodes.new("ShaderNodeValToRGB")
    color.location = (-70, 230)
    color.color_ramp.elements[0].position = 0.16
    color.color_ramp.elements[0].color = (*low, 1.0)
    color.color_ramp.elements[1].position = 0.84
    color.color_ramp.elements[1].color = (*high, 1.0)
    links.new(mottling.outputs["Fac"], color.inputs["Fac"])
    links.new(color.outputs["Color"], surface.inputs["Base Color"])

    reflect = nodes.new("ShaderNodeMapRange")
    reflect.location = (-40, -30)
    reflect.inputs["To Min"].default_value = roughness[0]
    reflect.inputs["To Max"].default_value = roughness[1]
    links.new(mottling.outputs["Fac"], reflect.inputs["Value"])
    links.new(reflect.outputs["Result"], surface.inputs["Roughness"])

    grain = nodes.new("ShaderNodeTexNoise")
    grain.location = (-375, -240)
    grain.inputs["Scale"].default_value = scale * 5
    grain.inputs["Detail"].default_value = 2.0
    links.new(coordinates, grain.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.location = (235, -150)
    bump.inputs["Strength"].default_value = 0.29
    bump.inputs["Distance"].default_value = relief
    links.new(grain.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], surface.inputs["Normal"])
    if key == "shell":
        joints = nodes.new("ShaderNodeTexWave")
        joints.location = (-390, -530)
        joints.bands_direction = "Z"
        joints.wave_profile = "SAW"
        joints.inputs["Scale"].default_value = 0.067
        links.new(position.outputs["Position"], joints.inputs["Vector"])
        joint_profile = nodes.new("ShaderNodeValToRGB")
        joint_profile.location = (-80, -530)
        joint_profile.color_ramp.elements[0].position = 0.004
        joint_profile.color_ramp.elements[0].color = (0.18, 0.18, 0.18, 1)
        joint_profile.color_ramp.elements[1].position = 0.021
        links.new(joints.outputs["Color"], joint_profile.inputs["Fac"])
        seam = nodes.new("ShaderNodeBump")
        seam.location = (235, -460)
        seam.inputs["Strength"].default_value = 0.47
        seam.inputs["Distance"].default_value = 0.14
        links.new(bump.outputs["Normal"], seam.inputs["Normal"])
        links.new(joint_profile.outputs["Color"], seam.inputs["Height"])
        links.new(seam.outputs["Normal"], surface.inputs["Normal"])

distant_ground = materials["soil"].copy()
distant_ground.name = "Gravel | Distance haze"
materials["distance"] = distant_ground
nodes, links = distant_ground.node_tree.nodes, distant_ground.node_tree.links
surface = nodes.get("Principled BSDF")
ground_color = surface.inputs["Base Color"].links[0].from_socket
camera_depth = nodes.new("ShaderNodeCameraData")
camera_depth.location = (-650, 500)
falloff = nodes.new("ShaderNodeMapRange")
falloff.location = (-420, 500)
falloff.inputs["From Min"].default_value = 10000
falloff.inputs["From Max"].default_value = 28000
links.new(camera_depth.outputs["View Distance"], falloff.inputs["Value"])
haze = nodes.new("ShaderNodeMixRGB")
haze.label = "Aerial perspective"
haze.location = (220, 380)
haze.inputs[2].default_value = (0.28, 0.32, 0.35, 1)
links.new(falloff.outputs["Result"], haze.inputs[0])
links.new(ground_color, haze.inputs[1])
links.new(haze.outputs[0], surface.inputs["Base Color"])

lettering = {}
for name, rgb in (
    ("Charcoal", (0.019, 0.024, 0.026)),
    ("Slate", (0.041, 0.050, 0.052)),
    ("Linen", (0.94, 0.91, 0.84)),
):
    mat = bpy.data.materials.new("Render lettering | " + name)
    mat.use_nodes = True
    mat.diffuse_color = (*rgb, 1)
    text_nodes = mat.node_tree.nodes
    text_nodes.clear()
    emission = text_nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (*rgb, 1)
    output = text_nodes.new("ShaderNodeOutputMaterial")
    mat.node_tree.links.new(emission.outputs[0], output.inputs["Surface"])
    lettering[name] = mat

world = bpy.data.worlds.new("Daylight | Cumulus sky")
world.use_nodes = True
scene.world = world
nodes, links = world.node_tree.nodes, world.node_tree.links
background = nodes.get("Background")
background.label = "World Background"
background.location = (80, 80)
nodes.get("World Output").location = (340, 80)
environment = nodes.new("ShaderNodeTexEnvironment")
environment.label = "Sky HDRI | Open an HDR or EXR to replace"
environment.location = (-250, -210)
environment.width = 290

if hdri_file:
    environment.image = bpy.data.images.load(str(hdri_file), check_existing=True)
    environment.image.pack()
    links.new(environment.outputs["Color"], background.inputs["Color"])
    if not HDRI_PATH:
        coordinates = nodes.new("ShaderNodeTexCoord")
        coordinates.location = (-850, -210)
        rotation = nodes.new("ShaderNodeVectorRotate")
        rotation.label = "Sky azimuth"
        rotation.rotation_type = "Z_AXIS"
        rotation.location = (-590, -210)
        rotation.inputs["Angle"].default_value = math.radians(65)
        links.new(coordinates.outputs["Generated"], rotation.inputs["Vector"])
        links.new(rotation.outputs["Vector"], environment.inputs["Vector"])
else:
    sky = nodes.new("ShaderNodeTexSky")
    sky.label = "Daylight"
    sky.location = (-250, 100)
    for property_name, value in (("sun_elevation", math.radians(30)),
                                 ("sun_rotation", math.radians(135)),
                                 ("sun_disc", False)):
        if hasattr(sky, property_name):
            setattr(sky, property_name, value)
    links.new(sky.outputs["Color"], background.inputs["Color"])
    background.inputs["Strength"].default_value = 0.32
    environment.label = "Load HDRI, then connect Color to World Background"
    print(f"Place {SKY_FILE} beside the script to use the photographic sky.")

sun_data = bpy.data.lights.new("Late afternoon sun", "SUN")
sun_data.energy = 2.2
sun_data.angle = math.radians(7)
sun_data.color = (1.0, 0.89, 0.75)
sun = bpy.data.objects.new(sun_data.name, sun_data)
collections["stage"].objects.link(sun)
sun.rotation_euler = Vector((0.6, 0.72, -0.70)).to_track_quat("-Z", "Y").to_euler()
sun.hide_render = bool(hdri_file)

bank_positions = [(x, y) for y in (-380, 0, 380) for x in (-388, 0, 388)]
collector_positions = [(x, y + 169) for x, y in bank_positions]
rotor_positions = [(x, y) for y in (-42, 42) for x in (-126, -42, 42, 126)]
pocket_width, pocket_depth, pocket_drop = 346, 178, 24
rotor_z = -11
radius_m = 30
rotor_mass_kg = 12_500_000
steel_density = 7850
rim_area = rotor_mass_kg / (steel_density * math.tau * radius_m)
rim_side = math.sqrt(rim_area)
rims_per_bank = len(rotor_positions)
rotor_count = len(bank_positions) * rims_per_bank

courtyard_width, courtyard_depth = 1452, 1452
site_width, site_depth = 1722, 1722
cx, cy = 90, 80
west, east = cx - courtyard_width / 2, cx + courtyard_width / 2
south, north = cy - courtyard_depth / 2, cy + courtyard_depth / 2
site_west, site_east = cx - site_width / 2, cx + site_width / 2
site_south, site_north = cy - site_depth / 2, cy + site_depth / 2

boxes, cylinders, rings, members, solid_meshes, plaques = [], [], [], [], [], []

for x0, x1, y0, y1 in (
    (-110000, -5500, -110000, 110000), (5500, 110000, -110000, 110000),
    (-5500, 5500, -110000, -5500), (-5500, 5500, 5500, 110000),
):
    boxes.append(("Distant terrain", ((x0 + x1) / 2, (y0 + y1) / 2, -1.6),
                  (x1 - x0, y1 - y0, 2.5), "distance", "civil", 0, 0))

for x0, x1, y0, y1 in (
    (-5500, site_west, -5500, 5500), (site_east, 5500, -5500, 5500),
    (site_west, site_east, -5500, site_south),
    (site_west, site_east, site_north, 5500),
):
    boxes.append(("Surrounding graded terrain", ((x0 + x1) / 2, (y0 + y1) / 2, -1.6),
                  (x1 - x0, y1 - y0, 2.5), "soil", "civil", 0, 0))
boxes.append(("Continuous subgrade foundation", (cx, cy, -29.75),
              (site_width, site_depth, 8.5), "soil", "civil", 1.0, 0))

outer_road_y, outer_road_x = site_south - 59, site_east + 61
access_west, access_north = -5500, 5500
access_east, access_south = outer_road_x + 9, outer_road_y - 9
boxes.extend([
    ("South exterior access road", ((access_west + access_east) / 2, outer_road_y,
     -0.20), (access_east - access_west, 18, 0.30), "road", "civil", 0.05, 0),
    ("East exterior access road", (outer_road_x, (access_south + access_north) / 2,
     -0.20), (18, access_north - access_south, 0.30), "road", "civil", 0.05, 0),
    ("Equipment delivery apron", (site_east + 28, cy - 465, -0.23),
     (49, 97, 0.24), "paving", "civil", 0.05, 0),
])
for x in range(-2200, round(outer_road_x - 15), 35):
    boxes.append(("Exterior access marking", (x, outer_road_y, -0.039),
                  (10, 0.5, 0.018), "line", "civil", 0, 0))
for y in range(round(outer_road_y + 20), 2450, 35):
    boxes.append(("Exterior access marking", (outer_road_x, y, -0.039),
                  (0.5, 10, 0.018), "line", "civil", 0, 0))

x_edges = sorted({site_west, site_east, west, east}
                 | {x + s * pocket_width / 2 for x, _ in bank_positions
                    for s in (-1, 1)})
y_edges = sorted({site_south, site_north, south, north}
                 | {y + s * pocket_depth / 2 for _, y in bank_positions
                    for s in (-1, 1)})
for x0, x1 in zip(x_edges, x_edges[1:]):
    for y0, y1 in zip(y_edges, y_edges[1:]):
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        if any(abs(x - bx) < pocket_width / 2 and abs(y - by) < pocket_depth / 2
               for bx, by in bank_positions):
            continue
        surface = "paving" if west < x < east and south < y < north else "road"
        for bottom, top, material, label in (
            (-25.5, -1, "soil", "Subgrade"),
            (-1, 0, surface, "Grade cap"),
        ):
            boxes.append((label, (x, y, (bottom + top) / 2),
                          (x1 - x0, y1 - y0, top - bottom),
                          material, "civil", 0, 0))

for index, (bx, by) in enumerate(bank_positions, 1):
    plaques.append((f"B{index:02d}", (bx - 26, by - 97, 0.18), 5.6, "line"))
    for side in (-1, 1):
        boxes.append(("Inspection gallery curb", (bx + side * 174.0, by, 0.34),
                      (1.0, 177, 0.68), "cast", "civil", 0.08, 0))
        x = bx + side * 174.0
        for height in (1.05, 1.90):
            members.append(("Guard tube", (x, by - 88.5, height),
                            (x, by + 88.5, height), 0.12, "zinc", "civil"))
        for offset in range(-84, 85, 12):
            members.append(("Guard stanchion", (x, by + offset, 0.33),
                            (x, by + offset, 1.9), 0.15, "zinc", "civil"))
        y = by + side * 90.5
        for endpoint in (-1, 1):
            x0, x1 = sorted((bx + endpoint * 173, bx + endpoint * 14))
            for height in (1.05, 1.90):
                members.append(("Cross-gallery guard tube", (x0, y, height),
                                (x1, y, height), 0.12, "zinc", "civil"))
            for step in range(0, 153, 12):
                x = x0 + step
                members.append(("Cross-gallery guard stanchion", (x, y, 0.0),
                                (x, y, 1.9), 0.15, "zinc", "civil"))

boxes.append(("Recessed bank floor", (0, 0, -24.75), (346, 178, 1.5),
              "cast", "bank", 0, 0))
for side in (-1, 1):
    boxes.append(("Recess wall | longitudinal", (side * 172, 0, -12),
                  (2, 178, 24), "cast", "bank", 0, 0))
    boxes.append(("Recess wall | transverse", (0, side * 88, -12),
                  (342, 2, 24), "cast", "bank", 0, 0))
    boxes.append(("Inspection ledge", (0, side * 85, -21.5),
                  (342, 3, 0.8), "cast", "bank", 0.10, 0))
    members.append(("Protected cable tray", (-164, side * 78, -19),
                    (165, side * 78, -19), 0.65, "oxide", "bank"))

for index, (x, y) in enumerate(rotor_positions, 1):
    prefix = f"Flywheel {index:02d}"
    boxes.append((prefix + " | inertia block", (x, y, -22.1),
                  (64, 64, 3.8), "cast", "bank", 0.22, 0))
    rings.extend([
        (prefix + " | cutaway vessel", (x, y, rotor_z), 34.6, 37,
         12, "enamel", "bank", 0.09, math.radians(250)),
        (prefix + " | bolted upper flange", (x, y, -5.0), 33.9, 37.5,
         0.72, "zinc", "bank", 0.09, math.radians(250)),
        (prefix + " | stress-screened ring", (x, y, rotor_z),
         radius_m - rim_side / 2, radius_m + rim_side / 2,
         rim_side, "stainless", "bank", 0.0, math.tau),
        (prefix + " | inner flange", (x, y, -10.1), 26.6, 29.0,
         0.85, "oxide", "bank", 0.0, math.tau),
    ])
    cylinders.extend([
        (prefix + " | motor casing", (x, y, -16.7), 7.0, 11, "enamel", "bank"),
        (prefix + " | machined hub", (x, y, -10.6), 5.6, 4.1, "aluminum", "bank"),
        (prefix + " | shaft cap", (x, y, -7.8), 2.9, 1.6, "stainless", "bank"),
    ])
    for radial in range(10):
        angle = math.tau * radial / 10
        t = (math.cos(angle), math.sin(angle))
        boxes.append((prefix + " | spoke", (x + 16.7 * t[0], y + 16.7 * t[1], -11.3),
                      (24.0, 2.6, 0.92), "zinc", "bank", 0.14, angle))
    for bolt in range(22):
        angle = 0.14 + bolt * math.radians(243) / 21
        cylinders.append(("Flange stud", (x + 36.10 * math.cos(angle),
                          y + 36.10 * math.sin(angle), -4.53),
                          0.34, 0.30, "stainless", "bank"))
    boxes.append((prefix + " | converter", (x + 20, y - 29, -17),
                  (8, 5, 7), "green", "bank", 0.20, 0))
    members.append((prefix + " | machine feeder", (x + 20, y - 29, -20),
                    (x + 20, -78 if y < 0 else 78, -20),
                    0.38, "zinc", "bank"))

boxes.append(("Independent bank switchgear", (157, -79, -19),
              (12, 10, 8), "green", "bank", 0.22, 0))

cylinders.extend([
    ("Collector foundation", (0, 0, 1), 57, 2.0, "cast", "collector"),
    ("Collector center machine room", (0, 0, 9), 15, 14, "enamel", "collector"),
])
rings.extend([
    ("Collector lower annular plenum", (0, 0, 4.4), 33.0, 50.0,
     4.8, "enamel", "collector", 0.0, math.tau),
    ("Collector intake crown", (0, 0, 36), 36.5, 50.0,
     2.0, "aluminum", "collector", 0.0, math.tau),
    ("Rolled collector fascia", (0, 0, 34.5), 48.5, 50.1,
     2.1, "oxide", "collector", 0.0, math.tau),
    ("Segmented screen rail", (0, 0, 22), 58, 58.6,
     0.65, "zinc", "collector", 0.08, math.radians(174)),
])
collector_radius, collector_height, turbine_count = 50, 37, 12
blade_span = math.radians(36)
for module in range(turbine_count):
    angle = module * math.tau / turbine_count
    ca, sa = math.cos(angle), math.sin(angle)
    x, y = 38.5 * ca, 38.5 * sa
    tx, ty = 45.0 * ca, 45.0 * sa
    cylinders.extend([
        ("Turbine local generator", (x, y, 7), 3.5, 4, "enamel", "collector"),
        ("Turbine shaft", (x, y, 20), 0.73, 28, "stainless", "collector"),
        ("Collector frame upright", (tx, ty, 18), 0.82, 35, "zinc", "collector"),
    ])
    members.append(("Spoke | upper steel tie", (tx, ty, 35), (10 * ca, 10 * sa, 35),
                    0.54, "zinc", "collector"))
    if module < 7:
        sx, sy = 58.0 * ca, 58.0 * sa
        members.extend([
            ("Independent intake screen post", (sx, sy, 0), (sx, sy, 22),
             0.62, "zinc", "collector"),
            ("Screen-to-foundation brace", (sx, sy, 20), (tx, ty, 5),
             0.30, "zinc", "collector"),
        ])
    for blade in range(3):
        points = []
        for step in range(17):
            fraction = step / 16
            twist = angle + blade * math.tau / 3 + 1.9 * fraction
            for side in (-1, 0, 1):
                azimuth = twist + side * blade_span
                radial = 3.55 if side else 4.0
                points.append((radial * math.cos(azimuth),
                               radial * math.sin(azimuth), 22 * fraction))
        faces = [
            (i, i + 1, i + 4, i + 3)
            for i in range(48) if i % 3 != 2
        ]
        solid_meshes.append(("Twisted turbine blade", (x, y, 9), points, faces,
                             "stainless", "collector", 0, 0.13, 0))

shell_height, shell_base, shell_top = 230, 90, 48
portal_sill, portal_height = 28, 145
portal_top = portal_sill + portal_height
portal_specs = []
walls = (
    ("North", (cx, north + shell_base / 2, 0), courtyard_width + 2 * shell_base, 0),
    ("South", (cx, south - shell_base / 2, 0), courtyard_width + 2 * shell_base, 0),
    ("West", (west - shell_base / 2, cy, 0), courtyard_depth - 24, math.pi / 2),
    ("East", (east + shell_base / 2, cy, 0), courtyard_depth - 24, math.pi / 2),
)
for side, center, length, angle in walls:
    name = side + " | Tapered concrete barrier"
    width = 0.19 * length
    centers = [length * 0.84 * slot / 3 for slot in (-1, 0, 1)]
    edges = [value + sign * width / 2 for value in centers for sign in (-1, 1)]
    z_sections = (0, portal_sill, portal_top, shell_height)

    vertices, indices = [], {}
    for iz, z in enumerate(z_sections):
        taper = z / shell_height
        half_length = length / 2 - 32 * taper
        half_depth = (shell_base - (shell_base - shell_top) * taper) / 2
        for ix, x in enumerate((-half_length, *edges, half_length)):
            for side_index, y in enumerate((-half_depth, half_depth)):
                indices[ix, iz, side_index] = len(vertices)
                vertices.append((x, y, z))

    faces = []
    for ix in range(7):
        for iz in range(3):
            if iz == 1 and ix in {1, 3, 5}:
                continue
            for sy in (0, 1):
                face = tuple(indices[x, z, sy] for x, z in
                             ((ix, iz), (ix + 1, iz), (ix + 1, iz + 1),
                              (ix, iz + 1)))
                faces.append(face if sy == 0 else face[::-1])
        for iz in (0, 3):
            face = tuple(indices[x, iz, sy] for x, sy in
                         ((ix, 0), (ix, 1), (ix + 1, 1), (ix + 1, 0)))
            faces.append(face if iz == 0 else face[::-1])
        if ix in {1, 3, 5}:
            for iz in (1, 2):
                face = tuple(indices[x, iz, sy] for x, sy in
                             ((ix, 0), (ix, 1), (ix + 1, 1), (ix + 1, 0)))
                faces.append(face if iz == 2 else face[::-1])
            for px in (ix, ix + 1):
                face = tuple(indices[px, z, sy] for z, sy in
                             ((1, 0), (2, 0), (2, 1), (1, 1)))
                faces.append(face[::-1] if px == ix else face)
    for ix in (0, 7):
        for iz in range(3):
            face = tuple(indices[ix, z, sy] for z, sy in
                         ((iz, 0), (iz + 1, 0), (iz + 1, 1), (iz, 1)))
            faces.append(face if ix == 0 else face[::-1])

    solid_meshes.append((name, center, vertices, faces, "shell", "shell",
                         0.35, 0, angle))
    portal_specs.append((name, centers, width))
    boxes.append((side + " | Cast strip footing", (center[0], center[1], -1.5),
                  (length + 8, shell_base + 8, 3), "cast", "shell", 0.18, angle))

    ca, sa = math.cos(angle), math.sin(angle)
    for local_x in centers:
        for local_y, z, key in ((-39, 24, "oxide"), (39, 24, "oxide"),
                                (-28.4, 179, "zinc"), (28.4, 179, "zinc")):
            x = center[0] + local_x * ca - local_y * sa
            y = center[1] + local_x * sa + local_y * ca
            boxes.append(("Gasketed portal fascia", (x, y, z),
                          (width + 11, 1.2, 3.1), key, "shell", 0.12, angle))

    for band in (10, 20):
        for outside in (-1, 1):
            offset = outside * ((shell_base - (shell_base - shell_top)
                                * band / shell_height) / 2 + 0.2)
            mx, my = center[0] - offset * sa, center[1] + offset * ca
            boxes.append(("Continuous weathering band", (mx, my, band),
                          (length - 11, 0.7, 0.45), "oxide", "shell", 0.04, angle))

plant_x, road_x = 666, 576
bus_x = 589
module_front, module_back = -469, 629
service_y = [module_front + (module_back - module_front) * f
             for f in (0.12, 0.36, 0.59, 0.82)]
boxes.append(("Perimeter service road", (road_x, 80, 0.06),
              (18, 1130, 0.12), "road", "services", 0, 0))
for y in range(-470, 630, 28):
    boxes.append(("Lane center marking", (road_x, y, 0.13),
                  (0.60, 10.0, 0.028), "line", "services", 0, 0))

members.append(("Sectionalized electrical run", (bus_x, module_front, 2.7),
                (bus_x, module_back, 2.7), 0.85, "oxide", "services"))
for x, y in bank_positions:
    bank_feeder_x = x + pocket_width / 2 - 12
    row_y = y - pocket_depth / 2 - 8
    members.extend([
        ("Bank feeder riser", (bank_feeder_x, row_y, -20),
         (bank_feeder_x, row_y, 2.7), 0.46, "zinc", "services"),
        ("Bank feeder branch", (bank_feeder_x, row_y, 2.7),
         (bus_x, row_y, 2.7), 0.55, "oxide", "services"),
    ])
for x, y in collector_positions:
    members.extend([
        ("Collector terminal branch", (x, y, 3.1), (x + 65, y, 3.1),
         0.45, "zinc", "services"),
        ("Collector terminal riser", (x + 65, y, 3.1), (x + 65, y + 73, 3.1),
         0.45, "zinc", "services"),
        ("Collector feeder", (x + 65, y + 73, 3.1), (bus_x, y + 73, 3.1),
         0.50, "oxide", "services"),
    ])

buildings = (
    ("Operations and essential loads", service_y[0], 80, 45, 23, "green"),
    ("Digital engineering laboratory", service_y[0] + 78, 75, 40, 21, "enamel"),
    ("Conversion and switchgear", service_y[1], 78, 42, 24, "enamel"),
    ("HTS and vacuum plant", service_y[2], 72, 40, 24, "green"),
    ("Materials research", service_y[3], 76, 44, 27, "oxide"),
)
for name, y, width, depth, height, accent in buildings:
    boxes.extend([
        (name + " | Pad", (plant_x, y, 0.5), (width + 10, depth + 10, 1),
         "cast", "services", 0.3, 0),
        (name + " | Cladding", (plant_x, y, (height + 1) / 2),
         (width, depth, height - 1), accent, "services", 0.33, 0),
        (name + " | Standing seam roof", (plant_x, y, height + 0.3),
         (width + 2.4, depth + 2.4, 0.6), "zinc", "services", 0.16, 0),
        (name + " | Clerestory", (plant_x, y - depth / 2 - 0.05, height * 0.72),
         (width - 10, 0.25, 3.1), "glass", "services", 0.07, 0),
    ])
    for step in range(1, 12):
        x = plant_x + (step / 12 - 0.5) * width
        boxes.append(("Folded roof seam", (x, y, height + 0.70),
                      (0.16, depth + 1.9, 0.19), "stainless", "services", 0, 0))
    for step in range(1, 12):
        offset = (step / 12 - 0.5) * depth
        boxes.append(("Vertical facade seam", (plant_x + width / 2, y + offset,
                      height / 2), (0.25, 0.18, height - 1.8), "zinc",
                      "services", 0, 0))
    plaques.append((name.upper(), (plant_x, y - depth / 2 - 7, 0.17), 3.5, "line"))

for column in range(8):
    for row in range(3):
        x = plant_x - 30 + column * 8
        y = service_y[0] - 10 + row * 9
        boxes.extend([
            ("Rooftop solar rack", (x, y, 24.35), (7.0, 7.3, 1.6),
             "zinc", "services", 0.06, 0),
            ("Rooftop photovoltaic module", (x, y, 25.20), (6.6, 6.9, 0.22),
             "glass", "services", 0.05, 0),
        ])
for i in range(12):
    x = plant_x + (i % 4 - 1.5) * 17
    y = service_y[1] + 68 + (i // 4 - 1) * 17
    boxes.extend([
        ("Duration reserve enclosure", (x, y, 7.0), (12, 13, 14),
         "green", "services", 0.25, 0),
        ("Reserve enclosure lid", (x, y, 14.2), (12.3, 13.3, 0.45),
         "zinc", "services", 0.11, 0),
    ])
for offset in (-24, 0, 24):
    x, y = plant_x + offset, service_y[2] + 46
    cylinders.extend([
        ("Thermal store | cylindrical vessel", (x, y, 15), 8, 30,
         "aluminum", "services"),
        ("Thermal store | flange", (x, y, 30.3), 8.2, 0.56,
         "zinc", "services"),
    ])
    members.append(("Thermal return", (x, y, 2.5), (x, y - 30, 2.5),
                    0.42, "oxide", "services"))

wx, wy = west + 40, north - 40
members.extend([
    ("Weather observation mast", (wx, wy, 0), (wx, wy, 75),
     1.1, "zinc", "services"),
    ("Weather mast instrument boom", (wx - 5, wy, 75), (wx + 5, wy, 75),
     0.24, "aluminum", "services"),
])
for side in (-1, 1):
    members.append(("Weather mast brace", (wx + 16 * side, wy + 13 * side, 0),
                    (wx, wy, 62), 0.16, "stainless", "services"))

for name, start, end, radius, mat, group in members:
    a, b = Vector(start), Vector(end)
    axis = b - a
    if axis.length < 0.001:
        continue
    cylinders.append((name, tuple((a + b) / 2), radius, axis.length, mat, group,
                      axis.to_track_quat("Z", "Y")))

cube_faces = ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
              (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))
cube_corners = ((-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
                (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1))
mesh_cache = {}
for name, location, dimensions, mat, group, bevel, rotation in boxes:
    key = ("box", dimensions, mat)
    mesh = mesh_cache.get(key)
    if mesh is None:
        points = [tuple(sign * size / 2 for sign, size in zip(corner, dimensions))
                  for corner in cube_corners]
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(points, [], cube_faces)
        mesh.materials.append(materials[mat])
        mesh_cache[key] = mesh
    obj = bpy.data.objects.new(name, mesh)
    collections[group].objects.link(obj)
    obj.location = location
    obj.rotation_euler.z = rotation
    if bevel:
        modifier = obj.modifiers.new("Soft manufactured edges", "BEVEL")
        modifier.width = bevel
        modifier.segments = 2
        normals = obj.modifiers.new("Weighted face normals", "WEIGHTED_NORMAL")
        normals.keep_sharp = True

for name, location, radius, height, mat, group, *orientation in cylinders:
    sides = 96 if radius >= 25 else 32 if radius >= 2 else 12
    key = ("cylinder", sides, mat)
    mesh = mesh_cache.get(key)
    if mesh is None:
        points = [(math.cos(math.tau * i / sides), math.sin(math.tau * i / sides), z)
                  for z in (-0.5, 0.5) for i in range(sides)]
        faces = [(i, (i + 1) % sides, (i + 1) % sides + sides, i + sides)
                 for i in range(sides)]
        faces += [tuple(reversed(range(sides))), tuple(range(sides, 2 * sides))]
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(points, [], faces)
        mesh.materials.append(materials[mat])
        for polygon in mesh.polygons[:sides]:
            polygon.use_smooth = True
        mesh_cache[key] = mesh
    obj = bpy.data.objects.new(name, mesh)
    collections[group].objects.link(obj)
    obj.location = location
    obj.scale = (radius, radius, height)
    if orientation:
        obj.rotation_mode = "QUATERNION"
        obj.rotation_quaternion = orientation[0]

for name, location, inner, outer, height, mat, group, start, span in rings:
    full = math.isclose(span, math.tau)
    count = max(48, round(128 * span / math.tau))
    size = count if full else count + 1
    key = ("ring", mat, inner, outer, height, start, span)
    mesh = mesh_cache.get(key)
    if mesh is None:
        points = []
        for i in range(size):
            angle = start + span * i / count
            c, s = math.cos(angle), math.sin(angle)
            points.extend((r * c, r * s, z * height)
                          for r, z in ((inner, -0.5), (outer, -0.5),
                                       (outer, 0.5), (inner, 0.5)))
        faces = []
        for i in range(count):
            a, b = 4 * i, 4 * ((i + 1) % size)
            faces.extend([(a + 1, b + 1, b + 2, a + 2),
                          (a, a + 3, b + 3, b),
                          (a, b, b + 1, a + 1),
                          (a + 3, a + 2, b + 2, b + 3)])
        if not full:
            end = 4 * count
            faces += [(0, 1, 2, 3), (end + 3, end + 2, end + 1, end)]
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(points, [], faces)
        mesh.materials.append(materials[mat])
        for polygon in mesh.polygons:
            polygon.use_smooth = polygon.index < 4 * count and polygon.index % 4 < 2
        mesh_cache[key] = mesh
    obj = bpy.data.objects.new(name, mesh)
    collections[group].objects.link(obj)
    obj.location = location
    if height > 0.57:
        bevel = obj.modifiers.new("Machined edge radii", "BEVEL")
        bevel.width = min(height / 5, 0.16)
        bevel.segments = 2
        normals = obj.modifiers.new("Weighted ring normals", "WEIGHTED_NORMAL")
        normals.keep_sharp = True

shell_objects = {}
for name, location, points, faces, mat, group, bevel, thickness, angle in solid_meshes:
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    mesh.update()
    mesh.materials.append(materials[mat])
    obj = bpy.data.objects.new(name, mesh)
    collections[group].objects.link(obj)
    obj.location = location
    obj.rotation_euler.z = angle
    if thickness:
        modifier = obj.modifiers.new("Blade sheet thickness", "SOLIDIFY")
        modifier.thickness = thickness
        for polygon in mesh.polygons:
            polygon.use_smooth = True
    if bevel:
        modifier = obj.modifiers.new("Cast arris", "BEVEL")
        modifier.width = bevel
        modifier.segments = 2
        normals = obj.modifiers.new("Weighted formwork normals", "WEIGHTED_NORMAL")
        normals.keep_sharp = True
    if group == "shell":
        shell_objects[name] = obj
        obj["role"] = "courtyard_monolith"
        obj["opening_count"] = 3

for prototype, positions, prefix, title, role, count in (
    ("bank", bank_positions, "B", "Flywheel bank", "flywheel_bank", rims_per_bank),
    ("collector", collector_positions, "C", "Storm collector", "storm_collector", 1),
):
    for index, (x, y) in enumerate(positions, 1):
        instance = bpy.data.objects.new(f"{prefix}{index:02d} | {title}", None)
        instance.instance_type = "COLLECTION"
        instance.instance_collection = collections[prototype]
        instance.location = (x, y, 0)
        instance["role"] = role
        instance["units_per_instance"] = count
        if prototype == "bank":
            instance["bank_index"] = index
        collections["plants"].objects.link(instance)

for name, centers, width in portal_specs:
    wall = shell_objects[name]
    for x in centers:
        for dx in (-0.4 * width, 0, 0.4 * width):
            for z in (portal_sill + 10, portal_sill + portal_height / 2, portal_top - 10):
                hit, *_ = wall.ray_cast((x + dx, -60, z), (0, 1, 0), distance=120)
                if hit:
                    raise RuntimeError(f"Blocked portal in {name}")
        hit, *_ = wall.ray_cast((x, -60, portal_sill / 2), (0, 1, 0), distance=120)
        if not hit:
            raise RuntimeError(f"Missing solid sill in {name}")

roots = [
    Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts",
    Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
    / "Microsoft/Windows/Fonts",
    Path.home() / "Library/Fonts",
    Path("/Library/Fonts"),
    Path.home() / ".local/share/fonts",
    Path("/usr/local/share/fonts"),
    Path("/usr/share/fonts"),
]
plex_files = []
for root in roots:
    if not root.is_dir():
        continue
    for path in root.rglob("*"):
        stem = "".join(char for char in path.stem.lower() if char.isalnum())
        if (stem.startswith("ibmplexsans") and path.suffix.lower() in {".ttf", ".otf"}
                and not any(word in stem for word in ("condensed", "italic", "hebrew",
                                                       "arabic", "thai", "jp", "kr"))):
            plex_files.append((stem, path))
plex_regular = sorted(path for stem, path in plex_files if "regular" in stem)
plex_neutral = sorted(path for stem, path in plex_files if stem == "ibmplexsans")
plex_variable = sorted(path for stem, path in plex_files if "wght" in stem)
plex_bold = sorted(path for stem, path in plex_files if "bold" in stem
                   and "extra" not in stem and "semi" not in stem)
font = font_bold = None
if FONT_PATH:
    font_file = Path(bpy.path.abspath(FONT_PATH)).expanduser()
    if not font_file.is_file():
        raise FileNotFoundError(f"Font file unavailable: {font_file}")
else:
    font_file = next(iter(plex_regular or plex_neutral or plex_variable), None)
if font_file:
    font = bpy.data.fonts.load(str(font_file), check_existing=True)
    font.pack()
    font_bold = font
    if plex_bold and not FONT_PATH:
        font_bold = bpy.data.fonts.load(str(plex_bold[0]), check_existing=True)
        font_bold.pack()
else:
    print("IBM Plex Sans is unavailable. Set FONT_PATH to its TTF or OTF file.")

for name, location, size, mat in plaques:
    text = bpy.data.curves.new(name, "FONT")
    text.body, text.size = name, size
    text.align_x = "CENTER"
    text.space_character = 1.06
    if font_bold:
        text.font = font_bold
    text.materials.append(materials[mat])
    plaque = bpy.data.objects.new(name, text)
    plaque.location = location
    collections["labels"].objects.link(plaque)

scene.render.engine = "CYCLES"
scene.render.resolution_x, scene.render.resolution_y = RESOLUTION
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.film_transparent = False
scene.unit_settings.system = "METRIC"
scene.cycles.samples = SAMPLES
scene.cycles.max_bounces = 8
scene.cycles.glossy_bounces = 4
scene.cycles.use_adaptive_sampling = False
try:
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.use_denoising = True
except (AttributeError, ValueError, TypeError, RuntimeError):
    scene.cycles.use_denoising = False
scene.view_settings.view_transform = "AgX"
scene.view_settings.exposure = -0.1

camera_data = bpy.data.cameras.new("Survey camera | 58 mm")
camera_data.lens = 58
camera_data.clip_start = 0.5
camera_data.clip_end = 20000
camera = bpy.data.objects.new(camera_data.name, camera_data)
collections["stage"].objects.link(camera)
scene.camera = camera
focus = Vector((cx, cy, 50))
direction = Vector((0.86, -1.35, 2.60)).normalized()
rotation = (-direction).to_track_quat("-Z", "Y")
camera.rotation_euler = rotation.to_euler()
right = rotation @ Vector((1, 0, 0))
up = rotation @ Vector((0, 1, 0))
frame = camera_data.view_frame(scene=scene)
tan_x = max(point.x / -point.z for point in frame)
tan_y = max(point.y / -point.z for point in frame)
bounds = (Vector((x, y, z)) - focus
          for x in (site_west, site_east)
          for y in (site_south, site_north)
          for z in (-34, 210))
distance = max((
    corner.dot(direction) + max(abs(corner.dot(right)) / (0.93 * tan_x),
                                abs(corner.dot(up)) / (0.70 * tan_y))
    for corner in bounds
))
camera.location = focus + direction * distance - up * (distance * tan_y * 0.18)

skyline_data = bpy.data.cameras.new("Skyline | Campus overview")
skyline_data.lens = 24.5
skyline_data.clip_start = 1.0
skyline_data.clip_end = 110000
skyline = bpy.data.objects.new(skyline_data.name, skyline_data)
collections["stage"].objects.link(skyline)
skyline.location = (cx + 1890, cy - 2170, 1030)
across = Vector((cx - skyline.location.x, cy - skyline.location.y, 0)).normalized()
across.z = -math.tan(math.radians(16.7))
skyline.rotation_euler = across.to_track_quat("-Z", "Y").to_euler()
scene.camera = skyline

detail_data = bpy.data.cameras.new("Detail | East flywheel bank and collector")
detail_data.lens = 53
detail_data.clip_end = 6500
detail = bpy.data.objects.new(detail_data.name, detail_data)
collections["stage"].objects.link(detail)
detail.location = (645, -300, 180)
detail_target = Vector((410, 54, 1))
detail.rotation_euler = (detail_target - detail.location).to_track_quat(
    "-Z", "Y"
).to_euler()

render_backend = "CPU"
scene.cycles.device = "CPU"
addon = bpy.context.preferences.addons.get("cycles")
if RENDER_DEVICE == "AUTO" and addon:
    preferences = addon.preferences
    for backend in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            preferences.compute_device_type = backend
            preferences.refresh_devices()
        except (AttributeError, RuntimeError, TypeError, ValueError):
            continue
        devices = [device for device in preferences.devices if device.type == backend]
        if not devices:
            continue
        for device in preferences.devices:
            device.use = device.id == devices[0].id
        scene.cycles.device = "GPU"
        render_backend = f"{backend} | {devices[0].name}"
        break

if bpy.context.screen:
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.clip_end = 20000
            space.region_3d.view_perspective = "CAMERA"
            space.shading.color_type = "MATERIAL"

steel_mass = rotor_count * rotor_mass_kg
reference_speed = radius_m * math.tau * 340 / 60
screen_pa = 500e6
screen_speed = math.sqrt(screen_pa / steel_density)
screen_rpm = 60 * screen_speed / (math.tau * radius_m)
gross_energy_gwh = steel_mass * screen_pa / (2 * steel_density * 3.6e12)
usable_mechanical_gwh = gross_energy_gwh * (1 - 0.5**2)
delivered_gwh = usable_mechanical_gwh * 0.90
wind_count = len(collector_positions) * turbine_count
wind_cap = wind_count * 0.5
storage_cap = rotor_count * 5.0
collector_area = collector_height * (2 * collector_radius)
input_mwh = usable_mechanical_gwh * 1000 / 0.90
service_energy_gwh = 20 * 6 * 70 / 1000
gross_pocket = pocket_width * pocket_depth * pocket_drop
excavation_pocket = pocket_width * pocket_depth * (pocket_drop + 1.5)
wind_scenarios = {}
for speed in (8, 12, 16, 20, 24, 25, 100):
    envelope_mw = (0.5 * 1.225 * (len(collector_positions) * collector_area)
                   * speed**3 * 0.30 * 0.90 / 1e6)
    wind_scenarios[str(speed)] = min(envelope_mw, wind_cap) if 3 <= speed < 25 else 0.0

monolith_volume = 0
for wall in shell_objects.values():
    mesh = wall.data
    mesh.calc_loop_triangles()
    signed_volume = 0
    for triangle in mesh.loop_triangles:
        a, b, c = (mesh.vertices[i].co for i in triangle.vertices)
        signed_volume += a.dot(b.cross(c)) / 6
    monolith_volume += abs(signed_volume)

metrics = {
    "concept_author": "Onri Jay Benally",
    "campus_name": CAMPUS,
    "blender_runtime": bpy.app.version_string,
    "source_document": "Mega Architecture for Extreme Weather Energy Harvesting",
    "notebook_reference": NOTEBOOK_REFERENCE,
    "scene_objects": len(scene.objects),
    "prototype_objects": len(collections["bank"].objects)
    + len(collections["collector"].objects),
    "instance_count": len(collections["plants"].objects),
    "font": font.name if font else "Blender default",
    "analytic_screen": {
        "bank_count": len(bank_positions), "rotors_per_bank": rims_per_bank,
        "total_rotor_count": rotor_count,
        "total_rotor_mass_tonnes": steel_mass / 1000,
        "rim_section_area_m2": rim_area, "rim_square_section_side_m": rim_side,
        "inherited_rim_speed_m_per_s": reference_speed,
        "inherited_hoop_stress_gpa": steel_density * reference_speed**2 / 1e9,
        "inherited_gross_energy_gwh": steel_mass * reference_speed**2 / 7.2e12,
        "screened_rpm": screen_rpm, "minimum_rpm": screen_rpm * 0.5,
        "screened_gross_energy_gwh": gross_energy_gwh,
        "screened_delivered_energy_gwh": delivered_gwh,
        "usable_mechanical_energy_gwh": usable_mechanical_gwh,
        "delivered_energy_per_bank_mwh": delivered_gwh * 1000 / len(bank_positions),
        "delivered_energy_per_rotor_mwh": delivered_gwh * 1000 / rotor_count,
        "service_continuous_hours": delivered_gwh * 1000 / 20,
        "service_scheduled_days": delivered_gwh * 1000 / (20 * 6),
        "service_energy_gwh": service_energy_gwh,
    },
    "energy_scenario": {
        "wind_generator_count": wind_count, "wind_nameplate_mw": wind_cap,
        "storage_motor_generator_count": rotor_count,
        "storage_ac_power_mw": storage_cap,
        "storage_full_power_hours": delivered_gwh * 1000 / storage_cap,
        "recharge_window_ac_input_mwh": input_mwh,
        "minimum_constant_nameplate_recharge_hours": input_mwh
        / min(wind_cap, storage_cap),
        "target_recharge_ac_power_mw": input_mwh / 24,
        "wind_generators_for_target_recharge": math.ceil(input_mwh / (24 * 0.5)),
        "storage_power_supports_recharge_target": storage_cap >= input_mwh / 24,
        "round_trip_window_efficiency": 0.90**2,
        "collector_frontal_envelope_area_each_m2": collector_area,
        "collector_frontal_envelope_area_total_m2": collector_area
        * len(collector_positions),
        "wind_speed_scenarios_mw": wind_scenarios,
        "annual_generation_sensitivity_gwh": {
            str(cf): wind_cap * 8760 * cf / 1000 for cf in (0.15, 0.30, 0.45)
        },
        "annual_generation_at_input_capacity_factor_gwh": (
            wind_cap * 8760 * 0.30 / 1000
        ),
        "service_energy_shortfall_gwh": max(0.0, service_energy_gwh - delivered_gwh),
        "basis": "Illustrative thin-ring and equipment nameplate scenarios.",
    },
    "courtyard": {
        "clear_width_m": courtyard_width, "clear_depth_m": courtyard_depth,
        "site_width_m": site_width, "site_depth_m": site_depth,
        "outer_width_m": courtyard_width + 2 * shell_base,
        "outer_depth_m": courtyard_depth + 2 * shell_base,
        "bank_positions_m": bank_positions, "collector_positions_m": collector_positions,
        "spanning_roof": False, "monolith_count": len(shell_objects),
        "through_portal_count": sum(len(centers) for _, centers, _ in portal_specs),
        "solid_monolith_geometric_volume_m3": monolith_volume,
        "hazard_status": "EF5 resilience is an engineering study target.",
    },
    "pockets": {
        "count": len(bank_positions), "rotors_each": rims_per_bank,
        "excavation_plan_width_m": pocket_width,
        "excavation_plan_depth_m": pocket_depth,
        "clear_width_m": pocket_width - 4, "clear_depth_m": pocket_depth - 4,
        "floor_depth_below_grade_m": pocket_drop, "rotor_center_elevation_m": rotor_z,
        "void_prism_to_floor_each_m3": gross_pocket,
        "void_prism_to_floor_total_m3": gross_pocket * len(bank_positions),
        "excavation_including_floor_slab_total_m3": excavation_pocket
        * len(bank_positions),
    },
}

features = (
    ("Wind capture", (
        f"{len(collector_positions)} collectors / {wind_count} turbines",
        f"{wind_cap:.0f} MW modeled nameplate",
        "Bypass and module isolation",
    )),
    ("Kinetic storage", (
        f"{rotor_count} flywheels / {len(bank_positions)} subgrade banks",
        f"{delivered_gwh:.2f} GWh delivered at {screen_pa / 1e6:.0f} MPa",
        f"{storage_cap:.0f} MW modeled discharge",
    )),
    ("Essential service", (
        "20 MW for 6 h/day over 70 days",
        f"{service_energy_gwh:.2f} GWh service target",
        "Separate reserve for longer duty",
    )),
    ("Civil and protection", (
        f"{len(shell_objects)} tapered walls / "
        f"{metrics['courtyard']['through_portal_count']} portals",
        "Debris screens and independent trips",
        "EF5 resilience design target",
    )),
)
metrics["render_features"] = dict(features)
metrics["environment_image"] = hdri_file.name if hdri_file else None

legend = [
    ("Title", "Courtyard Megastructure", 0.047, 0.921, 0.065, 0.65, font_bold,
     "Charcoal"),
    ("Subtitle", "Extreme weather energy harvesting campus", 0.048, 0.874,
     0.030, 0.62, font, "Charcoal"),
    ("Basis", "Illustrative capacities / Storage excludes standby and auxiliaries",
     0.048, 0.019, 0.017, 0.62, font, "Slate"),
    ("Credit", "ONRI JAY BENALLY   /   ARCHITECTURAL STUDY", 0.721, 0.019,
     0.017, 0.23, font, "Slate"),
]
for column, (heading, entries) in enumerate(features):
    x = 0.048 + 0.233 * column
    legend.append((heading, heading.upper(), x, 0.171, 0.023, 0.21, font_bold,
                   "Slate"))
    for row, value in enumerate(entries):
        legend.append((f"{heading} {row + 1}", value, x, 0.128 - 0.032 * row,
                       0.025 if row == 0 else 0.022, 0.214,
                       font_bold if row == 0 else font, "Charcoal"))

camera_only, text_fit = [], []
for view, prefix in ((skyline, "Skyline"), (camera, "Survey")):
    frame = view.data.view_frame(scene=scene)
    tan_x = max(point.x / -point.z for point in frame)
    tan_y = max(point.y / -point.z for point in frame)
    panel_z = 11
    mesh = bpy.data.meshes.new(prefix + " | Feature strip")
    corners = [((2 * x - 1) * panel_z * tan_x, (2 * y - 1) * panel_z * tan_y,
                -panel_z) for x, y in ((-0.01, -0.01), (1.01, -0.01),
                                      (1.01, 0.209), (-0.01, 0.209))]
    mesh.from_pydata(corners, [], [(0, 1, 2, 3)])
    mesh.materials.append(lettering["Linen"])
    panel = bpy.data.objects.new(mesh.name, mesh)
    panel.parent = view
    collections["labels"].objects.link(panel)
    camera_only.append(panel)

    for name, content, x, y, scale, width, face, tone in legend:
        depth = 10
        text = bpy.data.curves.new(f"{prefix} | {name}", "FONT")
        text.body = content
        text.size = scale * 2 * depth * tan_y
        if face:
            text.font = face
        text.materials.append(lettering[tone])
        obj = bpy.data.objects.new(text.name, text)
        obj.parent = view
        obj.location = ((2 * x - 1) * depth * tan_x,
                        (2 * y - 1) * depth * tan_y, -depth)
        collections["labels"].objects.link(obj)
        camera_only.append(obj)
        text_fit.append((obj, width * 2 * depth * tan_x))

if bpy.context.window:
    bpy.context.view_layer.update()
for obj, limit in text_fit:
    width = max(v[0] for v in obj.bound_box) - min(v[0] for v in obj.bound_box)
    if width > limit:
        obj.data.size *= limit / width
for obj in camera_only:
    for prop in ("visible_shadow", "visible_diffuse", "visible_glossy",
                 "visible_transmission", "visible_volume_scatter"):
        if hasattr(obj, prop):
            setattr(obj, prop, False)

scene["campus_name"] = CAMPUS
scene["collector_count"] = len(collector_positions)
scene["flywheel_bank_count"] = len(bank_positions)
scene["total_flywheels"] = rotor_count
scene["monolith_count"] = len(shell_objects)
scene["portal_count"] = metrics["courtyard"]["through_portal_count"]
scene["pocket_count"] = len(bank_positions)
scene["pocket_depth_m"] = pocket_drop
scene["spanning_roof"] = False

stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
folder = Path(OUTPUT_ROOT).expanduser().resolve() / f"{STEM}_{stamp}"
folder.mkdir(parents=True, exist_ok=False)
scene.render.filepath = str(folder / (STEM + ".png"))
text = bpy.data.texts.new("CAMPUS_METRICS.json")
scene["metadata_document"] = text
scene["metadata_text"] = text.name
render_status = "SCENE_READY"
try:
    if RENDER_NOW:
        try:
            outcome = bpy.ops.render.render(write_still=True, scene=scene.name)
        except RuntimeError as error:
            if scene.cycles.device == "CPU" or "cancel" in str(error).lower():
                raise
            scene.cycles.device = "CPU"
            render_backend = "CPU | GPU fallback"
            outcome = bpy.ops.render.render(write_still=True, scene=scene.name)
        render_status = "RENDERED" if "FINISHED" in outcome else "CANCELLED"
except RuntimeError:
    render_status = "FAILED"
    raise
finally:
    metrics["selected_device"] = render_backend
    metrics["render_status"] = render_status
    metrics["output_directory"] = str(folder)
    payload = json.dumps(metrics, indent=2, allow_nan=False)
    text.write(payload)
    (folder / (STEM + "_metrics.json")).write_text(payload, encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / (STEM + ".blend")),
                               check_existing=False, compress=True, copy=True)
print(f"{render_status} | {render_backend} | {folder}")
