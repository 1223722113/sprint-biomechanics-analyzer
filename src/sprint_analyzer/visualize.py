"""Publication-grade Chinese/English biomechanical figure generators (Kinogram, Causal Chain)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from PIL import Image


def load_cjk_fonts() -> tuple[FontProperties, FontProperties]:
    """Load Microsoft YaHei (Windows) or fallback sans-serif fonts cleanly."""
    reg_candidates = [
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ]
    bold_candidates = [
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\msyh.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    ]
    reg = next((p for p in reg_candidates if Path(p).exists()), None)
    bold = next((p for p in bold_candidates if Path(p).exists()), reg)
    fp = FontProperties(fname=reg) if reg else FontProperties()
    fp_b = FontProperties(fname=bold) if bold else FontProperties(weight="bold")
    plt.rcParams["axes.unicode_minus"] = False
    return fp, fp_b


def build_kinogram(
    frames_dir: str | Path,
    panels: list[dict[str, Any]],
    out_path: str | Path,
    title: str = "4K 60fps 高速跑完整步态周期序列图 (Kinogram)",
    subtitle: str = "",
    ground_y_local: float | None = None,
    head_y_local: float | None = None,
    cols: int = 4,
) -> Path:
    """
    Build a uniformly scaled, ground-aligned multi-frame 4K kinogram.
    Each panel dict: {frame: int, crop: [x0, y0, x1, y1], label: str, timestamp_s: float, note: str}
    """
    fp, fp_b = load_cjk_fonts()
    frames_dir = Path(frames_dir)
    n = len(panels)
    rows = (n + cols - 1) // cols

    fig, axes = plt.subplots(rows, cols, figsize=(cols * 4.5, rows * 5.2 + 1.3), dpi=160, facecolor="#0E121B")
    axes_flat = axes.ravel() if hasattr(axes, "ravel") else [axes]

    fig.text(0.5, 0.965, title, fontproperties=fp_b, fontsize=17, color="#F1F5F9", ha="center", va="center")
    if subtitle:
        fig.text(0.5, 0.935, subtitle, fontproperties=fp, fontsize=10.5, color="#94A3B8", ha="center", va="center")

    for idx, ax in enumerate(axes_flat):
        ax.set_facecolor("#161C29")
        if idx >= n:
            ax.axis("off")
            continue
        p = panels[idx]
        img_path = frames_dir / f"frame_{p['frame']:04d}.jpg"
        with Image.open(img_path) as im:
            crop = im.crop(tuple(p["crop"]))
        ax.imshow(crop)
        if ground_y_local is not None:
            ax.axhline(ground_y_local, color="#38BDF8", linestyle="--", linewidth=1.3, alpha=0.9)
        if head_y_local is not None:
            ax.axhline(head_y_local, color="#FACC15", linestyle=":", linewidth=1.2, alpha=0.85)
        ax.set_xticks([])
        ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_color("#334155")
            sp.set_linewidth(1.8)
        ax.set_title(
            f"F{p['frame']:03d} ({p['timestamp_s']:.3f}s) · {p['label']}",
            fontproperties=fp_b, fontsize=10.0, color="#F8FAFC", pad=6,
        )
        if p.get("note"):
            ax.set_xlabel(
                p["note"], fontproperties=fp, fontsize=8.8, color="#CBD5E1", labelpad=6,
                bbox=dict(boxstyle="round,pad=0.3", facecolor="#161C29", edgecolor="#475569", lw=0.9),
            )

    plt.subplots_adjust(left=0.03, right=0.97, top=0.89, bottom=0.05, wspace=0.08, hspace=0.26)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=160, facecolor="#0E121B")
    plt.close(fig)
    return out_path


def build_causal_chain_diagram(out_path: str | Path) -> Path:
    """Render the generic sprint biomechanics vicious-cycle diagram as a crisp high-DPI PNG."""
    fp, fp_b = load_cjk_fonts()
    fig, ax = plt.subplots(figsize=(14, 6.8), dpi=220, facecolor="#FFFFFF")
    ax.set_facecolor("#FFFFFF")
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 6.8)
    ax.axis("off")

    ax.text(7.0, 6.45, "高速跑常见生物力学恶性循环链（系统根因模型）",
            fontproperties=fp_b, fontsize=16, color="#0F172A", ha="center", va="center")
    ax.text(7.0, 6.08, "厚底软鞋与前倾探颈叠加踝足刚度不足，引发“过长后蹬 → 大半径拖腿 → 前甩制动”的闭环连锁反应",
            fontproperties=fp, fontsize=10.5, color="#475569", ha="center", va="center")

    nodes = [
        (0.55, 3.65, 3.85, 1.85, "01 · 装备与姿态起点",
         "厚底缓震鞋 + 躯干过倾/探颈",
         "• 厚软泡棉鞋底吸收反弹势能\n• 躯干过倾或前后俯仰晃动\n• 探颈前伸伴骨盆前倾锁死空间",
         "#1E3A8A", "#EFF6FF", "#1D4ED8"),
        (5.08, 3.65, 3.85, 1.85, "02 · 垂直支撑溃缩 (核心枢纽)",
         "踝足刚度不足 → GCT 拖长",
         "• 垂直支撑脚跟压实塌陷贴地\n• 支撑膝缓冲过深、重心下沉\n• 触地时间拉长，弹性势能漏损",
         "#B91C1C", "#FEF2F2", "#DC2626"),
        (9.60, 3.65, 3.85, 1.85, "03 · 末段代偿推离",
         "过度锁膝后蹬（后侧过长）",
         "• 支撑失弹迫使后段硬蹬补推力\n• 离地支撑膝接近完全锁直\n• 大腿后伸过深，拖慢离地时机",
         "#B45309", "#FFFBEB", "#D97706"),
        (9.60, 0.72, 3.85, 1.85, "04 · 早腾空回收受阻",
         "大半径低折叠拖腿",
         "• 离地后后腿仍大开直拖在身后\n• 转动惯量 I = ∑m·r² 显著增大\n• 摆动腿折回角速度滞后 33–50 ms",
         "#6D28D9", "#F5F3FF", "#7C3AED"),
        (5.08, 0.72, 3.85, 1.85, "05 · 前侧力学受限",
         "提膝不足 + 着地剪绞滞后",
         "• 前摆大腿峰值低于水平面\n• 着地瞬间摆动膝滞后支撑膝\n• 步频天花板被机械锁死",
         "#0F766E", "#F0FDFA", "#0D9488"),
        (0.55, 0.72, 3.85, 1.85, "06 · 末段制动与上肢代偿",
         "前甩小腿 Casting + 直臂甩摆",
         "• 落地前小腿主动前甩踢出\n• 脚落髋前过远产生水平刹车\n• 后摆手肘大幅甩直放大惯量",
         "#BE123C", "#FFF1F2", "#E11D48"),
    ]

    for (x, y, w, h, badge, title, body, bc, fc, bgc) in nodes:
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.06,rounding_size=0.14",
                                    linewidth=1.8, edgecolor=bc, facecolor=fc, zorder=2))
        ax.add_patch(FancyBboxPatch((x + 0.14, y + h - 0.36), 2.25, 0.27,
                                    boxstyle="round,pad=0.03,rounding_size=0.08",
                                    linewidth=0, facecolor=bgc, zorder=3))
        ax.text(x + 1.265, y + h - 0.225, badge, fontproperties=fp_b, fontsize=8.4,
                color="#FFFFFF", ha="center", va="center", zorder=4)
        ax.text(x + 0.16, y + h - 0.65, title, fontproperties=fp_b, fontsize=11.0,
                color="#0F172A", ha="left", va="center", zorder=4)
        ax.text(x + 0.16, y + 0.56, body, fontproperties=fp, fontsize=8.7,
                color="#334155", ha="left", va="center", linespacing=1.45, zorder=4)

    def _arrow(p1, p2, color="#334155", lw=2.2, rad=0.0, ls="-"):
        ax.add_patch(FancyArrowPatch(p1, p2, connectionstyle=f"arc3,rad={rad}",
                                     arrowstyle="-|>,head_length=8,head_width=5",
                                     color=color, linewidth=lw, linestyle=ls, zorder=5))

    _arrow((4.46, 4.58), (5.02, 4.58), color="#1E3A8A")
    _arrow((8.99, 4.58), (9.54, 4.58), color="#B91C1C")
    _arrow((11.52, 3.59), (11.52, 2.63), color="#B45309")
    _arrow((9.54, 1.65), (8.99, 1.65), color="#6D28D9")
    _arrow((5.02, 1.65), (4.46, 1.65), color="#0F766E")
    _arrow((3.45, 2.63), (5.55, 3.59), color="#DC2626", lw=2.4, rad=-0.12, ls="--")

    ax.text(4.78, 3.12, "增大水平制动与垂直冲击\n持续压垮踝足刚度（恶性闭环）",
            fontproperties=fp_b, fontsize=8.8, color="#B91C1C", ha="center", va="center",
            bbox=dict(boxstyle="round,pad=0.28", facecolor="#FEF2F2", edgecolor="#DC2626", lw=1.1), zorder=6)
    ax.text(7.0, 0.22, "破局总开关：Wicket 标志碟节奏跑（截断 03→06）+ 踝足刚度训练（重塑 02）+ 腘绳肌高速离心与薄底鞋过渡（消除 01 & 06）",
            fontproperties=fp_b, fontsize=9.5, color="#0F766E", ha="center", va="center",
            bbox=dict(boxstyle="round,pad=0.35", facecolor="#ECFDF5", edgecolor="#059669", lw=1.2))

    plt.tight_layout(pad=0.2)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=220, facecolor="#FFFFFF")
    plt.close(fig)
    return out_path
