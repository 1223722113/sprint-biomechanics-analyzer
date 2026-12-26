"""Synthetic template for DETAILED_META used by `sprint-analyze build-detailed`."""

from docx.shared import RGBColor

DETAILED_META = {
    "accent_hex": "1D4ED8",
    "light_bg": "EFF6FF",
    "soft_rgb": RGBColor(0xBF, 0xDB, 0xFE),
    "video_label": "示例 · 视频 #1",
    "athlete_desc": "示例受测运动员（请替换为实际可见着装特征）",
    "short_tag": "示例运动员",
    "source_filename": "sample_sprint_4k60.mp4",
    "resolution_fps": "3840 × 2160 (4K UHD) · 60.00 fps 原速实拍",
    "duration_frames": "5.00 s（共 300 帧，48 kHz 立体声）",
    "report_date": "2026 年",
    "summary_verdict": "示例核心体检总结：概述宏观阶段、核心步频/触地时间指标、保留优势与 P0 级改进瓶颈。",
    "key_metrics_cards": [
        ("核心定量指标", "1D4ED8", "EFF6FF", [
            "核心步频：4.20 步/秒",
            "触地 / 腾空：115 ms / 123 ms",
            "重心垂直起伏：3.2% 身高",
        ]),
        ("核心技术亮点", "059669", "ECFDF5", [
            "重心垂直控制平稳",
            "躯干前倾角稳定可控",
            "具备落地前主动回扒意识",
        ]),
        ("P0 优先改进项", "DC2626", "FEF2F2", [
            "缩短支撑期脚跟塌陷与触地时间",
            "收短离地后侧拖腿与提高前摆",
            "提升左右双侧摆臂与着地对称性",
        ]),
    ],
}
