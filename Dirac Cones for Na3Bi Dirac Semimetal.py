"""This script draws six Na3Bi views in Blender 5.3.0.

Cone axes show momentum offsets from the Dirac point in inverse Angstroms.
The slopes come from the measured fit. The cutaway spans +/-0.27 and
the slices span +/-0.20 along both in-plane directions.
Binding energy increases downward from the Fermi level.
The intensity maps model Figs. 2C and 4C using synthetic data.
Liu et al., Science 343, 864-867 (2014), DOI 10.1126/science.1245085.
"""

from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

rings = 66
energy_limit = 0.20

font_name = "IBM Plex Sans Regular"
font = bpy.data.fonts.get(font_name)
folder = Path(globals().get("__file__", "cones.py")).resolve().parent
project = folder / "Na3Bi_Six_Views.blend"
if not font and project.is_file():
    with bpy.data.libraries.load(str(project)) as (src, dst):
        dst.fonts = [font_name] if font_name in src.fonts else []
    font = bpy.data.fonts.get(font_name)

for root in [
    Path("C:/Windows/Fonts"),
    Path.home() / "AppData/Local/Microsoft/Windows/Fonts",
    Path("/usr/share/fonts"),
    Path("/Library/Fonts"),
    Path.home() / "Library/Fonts",
]:
    if font:
        break
    for path in root.rglob("IBM*Regular.*tf"):
        if path.stem in (
            "IBMPlexSans-Regular", "IBMPlexSans_400Regular", "IBM Plex Sans Regular"
        ):
            font = bpy.data.fonts.load(str(path))
            break

if not font:
    raise FileNotFoundError("Install IBM Plex Sans Regular or open the .blend.")
if not font.packed_file:
    font.pack()

scene = bpy.data.scenes.new("Na3Bi Dirac cones")
bpy.context.window.scene = scene
objects = scene.collection.objects

bpy.ops.mesh.primitive_quad_sphere_add(segments=2, radius=0.0095)
bpy.ops.object.shade_smooth()
sphere = bpy.context.object
sphere.name = "Quad sphere"
sphere.hide_set(True)
sphere.hide_render = True

mat = bpy.data.materials.new("Band colors")
tree = mat.node_tree
shader = tree.nodes["Principled BSDF"]
tint = tree.nodes.new("ShaderNodeAttribute")
tint.attribute_type = "INSTANCER"
tint.attribute_name = "tint"
tint.location = (-520, 300)
tree.links.new(tint.outputs["Color"], shader.inputs["Base Color"])
tree.links.new(tint.outputs["Color"], shader.inputs["Emission Color"])
shader.inputs["Emission Strength"].default_value = 0.55
sphere.data.materials.append(mat)

group = bpy.data.node_groups.new("Quad spheres", "GeometryNodeTree")
for side in ("INPUT", "OUTPUT"):
    group.interface.new_socket(
        name="Geometry", in_out=side, socket_type="NodeSocketGeometry"
    )

source = group.nodes.new("NodeGroupInput")
info = group.nodes.new("GeometryNodeObjectInfo")
inst = group.nodes.new("GeometryNodeInstanceOnPoints")
out = group.nodes.new("NodeGroupOutput")
source.location = (-400, 150)
info.location = (-400, 20)
out.location = (230, 0)
info.inputs["Object"].default_value = sphere
group.links.new(source.outputs[0], inst.inputs["Points"])
group.links.new(info.outputs["Geometry"], inst.inputs["Instance"])
group.links.new(inst.outputs[0], out.inputs[0])

sx, sy, sz = 2.75, 2.39, 0.60
levels = np.arange(rings + 1)
ring = np.repeat(levels, np.maximum(1, 6 * levels))
angle = 2 * np.pi * np.arange(len(ring)) / np.maximum(1, 6 * ring)
angle += 2.4 * ring
t = ring / rings
energy = energy_limit * t
kx = energy * np.cos(angle) / sx
k_scale = 1.58 * sx / energy_limit

clouds = []
labels = [
    ("Na3Bi Dirac cones", -3.38, 5.12, 0.43),
    ("Modeled ARPES", 5.7, 5.12, 0.39),
    ("Pristine Na3Bi cutaway", 5.7, 1.01, 0.30),
    ("K-doped energy slices", 5.7, -5.19, 0.30),
    ("Binding energy", 2.83, 3.08, 0.19),
    ("Binding energy", 2.83, -2.10, 0.19),
]

for plane, slope, x, tilt, yaw in [
    ("kx-ky", sy, -6.10, -1.27, 0.81),
    ("kx-kz", sz, -0.65, -1.46, 0.36),
]:
    k = energy * np.sin(angle) / slope
    labels.append((plane + "   Lower branch", x, 1.01, 0.30))
    labels.append((plane + "   Both branches", x, -5.19, 0.30))

    for sign, band, inner, outer in [
        (-1, "Lower", (0.08, 1, 1), (0.01, 0.16, 1)),
        (1, "Upper", (1, 0.87, 0.14), (1, 0.12, 0.015)),
    ]:
        xyz = np.column_stack((kx * k_scale, k * k_scale, sign * 2 * t))
        rgb = (1 - t[:, None]) * inner + t[:, None] * outer
        rgb[ring == rings] *= 2
        rgb[0] = 1
        rows = [4.18, -2.10] if sign < 0 else [-2.10]
        for y in rows:
            name = plane + (" only" if y > 0 else " pair") + " " + band
            clouds.append((name, xyz, rgb, x, y, tilt, yaw + np.pi))

for row, signs in [(4.18, (-1, 0)), (-2.10, (-1, 0, 1))]:
    for sign in signs:
        value = 1000 * sign * energy_limit
        text = f"{value:+g} meV" if sign else "0 meV"
        labels.append((text, -3.93, row + 1.95 * sign, 0.19))

grid = np.arange(-75, 76) / 75
u, v = np.meshgrid(grid, grid)
u, v = u.ravel(), v.ravel()
one = np.ones_like(u)
faces = [
    (u, v, -one), (u, v, one),
    (-one, u, v), (u, -one, v),
    (one, u, v), (u, one, v),
    (0 * u, -abs(u), v), (-abs(u), 0 * u, v),
]
a, b, c = np.unique(np.hstack(faces).T, axis=0).T
keep = (a >= 0) | (b >= 0) | (c == -1)
a, b, c = a[keep], b[keep], c[keep]
binding = 0.40 * (1 - c)
dispersion = 0.27 * np.hypot(sx * a, sy * b)
width = 0.03 + 0.12 * binding
signal = np.exp(-0.5 * ((binding - dispersion) / width) ** 2)
palette = np.array([
    [0.24, 0.004, 0.003], [1, 0.08, 0.01], [1, 0.75, 0.02],
    [0.12, 0.85, 0.04], [0.03, 0.88, 1], [0.06, 0.23, 1],
])
rgb = np.column_stack([
    np.interp(signal, np.linspace(0, 1, len(ch)), ch) for ch in palette.T
])
xyz = np.column_stack((1.34 * a, 1.34 * b, 1.15 * c))
clouds.append(("Cutaway", xyz, rgb, 5.95, 3.08, -1.24, 0.71))

for depth in [0, 0.2, 0.4, 0.6, 0.8]:
    labels.append((f"{depth:.1f} eV", 3.35, 4.17 - 2.72 * depth, 0.18))

dispersion = 0.20 * np.hypot(sx * u, sy * v)
for i in range(7):
    binding = 0.1 * i
    delta = dispersion - abs(binding - 0.20)
    signal = np.exp(-0.5 * (delta / 0.028) ** 2)
    rgb = np.column_stack((
        0.012 + 1.6 * signal, 0.019 + 0.48 * signal**3, 0.041 * one
    ))
    xyz = np.column_stack((1.45 * u, 1.45 * v, (3 - i) * 0.66 * one))
    y = -0.15 - 0.65 * i
    name = f"{binding:.1f} eV"
    labels.append((name, 3.35, y, 0.18))
    clouds.append(("Slice " + name, xyz, rgb, 5.95, -2.10, -1.38, 0.54))

depth = np.linspace(0, 0.6, 601)
depth = depth[np.arange(601) % 50 < 22]
dx, dy = np.cos(0.54), -np.sin(0.54)
r = 1.45 * (depth - 0.20) / (0.20 * np.hypot(sx * dx, sy * dy))
for side in (-1, 1):
    xyz = np.column_stack((side * dx * r, side * dy * r, 6.6 * (0.3 - depth)))
    clouds.append(("Guide", xyz, np.ones_like(xyz), 5.95, -2.10, -1.38, 0.54))

ink = bpy.data.materials.new("White")
text_shader = ink.node_tree.nodes["Principled BSDF"].inputs
text_shader["Emission Color"].default_value = (0.9, 0.95, 1, 1)
text_shader["Emission Strength"].default_value = 1

axes = []
for name, xyz, rgb, x, y, tilt, yaw in clouds:
    cloud = bpy.data.pointclouds.new(name)
    cloud.resize(len(xyz))
    cloud.points.foreach_set("co", xyz.astype("f").ravel())
    rgba = np.column_stack((rgb, np.ones(len(xyz))))
    attr = cloud.attributes.new("tint", "FLOAT_COLOR", "POINT")
    attr.data.foreach_set("color", rgba.astype("f").ravel())
    obj = bpy.data.objects.new(name, cloud)
    objects.link(obj)
    obj.location = (x, y, 0)
    obj.rotation_mode = "ZYX"
    obj.rotation_euler = (tilt, 0, yaw)
    obj.modifiers.new("Quad spheres", "NODES").node_group = group

    basis = obj.rotation_euler.to_matrix()
    if name.endswith("Lower"):
        bpy.ops.mesh.primitive_quad_sphere_add(
            segments=3, radius=0.038, location=(x, y, 0)
        )
        bpy.ops.object.shade_smooth()
        node = bpy.context.object
        node.name = "Dirac point"
        node.data.materials.append(ink)

        other = ("ky", sy) if "ky" in name else ("kz", sz)
        for i, (symbol, axis_slope) in enumerate([("kx", sx), other]):
            radius = k_scale * energy_limit / axis_slope
            edge = radius * basis.col[i]
            axes.append((symbol, obj.location.copy(), edge, basis.col[2]))
    elif name in ("Cutaway", "Slice 0.6 eV"):
        half, drop = (1.42, 1.20) if name == "Cutaway" else (1.53, 2.06)
        corner = obj.location + basis @ Vector((-half, -half, -drop))
        for i, symbol in enumerate(("kx", "ky")):
            axes.append((symbol, corner, 2 * half * basis.col[i], None))

for symbol, start, edge, vertical in axes:
    if vertical is not None:
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=12, radius=0.0055, depth=0.10,
            location=start + edge - 0.10 * vertical
        )
        guide = bpy.context.object
        guide.name = "Projection " + symbol
        guide.rotation_euler = vertical.to_track_quat("Z", "Y").to_euler()
        guide.data.materials.append(ink)
        guide.visible_shadow = False
        dashes = guide.modifiers.new("Dashes", "ARRAY")
        dashes.count = 10
        dashes.relative_offset_displace = (0, 0, -2)
        arrow = edge * (1.12 if symbol == "kz" else 1.35)
        tag = start + arrow + Vector((0, 0.22, 0))
    else:
        arrow = edge
        tag = start + 0.57 * arrow - Vector((0, 0.20, 0))
    labels.append((symbol, tag.x, tag.y, 0.24))

    head = arrow * (0.15 / arrow.xy.length)
    stem = arrow - head
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=12, radius=0.010, depth=stem.length, location=start + stem / 2
    )
    shaft = bpy.context.object
    bpy.ops.mesh.primitive_cone_add(
        vertices=16, radius1=0.045, radius2=0, depth=head.length,
        location=start + stem + head / 2
    )
    for part in (shaft, bpy.context.object):
        part.name = "Axis " + symbol
        part.rotation_euler = arrow.to_track_quat("Z", "Y").to_euler()
        part.data.materials.append(ink)
        part.visible_shadow = False

for label, x, y, size in labels:
    curve = bpy.data.curves.new(label, "FONT")
    curve.body = label
    curve.font = font
    curve.size = size
    curve.align_x = curve.align_y = "CENTER"
    curve.materials.append(ink)
    obj = bpy.data.objects.new(label, curve)
    objects.link(obj)
    obj.location = (x, y, 8)
    if label == "Binding energy":
        obj.rotation_euler.z = np.pi / 2
    obj.visible_shadow = False

scene.world = bpy.data.worlds.new("Black")
scene.world.color = (0, 0, 0)
scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0

sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
objects.link(sun)
sun.rotation_euler = (0.45, -0.55, 0)
sun.data.energy = 4

camera = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
objects.link(camera)
camera.location = (0, 0, 24)
camera.data.type = "ORTHO"
camera.data.ortho_scale = 17.6
scene.camera = camera
scene.view_settings.view_transform = "Standard"
scene.render.engine = "CYCLES"
scene.cycles.samples = 12
scene.cycles.max_bounces = 1
scene.cycles.use_denoising = False
scene.render.resolution_x = 4400
scene.render.resolution_y = 2900
