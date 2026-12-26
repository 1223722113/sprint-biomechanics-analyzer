"""Dual-band 48kHz stereo audio footstep impact detector and L/R asymmetry analyzer."""

from __future__ import annotations

import json
import wave
from pathlib import Path
from typing import Any

import numpy as np


def load_wav(wav_path: str | Path) -> tuple[int, np.ndarray]:
    """Load 16-bit PCM WAV file into float32 numpy array of shape (N, channels)."""
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        n_ch = wf.getnchannels()
        n_frames = wf.getnframes()
        raw = wf.readframes(n_frames)
    data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if n_ch > 1:
        data = data.reshape(-1, n_ch)
    else:
        data = data.reshape(-1, 1)
    return sr, data


def bandpass_fft(signal: np.ndarray, sr: int, low_hz: float, high_hz: float) -> np.ndarray:
    """Zero-phase FFT bandpass filter using pure NumPy (no SciPy required)."""
    n = len(signal)
    freqs = np.fft.rfftfreq(n, d=1.0 / sr)
    spec = np.fft.rfft(signal)
    mask = (freqs >= low_hz) & (freqs <= high_hz)
    return np.fft.irfft(spec * mask, n=n)


def detect_footstep_peaks(
    wav_path: str | Path,
    low_hz: float = 350.0,
    high_hz: float = 4500.0,
    high_band_hz: float = 1500.0,
    min_step_ms: float = 180.0,
    threshold_sigma: float = 4.0,
    rel_peak_floor: float = 0.18,
    out_json: str | Path | None = None,
) -> dict[str, Any]:
    """Detect footstep acoustic transients, stereo pan, RMS amplitude, and step intervals."""
    sr, stereo = load_wav(wav_path)
    mono = stereo.mean(axis=1)

    bp_full = bandpass_fft(mono, sr, low_hz, high_hz)
    bp_high = bandpass_fft(mono, sr, high_band_hz, high_hz)

    win = max(1, int(sr * 0.012))  # 12 ms RMS envelope
    kernel = np.ones(win, dtype=np.float32) / win
    env_full = np.sqrt(np.convolve(bp_full ** 2, kernel, mode="same") + 1e-12)
    env_high = np.sqrt(np.convolve(bp_high ** 2, kernel, mode="same") + 1e-12)

    med = float(np.median(env_full))
    mad = float(np.median(np.abs(env_full - med))) * 1.4826 + 1e-9
    thresh = max(med + threshold_sigma * mad, med + rel_peak_floor * (float(np.max(env_full)) - med))

    min_dist = int(sr * (min_step_ms / 1000.0))
    peaks: list[int] = []
    i = 1
    n = len(env_full) - 1
    while i < n:
        if env_full[i] >= thresh and env_full[i] >= env_full[i - 1] and env_full[i] >= env_full[i + 1]:
            if not peaks or (i - peaks[-1]) >= min_dist:
                peaks.append(i)
            elif env_full[i] > env_full[peaks[-1]]:
                peaks[-1] = i
        i += 1

    events = []
    half_w = int(sr * 0.015)
    for idx, p in enumerate(peaks, start=1):
        s0, s1 = max(0, p - half_w), min(len(mono), p + half_w)
        rms_full = float(np.sqrt(np.mean(bp_full[s0:s1] ** 2)))
        rms_high = float(np.sqrt(np.mean(bp_high[s0:s1] ** 2)))
        pan = 0.0
        if stereo.shape[1] >= 2:
            l_rms = float(np.sqrt(np.mean(stereo[s0:s1, 0] ** 2)))
            r_rms = float(np.sqrt(np.mean(stereo[s0:s1, 1] ** 2)))
            pan = (r_rms - l_rms) / (r_rms + l_rms + 1e-9)
        t_s = p / sr
        dt_ms = (t_s - peaks[idx - 2] / sr) * 1000.0 if idx > 1 else None
        events.append({
            "peak_idx": idx,
            "time_s": round(t_s, 4),
            "interval_ms": round(dt_ms, 1) if dt_ms is not None else None,
            "inst_freq_hz": round(1000.0 / dt_ms, 2) if (dt_ms and dt_ms > 0) else None,
            "rms_full": round(rms_full, 6),
            "rms_high": round(rms_high, 6),
            "stereo_pan": round(pan, 3),
        })

    # Alternate-step (odd vs even) asymmetry summary
    odd_rms = [e["rms_high"] for e in events[::2]]
    even_rms = [e["rms_high"] for e in events[1::2]]
    odd_mean = float(np.mean(odd_rms)) if odd_rms else 0.0
    even_mean = float(np.mean(even_rms)) if even_rms else 0.0
    ratio = (max(odd_mean, even_mean) / (min(odd_mean, even_mean) + 1e-12)) if (odd_mean and even_mean) else 1.0
    db_diff = float(20.0 * np.log10(ratio)) if ratio > 0 else 0.0

    valid_intervals = [e["interval_ms"] for e in events if e["interval_ms"] and 180 <= e["interval_ms"] <= 350]
    result = {
        "sample_rate": sr,
        "channels": int(stereo.shape[1]),
        "duration_s": round(len(mono) / sr, 4),
        "peak_count": len(events),
        "mean_interval_ms": round(float(np.mean(valid_intervals)), 2) if valid_intervals else None,
        "mean_cadence_hz": round(1000.0 / float(np.mean(valid_intervals)), 2) if valid_intervals else None,
        "odd_high_rms_mean": round(odd_mean, 6),
        "even_high_rms_mean": round(even_mean, 6),
        "asymmetry_ratio": round(ratio, 2),
        "asymmetry_db": round(db_diff, 2),
        "events": events,
    }

    if out_json:
        out_path = Path(out_json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result
