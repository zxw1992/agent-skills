"""Import from a project build.py in a NEW background Blender process only.
Time is in seconds relative to a shot. Blender frames are inclusive and start at 1.
"""
import bpy
import json
import math
from pathlib import Path
from mathutils import Vector


def setup(cut, engine="CYCLES", samples=96, resolution=(1920, 1080)):
    cut = Path(cut).resolve()
    timeline = json.loads((cut/"timeline.json").read_text(encoding="utf-8"))
    if not bpy.app.background or bpy.data.filepath:
        raise RuntimeError("仅在新的 Blender 后台会话构建，编辑过的文件请直接复渲")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = engine
    if engine == "CYCLES":
        sc.cycles.samples = samples
        sc.cycles.use_denoising = True
        sc.cycles.use_adaptive_sampling = True
    elif engine == "BLENDER_EEVEE" and hasattr(sc.eevee, "taa_render_samples"):
        sc.eevee.taa_render_samples = samples
    sc.render.fps = timeline["fps"]
    sc.render.fps_base = 1.0
    sc.frame_start, sc.frame_end = 1, timeline["frames"]
    sc.render.resolution_x, sc.render.resolution_y = resolution
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.view_settings.view_transform = "AgX"
    sc.world = bpy.data.worlds.new("Studio world")
    sc.world.color = (0.008, 0.016, 0.036)
    editor = sc.sequence_editor_create()
    strips = editor.strips if hasattr(editor, "strips") else editor.sequences
    strips.new_sound("Narration", str(cut/"narration.wav"), 1, 1)
    sc.render.use_sequencer = False
    sc.sync_mode = "AUDIO_SYNC"
    for s in timeline["shots"]:
        sc.timeline_markers.new(s["id"], frame=s["start"])
    return sc, {s["id"]: s for s in timeline["shots"]}


def frame(shot, seconds):
    n = shot["start"] + round(seconds*bpy.context.scene.render.fps)
    if not shot["start"] <= n <= shot["end"]:
        raise ValueError(f"{shot['id']} 动作越界 {seconds} 秒")
    return n


def place(obj, xyz, target=None):
    bpy.context.scene.collection.objects.link(obj)
    obj.location = xyz
    if target is not None:
        obj.rotation_euler = (Vector(target)-Vector(xyz)).to_track_quat("-Z", "Y").to_euler()
    return obj


def camera(label, xyz, target=(0, 0, 0), lens=55, ortho=None, shot=None):
    data = bpy.data.cameras.new(label)
    data.lens = lens
    if ortho:
        data.type, data.ortho_scale = "ORTHO", ortho
    cam = place(bpy.data.objects.new(label, data), xyz, target)
    sc = bpy.context.scene
    if shot:
        sc.timeline_markers[shot["id"]].camera = cam
    if sc.camera is None or (shot and shot["start"] == 1):
        sc.camera = cam
    return cam


def panel(label, xyz, watts, size, color=(1, 1, 1), target=(0, 0, 0)):
    data = bpy.data.lights.new(label, "AREA")
    data.energy, data.size, data.color = watts, size, color
    data.shape = "DISK"
    return place(bpy.data.objects.new(label, data), xyz, target)


def material(label, rgb, roughness=.32, metallic=0.0):
    mat = bpy.data.materials.new(label)
    mat.use_nodes = True
    bsdf = next(node for node in mat.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
    mat.diffuse_color = (*rgb, 1)
    for key, val in (("Base Color", (*rgb, 1)), ("Roughness", roughness), ("Metallic", metallic)):
        bsdf.inputs[key].default_value = val
    return mat


def save(path):
    path = Path(path).resolve()
    if path.exists() or path.suffix != ".blend":
        raise FileExistsError(f"请指定新的 .blend 文件 {path}")
    sc = bpy.context.scene
    if sc.camera is None:
        raise RuntimeError("未指定摄影机")
    sc.frame_set(1)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True)
