"""This script animates a glowing arrow with random 180-degree flips.

Authored by Onri Jay Benally (2026)
Open Access (CC-BY-4.0)
"""

import math
import random

import bpy
from mathutils import Color

distribution = "uniform"
dwell_min, dwell_max = 0.8, 2.2
flip_frames = 10
strength = 50.0
rng = random.Random(12345)

scene = bpy.context.scene
fps = scene.render.fps / scene.render.fps_base
scene.frame_start = 1
scene.frame_end = max(scene.frame_end, round(20 * fps))

arrow = scene.objects.get("Arrow")

if arrow is not None and arrow.type != "MESH":
    raise TypeError("The object named Arrow must be a mesh.")

if arrow is None:
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.05, depth=1.5, location=(0, 0, 0), enter_editmode=True
    )
    bpy.ops.mesh.primitive_cone_add(
        radius1=0.18, depth=0.6, location=(0, 0, 1.05)
    )
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")

    arrow = bpy.context.object
    arrow.name = "Arrow"
    arrow.location = (0, 0, 0)

for handler in list(bpy.app.handlers.frame_change_post):
    if getattr(handler, "__name__", "") == "sync_freq_rand_handler":
        bpy.app.handlers.frame_change_post.remove(handler)

arrow.rotation_mode = "XYZ"
arrow.driver_remove("rotation_euler", 0)
arrow.keyframe_insert(data_path="rotation_euler", index=0, frame=1)
action = arrow.animation_data.action

if hasattr(action, "fcurve_ensure_for_datablock"):
    curve = action.fcurve_ensure_for_datablock(
        arrow, "rotation_euler", index=0
    )
else:
    curve = action.fcurves.find("rotation_euler", index=0)

curve.extrapolation = "CONSTANT"

for modifier in list(curve.modifiers):
    curve.modifiers.remove(modifier)

keys = curve.keyframe_points
keys.clear()

frame = 1
angle = 0.0
keys.insert(frame, angle).interpolation = "CONSTANT"

while frame < scene.frame_end:
    if distribution == "exponential":
        dwell = rng.expovariate(1 / 1.4)
        dwell = min(dwell_max, max(dwell_min, dwell))
    else:
        dwell = rng.uniform(dwell_min, dwell_max)

    start = frame + max(1, round(dwell * fps))

    if start >= scene.frame_end:
        break

    keys.insert(start, angle).interpolation = "LINEAR"
    frame = min(start + flip_frames, scene.frame_end)
    angle = math.pi - angle
    keys.insert(frame, angle).interpolation = "CONSTANT"

curve.update()

name = "Arrow_Emit_UpDown"
material = bpy.data.materials.get(name) or bpy.data.materials.new(name)
material.use_nodes = True

tree = material.node_tree
tree.animation_data_clear()
tree.nodes.clear()

mix = tree.nodes.new("ShaderNodeMixRGB")

for index, rgba in ((1, "FF3A3AFF"), (2, "393AFFFF")):
    r, g, b, a = bytes.fromhex(rgba)
    rgb = Color((r / 255, g / 255, b / 255)).from_srgb_to_scene_linear()
    mix.inputs[index].default_value = (*rgb, a / 255)

driver = mix.inputs[0].driver_add("default_value").driver
variable = driver.variables.new()
variable.name = "rx"
variable.targets[0].id = arrow
variable.targets[0].data_path = "rotation_euler[0]"
driver.expression = "cos(rx) > 0"

emission = tree.nodes.new("ShaderNodeEmission")
emission.location = (240, 0)
emission.inputs["Strength"].default_value = strength

output = tree.nodes.new("ShaderNodeOutputMaterial")
output.location = (480, 0)

tree.links.new(mix.outputs[0], emission.inputs["Color"])
tree.links.new(emission.outputs[0], output.inputs["Surface"])

arrow.active_material_index = 0
arrow.active_material = material

scene.render.engine = "CYCLES"
scene.cycles.samples = 50
scene.cycles.use_adaptive_sampling = False

cycles = bpy.context.preferences.addons["cycles"].preferences
scene.cycles.device = "GPU" if cycles.has_active_device() else "CPU"

scene.world = scene.world or bpy.data.worlds.new("World")
scene.world.use_nodes = True

for node in scene.world.node_tree.nodes:
    if node.type == "BACKGROUND":
        node.inputs["Strength"].default_value = 0.0

scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "None"
scene.view_settings.exposure = 0.0
scene.render.dither_intensity = 1.0
scene.render.use_compositing = True

if hasattr(scene, "compositor_effects"):
    effects = scene.compositor_effects
    effect = effects.get("Arrow Glow") or effects.new("Arrow Glow")

    if effect.node_group is None:
        effects.active = effect
        bpy.ops.scene.new_compositor_effect_node_group()

    comp = effect.node_group

elif bpy.app.version >= (5, 0, 0):
    comp = scene.compositing_node_group

    if comp is None:
        comp = bpy.data.node_groups.new("Arrow Glow", "CompositorNodeTree")
        comp.interface.new_socket(
            name="Image", in_out="OUTPUT", socket_type="NodeSocketColor"
        )
        comp.nodes.new("NodeGroupOutput")
        scene.compositing_node_group = comp

else:
    scene.use_nodes = True
    comp = scene.node_tree

glare = comp.nodes.get("Arrow Fog Glow") or comp.nodes.get("Arrow Bloom")

if glare is None:
    target = next(
        n for n in comp.nodes if n.type in {"GROUP_OUTPUT", "COMPOSITE"}
    )

    image = target.inputs[0]

    if image.is_linked:
        source = image.links[0].from_socket
    else:
        source = comp.nodes.new("CompositorNodeRLayers").outputs["Image"]

    glare = comp.nodes.new("CompositorNodeGlare")
    glare.location = (target.location.x - 240, target.location.y)
    source.node.location.x = min(source.node.location.x, glare.location.x - 300)

    comp.links.new(source, glare.inputs["Image"])
    comp.links.new(glare.outputs["Image"], image)

glare.name = "Arrow Fog Glow"
glare.mute = False

if "Type" in glare.inputs:
    glare.inputs["Type"].default_value = "Fog Glow"
    glare.inputs["Quality"].default_value = "Medium"
else:
    glare.glare_type = "FOG_GLOW"
    glare.quality = "MEDIUM"

if "Size" in glare.inputs:
    glare.inputs["Threshold"].default_value = 1.0
    glare.inputs["Smoothness"].default_value = 0.1
    glare.inputs["Clamp"].default_value = True
    glare.inputs["Maximum"].default_value = strength
    glare.inputs["Strength"].default_value = 1.0
    glare.inputs["Saturation"].default_value = 1.0
    glare.inputs["Tint"].default_value = (1.0, 1.0, 1.0, 1.0)
    glare.inputs["Size"].default_value = 0.5
else:
    glare.size = 8

viewer = comp.nodes.get("Arrow Viewer")

if viewer is None:
    viewer = comp.nodes.new("CompositorNodeViewer")
    viewer.name = "Arrow Viewer"
    viewer.location = (glare.location.x + 280, glare.location.y - 180)
    comp.links.new(glare.outputs["Image"], viewer.inputs["Image"])

if bpy.context.screen:
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            area.spaces.active.shading.use_compositor = "ALWAYS"

scene.frame_set(1)
