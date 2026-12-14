#!/usr/bin/env python3
"""Inspect the decoded film and SRT. Never label scientific or subjective review as passed."""
import argparse
import json
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path


def metadata(video):
    res = subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-show_format",
                                   "-of", "json", str(video)])
    return json.loads(res)


def stream(meta, kind):
    return next((s for s in meta["streams"] if s["codec_type"] == kind), None)


def subtitle_check(path, end, errors, warnings):
    def at(stamp):
        h, m, s, ms = map(int, re.split(r"[:,]", stamp))
        if m >= 60 or s >= 60:
            raise ValueError("SRT 时间格式有误")
        return (h*3600+m*60+s)*1000+ms
    content = path.read_text(encoding="utf-8-sig").strip()
    parts = re.split(r"\n\s*\n", content)
    last = 0
    for i, block in enumerate(parts, 1):
        lines = block.splitlines()
        if len(lines) < 3 or not lines[0].isdigit() or not re.fullmatch(
                r"\d{2,}:\d\d:\d\d,\d{3}\s+-->\s+\d{2,}:\d\d:\d\d,\d{3}", lines[1]):
            errors.append(f"SRT 第 {i} 条结构错误")
            continue
        a, b = map(at, map(str.strip, lines[1].split("-->")))
        if not last <= a < b <= round(end*1000)+1:
            errors.append(f"SRT 第 {i} 条越界或重叠")
        if len(lines) > 4 or len("".join(lines[2:]))*1000 > 9*(b-a):
            warnings.append(f"SRT 第 {i} 条需复核阅读时间或行数")
        last = b
    return len(parts)


def scan(video, srt=None, timeline=None, size=None):
    meta = metadata(video)
    v, a = stream(meta, "video"), stream(meta, "audio")
    if not v or not a:
        raise ValueError("缺视频流或音频流")
    fps = float(Fraction(v["avg_frame_rate"]))
    seconds = float(v.get("duration") or meta["format"]["duration"])
    audio = float(a.get("duration") or meta["format"]["duration"])
    errors, warnings = [], []
    info = dict(file=video.name, width=v["width"], height=v["height"], fps=fps, video_seconds=seconds,
                audio_seconds=audio, sample_rate=int(a["sample_rate"]), errors=errors, warnings=warnings)
    if not fps or not seconds:
        raise ValueError("无有效帧率或片长")
    if size and (v["width"], v["height"]) != tuple(size):
        errors.append("输出分辨率不符")
    tolerance = max(1/fps, .025)
    if abs(seconds-audio) > tolerance or abs(float(a.get("start_time", 0))-float(v.get("start_time", 0))) > tolerance:
        errors.append("音视频起点或时长偏差过大")
    if info["sample_rate"] != 48000:
        warnings.append("音轨采样率不是 48 kHz")
    if srt:
        info["cues"] = subtitle_check(srt, seconds, errors, warnings)
    cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-nostats", "-xerror", "-i", str(video),
           "-map", "0:v:0", "-map", "0:a:0", "-vf",
           "scale=320:-2,blackdetect=d=0.25:pix_th=0.07,freezedetect=n=-55dB:d=2",
           "-af", "ebur128=peak=true:framelog=verbose", "-fps_mode", "passthrough",
           "-progress", "pipe:1", "-f", "null", "-"]
    p = subprocess.run(cmd, text=True, capture_output=True)
    if p.returncode:
        raise ValueError("视频解码检查失败\n"+p.stderr[-1200:])
    count = re.findall(r"(?m)^frame=\s*(\d+)", p.stdout)
    if not count:
        raise ValueError("未读出帧数")
    info["frames"] = int(count[-1])
    if timeline:
        t = json.loads(timeline.read_text(encoding="utf-8"))
        if abs(fps-t["fps"]) > .001 or info["frames"] != t["frames"] or abs(seconds-t["frames"]/t["fps"]) > tolerance:
            errors.append("解码帧数、片长或帧率与时间线不符")
    for label, value in re.findall(r"(black_start|freeze_start):?\s*([0-9.]+)", p.stderr):
        warnings.append(f"复查 {label} {value}s，确认是否为设计停顿")
    for key, regex in [("lufs", r"\bI:\s*([+\-\d.inf]+) LUFS"), ("true_peak_db", r"\bPeak:\s*([+\-\d.inf]+) dBFS")]:
        values = re.findall(regex, p.stderr)
        if not values or "inf" in values[-1]:
            errors.append("未检测到有效音频读数 "+key)
            continue
        info[key] = float(values[-1])
    if info.get("true_peak_db", -99) > -1:
        warnings.append("真峰值高于 -1 dBTP")
    if abs(info.get("lufs", -16)+16) > 1:
        warnings.append("综合响度偏离 -16 LUFS 超过 1 LU")
    info["scope"] = "仅限解码、时间、响度、疑似黑帧或冻结等技术检查。科学、听感、视觉需另审。"
    return info


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("video", type=Path)
    cli.add_argument("--srt", type=Path)
    cli.add_argument("--timeline", type=Path)
    cli.add_argument("--out", type=Path)
    a = cli.parse_args()
    report = scan(a.video, a.srt, a.timeline)
    data = json.dumps(report, ensure_ascii=False, indent=2)
    print(data)
    if a.out:
        with a.out.open("x", encoding="utf-8") as f:
            f.write(data+"\n")
    if report["errors"]:
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
