# Sprint Biomechanics Analyzer（高速跑 4K 60fps 视频生物力学分析与双版本 Word 报告工具）

一套面向**固定机位 / 轻度跟拍 4K 60fps 高速跑视频**的开源生物力学分析程序与 AI Agent Skill 工作流：覆盖逐帧抽帧与精确时间戳导出、静态锚点 NCC 防抖补偿、48 kHz 立体声音轨脚步声冲击与左右不对称检测、统一坐标系运动学角度量化、4K 序列图谱渲染，以及一键编译**专业详尽版**与**大白话个人复盘 + 8 周训练处方版**双版本 Word (`.docx`) 报告。

> **隐私与纯代码说明**：本仓库仅包含纯程序源码、标准示例模板与 Agent Skill 定义，**不包含任何真实运动员视频、分析图片或个人 Word 报告文件**（已通过 `.gitignore` 严格隔离）。

---

## 核心功能模块

| 模块路径 | 功能说明 |
| :--- | :--- |
| `src/sprint_analyzer/probe.py` | 基于 `ffprobe`/`ffmpeg` 提取原生无损帧序列（`-vsync 0`）、逐帧毫秒时间戳 `timestamps.csv` 及 48 kHz PCM 音轨 `audio.wav` |
| `src/sprint_analyzer/track_and_stabilize.py` | 中值背景差分活跃区追踪、高对比静态锚点 NCC 手持微晃防抖估计、带编号活跃帧接触表与 1:1 4K 像素坐标网格裁切 |
| `src/sprint_analyzer/audio_gait.py` | 纯 NumPy 零相位双频带（350–4500 Hz / 1500–4500 Hz）脚步声瞬态峰值检测、立体声声像平移与左右脚拍地响度不对称（dB / 倍数）分析 |
| `src/sprint_analyzer/kinematics.py` | 统一矢状面生物力学坐标系角度计算（躯干前倾、头颈前探、大腿/小腿角、膝/肘内角、鞋底俯仰角）与步态时空指标（GCT/FT/占空比/步频/速度/对称性） |
| `src/sprint_analyzer/visualize.py` | 跨平台中文字体（微软雅黑/苹方/Noto CJK）高清多帧序列图（Kinogram）与生物力学因果链图渲染引擎 |
| `src/sprint_analyzer/detailed_docx_engine.py` | **专业详尽版 Word (`.docx`) 引擎**：A4 封面横幅、三栏速览卡、跨页重复深蓝表头、防断行表格、原生提示框、动态页码与零 Markdown/HTML/LaTeX 源码残留审计 |
| `src/sprint_analyzer/personal_docx_engine.py` | **大白话个人复盘 + 8 周训练处方 Word (`.docx`) 引擎**：专属配色单页封面、30 秒图例小白对照表、全阶段通俗拆解、力量/技术/体能 8 周日历与安全换鞋阶梯 |
| `src/sprint_analyzer/cli.py` | 统一命令行入口 `sprint-analyze` |
| `skills/sprint-biomechanics-analyzer/SKILL.md` | 可直接复用的 AI Agent / Antigravity 多子代理并行分析技能规范 |

---

## 快速安装与依赖

前置系统工具：确保 `ffmpeg` 与 `ffprobe` 已安装并在系统 `PATH` 中，Python 版本 `>= 3.10`。

使用 [uv](https://docs.astral.sh/uv/)（推荐）或 `pip` 安装：

```bash
# 方式 1：使用 uv 直接安装可编辑包
uv pip install -e .

# 方式 2：使用标准 pip
pip install -e .
```

---

## 新手文字教程（5 步上手）

无论你是想**手动跑命令行**，还是让 **AI Agent 自动帮你出完整报告**，按下面 5 步即可快速用起来：

### 第 1 步：准备一段合格的短跑视频
- **机位**：尽量使用三脚架**固定机位**，从跑道**正侧面（90° 矢状面）**拍摄；若手持轻度跟拍，画面中尽量保留标志桶、栏架或跑道线等静止参照物用于防抖。
- **画质与帧率**：推荐手机或相机开启 **4K 60fps**（至少 1080p 60fps），并正常录制环境声音（用于脚步声冲击与左右脚对称性分析）。
- **格式**：常见的 `.mp4` / `.mov` 均可。

### 第 2 步：安装工具并验证环境
克隆本仓库并安装（见上方「快速安装与依赖」），完成后在终端输入：

```bash
sprint-analyze --help
```

如果能看到 `probe`、`extract`、`track`、`audio` 等子命令列表，说明安装成功。

### 第 3 步：拆解视频素材（抽帧 + 音轨 + 找关键帧）
假设你的视频路径是 `videos/run1.mp4`，新建一个工作目录 `work/run1` 依次执行：

```bash
# 1) 抽取原生帧序列、逐帧时间戳 timestamps.csv 和 48kHz 音轨 audio.wav
sprint-analyze extract videos/run1.mp4 -o work/run1

# 2) 自动找出运动员入画到出画的活跃帧区间，并生成带帧号缩略图 contact_sheet.jpg
sprint-analyze track work/run1/frames -o work/run1 --stride 2

# 3) 从音轨自动检测脚步声峰值、步频与左右脚冲击差异
sprint-analyze audio work/run1/audio.wav -o work/run1/audio_peaks.json
```

打开生成的 `work/run1/contact_sheet.jpg`，你就能直观看到每一步对应的帧号（例如着地帧、支撑中点帧、离地帧）。

### 第 4 步：精确量角度与步态参数
挑出画面中央最清晰的几个关键帧（如 `frame_0176.jpg`），导出 1:1 像素坐标网格图来读取关节点坐标：

```bash
# 导出带像素坐标网格的特写图（--box 为裁切区域 X0 Y0 X1 Y1）
sprint-analyze grid work/run1/frames/frame_0176.jpg --box 1570 965 2230 1625 --step 50 -o work/run1/grid_f176.jpg
```

将读取到的步态帧号与关节点坐标保存为 JSON（例如 `work/run1/landmarks_and_steps.json`），再运行计算：

```bash
# --direction 1 表示从左向右跑，-1 表示从右向左跑；--fps 填 probe 查到的实际帧率
sprint-analyze kinematics work/run1/landmarks_and_steps.json --fps 60.04 --direction 1 -o work/run1/metrics.json
```

输出 `metrics.json` 中会包含标准化后的触地时间（GCT）、腾空时间（FT）、步频、躯干前倾角、膝/肘角与左右对称性指标。

### 第 5 步：生成图谱与双版本 Word 报告
参考 `examples/sample_detailed_meta.py` 和 `examples/sample_personal_cfg.py` 填入你的分析文字与图片路径后，一键编译为排版精美的 `.docx` 报告：

```bash
# 生成专业详尽版 Word（面向教练/深度技术复盘）
sprint-analyze build-detailed --md work/run1/analysis.md --meta examples/sample_detailed_meta.py --fig-dir work/run1 --prefix run1 -o work/run1/detailed_report.docx

# 生成大白话个人复盘 + 8 周训练处方 Word（面向跑者本人）
sprint-analyze build-personal --cfg examples/sample_personal_cfg.py -o work/run1/personal_handbook.docx
```

> **懒人全自动方式（AI Agent Skill）**：如果你使用支持 Agent Skill 的 AI 助手（如 Antigravity），只需安装好本工具并将 `skills/sprint-biomechanics-analyzer/` 放入 Agent 的技能目录，然后直接把视频路径发给 AI，它会自动完成抽帧、网格读点、画图、写分析并生成两份 Word 报告。

---

## 命令行（CLI）使用指南

```bash
# 1. 查看视频与音轨元数据
sprint-analyze probe path/to/sprint.mp4

# 2. 提取全部原生 4K 帧、timestamps.csv 与 48kHz audio.wav
sprint-analyze extract path/to/sprint.mp4 -o work/run1

# 3. 检测运动员入/出画活跃区间并生成带帧号接触表
sprint-analyze track work/run1/frames -o work/run1 --stride 2

# 4. 检测 48kHz 音轨脚步声峰、步频及左右脚冲击不对称
sprint-analyze audio work/run1/audio.wav -o work/run1/audio_peaks.json

# 5. 生成 1:1 原始像素坐标网格特写（用于精确读取关节坐标）
sprint-analyze grid work/run1/frames/frame_0176.jpg --box 1570 965 2230 1625 --step 50 -o work/run1/grid_f176.jpg

# 6. 由实测步态与关节点 JSON 计算标准化生物力学角度与时空参数
sprint-analyze kinematics work/run1/landmarks_and_steps.json --fps 60.04 --direction 1 -o work/run1/metrics.json

# 7. 渲染通用生物力学因果链图谱
sprint-analyze causal-diagram -o work/run1/causal_chain.png

# 8. 编译【专业详尽版】Word 报告并自动执行零残留审计
sprint-analyze build-detailed --md work/run1/analysis.md --meta examples/sample_detailed_meta.py --fig-dir work/run1 --prefix run1 -o work/run1/detailed_report.docx

# 9. 编译【大白话个人复盘 + 训练处方】Word 手册并自动审计
sprint-analyze build-personal --cfg examples/sample_personal_cfg.py -o work/run1/personal_handbook.docx

# 10. 单独审计任意 Word 报告的媒体嵌入数与源码残留
sprint-analyze audit-docx work/run1/detailed_report.docx
```

---

## 统一生物力学坐标系约定

为保证跨视频、跨运动员横向对比严谨一致，本程序全部采用以下矢状面（正侧视角）标准定义：

- **躯干前倾角 & 头颈前探角**：相对竖直向上方向为 `0°`，朝跑进方向前倾为正（`+`）。
- **大腿角 & 小腿角**：相对竖直向下方向为 `0°`，远端位于近端前方（跑进方向）为正（`+90°` = 水平前抬），位于后方为负（`-`）。
- **膝关节 / 肘关节角度**：解剖学内夹角，`180°` 表示完全伸直。
- **鞋底俯仰角**：相对地面水平面为 `0°`，前掌低于后跟（前脚掌先触地）为正（`+`），脚跟低于前掌（脚跟先着地）为负（`-`）。

---

## 运行单元测试

```bash
uv run --python 3.11 --with numpy --with pillow --with matplotlib --with python-docx python tests/test_core.py
```

---

## License

MIT License — see [LICENSE](LICENSE).
