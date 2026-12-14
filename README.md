# Paper to Documentary · 论文科学纪录片

把论文 PDF、DOI 或一组研究交给 Agent，做成用 Blender 三维动画讲原理的中文科普视频。从论文里提取研究问题、关键证据和结论边界，为每个核心镜头保留原文定位。可以做一篇论文，也可以把同题研究、一个团队多年的工作或一个领域的发展做成系列。

## 一句话安装

在 Codex 等能操作本地文件和运行命令的 Agent 里，直接粘贴下面这句话。

> 请从 https://github.com/zxw1992/paper-to-documentary 安装 `skills/paper-to-documentary`，把整个目录放到你支持的用户级 Skills 目录，验证 `SKILL.md` 已就位，并告诉我怎么调用。

在 Codex 中，Agent 可以用 `$skill-installer` 安装。安装后用 `$paper-to-documentary` 调用。如果技能列表还没显示，重启 Codex 再试。其他支持 Agent Skills 的工具可按各自的目录规则安装，渲染时仍需能调用本机程序。[Codex Skills 文档](https://developers.openai.com/codex/skills)

## 用法

**做一集完整视频**

> 用 `$paper-to-documentary` 把我附的 `paper.pdf` 做成一集约 4 分钟的中文科学纪录片。用 Blender 动画讲清核心机制、实验如何验证它、结论能推到哪里。请交付带中文字幕的 1080p MP4、可编辑的 Blender 工程和逐镜证据表。配音用本机普通话语音。

**先做脚本和分镜**

> 用 `$paper-to-documentary` 阅读这三个 DOI，整理成一个两集系列。每集围绕一个科学问题。先交普通话口播稿和科学分镜，标出对应的论文图表或章节，制作停在分镜阶段。

也可以给 Agent 已有的 Blender 工程、普通话录音或剪辑版本，让它从指定阶段继续。完整流程默认每集输出一条 1920×1080、16:9、24 fps 的普通话 MP4，中文字幕直接烧录，另附 `.blend`、SRT、旁白 WAV、逐镜科学依据和审片记录。可以明确指定 4K，或只做一个制作阶段。

## 工具与环境

| 用到哪一步 | 需要什么 |
| --- | --- |
| 安装 Skill | 支持 Agent Skills、能联网访问 GitHub 并写入本地 Skills 目录的 Agent。 |
| 查论文、写旁白和分镜 | 能读取论文 PDF 全文及图表的 Agent。仅给 DOI 或需要补充文献时，需要访问相应全文。项目脚本使用 Python 3.9+ 标准库，建议用 3.12+ 读取扩展格式 WAV。 |
| 配音 | 按口播段落提供 48 kHz、单声道、24 位 PCM WAV，或者让 Agent 用已配置的普通话 TTS 生成再转换。macOS 可用 `say` 和已安装的中文语音。已有共享配音工具的环境可以使用 DeepSeek `stella` / `tide`，需自行配置服务凭证。 |
| 三维动画、渲染和导出 | 本机 Blender 命令行程序、`ffmpeg`、`ffprobe`，以及可调用的中文字库。FFmpeg 构建需具备 `libx264`、AAC、`libass` 的 `subtitles` 滤镜及 `loudnorm`。渲染帧需要磁盘空间。 |

本地验证环境为 Apple Silicon macOS、Blender 5.3.1、FFmpeg 8.1.1 和 Python 3.12。其他系统按实际安装位置调整 Blender 路径，导出时用 `--font` 指定本机可用的中文字体，例如 `Noto Sans CJK SC`。安装 Skill 后，Agent 会根据制作阶段检查所需程序。

## 文件与制作手册

- [SKILL.md](skills/paper-to-documentary/SKILL.md) 是 Agent 的工作流入口。
- [本地制作手册](skills/paper-to-documentary/references/production.md) 说明如何初始化项目、导入录音、生成时间线和复渲。
- [scripts/](skills/paper-to-documentary/scripts) 提供项目初始化、分镜检查、时间线编译、渲染、导出和技术检查。Agent 根据论文制作对应的 Blender 场景。

## 许可证

代码、工作流和模板采用 [MIT License](LICENSE)。
