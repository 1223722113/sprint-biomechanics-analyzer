"""Command-line interface for sprint-biomechanics-analyzer."""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

from .audio_gait import detect_footstep_peaks
from .detailed_docx_engine import audit_docx, build_detailed_word_from_markdown
from .kinematics import compute_frame_angles, compute_step_metrics
from .personal_docx_engine import build_personal_report
from .probe import extract_frames_and_audio, probe_video
from .track_and_stabilize import detect_active_window, make_contact_sheet, make_pixel_grid_crop
from .visualize import build_causal_chain_diagram


def _load_py_dict(py_path: str, var_name: str):
    spec = importlib.util.spec_from_file_location("cfg_mod", py_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, var_name)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="sprint-analyze",
        description="Fixed-camera 4K 60fps high-speed sprint biomechanics analysis & Word report toolkit.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_probe = sub.add_parser("probe", help="Inspect video/audio metadata via ffprobe")
    p_probe.add_argument("video", help="Path to input video file (.mp4/.mov)")

    p_ext = sub.add_parser("extract", help="Extract native 4K frames, timestamps.csv, and 48kHz audio.wav")
    p_ext.add_argument("video", help="Path to input video file")
    p_ext.add_argument("-o", "--out-dir", required=True, help="Output working directory")
    p_ext.add_argument("-q", "--quality", type=int, default=2, help="JPEG quality (2=highest, default 2)")

    p_trk = sub.add_parser("track", help="Detect active runner window and generate numbered contact sheet")
    p_trk.add_argument("frames_dir", help="Directory containing frame_0001.jpg ...")
    p_trk.add_argument("-o", "--out-dir", required=True, help="Output directory for detections.json and contact_sheet.jpg")
    p_trk.add_argument("--stride", type=int, default=2, help="Frame stride for contact sheet (default 2)")

    p_aud = sub.add_parser("audio", help="Detect footstep acoustic peaks and L/R impact asymmetry from WAV")
    p_aud.add_argument("wav", help="Path to extracted audio.wav")
    p_aud.add_argument("-o", "--out-json", required=True, help="Output JSON path")

    p_kin = sub.add_parser("kinematics", help="Compute standardized biomechanics angles & step metrics from JSON")
    p_kin.add_argument("input_json", help="Input JSON containing 'steps' and/or 'landmarks'")
    p_kin.add_argument("--fps", type=float, default=60.04, help="Video FPS (default 60.04)")
    p_kin.add_argument("--direction", type=int, default=1, choices=[-1, 1], help="Run direction: 1=L->R, -1=R->L")
    p_kin.add_argument("--horizon-deg", type=float, default=0.0, help="Track horizon tilt correction in degrees")
    p_kin.add_argument("-o", "--out-json", required=True, help="Output computed metrics JSON")

    p_grid = sub.add_parser("grid", help="Generate a 1:1 native-resolution pixel coordinate grid crop")
    p_grid.add_argument("frame", help="Path to frame_XXXX.jpg")
    p_grid.add_argument("--box", nargs=4, type=int, required=True, metavar=("X0", "Y0", "X1", "Y1"))
    p_grid.add_argument("--step", type=int, default=50, help="Grid line interval in pixels (default 50)")
    p_grid.add_argument("--title", default="", help="Optional bottom label")
    p_grid.add_argument("-o", "--out", required=True, help="Output image path")

    p_causal = sub.add_parser("causal-diagram", help="Render the generic sprint biomechanics causal chain diagram")
    p_causal.add_argument("-o", "--out", required=True, help="Output PNG path")

    p_det = sub.add_parser("build-detailed", help="Compile professional detailed Markdown + meta + figures into .docx")
    p_det.add_argument("--md", required=True, help="Path to detailed analysis Markdown file")
    p_det.add_argument("--meta", required=True, help="Path to Python file defining DETAILED_META dict")
    p_det.add_argument("--fig-dir", required=True, help="Directory containing overview/kinogram/diagnostics PNGs")
    p_det.add_argument("--prefix", required=True, help="Figure filename prefix (e.g. b2_v1)")
    p_det.add_argument("-o", "--out", required=True, help="Output .docx path")

    p_per = sub.add_parser("build-personal", help="Compile plain-language personal review & 8-week plan into .docx")
    p_per.add_argument("--cfg", required=True, help="Path to Python file defining PERSONAL_CFG dict")
    p_per.add_argument("-o", "--out", required=True, help="Output .docx path")

    p_aud_doc = sub.add_parser("audit-docx", help="Verify .docx embedded media count and zero raw Markdown/HTML leaks")
    p_aud_doc.add_argument("docx", help="Path to .docx file")

    args = parser.parse_args(argv)

    if args.command == "probe":
        print(json.dumps(probe_video(args.video), ensure_ascii=False, indent=2))
    elif args.command == "extract":
        meta = extract_frames_and_audio(args.video, args.out_dir, jpeg_quality=args.quality)
        print(json.dumps(meta, ensure_ascii=False, indent=2))
    elif args.command == "track":
        out_dir = Path(args.out_dir)
        det = detect_active_window(args.frames_dir, out_json=out_dir / "detections.json")
        if det["first_active_frame"] and det["last_active_frame"]:
            idxs = list(range(det["first_active_frame"], det["last_active_frame"] + 1, args.stride))
            make_contact_sheet(args.frames_dir, idxs, out_dir / "contact_sheet.jpg")
        print(json.dumps({k: v for k, v in det.items() if k != "detections"}, ensure_ascii=False, indent=2))
    elif args.command == "audio":
        res = detect_footstep_peaks(args.wav, out_json=args.out_json)
        print(json.dumps({k: v for k, v in res.items() if k != "events"}, ensure_ascii=False, indent=2))
    elif args.command == "kinematics":
        raw = json.loads(Path(args.input_json).read_text(encoding="utf-8"))
        out = {}
        if "steps" in raw:
            out["step_metrics"] = compute_step_metrics(raw["steps"], fps=args.fps)
        if "landmarks" in raw:
            out["frame_angles"] = {
                k: compute_frame_angles(v, direction=args.direction, horizon_deg=args.horizon_deg)
                for k, v in raw["landmarks"].items()
            }
        Path(args.out_json).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(out, ensure_ascii=False, indent=2))
    elif args.command == "grid":
        make_pixel_grid_crop(args.frame, tuple(args.box), args.out, grid_step=args.step, title=args.title)
        print(f"Saved pixel grid crop: {args.out}")
    elif args.command == "causal-diagram":
        build_causal_chain_diagram(args.out)
        print(f"Saved causal diagram: {args.out}")
    elif args.command == "build-detailed":
        meta = _load_py_dict(args.meta, "DETAILED_META")
        fig_dir = Path(args.fig_dir)
        fig_map = [
            (f"{args.prefix}_overview.png", str(fig_dir / f"{args.prefix}_overview.png"), "图 1：全景轨迹与运动学/声学总览图"),
            (f"{args.prefix}_kinogram.png", str(fig_dir / f"{args.prefix}_kinogram.png"), "图 2：完整双侧步态周期 4K 高清序列图"),
            (f"{args.prefix}_diagnostics.png", str(fig_dir / f"{args.prefix}_diagnostics.png"), "图 3：关键技术瞬间 4K 解剖诊断图谱"),
        ]
        out = build_detailed_word_from_markdown(args.md, meta, fig_map, args.out)
        print(json.dumps(audit_docx(out), ensure_ascii=False, indent=2))
    elif args.command == "build-personal":
        cfg = _load_py_dict(args.cfg, "PERSONAL_CFG")
        out = build_personal_report(cfg, args.out)
        print(json.dumps(audit_docx(out), ensure_ascii=False, indent=2))
    elif args.command == "audit-docx":
        print(json.dumps(audit_docx(args.docx), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
