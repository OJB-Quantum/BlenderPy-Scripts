"""This script draws 30 real hydrogen orbitals in Blender 5.3.0."""

from math import comb, factorial
import os
from pathlib import Path
import re

import bpy
import numpy as np


# Control Knobs

POINTS = 18_000
COMPARE_SHAPES = True
RANDOM_SEED = 7
PROJECT_FILENAME = "Hydrogen_Orbitals_30.blend"

# Strictly accepted IBM Plex Sans datablock names and font filenames.
FONT_FAMILY_NAMES = (
    "IBM Plex Sans Regular",
    "IBM Plex Sans",
)
EXCLUDED_FONT_TOKENS = (
    "condensed",
    "mono",
    "serif",
    "arabic",
    "devanagari",
    "hebrew",
    "jp",
    "kr",
    "thai",
)
FONT_FILENAMES = (
    "ibmplexsans-regular.ttf",
    "ibmplexsans-regular.otf",
    "ibm plex sans regular.ttf",
    "ibm plex sans regular.otf",
    "ibmplexsans_regular.ttf",
    "ibmplexsans_regular.otf",
    "ibm_plex_sans_regular.ttf",
    "ibm_plex_sans_regular.otf",
    "ibmplexsans-variablefont_wdth,wght.ttf",
    "ibmplexsans[wdth,wght].ttf",
    "ibmplexsans.ttf",
    "ibmplexsans.otf",
    "ibm plex sans.ttf",
    "ibm plex sans.otf",
)

RENDER_SAMPLES = 12
RENDER_MAX_BOUNCES = 1
RENDER_RESOLUTION_X = 6000
RENDER_RESOLUTION_Y = 2000


# Font Loading

font = None
suffix_pattern = re.compile(r"\.\d{3}$")

script_file = globals().get("__file__")
if script_file:
    folder = Path(script_file).resolve().parent
elif bpy.data.filepath:
    folder = Path(bpy.data.filepath).resolve().parent
else:
    folder = Path.cwd()

project = folder / PROJECT_FILENAME

for candidate in bpy.data.fonts:
    if candidate.filepath == "<builtin>":
        continue
    base_name = suffix_pattern.sub("", candidate.name)
    if base_name in FONT_FAMILY_NAMES:
        font = candidate
        break

if not font and project.is_file():
    with bpy.data.libraries.load(str(project)) as (source, target):
        target.fonts = [
            name
            for name in source.fonts
            if suffix_pattern.sub("", name) in FONT_FAMILY_NAMES
        ]
    for candidate in bpy.data.fonts:
        if candidate.filepath == "<builtin>":
            continue
        base_name = suffix_pattern.sub("", candidate.name)
        if base_name in FONT_FAMILY_NAMES:
            font = candidate
            break

if not font:
    search_roots = [folder]
    if bpy.data.filepath:
        blend_dir = Path(bpy.data.filepath).resolve().parent
        if blend_dir not in search_roots:
            search_roots.append(blend_dir)
    search_roots.extend([
        Path("C:/Windows/Fonts"),
        Path.home() / "AppData/Local/Microsoft/Windows/Fonts",
        Path("/usr/share/fonts"),
        Path("/usr/local/share/fonts"),
        Path.home() / ".local/share/fonts",
        Path.home() / ".fonts",
        Path("/System/Library/Fonts"),
        Path("/Library/Fonts"),
        Path.home() / "Library/Fonts",
    ])
    filename_rank = {name: idx for idx, name in enumerate(FONT_FILENAMES)}
    best_match = None
    best_rank = len(FONT_FILENAMES)

    for root in search_roots:
        if not root.is_dir():
            continue
        for dirpath, _, filenames in os.walk(root):
            for filename in filenames:
                rank = filename_rank.get(filename.lower())
                if rank is not None and rank < best_rank:
                    best_match = Path(dirpath) / filename
                    best_rank = rank
            if best_rank == 0:
                break
        if best_rank == 0:
            break

    if best_match is not None:
        loaded_font = bpy.data.fonts.load(str(best_match), check_existing=True)
        base_name = suffix_pattern.sub("", loaded_font.name)
        lower_name = base_name.lower()
        is_valid_plex = (
            loaded_font.filepath != "<builtin>"
            and lower_name.startswith("ibm plex sans")
            and not any(token in lower_name for token in EXCLUDED_FONT_TOKENS)
        )
        if is_valid_plex:
            font = loaded_font
        elif loaded_font.users == 0:
            bpy.data.fonts.remove(loaded_font)

if not font:
    raise FileNotFoundError(
        "Install IBM Plex Sans Regular or open the supplied blend file."
    )
if not font.packed_file:
    font.pack()


# Scene and Materials

rng = np.random.default_rng(RANDOM_SEED)
scene = bpy.data.scenes.new("Hydrogen n = 1 to 4")
bpy.context.window.scene = scene
objects = scene.collection.objects
materials = {}
groups = {}

for key, color in [
    ("+", (0.03, 0.48, 1, 1)),
    ("-", (1, 0.245, 0.03, 1)),
    ("White", (0.88, 0.93, 1, 1)),
    ("Gray", (0.42, 0.56, 0.72, 1)),
]:
    mat = bpy.data.materials.new(key)
    materials[key] = mat
    mat.diffuse_color = color
    shader = mat.node_tree.nodes["Principled BSDF"].inputs
    shader["Base Color"].default_value = color
    shader["Emission Color"].default_value = color
    shader["Emission Strength"].default_value = 0.42


# Instancing Geometry Nodes

for sign in ("+", "-"):
    bpy.ops.mesh.primitive_quad_sphere_add(segments=2, radius=0.0067)
    bpy.ops.object.shade_smooth()
    sphere = bpy.context.object
    sphere.name = "Quad sphere " + sign
    sphere.hide_set(True)
    sphere.hide_render = True
    sphere.data.materials.append(materials[sign])

    group = bpy.data.node_groups.new(sphere.name, "GeometryNodeTree")
    groups[sign] = group
    for side in ("INPUT", "OUTPUT"):
        group.interface.new_socket(
            name="Geometry", in_out=side, socket_type="NodeSocketGeometry"
        )

    source = group.nodes.new("NodeGroupInput")
    info = group.nodes.new("GeometryNodeObjectInfo")
    inst = group.nodes.new("GeometryNodeInstanceOnPoints")
    out = group.nodes.new("NodeGroupOutput")
    source.location = (-440, 180)
    info.location = (-440, 40)
    out.location = (240, 0)
    info.inputs["Object"].default_value = sphere
    group.links.new(source.outputs[0], inst.inputs["Points"])
    group.links.new(info.outputs["Geometry"], inst.inputs["Instance"])
    group.links.new(inst.outputs[0], out.inputs[0])


# Orbital Sampling and Point Clouds

basis = [
    ("s", 0),
    ("p_x", 1),
    ("p_y", -1),
    ("p_z", 0),
    ("d_xy", -2),
    ("d_xz", 1),
    ("d_yz", -1),
    ("d_x2-y2", 2),
    ("d_z2", 0),
    ("f_xyz", -2),
    ("f_z(x2-y2)", 2),
    ("f_xz2", 1),
    ("f_yz2", -1),
    ("f_z3", 0),
    ("f_x(x2-3y2)", 3),
    ("f_y(3x2-y2)", -3),
]

# Dimensionless radial coordinate rho, polar cosine u, and azimuth phi.
rho = np.linspace(0, 64, 32769)
u = np.linspace(-1, 1, 8193)
phi = np.linspace(0, 2 * np.pi, 8193)
labels = [
    ("Hydrogen orbitals", -19, 7.5, 1.45, "White"),
    ("Wavefunction sign", 15.6, 7.5, 0.78, "White"),
    ("Positive", 20.2, 7.5, 0.74, "+"),
    ("Negative", 24.0, 7.5, 0.74, "-"),
]

for n in range(1, 5):
    energy = f"{-13.6 / n**2:.2f} eV"
    level = bpy.data.collections.new(f"n = {n}   {energy}")
    scene.collection.children.link(level)
    row = 7.5 - 4.8 * (n - 1)
    spacing = 3.3 + 0.65 * (4 - n)
    edge = spacing * (n**2 - 1) / 2 + 3.35
    scale = (3, 8, 15, 27)[n - 1] if COMPARE_SHAPES else 27
    labels.append((f"n = {n}", -edge, row, 0.76, "White"))
    labels.append((energy, edge, row, 0.68, "Gray"))

    for j, (suffix, m) in enumerate(basis[: n**2]):
        name = f"{n}{suffix}"
        ell = "spdf".index(suffix[0])
        col = spacing * (j - (n**2 - 1) / 2)
        labels.append((name, col, row - 2.02, 0.54, "White"))
        orbital = bpy.data.collections.new(name)
        level.children.link(orbital)

        coeff = [
            (-1) ** k * comb(n + ell, n - ell - 1 - k) / factorial(k)
            for k in range(n - ell)
        ]
        laguerre = np.polynomial.polynomial.polyval(rho, coeff)
        radial = rho ** (ell + 1) * np.exp(-rho / 2) * laguerre
        polar = np.polynomial.Legendre.basis(ell).deriv(abs(m))(u)
        polar *= (1 - u**2) ** (abs(m) / 2)
        azimuth = np.cos(m * phi) if m >= 0 else np.sin(-m * phi)

        samples = []
        phase = np.ones(POINTS)
        for grid, wave in [(rho, radial), (u, polar), (phi, azimuth)]:
            density = wave**2
            cdf = np.cumsum(density) - density / 2
            draw = rng.uniform(cdf[0], cdf[-1], POINTS)
            value = np.interp(draw, cdf, grid)
            samples.append(value)
            phase *= np.interp(value, grid, wave)

        sampled_rho, z, angle = samples
        radius_bohr = sampled_rho * n / 2
        s = np.sqrt(1 - z**2)
        xyz = np.column_stack((s * np.cos(angle), s * np.sin(angle), z))
        xyz *= (radius_bohr / scale)[:, None]

        for sign, mask in [("+", phase >= 0), ("-", phase < 0)]:
            if not mask.any():
                continue
            cloud = bpy.data.pointclouds.new(name + " " + sign)
            cloud.resize(int(mask.sum()))
            cloud.points.foreach_set("co", xyz[mask].astype("f").ravel())
            obj = bpy.data.objects.new(cloud.name, cloud)
            orbital.objects.link(obj)
            obj.location = (col, row, 0)
            obj.rotation_mode = "ZYX"
            obj.rotation_euler = (-0.95, 0, -0.67)
            if ell >= 2 and abs(m) == ell:
                obj.rotation_euler = (0, 0, 0)
            elif ell >= 2 and m == 0:
                obj.rotation_euler = (-1.42, 0, 0)
            obj.modifiers.new("Quad spheres", "NODES").node_group = groups[sign]


# Labels

captions = bpy.data.collections.new("Labels")
scene.collection.children.link(captions)
for text, x, y, size, key in labels:
    assert text.isascii()
    curve = bpy.data.curves.new(text, "FONT")
    curve.body = text
    curve.size = size
    curve.align_x = curve.align_y = "CENTER"
    curve.font = font
    curve.font_bold = font
    curve.font_italic = font
    curve.font_bold_italic = font
    curve.materials.append(materials[key])
    obj = bpy.data.objects.new(text, curve)
    captions.objects.link(obj)
    obj.location = (x, y, 4)
    obj.visible_shadow = False

for existing_font in list(bpy.data.fonts):
    if existing_font != font and existing_font.users == 0:
        bpy.data.fonts.remove(existing_font)


# Lighting, Camera, and Render Settings

scene.world = bpy.data.worlds.new("Black")
scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
objects.link(sun)
sun.rotation_euler = (0.45, -0.55, 0)
sun.data.energy = 4

camera = bpy.data.objects.new("Top", bpy.data.cameras.new("Top"))
objects.link(camera)
camera.location.z = 18
camera.data.type = "ORTHO"
camera.data.ortho_scale = 60
scene.camera = camera
scene.view_settings.view_transform = "Standard"
scene.render.engine = "CYCLES"
scene.cycles.samples = RENDER_SAMPLES
scene.cycles.max_bounces = RENDER_MAX_BOUNCES
scene.cycles.use_denoising = False
scene.render.resolution_x = RENDER_RESOLUTION_X
scene.render.resolution_y = RENDER_RESOLUTION_Y
