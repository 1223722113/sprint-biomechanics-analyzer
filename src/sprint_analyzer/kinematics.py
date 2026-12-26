"""Unified sprint biomechanics kinematics calculator (60fps+ sagittal-plane conventions)."""

from __future__ import annotations

import math
from typing import Any


def angle_from_vertical_up(p_base: tuple[float, float], p_top: tuple[float, float], direction: int = 1) -> float:
    """Angle in degrees relative to vertical-up (0 deg). Forward lean in run direction is positive."""
    dx = (p_top[0] - p_base[0]) * direction
    dy = p_base[1] - p_top[1]  # image y grows downward
    return math.degrees(math.atan2(dx, dy))


def angle_from_vertical_down(p_prox: tuple[float, float], p_dist: tuple[float, float], direction: int = 1) -> float:
    """
    Angle in degrees relative to vertical-down (0 deg).
    Distal joint ahead of proximal joint (in run direction) is positive (+90 deg = horizontal forward).
    Behind is negative.
    """
    dx = (p_dist[0] - p_prox[0]) * direction
    dy = p_dist[1] - p_prox[1]  # positive downward
    return math.degrees(math.atan2(dx, dy))


def interior_joint_angle(
    p_a: tuple[float, float],
    p_vertex: tuple[float, float],
    p_c: tuple[float, float],
) -> float:
    """Interior anatomical joint angle in degrees (180 deg = fully extended)."""
    v1 = (p_a[0] - p_vertex[0], p_a[1] - p_vertex[1])
    v2 = (p_c[0] - p_vertex[0], p_c[1] - p_vertex[1])
    n1 = math.hypot(*v1)
    n2 = math.hypot(*v2)
    if n1 == 0 or n2 == 0:
        return 0.0
    cos_val = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)))
    return math.degrees(math.acos(cos_val))


def shoe_pitch_deg(heel: tuple[float, float], toe: tuple[float, float], direction: int = 1) -> float:
    """
    Shoe sole pitch relative to horizontal (0 deg = flat on track).
    Positive = forefoot lower than heel (forefoot strike); negative = heel lower than toe (heel strike).
    """
    dx = (toe[0] - heel[0]) * direction
    dy = toe[1] - heel[1]  # positive when toe y > heel y (forefoot lower in image coordinates)
    return math.degrees(math.atan2(dy, dx))


def compute_frame_angles(landmarks: dict[str, list[float]], direction: int = 1, horizon_deg: float = 0.0) -> dict[str, float]:
    """
    Compute standardized biomechanical angles from 2D pixel landmarks for a single frame.
    Optional keys supported: ear, shoulder, hip, st_knee, st_ankle, st_heel, st_toe,
    sw_knee, sw_ankle, f_shoulder, f_elbow, f_wrist, b_shoulder, b_elbow, b_wrist.
    """
    out: dict[str, float] = {}
    pts = {k: (float(v[0]), float(v[1])) for k, v in landmarks.items() if isinstance(v, (list, tuple)) and len(v) == 2}

    if "hip" in pts and "shoulder" in pts:
        out["trunk_lean_deg"] = round(angle_from_vertical_up(pts["hip"], pts["shoulder"], direction) - horizon_deg, 1)
    if "shoulder" in pts and "ear" in pts:
        out["neck_forward_deg"] = round(angle_from_vertical_up(pts["shoulder"], pts["ear"], direction) - horizon_deg, 1)
    if "hip" in pts and "st_knee" in pts:
        out["st_thigh_deg"] = round(angle_from_vertical_down(pts["hip"], pts["st_knee"], direction) - horizon_deg, 1)
    if "st_knee" in pts and "st_ankle" in pts:
        out["st_shin_deg"] = round(angle_from_vertical_down(pts["st_knee"], pts["st_ankle"], direction) - horizon_deg, 1)
    if "hip" in pts and "st_knee" in pts and "st_ankle" in pts:
        out["st_knee_deg"] = round(interior_joint_angle(pts["hip"], pts["st_knee"], pts["st_ankle"]), 1)
    if "st_heel" in pts and "st_toe" in pts:
        out["shoe_pitch_deg"] = round(shoe_pitch_deg(pts["st_heel"], pts["st_toe"], direction) - horizon_deg, 1)
    if "hip" in pts and "st_ankle" in pts:
        out["ankle_ahead_hip_px"] = round((pts["st_ankle"][0] - pts["hip"][0]) * direction, 1)
    if "hip" in pts and "sw_knee" in pts:
        out["sw_thigh_deg"] = round(angle_from_vertical_down(pts["hip"], pts["sw_knee"], direction) - horizon_deg, 1)
    if "sw_knee" in pts and "sw_ankle" in pts:
        out["sw_shin_deg"] = round(angle_from_vertical_down(pts["sw_knee"], pts["sw_ankle"], direction) - horizon_deg, 1)
    if "hip" in pts and "sw_knee" in pts and "sw_ankle" in pts:
        out["sw_knee_deg"] = round(interior_joint_angle(pts["hip"], pts["sw_knee"], pts["sw_ankle"]), 1)
    if "sw_knee" in pts and "st_knee" in pts:
        out["sw_knee_vs_st_knee_px"] = round((pts["sw_knee"][0] - pts["st_knee"][0]) * direction, 1)
    if "f_shoulder" in pts and "f_elbow" in pts and "f_wrist" in pts:
        out["front_elbow_deg"] = round(interior_joint_angle(pts["f_shoulder"], pts["f_elbow"], pts["f_wrist"]), 1)
    if "b_shoulder" in pts and "b_elbow" in pts and "b_wrist" in pts:
        out["back_elbow_deg"] = round(interior_joint_angle(pts["b_shoulder"], pts["b_elbow"], pts["b_wrist"]), 1)
    return out


def compute_step_metrics(steps: list[dict[str, Any]], fps: float = 60.04) -> dict[str, Any]:
    """
    Compute per-step and summary spatio-temporal metrics from a list of step dicts:
    each step has keys: step, leg ('L'/'R'), td_frame, to_frame, foot_x (stabilized px).
    """
    dt_ms = 1000.0 / fps
    enriched = []
    for idx, st in enumerate(steps):
        n_contact = st["to_frame"] - st["td_frame"]
        gct_ms = n_contact * dt_ms
        ft_ms = None
        step_time_ms = None
        step_freq_hz = None
        duty_pct = None
        step_len_px = None
        vel_px_s = None

        if idx + 1 < len(steps):
            nxt = steps[idx + 1]
            n_flight = nxt["td_frame"] - st["to_frame"]
            ft_ms = n_flight * dt_ms
            step_time_ms = (nxt["td_frame"] - st["td_frame"]) * dt_ms
            step_freq_hz = 1000.0 / step_time_ms if step_time_ms > 0 else None
            duty_pct = (gct_ms / step_time_ms) * 100.0 if step_time_ms > 0 else None
            if "foot_x" in st and "foot_x" in nxt:
                step_len_px = abs(nxt["foot_x"] - st["foot_x"])
                vel_px_s = step_len_px / (step_time_ms / 1000.0) if step_time_ms > 0 else None

        enriched.append({
            **st,
            "contact_frames": n_contact,
            "gct_ms": round(gct_ms, 1),
            "ft_ms": round(ft_ms, 1) if ft_ms is not None else None,
            "step_time_ms": round(step_time_ms, 1) if step_time_ms is not None else None,
            "step_freq_hz": round(step_freq_hz, 2) if step_freq_hz is not None else None,
            "duty_factor_pct": round(duty_pct, 1) if duty_pct is not None else None,
            "step_len_px": round(step_len_px, 1) if step_len_px is not None else None,
            "vel_px_s": round(vel_px_s, 1) if vel_px_s is not None else None,
        })

    def _avg(vals: list[float]) -> float | None:
        return round(sum(vals) / len(vals), 2) if vals else None

    l_steps = [e for e in enriched if e["leg"].upper() == "L"]
    r_steps = [e for e in enriched if e["leg"].upper() == "R"]

    return {
        "fps": fps,
        "frame_dt_ms": round(dt_ms, 3),
        "uncertainty_ms": round(dt_ms, 1),
        "mean_gct_ms": _avg([e["gct_ms"] for e in enriched]),
        "mean_ft_ms": _avg([e["ft_ms"] for e in enriched if e["ft_ms"] is not None]),
        "mean_freq_hz": _avg([e["step_freq_hz"] for e in enriched if e["step_freq_hz"] is not None]),
        "mean_duty_pct": _avg([e["duty_factor_pct"] for e in enriched if e["duty_factor_pct"] is not None]),
        "mean_step_len_px": _avg([e["step_len_px"] for e in enriched if e["step_len_px"] is not None]),
        "mean_vel_px_s": _avg([e["vel_px_s"] for e in enriched if e["vel_px_s"] is not None]),
        "left_mean_gct_ms": _avg([e["gct_ms"] for e in l_steps]),
        "right_mean_gct_ms": _avg([e["gct_ms"] for e in r_steps]),
        "left_mean_vel_px_s": _avg([e["vel_px_s"] for e in l_steps if e["vel_px_s"] is not None]),
        "right_mean_vel_px_s": _avg([e["vel_px_s"] for e in r_steps if e["vel_px_s"] is not None]),
        "steps": enriched,
    }
