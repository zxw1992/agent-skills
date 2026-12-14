#!/usr/bin/env python3
"""Build a versioned, evidence-linked Blender timeline from actual recordings."""
import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

HOME = Path(__file__).resolve().parent
MODES = ("single", "topic", "author", "field")
RATE = 48000
DEFAULT_VOICE = "stella"


def require(ok, why):
    if not ok:
        raise ValueError(why)


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write(path, data):
    with Path(path).open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()


def name(s):
    require(isinstance(s, str) and re.fullmatch(r"[\w-]{1,80}", s), f"编号只能用字母、数字、中文、下划线或短横线，收到 {s!r}")
    return s


def filled(s):
    return isinstance(s, str) and bool(s.strip())


def index(rows, group):
    require(isinstance(rows, list) and rows, f"{group} 不能为空")
    result = {}
    for r in rows:
        key = name(r["id"])
        require(key not in result, f"{group} 编号重复 {key}")
        result[key] = r
    return result


def initial(p, mode):
    p.mkdir(parents=True, exist_ok=False)
    src = p/"source"
    for sub in ["voice", "tools", "assets"]:
        (src/sub).mkdir(parents=True)
    # Keep the production tools local so a moved project can be re-rendered.
    for tool in ("film.py", "render.py", "audit.py", "deliver.py"):
        shutil.copy2(HOME/tool, src/"tools"/tool)
    assets = HOME.parent/"assets"
    for f in ("stage.py", "review.md"):
        shutil.copy2(assets/f, src/"assets"/f)
    write(src/"research.json", dict(mode=mode, question="", papers=[], relations=[], claims=[]))
    write(src/"story.json", dict(fps=24, blocks=[]))
    print("已新建", p)


def init(a):
    if not a.episodes:
        initial(a.project, a.mode)
        return
    require(2 <= a.episodes <= 99, "系列集数应在 2–99 之间")
    a.project.mkdir(parents=True, exist_ok=False)
    (a.project/"shared").mkdir()
    plan = dict(mode=a.mode, theme="", papers=[], relations=[], terms={}, visual_key={}, voice=DEFAULT_VOICE, episodes=[])
    for i in range(1, a.episodes+1):
        folder = f"EP{i:02d}"
        initial(a.project/folder, a.mode)
        plan["episodes"].append(dict(folder=folder, question="", papers=[], conclusion="", bridge=""))
    write(a.project/"series.json", plan)


def validate_research(r):
    require(r["mode"] in MODES and filled(r["question"]), "请指定模式和中心问题")
    papers = index(r["papers"], "文献")
    for key, p in papers.items():
        require(p["origin"] in ("user", "added") and filled(p["cite"]) and filled(p["review"]),
                f"{key} 需要来源、完整引文和图表/证明取舍记录")
        if p["origin"] == "added":
            require(filled(p.get("reason")), f"{key} 需要说明补充原因")
    related = set()
    for edge in r.get("relations", []):
        ids = edge["papers"]
        require(isinstance(ids, list) and len(set(ids)) >= 2 and set(ids) <= papers.keys()
                and filled(edge["type"]) and filled(edge["basis"]), f"不完整或来源未知的研究关系 {edge}")
        related.update(ids)
    if len(papers) > 1 and r["mode"] != "single":
        require(related == papers.keys(), f"缺少研究关系或独立/不可比说明 {sorted(papers.keys()-related)}")
    claims = index(r["claims"], "论点")
    covered = set()
    for key, c in claims.items():
        require(filled(c["text"]) and filled(c["kind"]) and filled(c["boundary"]) and c["verified"] is True,
                f"{key} 须回原文核实，写明性质和边界")
        require(isinstance(c["refs"], dict) and c["refs"], f"{key} 无对应出处")
        for ref, at in c["refs"].items():
            require(ref in papers and filled(at), f"{key} 来源 {ref} 未登记或缺定位")
            covered.add(ref)
    for key in papers.keys()-covered:
        require(filled(papers[key].get("omit")), f"{key} 未使用，请说明省略原因")
    return claims


def series(a):
    data = read(a.project/"series.json")
    require(filled(data["theme"]) and len(data["episodes"]) >= 2, "缺系列主题或分集")
    papers = index(data["papers"], "系列文献")
    assigned, folders, questions = set(), set(), set()
    for item in data["episodes"]:
        folder = name(item["folder"])
        question = item["question"]
        require(folder not in folders and filled(question) and question not in questions and filled(item["conclusion"]),
                f"{folder} 分集编号或中心问题重复、未写问题或结论")
        folders.add(folder)
        questions.add(question)
        r = read(a.project/folder/"source"/"research.json")
        validate_research(r)
        actual = index(r["papers"], folder)
        require(r["question"] == question and isinstance(item["papers"], list) and
                set(item["papers"]) == actual.keys() and actual.keys() <= papers.keys(),
                f"{folder} 分集问题或文献清单与系列总表不符")
        for pid, paper in actual.items():
            require(all(papers[pid][k] == paper[k] for k in ("cite", "origin")),
                    f"{folder} 文献 {pid} 引文或来源类别与系列不一致")
        assigned.update(pid for c in r["claims"] for pid in c["refs"])
    for pid in papers.keys()-assigned:
        require(filled(papers[pid].get("omit")), f"系列未覆盖 {pid} 且无省略理由")
    print(f"已核对 {len(folders)} 集，覆盖 {len(assigned)} / {len(papers)} 篇。另需复查跨集叙事、术语和视觉。")


def check_story(story):
    fps = story["fps"]
    require(type(fps) is int and 1 <= fps <= 120 and RATE % fps == 0, "请用可整除 48000 的整数帧率，如 24/25/30/50/60")
    blocks = index(story["blocks"], "段落")
    used = set()
    for k, b in blocks.items():
        require(filled(b["speech"]) and "\n" not in b["speech"], f"{k} 应为一行完整口播")
        take = name(b.get("take", k))
        require(take not in used, f"重复使用录音编号 {take}")
        used.add(take)
    return blocks


def voice(a):
    src = a.project/"source"
    blocks = check_story(read(src/"story.json"))
    ids = a.only or list(blocks)
    require(set(ids) <= blocks.keys(), "选中的段落编号不存在")
    online = a.preset in ("stella", "tide")
    entry = Path("配音.zsh") if online else Path("选型测试/按编号配音.zsh")
    root = a.studio or next((p/"00_共享资源"/"配音" for p in [a.project, *a.project.parents, Path.cwd()]
                             if (p/"00_共享资源"/"配音"/entry).is_file()), None)
    require(root, "未发现共享配音库，请传 --studio 配音目录，或导入已有 WAV")
    script = root.resolve()/entry
    if online:
        require((root/"DeepSeek"/"narrate.py").is_file(), "共享配音库缺少 DeepSeek 配音脚本，请检查 --studio")
        preset = dict(provider="DeepSeek", voice_id=a.preset, format="wav", filter_markdown=False,
                      master=dict(sample_rate=RATE, channels=1, subtype="PCM_24"))
    else:
        preset = read(script.parent/"预设"/(name(a.preset)+".json"))
    pending = []
    for k in ids:
        b = blocks[k]
        target = src/"voice"/(b.get("take", k)+".wav")
        note = target.with_suffix(".json")
        data = dict(speech=b["speech"], preset=a.preset, settings=preset)
        if target.exists() or note.exists():
            require(target.is_file() and note.is_file() and read(note) == dict(data, sha256=digest(target)),
                    f"{k} 已有不同录音或设置，请更换 take 编号，原件已保留")
            print("复用", target)
            continue
        pending.append((target, note, data))
    # Check all existing takes before making any paid requests.
    for target, note, data in pending:
        if online:
            subprocess.run(["zsh", str(script), "--voice", a.preset, "--file", "-", "--out", str(target)],
                           input=data["speech"].encode("utf-8"), check=True)
        else:
            subprocess.run(["zsh", str(script), a.preset, "--text", data["speech"], "--out", str(target)], check=True)
        write(note, dict(data, sha256=digest(target)))


def stamp(ms):
    seconds, ms = divmod(ms, 1000)
    minutes, s = divmod(seconds, 60)
    h, m = divmod(minutes, 60)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def seconds(v):
    require(type(v) in (int, float) and math.isfinite(v) and v >= 0, f"时间应为非负秒数 {v!r}")
    return v


def board(research, story):
    """Check scientific coverage before paying for narration or rendering."""
    claims = validate_research(research)
    blocks = check_story(story)
    used, shots = set(), []
    for key, b in blocks.items():
        require(b.get("shots"), f"{key} 尚未规划镜头")
        for shot in b["shots"]:
            ids = shot["claims"]
            require(isinstance(ids, list) and set(ids) <= claims.keys() and
                    (ids or filled(shot.get("transition"))) and filled(shot["action"]),
                    f"{key} 镜头缺说明或论点无效 {ids}")
            shots.append(dict(shot, block=key))
            used.update(ids)
    index(shots, "镜头")
    require(used == claims.keys(), f"有核心论点未分配到镜头 {sorted(claims.keys()-used)}")
    return blocks, shots


def plan(a):
    src = a.project/"source"
    research = read(src/"research.json")
    blocks, shots = board(research, read(src/"story.json"))
    text = report(research, dict(shots=shots), blocks)
    if a.out:
        with a.out.open("x", encoding="utf-8") as f:
            f.write(text)
    else:
        print(text)


def build(src, research, story):
    blocks, _ = board(research, story)
    fps = story["fps"]
    step = RATE//fps
    frames = 0
    recordings, shots, captions, warnings = [], [], [], []
    for key, b in blocks.items():
        file = src/"voice"/(b.get("take", key)+".wav")
        note = file.with_suffix(".json")
        sha = digest(file)
        if note.exists():
            meta = read(note)
            require(meta["speech"] == b["speech"] and meta["sha256"] == sha, f"{key} 文案或音频已变更，请更新录音及 take")
        else:
            require(filled(b.get("credit")), f"{key} 外部 WAV 请写明 credit 来源和核对情况")
        with wave.open(str(file)) as w:
            n = w.getnframes()
            require((w.getframerate(), w.getnchannels(), w.getsampwidth()) == (RATE, 1, 3) and n > 0,
                    f"{file} 需 48kHz、单声道、24 位小端 PCM WAV")
        duration = n / RATE
        length = math.ceil((n + round(seconds(b.get("gap", 0))*RATE))/step)
        recordings.append(dict(id=key, wav=file.name, sha256=sha, samples=n, start=frames+1,
                               end=frames+length, duration=duration, pad=length*step-n))
        require(b["cues"], f"{key} 缺字幕，请按实际声音对齐")
        last = 0
        for start, end, text in b["cues"]:
            start, end = seconds(start), seconds(end)
            require(last <= start < end <= duration+0.001 and filled(text) and "\n\n" not in text,
                    f"{key} 字幕重叠、越过录音或为空，录音长 {duration:.4f}s")
            last = end
            if len(text.splitlines()) > 2 or len(text.replace("\n", ""))/(end-start) > 9 or end-start < .6:
                warnings.append(f"{key} 检查阅读时间 {text}")
            t0 = round(1000*(frames/fps+start))
            t1 = min(round(1000*(frames/fps+end)), round(1000*(frames+length)/fps))
            require(t0 < t1, f"{key} 字幕短于毫秒")
            captions.append(f"{len(captions)+1}\n{stamp(t0)} --> {stamp(t1)}\n{text.strip()}\n\n")
        require(b["shots"] and b["shots"][0]["at"] == 0, f"{key} 第一镜应从 0 秒开始")
        for shot in b["shots"]:
            at = frames+round(seconds(shot["at"])*fps)+1
            require(at <= frames+length and (not shots or at > shots[-1]["start"]), f"{key} 切点重复、倒序或越界")
            if shots:
                shots[-1]["end"] = at-1
            shots.append(dict(shot, start=at, block=key))
        frames += length
    shots[-1]["end"] = frames
    return dict(fps=fps, frames=frames, seconds=frames/fps, shots=shots, recordings=recordings, warnings=warnings), "".join(captions)


def report(r, t, blocks=None):
    lines = ["# " + r["question"], "", "## 分镜草案（待实录定时）" if blocks else "## 逐镜依据", ""]
    previous = None
    for s in t["shots"]:
        if blocks and previous != s["block"]:
            previous = s["block"]
            lines.extend([f"**{previous} 口播**　" + blocks[previous]["speech"], ""])
        timing = "" if blocks else f" · 第 {s['start']}–{s['end']} 帧"
        lines.extend([f"### {s['id']}{timing}", "", s["action"], ""])
        if not s["claims"]:
            lines.append("转场 · " + s["transition"])
        for k in s["claims"]:
            c = next(x for x in r["claims"] if x["id"] == k)
            refs = " / ".join(f"{p} · {v}" for p, v in c["refs"].items())
            lines.extend([f"- {k}（{c['kind']}）{c['text']}  ", f"  依据 {refs}  ", f"  边界 {c['boundary']}"])
        lines.append("")
    if r.get("relations"):
        lines.extend(["## 研究之间的关系", ""])
    for edge in r.get("relations", []):
        lines.append(f"- {' / '.join(edge['papers'])} · {edge['type']} · {edge['basis']}")
    lines.extend(["", "## 文献与取舍", ""])
    for p in r["papers"]:
        origin = "用户提供" if p["origin"] == "user" else "补充 · "+p["reason"]
        lines.extend([f"- {p['id']}（{origin}）{p['cite']}  ", "  "+p["review"]+" "+p.get("omit", "")])
    return "\n".join(lines)+"\n"


def compile_cut(a):
    src = a.project/"source"
    r, story = read(src/"research.json"), read(src/"story.json")
    timeline, srt = build(src, r, story)
    cut = a.project/"cuts"/name(a.version)
    cut.mkdir(parents=True, exist_ok=False)
    with wave.open(str(cut/"narration.wav"), "wb") as out:
        out.setparams((1, 3, RATE, 0, "NONE", "not compressed"))
        for take in timeline["recordings"]:
            with wave.open(str(src/"voice"/take["wav"]), "rb") as inp:
                raw = inp.readframes(take["samples"])
                require(len(raw) == take["samples"]*3, f"录音损坏 {take['wav']}")
                out.writeframes(raw)
                out.writeframes(bytes(take["pad"]*3))
    write(cut/"timeline.json", timeline)
    write(cut/"research.json", r)
    write(cut/"story.json", story)
    (cut/"zh.srt").write_text(srt, encoding="utf-8")
    (cut/"旁白.txt").write_text("\n\n".join(b["speech"] for b in story["blocks"])+"\n", encoding="utf-8")
    (cut/"科学依据.md").write_text(report(r, timeline), encoding="utf-8")
    shutil.copy2(src/"assets"/"review.md", cut/"审片.md")
    print(cut, timeline["frames"], "帧，", round(timeline["seconds"], 3), "秒")
    for w in timeline["warnings"]:
        print("待复核", w)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(required=True)
    for cmd, fn in (("init", init), ("voice", voice), ("check", None), ("series", series),
                    ("plan", plan), ("compile", compile_cut)):
        sub = commands.add_parser(cmd)
        sub.set_defaults(func=fn)
        sub.add_argument("project", type=Path)
        if cmd == "init":
            sub.add_argument("--mode", choices=MODES, default="single")
            sub.add_argument("--episodes", type=int)
        if cmd == "voice":
            sub.add_argument("--studio", type=Path)
            sub.add_argument("--preset", default=DEFAULT_VOICE,
                             help="默认 DeepSeek 海星 stella（在线计费），可选 tide 或离线预设编号")
            sub.add_argument("--only", nargs="+")
        if cmd == "compile":
            sub.add_argument("version")
        if cmd == "plan":
            sub.add_argument("--out", type=Path)
    a = cli.parse_args()
    a.project = a.project.resolve()
    if a.func:
        a.func(a)
    else:
        claims = validate_research(read(a.project/"source"/"research.json"))
        print(f"{len(claims)} 条论点通过结构检查，科学正确性需对照原文。")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, IndexError, TypeError, OSError, wave.Error, EOFError, subprocess.CalledProcessError) as exc:
        sys.exit("未完成 · " + str(exc))
