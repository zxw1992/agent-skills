# Agent Skills

一组可单独安装的 Agent Skills。每个 Skill 都有自己的使用指南和工具依赖。

## 技能列表

| 技能 | 用途 |
| --- | --- |
| [Paper to Documentary · 论文科学纪录片](skills/paper-to-documentary/README.md) | 把论文 PDF、DOI 或一组相关研究做成有逐镜引证、普通话配音和 Blender 三维动画的科普视频。也可以只做脚本和分镜。 |
| [LaTeX Writer · LaTeX 写作助手](skills/latex-writer/README.md) | 写中英文 LaTeX 文档、公式、表格和 TikZ 图，把图片转成可编辑源码，或修复已有工程的编译问题。 |

## 一句话安装

选一个 Skill，把对应的这句话发给能访问 GitHub、写入本地技能目录的 Agent。

**Paper to Documentary**

> 帮我安装 Paper to Documentary skill：https://github.com/zxw1992/agent-skills/tree/main/skills/paper-to-documentary

**LaTeX Writer**

> 帮我安装 LaTeX Writer skill：https://github.com/zxw1992/agent-skills/tree/main/skills/latex-writer

每个技能都在独立的 `skills/<技能名>/` 目录。Agent 可以打开链接，按该目录的 README 安装所选技能。在 Codex 中，安装后可用 `$paper-to-documentary` 或 `$latex-writer` 调用。

## 许可证

[MIT License](LICENSE)
