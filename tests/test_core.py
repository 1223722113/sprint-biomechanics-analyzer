"""Automated unit tests for sprint-biomechanics-analyzer (pure synthetic, zero binary fixtures)."""

from __future__ import annotations

import math
import tempfile
import wave
from pathlib import Path

import numpy as np
from docx.shared import RGBColor

from sprint_analyzer.audio_gait import detect_footstep_peaks
from sprint_analyzer.detailed_docx_engine import audit_docx, build_detailed_word_from_markdown
from sprint_analyzer.kinematics import compute_frame_angles, compute_step_metrics
from sprint_analyzer.personal_docx_engine import build_personal_report
from sprint_analyzer.visualize import build_causal_chain_diagram


def test_kinematics_angles_and_steps():
    # Vertical trunk, 90 deg front thigh (horizontal), 0 deg vertical stance shin, 180 deg straight knee
    lm = {
        "ear": [100, 50],
        "shoulder": [100, 100],
        "hip": [100, 200],
        "st_knee": [100, 300],
        "st_ankle": [100, 400],
        "st_heel": [90, 410],
        "st_toe": [120, 410],
        "sw_knee": [200, 200],
        "sw_ankle": [200, 300],
    }
    ang = compute_frame_angles(lm, direction=1)
    assert ang["trunk_lean_deg"] == 0.0
    assert ang["neck_forward_deg"] == 0.0
    assert ang["st_shin_deg"] == 0.0
    assert ang["st_knee_deg"] == 180.0
    assert ang["shoe_pitch_deg"] == 0.0
    assert ang["sw_thigh_deg"] == 90.0
    assert ang["sw_knee_deg"] == 90.0

    steps = [
        {"step": 1, "leg": "L", "td_frame": 100, "to_frame": 107, "foot_x": 500.0},
        {"step": 2, "leg": "R", "td_frame": 115, "to_frame": 122, "foot_x": 1050.0},
        {"step": 3, "leg": "L", "td_frame": 130, "to_frame": 137, "foot_x": 1600.0},
    ]
    m = compute_step_metrics(steps, fps=60.0)
    assert m["mean_gct_ms"] == 116.7
    assert m["mean_ft_ms"] == 133.3
    assert m["mean_freq_hz"] == 4.0
    assert m["mean_step_len_px"] == 550.0


def test_audio_footstep_detection():
    sr = 48000
    dur = 2.0
    t = np.arange(int(sr * dur)) / sr
    sig = np.random.default_rng(42).normal(0, 0.001, size=len(t))
    # Inject 6 footstep bursts at 250 ms spacing (4.0 Hz), alternating louder/softer
    for i, peak_t in enumerate([0.30, 0.55, 0.80, 1.05, 1.30, 1.55]):
        amp = 0.20 if i % 2 == 0 else 0.08
        env = np.exp(-((t - peak_t) / 0.006) ** 2)
        sig += amp * env * np.sin(2 * math.pi * 2200 * t)
    pcm = np.clip(sig * 32767, -32768, 32767).astype(np.int16)
    stereo = np.stack([pcm, pcm], axis=1)

    with tempfile.TemporaryDirectory() as td:
        wav_path = Path(td) / "synth.wav"
        with wave.open(str(wav_path), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(stereo.tobytes())
        res = detect_footstep_peaks(wav_path)
        assert res["peak_count"] == 6
        assert 3.9 <= res["mean_cadence_hz"] <= 4.1
        assert res["asymmetry_ratio"] > 2.0


def test_dual_word_engines_and_audit():
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        img_path = build_causal_chain_diagram(td_path / "sample_fig.png")

        md_path = td_path / "sample.md"
        md_path.write_text(
            "# Sample\n\n## 一、测试章节\n\n> [!IMPORTANT]\n> 核心验证段落含 **加粗** 与 `代码` 与 $I = \\sum m r^2$。\n\n"
            "| 指标 | 实测 | 标准 |\n| :--- | :---: | :---: |\n| 步频 | **4.20 Hz** | 4.50 Hz |\n\n"
            "![示例图](sample_fig.png)\n",
            encoding="utf-8",
        )
        meta = {
            "accent_hex": "1D4ED8",
            "light_bg": "EFF6FF",
            "soft_rgb": RGBColor(0xBF, 0xDB, 0xFE),
            "video_label": "测试视频",
            "athlete_desc": "合成测试样本",
            "source_filename": "synth.mp4",
            "resolution_fps": "3840x2160 @ 60fps",
            "duration_frames": "2.0s / 120 帧",
            "summary_verdict": "自动化单元测试通过。",
            "key_metrics_cards": [("卡片1", "1D4ED8", "EFF6FF", ["条目 A"])],
        }
        det_docx = td_path / "detailed.docx"
        build_detailed_word_from_markdown(md_path, meta, [("sample_fig.png", str(img_path), "图 1")], det_docx)
        aud1 = audit_docx(det_docx)
        assert aud1["passed"] is True
        assert aud1["media_count"] == 1

        # Test personal handbook engine
        import sys
        repo_root = Path(__file__).resolve().parents[1]
        sys.path.insert(0, str(repo_root / "examples"))
        from sample_personal_cfg import PERSONAL_CFG
        cfg = dict(PERSONAL_CFG)
        cfg["figures"] = [{"path": str(img_path), "caption": "图 1：示例图", "guide": ["- 测试解说"]}]
        per_docx = td_path / "personal.docx"
        build_personal_report(cfg, per_docx)
        aud2 = audit_docx(per_docx)
        assert aud2["passed"] is True
        assert aud2["media_count"] == 1


if __name__ == "__main__":
    test_kinematics_angles_and_steps()
    test_audio_footstep_detection()
    test_dual_word_engines_and_audit()
    print("ALL_UNIT_TESTS_PASSED")
