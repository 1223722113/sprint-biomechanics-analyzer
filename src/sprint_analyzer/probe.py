"""Video/audio metadata probing and lossless 4K 60fps frame extraction via ffprobe/ffmpeg."""

from __future__ import annotations

import csv
import json
import os
import subprocess
from pathlib import Path
from typing import Any


def probe_video(video_path: str | Path) -> dict[str, Any]:
    """Return structured video and audio stream metadata using ffprobe."""
    video_path = str(video_path)
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_format",
        "-show_streams",
        "-of", "json",
        video_path,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    raw = json.loads(res.stdout)

    v_stream = next((s for s in raw.get("streams", []) if s.get("codec_type") == "video"), {})
    a_stream = next((s for s in raw.get("streams", []) if s.get("codec_type") == "audio"), {})
    fmt = raw.get("format", {})

    def _parse_rate(rate_str: str | None) -> float:
        if not rate_str:
            return 0.0
        if "/" in rate_str:
            num, den = rate_str.split("/", 1)
            return float(num) / float(den) if float(den) != 0 else 0.0
        return float(rate_str)

    return {
        "file": os.path.basename(video_path),
        "width": int(v_stream.get("width", 0)),
        "height": int(v_stream.get("height", 0)),
        "codec": v_stream.get("codec_name", ""),
        "r_fps": round(_parse_rate(v_stream.get("r_frame_rate")), 4),
        "avg_fps": round(_parse_rate(v_stream.get("avg_frame_rate")), 4),
        "nb_frames": int(v_stream.get("nb_frames", 0) or 0),
        "duration_s": round(float(v_stream.get("duration") or fmt.get("duration") or 0.0), 6),
        "bit_rate": int(v_stream.get("bit_rate") or fmt.get("bit_rate") or 0),
        "audio_codec": a_stream.get("codec_name", ""),
        "audio_sample_rate": int(a_stream.get("sample_rate", 0) or 0),
        "audio_channels": int(a_stream.get("channels", 0) or 0),
    }


def export_frame_timestamps(video_path: str | Path, out_csv: str | Path) -> list[float]:
    """Export exact 1-indexed frame PTS timestamps (seconds) via ffprobe."""
    cmd = [
        "ffprobe",
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "frame=best_effort_timestamp_time",
        "-of", "csv=p=0",
        str(video_path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    times = [float(line.strip()) for line in res.stdout.splitlines() if line.strip()]

    out_csv = Path(out_csv)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["frame_idx", "timestamp_s", "dt_ms"])
        for idx, t in enumerate(times, start=1):
            dt_ms = (t - times[idx - 2]) * 1000.0 if idx > 1 else 0.0
            w.writerow([idx, f"{t:.6f}", f"{dt_ms:.3f}"])
    return times


def extract_frames_and_audio(
    video_path: str | Path,
    work_dir: str | Path,
    jpeg_quality: int = 2,
    extract_audio: bool = True,
) -> dict[str, Any]:
    """Extract all native CFR/VFR frames (-vsync 0) and 48kHz stereo WAV audio."""
    work_dir = Path(work_dir)
    frames_dir = work_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)

    meta = probe_video(video_path)
    ts_csv = work_dir / "timestamps.csv"
    times = export_frame_timestamps(video_path, ts_csv)

    frame_pattern = str(frames_dir / "frame_%04d.jpg")
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(video_path),
            "-vsync", "0",
            "-q:v", str(jpeg_quality),
            frame_pattern,
        ],
        check=True,
    )

    audio_wav = None
    if extract_audio and meta["audio_channels"] > 0:
        audio_wav = work_dir / "audio.wav"
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-i", str(video_path),
                "-vn", "-acodec", "pcm_s16le",
                "-ar", str(meta["audio_sample_rate"] or 48000),
                str(audio_wav),
            ],
            check=True,
        )

    meta["extracted_frames"] = len(list(frames_dir.glob("frame_*.jpg")))
    meta["timestamps_csv"] = str(ts_csv)
    meta["frames_dir"] = str(frames_dir)
    meta["audio_wav"] = str(audio_wav) if audio_wav else None
    meta["dt_ms_mean"] = (
        round((times[-1] - times[0]) * 1000.0 / (len(times) - 1), 3) if len(times) > 1 else 0.0
    )

    with (work_dir / "metadata.json").open("w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    return meta
