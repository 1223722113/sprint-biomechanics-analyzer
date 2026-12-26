---
name: sprint-biomechanics-analyzer
description: End-to-end 4K 60fps fixed-camera high-speed sprint video biomechanics analysis and dual-edition Word (.docx) report pipeline. Orchestrates parallel per-video subagents for native frame extraction, NCC stabilization, 48kHz audio footstep cross-validation, 1:1 4K landmark angle verification, 3 visually QA'd biomechanical figures, a professional detailed Word review report, and a plain-language personal review + 8-week training prescription Word handbook.
---

# Sprint Biomechanics Analyzer Skill

## When to Use
Use this skill whenever the user provides one or more fixed-camera (or lightly panned) high-speed sprint videos (`.mp4` / `.mov`, 30–240 fps) and requests:
- Frame-by-frame biomechanical & gait analysis across all sprint phases
- Multimodal audio-visual step cadence and left/right impact asymmetry verification
- Annotated 4K performance figures (Overview, Kinogram, Diagnostic Close-Ups)
- Structured training prescriptions covering **Strength**, **Technical Drills**, and **Conditioning / 8-Week Periodization**
- Dual-edition formatted Word (`.docx`) deliverables:
  1. **Professional Detailed Edition (`专业详尽版`)** for coaches and technical review
  2. **Plain-Language Personal Review & 8-Week Prescription Edition (`个人复盘与训练处方版`)** rewritten without unexplained jargon for athletes

---

## Core Architecture & Multi-Subagent Workflow

### Step 1: Probe & Inventory All Videos
Run `sprint-analyze probe <video>` (or `ffprobe`) on every video in the input folder to obtain exact resolution, CFR/VFR frame rate, frame count, duration, and audio stream specs. Create isolated per-video working directories (`v1/`, `v2/`, ...) so parallel subagents never collide.

### Step 2: Parallel Per-Video Subagent Pipeline (1 Subagent per Video)
Launch one independent subagent per video to execute these 5 strict stages (zero hallucination):

1. **Full Video & Audio Inspection + Native Frame Extraction**
   - Watch the clip with audio enabled to log every observable detail: camera angle/stability, track lane & cone/distance markers, background landmarks/people, athlete clothing & footwear (spikes vs cushioned trainers), entry/exit frames, and footstep acoustics.
   - Run `sprint-analyze extract <video> -o <work_dir>` to export exact `timestamps.csv`, native frames (`frames/frame_%04d.jpg`), and `audio.wav`.
   - Run `sprint-analyze track <frames_dir> -o <work_dir>` and `sprint-analyze audio <audio.wav> -o <work_dir>/audio_peaks.json`.
   - If handheld drift or panning exists, compute static-anchor NCC shifts (`track_and_stabilize.estimate_camera_drift_ncc`) and subtract camera motion from all displacement, velocity, and vertical oscillation metrics.

2. **1:1 4K Pixel-Grid Anatomical Verification**
   - Generate 1:1 native-resolution pixel coordinate grid crops (`sprint-analyze grid ...`) for a complete left + right stride cycle in the optical center of the frame (TD, MS, TO, Early Flight +3f, Late Swing / Pre-TD).
   - Visually inspect every grid crop at high resolution, record verified joint pixel coordinates, and compute standardized metrics via `sprint-analyze kinematics`:
     - **Unified Coordinate Convention**:
       - Trunk lean & forward head: relative to vertical-up (`0°`), forward = `+`
       - Thigh & shin angles: relative to vertical-down (`0°`), forward = `+` (`+90°` = horizontal), backward = `-`
       - Knee & elbow angles: interior anatomical angle (`180°` = fully extended)
       - Shoe pitch: relative to horizontal (`0°`), forefoot lower = `+`, heel strike = `-`
     - Quantify GCT, FT, duty factor, cadence, step length (pixels, `%` body height, and cone-interval ratio), stabilized velocity trend, vertical oscillation (`%` height), bilateral L/R symmetry (visual + acoustic cross-check), and explicit sampling uncertainty (`±0.5` to `±1` frame).

3. **3 Visually Verified High-Resolution Biomechanical Figures**
   Using CJK-capable system fonts (`msyh.ttc` / `msyhbd.ttc` on Windows):
   - `<prefix>_overview.png`: Full-frame stroboscopic trajectory, cone/lane ruler, velocity/vertical oscillation plot, and GCT/FT + acoustic impact spectrum.
   - `<prefix>_kinogram.png`: 6–8 panel uniformly cropped, ground-aligned sequential 4K stride cycle with exact frame numbers, timestamps, phase titles, and key observations.
   - `<prefix>_diagnostics.png`: 4 zoomed 4K diagnostic panels with verified anatomical skeletons, hip plumb lines, ground reference lines, and inset close-ups (e.g., L/R shoe collapse or L/R arm swing height).
   - **Mandatory Visual QA**: Inspect all 3 figures at high resolution and fix any clipped limbs, misaligned joint lines, overlapping labels, or missing glyphs before proceeding.

4. **Professional Detailed Technical Review (`analysis_<prefix>.md` + `detailed_meta_<prefix>.py`)**
   Must cover 6 complete sections:
   - Global metadata & zero-omission scene/audio inventory
   - 60fps frame-by-frame gait table, 1:1 4K joint angle table, bilateral symmetry table, and error/viewpoint limitations
   - Complete phase-by-phase breakdown: 4 macro sprint phases + all 6 micro stride sub-phases (Touchdown/Braking, Mid-Stance/Stiffness, Propulsion/Toe-Off, Early Flight/Heel Recovery, Front-Side Knee Drive/Scissor, Late Swing/Active Paw-Back) + Upper Body/Arms/Head/Core — each with observed frame evidence, ideal standard comparison, causal chain, and coaching cues
   - Retained strengths & P0 / P1 / P2 priority matrix
   - 3-pillar training prescription: **Strength**, **Technical Drills** (including Wicket cone spacing progressions), **Conditioning & 8-Week Periodization** + footwear transition ladder + 4–8 week re-test KPIs
   - Embedded 3 figures with detailed per-figure motion performance interpretation

5. **Plain-Language Personal Review & 8-Week Prescription (`personal_cfg_<prefix>.py`)**
   - Retain 100% of measured data, all 3 figures, all sprint phases, and full 8-week 3-pillar training calendar.
   - Rewrite all technical jargon into vivid everyday language (e.g., `GCT` → `脚粘地耗时`, `Overstriding` → `迈太远踩刹车`, `Casting` → `落地前忍不住往前踢小腿`, `Ankle Stiffness` → `脚踝硬弹簧`, `Moment of Inertia` → `花样滑冰收臂转得快、伸臂立刻变慢`, `Anterior Pelvic Tilt` → `塌腰翘屁股`).
   - Include a "30-second chart label decoder" table right before the embedded figures, step-by-step beginner exercise instructions with unilateral weak-side extra sets, and a checkable 4–8 week re-test list.

### Step 3: Build & Audit All Dual-Edition Word (`.docx`) Deliverables
1. Run `sprint-analyze build-detailed` and `sprint-analyze build-personal` for each video.
2. Run `sprint-analyze audit-docx` on every generated `.docx` to guarantee:
   - Exact embedded media count (`media_count == 3`)
   - Zero raw Markdown/HTML/LaTeX leaks (`**`, `` ` ``, `<br`, `file:///`, `$`, `[!`)
3. Visually inspect rendered pages (especially Cover Page 1, wide kinematics tables, embedded figures, and final page) to verify zero overflow, clean page breaks, and balanced pagination.
