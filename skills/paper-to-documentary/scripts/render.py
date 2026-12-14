"""Run via Blender -b saved.blend --python-exit-code 1 -P render.py -- CUT OUT [--scale 25]."""
import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
import bpy


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for part in iter(lambda: f.read(1024*1024), b""):
            h.update(part)
    return h.hexdigest()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("cut", type=Path)
    cli.add_argument("out", type=Path)
    cli.add_argument("--4k", "--4K", dest="uhd", action="store_true",
                     help="render at 3840x2160 instead of the default 1920x1080")
    cli.add_argument("--scale", type=int, default=100, choices=range(1, 101), metavar="1-100")
    modes = cli.add_mutually_exclusive_group()
    modes.add_argument("--stills", help="1,5,20 or key for first/middle/last of each shot")
    modes.add_argument("--span", nargs=2, type=int, metavar=("START", "END"))
    cli.add_argument("--samples", type=int, help="override for a preview render only")
    cli.add_argument("--device", choices=("CPU", "GPU"), help="Cycles only, use Blender's configured device")
    cli.add_argument("--persistent", action="store_true", help="cache scene data between frames when memory permits")
    a = cli.parse_args(sys.argv[sys.argv.index("--")+1:])
    sc = bpy.context.scene
    path = a.cut/"timeline.json"
    t = json.loads(path.read_text(encoding="utf-8"))
    if (sc.frame_start, sc.frame_end, sc.render.fps/sc.render.fps_base) != (1, t["frames"], t["fps"]):
        raise ValueError("工程与录音时间线不匹配，检查首尾帧、fps 和版本")
    if sc.camera is None or not bpy.data.filepath:
        raise ValueError("需要有活动摄影机的已保存工程")
    if a.stills == "key":
        frames = sorted({i for s in t["shots"] for i in (s["start"], (s["start"]+s["end"])//2, s["end"])})
    elif a.stills:
        frames = sorted(set(map(int, a.stills.split(","))))
    else:
        lo, hi = a.span or (1, t["frames"])
        frames = range(lo, hi+1)
    if not frames or frames[0] < 1 or frames[-1] > t["frames"]:
        raise ValueError("渲染帧越界")
    if a.device:
        if sc.render.engine != "CYCLES":
            raise ValueError("--device 仅适用于 Cycles")
        if a.device == "GPU":
            prefs = bpy.context.preferences.addons["cycles"].preferences
            backend = prefs.compute_device_type
            if backend == "NONE" or not any(
                    d.type == backend and d.use for d in prefs.get_devices_for_type(backend)):
                raise ValueError("未启用可用的 Cycles GPU，改用 CPU 或当前工程设置")
            print("Cycles", backend, flush=True)
        sc.cycles.device = a.device
    if a.persistent:
        sc.render.use_persistent_data = True
    if a.samples is not None:
        if a.samples < 1:
            raise ValueError("采样数无效")
        if sc.render.engine == "CYCLES":
            sc.cycles.samples = a.samples
        elif sc.render.engine == "BLENDER_EEVEE" and hasattr(sc.eevee, "taa_render_samples"):
            sc.eevee.taa_render_samples = a.samples
        else:
            raise ValueError("当前引擎不支持覆盖采样数")
    # Apply the requested size in memory even when reopening an older UHD project.
    if (sc.render.resolution_x * 9 == sc.render.resolution_y * 16) or a.uhd:
        sc.render.resolution_x, sc.render.resolution_y = (3840, 2160) if a.uhd else (1920, 1080)
    sc.render.resolution_percentage = a.scale
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.use_file_extension = True
    spec = dict(blend=sha(bpy.data.filepath), timeline=sha(path), scale=a.scale,
                resolution=[sc.render.resolution_x, sc.render.resolution_y],
                samples=a.samples, engine=sc.render.engine, blender=bpy.app.version_string)
    if a.device:
        spec["device"] = backend if a.device == "GPU" else "CPU"
    if a.persistent:
        spec["persistent"] = True
    out = a.out.resolve()
    out.mkdir(exist_ok=True, parents=True)
    tag = out/"render.json"
    if tag.exists():
        if json.loads(tag.read_text()) != spec:
            raise ValueError("场景/时间线/渲染设置已改变，请使用新输出目录")
    elif any(out.iterdir()):
        raise FileExistsError("请选择空帧目录")
    else:
        with tag.open("x") as f:
            json.dump(spec, f)
    start = time.perf_counter()
    count = 0
    for i in frames:
        dest = out/f"{i:06d}.png"
        if dest.is_file():
            continue
        sc.frame_set(i)
        temp = out/f".next-{i:06d}.png"
        sc.render.filepath = str(temp)
        bpy.ops.render.render(write_still=True)
        if not temp.is_file() or temp.stat().st_size == 0:
            raise RuntimeError(f"未生成第 {i} 帧")
        temp.replace(dest)
        count += 1
        avg = (time.perf_counter()-start)/count
        print(f"Frame {i} | avg {avg:.2f}s | estimated full film {t['frames']*avg/60:.1f} min", flush=True)
    print(f"本次新渲染 {count} / 所选 {len(frames)} 帧。")


if __name__ == "__main__":
    main()
