# 本地制作手册

以下命令采用 POSIX shell 写法。使用 Python 3.9+ 标准库（扩展格式 WAV 用 3.12+）、FFmpeg、FFprobe、Blender。先检查可执行文件、磁盘空间和可用字体。内置导出器使用 libx264、AAC、libass、loudnorm。其他平台替换程序路径及字体，其他画幅或帧率按实际需求改项目副本。更换工具时，保留可复查的依据、时间和验证记录。

## 1. 项目和研究

把 `K` 设为当前 `SKILL.md` 所在目录，`B` 设为 Blender 命令或可执行文件完整路径。macOS 应用包中的 Blender 通常位于 `/Applications/Blender.app/Contents/MacOS/Blender`。

```sh
K="/path/to/installed/paper-to-documentary"
B=blender
P="$PWD/年份_简称_中文题目"
python3 "$K/scripts/film.py" init "$P" --mode single
cd "$P"
F=source/tools/film.py
```

只对不存在的项目用 init。已有项目从它的实际入口继续。`--mode` 可选 single、topic、author、field。系列改用 `init "$P" --mode author --episodes 3`，填顶层 `series.json` 后，依次进入 EP01 等分集目录。单集和各集都生成独立的 `source/` 工具副本。相对路径以该集根目录为基准。

**系列核对。** 在 `series.json` 填 `theme`、`papers`（同下文献格式）、跨集 `relations`、术语表 `terms`、视觉约定 `visual_key` 和声音设置 `voice`。每个 episode 填 `folder`、`question`、`papers`（本集文献 ID 数组）、`conclusion`、`bridge`。写好每集研究清单后，在系列根运行 `python3 EP01/source/tools/film.py series .`，检查文献编号、引文、来源、分集问题和全局未覆盖项。各集问题与总表保持一致。全系列未用到的文献，在总表注明 `omit`。

填写 `source/research.json`。以下为字段示意，替换成真实证据。`verified` 在核查后才写 true。多份材料的 topic、author、field 模式需覆盖所有文献的关系。若一篇没用于论证，在该篇写 `omit` 理由。`claims` 只存入片论点。

```json
{
  "mode": "topic",
  "question": "相同任务下两种指标是否能直接比较？",
  "papers": [
    {"id":"P1","origin":"user","cite":"原文完整书目信息及定位","review":"图1给定义，表1给主结果"},
    {"id":"P2","origin":"added","cite":"补充文献书目和直接链接","reason":"核对评价范围","review":"附录B核对分母"}
  ],
  "relations":[{"papers":["P1","P2"],"type":"条件不同","basis":"P1 表1与 P2 附录B纳入范围不同，具体差异写在此处"}],
  "claims":[{"id":"C1","kind":"跨文献综合","text":"两项数值使用的分母不同。","refs":{"P1":"表1脚注","P2":"附录B第2段"},"boundary":"仅说明口径差异，无法据此排名。","verified":false}]
}
```

运行 `python3 "$F" check .`。检查覆盖和引用完整性，不验证科学内容。无需为了通过脚本编造文献或从 false 直接改成 true，未解决的核心疑点先查原文。

## 2. 声音与时间线

先填 `source/story.json` 的 `fps` 和 `blocks`。每段写 `id`、`speech` 和 `shots`，见下例。录制前可以省略 `cues` 和各镜头的 `at`。先运行 `python3 "$F" plan . --out 分镜草案.md`，核对论点覆盖和镜号，导出含口播、动作和原文定位的可读草案。只做试音时每段有 `id` 与 `speech` 即可。

### 导入录音或使用本机语音

按口播段落把 WAV 存到 `source/voice/`，文件名对应 `take`，省略 `take` 时对应 `id`，例如 `B01.wav`。在 `story.json` 的对应段落里填写 `credit`，记录音频来源、剪辑和核对情况。复用之前的 WAV 时直接引用现有版本。修改录音时用新的 `take` 保留旧版。

可用自己的录音或已安装的 TTS。把每段转为 48 kHz、单声道、24 位 PCM WAV。macOS 可用 `say -v '?'` 查看语音，选用可用的中文语音，把 `speech` 原文存为 UTF-8 文本后合成。以下命令使用 `Tingting`。

```sh
mkdir -p work/voice
say -v Tingting -f work/voice/B01.txt -o work/voice/B01.aiff
ffmpeg -n -i work/voice/B01.aiff -ar 48000 -ac 1 -c:a pcm_s24le source/voice/B01.wav
```

FFmpeg 输出扩展格式的 PCM WAV 时，用 Python 3.12+ 运行 `compile`。系列项目把 `series.json` 的 `voice` 更新为实际使用的声音。

### 已有共享配音工具时

`voice` 子命令适用于已有配音工具和凭证的环境。`--studio` 可显式指定配音目录，省略时在项目及其上级查找 `00_共享资源/配音`。`stella`（海星）和 `tide`（暗潮）通过兼容的 `配音.zsh` 和 `DeepSeek/narrate.py` 接入在线服务，服务费用由账号承担。离线预设需要已有的 `选型测试/按编号配音.zsh` 和对应配置。共享配音工具由使用者自行提供，本 Skill 自带上面的 WAV 导入流程。

```sh
python3 "$F" voice . --studio "/path/to/voice-studio" --preset stella --only B01 B02
```

试听后，用相同选项去掉 `--only B01 B02` 可补录其余段落。相同内容和参数会复用通过校验的录音。重录时换 `take`（例如 `B01_v2`）。用当前技能的 `scripts/film.py voice` 也可以给已有工程补录。

### 对齐声音、画面和字幕

实听、看波形和停顿，必要时用本地对齐工具，填写 `cues` 和 `shots`。下面仅演示一段 6 秒录音的相对时间。

```json
{
  "fps":24,
  "blocks":[{
    "id":"B01",
    "speech":"两个得分，看上去很接近。可它们统计的是同一批对象吗？",
    "gap":0.25,
    "cues":[[0.18,2.4,"两个得分，看上去很接近。"],[2.65,5.75,"可它们统计的是同一批对象吗？"]],
    "shots":[
      {"id":"S01","at":0,"action":"并排摆放两项指标，注明评价集","claims":["C1"]},
      {"id":"S02","at":2.5,"action":"对齐分母并指出样本范围不同的区域","claims":["C1"]}
    ]
  }]
}
```

- 一段可含多个镜头，连续长镜头跨段时用相邻的不同镜号，在项目构建脚本里用同一摄影机接续。纯转场允许 `"claims":[], "transition":"承接前后视角"`。每段首镜 at=0，后续递增。镜头编号全片唯一。
- `cues` 为录音内起秒、止秒、屏幕文字。可用标准符号显示口播读音。字幕不跨过录音末尾。`gap` 是原录音已有尾部停顿以外的追加秒数，默认 0。切点就近取帧，录音补静音到整帧，不变速。Blender 帧从 1 起，首尾均包含。录音和字幕从 0 秒起。
- `python3 "$F" compile . v01` 生成 `cuts/v01/` 中的时间线、旁白 WAV、SRT、科学依据、文稿、审片模板和输入快照。录音/字幕改变后编译新版本。字段错误会阻止导出，提示警告仍需处理。

## 3. 按需建模和渲染

默认用 1920×1080 建立横屏场景并直接渲染。当前版 `render.py` 会在内存中把旧 16:9 工程的渲染尺寸设为 1080p，保留磁盘上的原工程。复用旧项目时先检查其本地工具是否仍会批量输出多种规格。若需要，直接调用本技能的新版 `$K/scripts/render.py` 和 `$K/scripts/deliver.py`，保留旧脚本。自定义流程同样按本次要求选择尺寸。使用新帧目录，防止混入其他尺寸的旧帧。

让 `source/build.py` 读取当前 cut，写该论文专属的场景、材质、动画和镜头。下面是与辅助模块对接的示例片段，需要补上实际模型与关键帧。脚本从项目根目录运行。

```python
from pathlib import Path
import sys
src = Path(__file__).resolve().parent
sys.path.insert(0, str(src/"assets"))
import stage
cut = Path(sys.argv[sys.argv.index("--")+1]).resolve()
scene, shots = stage.setup(cut, engine="CYCLES", samples=96)
cam = stage.camera("Main", (0,-8,3), target=(0,0,0), lens=50)
stage.panel("Key", (3,-4,5), watts=520, size=4)
first = shots["S01"]
beat = stage.frame(first, 0.5)
# 在此建立研究对象、绑定数据并制作实际运动。材质 RGB 为线性空间。
stage.save(cut/"scene.blend")
```

stage.setup 仅供新后台工程，创建时间标记与可打包的旁白，渲染默认使用三维场景。指定 `stage.camera(..., shot=shots["S02"])` 可绑定切镜。`stage.panel` 提供面光，`stage.material` 创建可扩展的 Principled 材质。改造已有工程时用原始入口。自行检查贴图、缓存与外部资源，pack_all 不覆盖一切依赖。

```zsh
C=cuts/v01
R=source/tools/render.py
"$B" -b --factory-startup --python-exit-code 1 -P source/build.py -- "$C"
"$B" -b "$C/scene.blend" --python-exit-code 1 -P "$R" -- "$C" work/check --scale 50 --stills key
"$B" -b "$C/scene.blend" --python-exit-code 1 -P "$R" -- "$C" work/low --scale 50 --samples 8
python3 source/tools/deliver.py "$C" work/low work/rough-v01 --preview
```

用 `--stills 12,42,95` 试特定帧，`--span 1 360` 做部分运动预览。部分帧请用 FFmpeg 按相同帧区间切旁白和画面，小样单独保存。全片导出器拒收缺帧。渲染记录绑定工程、时间线、采样覆盖、分辨率比例和 Blender 版本。原参数重跑可断点续渲。外部缓存、纹理、驱动和脚本变化也要另建帧目录。Cycles 可在渲染参数末尾加 `--device GPU` 使用 Blender 已启用的计算后端，或 `--device CPU`。内存足够且多帧共享模型时可试 `--persistent`。分别在不同目录测试代表帧，区分首次启动和稳定帧耗时，检查日志和画质再选。仅轻量预览可降低采样。

## 4. 合成、检查和存档

默认每集只生成 `film_1080p.mp4`，1920×1080，中文字幕烧录在画面内。已有高分辨率帧可直接缩小合成，无需重渲。不得为默认交付额外制作 4K 或无字幕版。

```zsh
"$B" -b "$C/scene.blend" --python-exit-code 1 -P "$R" -- "$C" work/final-v01
python3 source/tools/deliver.py "$C" work/final-v01 release/v01
python3 source/tools/audit.py release/v01/film_1080p.mp4 --srt "$C/zh.srt" --timeline "$C/timeline.json"
```

- deliver 需要编号 `000001.png` 起的完整 16:9 RGB 序列。画面先合成必要标注、章节和图表，留出旁白字幕区。若使用项目自定义后期，核准帧序、总帧数和时间线后对合成序列用 `--composited`。字幕由导出器烧录，勿重复烘焙。`--font "Heiti SC"` 可换成本机字体，检查中文、拉丁字母、数学符号的实际输出。
- 只有用户明确指定 4K，才将新工程的 `stage.setup` 设为 `resolution=(3840, 2160)`，并在正式渲染与导出命令末尾分别加 `--4k`。用原生 4K 帧生成一条带中文字幕的 `film_4K.mp4`，审片命令改用该文件。若用户明确要求两种分辨率，可复用同一套 4K 帧，分别调用导出器。仅在明确需要无字幕版时才用 `--clean`。每次导出使用全新目录。
- 配乐需先按旁白编排并压低，时长与时间线一致。无合适授权或用户不需要可省略 `--music`，记录原因。混音、独立声轨、SRT、依据、审片表和技术报告作为配套文件保留。`--preview` 只生成内部试片，最高 1080p，不作为额外交付版本。
- 最后读取 `技术检查.json` 并**填写 release 目录内的 `审片.md`**。警告逐项听看，核对黑场/冻结是否有意，必要时从源文件修正。报告不证明声画语义一致。交付链接同时指向发布目录、已复渲的 .blend、研究及构建源文件和使用说明。把复现所需素材与脚本留在项目内，避免把缓存和共享模型一并打包。
