#!/usr/bin/env python3
"""Export one 1080p film with burned-in Chinese subtitles by default, then decode and check it."""
import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

from audit import scan, metadata, stream
from film import digest, write, read, require

FF = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-n", "-xerror"]


def run(args, folder):
    subprocess.run(FF+args, cwd=folder, check=True)


def mix(cut, out, t, music):
    samples = t["frames"]*48000//t["fps"]
    args = ["-i", str(cut/"narration.wav")]
    base = "[0:a]aresample=48000,aformat=channel_layouts=stereo[voice];"
    if music:
        ma = metadata(music)
        m = stream(ma, "audio")
        require(m and abs(float(m.get("duration") or ma["format"]["duration"])-t["seconds"]) < 1/t["fps"]+.001,
                "请将配乐剪辑、淡出并对齐至全片长度后再合成")
        if music.suffix.lower() == ".wav":
            shutil.copy2(music, out/"music.wav")
        else:
            run(["-i", str(music), "-vn", "-ar", "48000", "-c:a", "pcm_s24le", "music.wav"], out)
        args += ["-i", "music.wav"]
        base += ("[1:a]aresample=48000,aformat=channel_layouts=stereo[bed];"
                 "[voice][bed]amix=inputs=2:duration=first:normalize=0,")
    else:
        base += "[voice]"
    norm = "loudnorm=I=-16:TP=-1.8:LRA=9"
    measure = subprocess.run(["ffmpeg", "-nostdin", "-nostats", "-hide_banner"]+args+
                             ["-filter_complex", base+norm+":print_format=json", "-f", "null", "-"],
                             cwd=out, capture_output=True, text=True)
    match = re.search(r'\{\s*"input_i".*?\}', measure.stderr, re.S)
    require(not measure.returncode and match, "无法测量混音\n"+measure.stderr[-1200:])
    stats = json.loads(match[0])
    require(all(math.isfinite(float(stats[k])) for k in ["input_i", "input_tp", "input_lra", "input_thresh", "target_offset"]),
            "有效旁白过短或静音，无法测量")
    for k in ("i", "tp", "lra", "thresh"):
        norm += f":measured_{k.upper() if k!='thresh' else k}="+stats["input_"+k]
    norm += ":offset="+stats["target_offset"]+":linear=true"
    run(args+["-filter_complex", base+norm+f",aresample=48000,apad=whole_len={samples},atrim=end_sample={samples}",
              "-ar", "48000", "-c:a", "pcm_s24le", "mix.wav"], out)
    return stats


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("cut", "frames", "out"):
        cli.add_argument(key, type=Path)
    cli.add_argument("--music", type=Path, help="optional pre-balanced, full-length music stem")
    size = cli.add_mutually_exclusive_group()
    size.add_argument("--preview", action="store_true", help="preview at source resolution up to 1080p")
    size.add_argument("--4k", "--4K", dest="uhd", action="store_true",
                      help="export one 3840x2160 film from native UHD frames instead of 1080p")
    cli.add_argument("--clean", action="store_true", help="omit burned-in subtitles only if explicitly requested")
    cli.add_argument("--composited", action="store_true", help="accept post-processed frames without render.json")
    cli.add_argument("--font", default="Heiti SC")
    a = cli.parse_args()
    cut, frames, out = [p.resolve() for p in (a.cut, a.frames, a.out)]
    t = read(cut/"timeline.json")
    require(re.fullmatch(r"[\w .-]+", a.font), "请填写字体名称")
    if (frames/"render.json").exists():
        tag = read(frames/"render.json")
        require(tag["timeline"] == digest(cut/"timeline.json"), "帧与时间线版本不同")
    else:
        require(a.composited, "缺少渲染记录，外部合成序列核对后使用 --composited")
        tag = {"composited": True}
    expected = {f"{i:06d}.png" for i in range(1, t["frames"]+1)}
    actual = {p.name for p in frames.glob("*.png") if p.is_file() and p.stat().st_size > 0}
    require(expected == actual, f"缺帧 {sorted(expected-actual)[:5]}，额外帧 {sorted(actual-expected)[:5]}")
    first = stream(metadata(frames/"000001.png"), "video")
    w, h = first["width"], first["height"]
    require(w*9 == h*16 and not (w%2 or h%2), "该导出器要求 16:9 且宽高为偶数")
    width, height = (3840, 2160) if a.uhd else (1920, 1080)
    if a.preview:
        width, height = min(w, width), min(h, height)
    require(w >= width and h >= height, f"请以至少 {width}×{height} 渲染后再导出，不能放大预览帧")
    label = "preview" if a.preview else ("film_4K" if a.uhd else "film_1080p")
    if a.clean:
        label += "_clean"
    for file in expected:
        with (frames/file).open("rb") as f:
            hdr = f.read(24)
        require(hdr.startswith(b"\x89PNG\r\n\x1a\n") and (int.from_bytes(hdr[16:20],"big"),int.from_bytes(hdr[20:24],"big"))==(w,h),
                f"帧尺寸或 PNG 格式错误 {file}")
    out.mkdir(parents=True, exist_ok=False)
    for name in ("zh.srt", "narration.wav", "科学依据.md", "旁白.txt", "审片.md", "timeline.json"):
        shutil.copy2(cut/name, out/name)
    stats = mix(cut, out, t, a.music.resolve() if a.music else None)
    write(out/"export.json", dict(input_mix=stats, render=tag, preview=a.preview, font=a.font,
                                  resolution=[width, height], burned_in_subtitles=not a.clean,
                                  soundtrack="music.wav" if a.music else None))
    print("导出", label, flush=True)
    video = out/(label+".mp4")
    filters = [f"scale={width}:{height}:flags=lanczos:out_color_matrix=bt709", "setsar=1", "format=yuv420p"]
    if not a.clean:
        filters.append("subtitles=zh.srt:force_style='FontName="+a.font+
                       ",Fontsize=15,Outline=1,Shadow=0,MarginV=15,Alignment=2'")
    run(["-framerate", str(t["fps"]), "-start_number", "1", "-i", str(frames/"%06d.png"),
         "-i", "mix.wav", "-map", "0:v:0", "-map", "1:a:0", "-vf", ",".join(filters),
         "-c:v", "libx264", "-preset", "veryfast" if a.preview else "medium", "-crf", "17" if a.preview else "16",
         "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
         "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-movflags", "+faststart", video.name], out)
    item = scan(video, None if a.clean else out/"zh.srt", out/"timeline.json", (width, height))
    write(out/"技术检查.json", [item])
    print(item["file"], item["frames"], "帧", item.get("lufs"), "LUFS", item["warnings"], item["errors"])
    require(not item["errors"], "发现技术错误，请复核报告")
    print(out)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit("未完成 · "+str(exc))
