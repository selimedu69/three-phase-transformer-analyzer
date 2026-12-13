"""Core electrical engineering calculations for 3-phase distribution transformers."""

import math
import numpy as np


# Extract per-phase LV equivalent circuit from OC/SC tests
def compute_equivalent_circuit(s_kva, v1_line, v2_line, p_oc_w, i_oc_a, p_sc_w, uk_pct, connection):
    if s_kva <= 0 or v1_line <= 0 or v2_line <= 0 or uk_pct <= 0:
        raise ValueError("Ratings (S, V1, V2, uk%) must be positive numbers.")
    if p_oc_w < 0 or p_sc_w <= 0 or i_oc_a <= 0:
        raise ValueError("Test data (P_oc >= 0, P_sc > 0, I_oc > 0) must be valid.")

    # Per-phase Y-equivalent base values
    s_total = s_kva * 1e3
    s_ph = s_total / 3.0
    v2_ph = v2_line / math.sqrt(3.0)
    i2_fl = s_ph / v2_ph

    # Connection winding voltages, currents, turns ratio
    i1_line_fl = s_total / (math.sqrt(3.0) * v1_line)
    v1_actual_ph = v1_line if connection.startswith("D-") else v1_line / math.sqrt(3.0)
    i1_actual_ph = i1_line_fl / math.sqrt(3.0) if connection.startswith("D-") else i1_line_fl
    v2_actual_ph = v2_line if connection.endswith("-D") else v2_line / math.sqrt(3.0)
    i2_actual_ph = i2_fl / math.sqrt(3.0) if connection.endswith("-D") else i2_fl
    turns_ratio = v1_actual_ph / v2_actual_ph

    # Vector group and phase shift lookup
    vector_map = {
        "D-Y": ("Dyn11", "+30° (LV leads HV)"),
        "Y-Y": ("Yy0",   "0° (In phase)"),
        "D-D": ("Dd0",   "0° (In phase)"),
        "Y-D": ("Yd1",   "-30° (LV lags HV)"),
    }
    vector_group, phase_shift = vector_map.get(connection, ("Custom", "0°"))
    delta_sec_factor = 3.0 if connection.endswith("-D") else 1.0  # Delta impedance is 3x Y

    # Open-circuit branch (Rc, Xm)
    p_oc_ph = p_oc_w / 3.0
    r_c = (v2_ph ** 2) / p_oc_ph if p_oc_ph > 0 else float("inf")
    i_c = v2_ph / r_c if r_c != float("inf") else 0.0
    if i_c > i_oc_a:
        raise ValueError(
            f"Invalid OC test data: core-loss current I_c ({i_c:.2f} A) exceeds "
            f"no-load current I_oc ({i_oc_a:.2f} A). Increase I_oc or decrease P_oc."
        )
    i_m = math.sqrt(max(i_oc_a ** 2 - i_c ** 2, 1e-12))
    x_m = v2_ph / i_m

    # Short-circuit impedance (Req, Xeq)
    p_sc_ph = p_sc_w / 3.0
    z_base_lv = v2_ph / i2_fl
    z_eq = (uk_pct / 100.0) * z_base_lv
    r_eq = p_sc_ph / (i2_fl ** 2)
    if r_eq >= z_eq:
        raise ValueError(
            f"Invalid SC test data: R_eq ({r_eq:.5f} Ohm) >= Z_eq ({z_eq:.5f} Ohm). "
            "Increase uk% or decrease P_sc."
        )
    x_eq = math.sqrt(z_eq ** 2 - r_eq ** 2)
    x_max = math.sqrt(p_oc_w / p_sc_w)  # Maximum efficiency load fraction

    return {
        "S_total": s_total,
        "S_kVA": s_kva,
        "V1_line": v1_line,
        "V2_line": v2_line,
        "V2_ph": v2_ph,
        "I2_fl": i2_fl,
        "turns_ratio": turns_ratio,
        "connection": connection,
        "vector_group": vector_group,
        "phase_shift": phase_shift,
        "V1_w_ph": v1_actual_ph,
        "I1_w_ph": i1_actual_ph,
        "I1_line_fl": i1_line_fl,
        "V2_w_ph": v2_actual_ph,
        "I2_w_ph": i2_actual_ph,
        "R_eq_w": r_eq * delta_sec_factor,
        "X_eq_w": x_eq * delta_sec_factor,
        "P_oc": p_oc_w,
        "P_sc": p_sc_w,
        "uk_pct": uk_pct,
        "R_c": r_c,
        "X_m": x_m,
        "R_eq": r_eq,
        "X_eq": x_eq,
        "Z_eq": z_eq,
        "R_pu": r_eq / z_base_lv,
        "X_pu": x_eq / z_base_lv,
        "x_max": x_max,
    }


# Calculate 3-phase efficiency [%]
def calc_efficiency(x, pf, params):
    p_out = x * params["S_total"] * pf
    p_loss = params["P_oc"] + (x ** 2) * params["P_sc"]
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(p_out > 0, (p_out / (p_out + p_loss)) * 100.0, 0.0)


# Exact phasor & approximate analysis at operating point
def calc_operating_point(x, pf, lagging, params):
    if not (0 < pf <= 1.0):
        raise ValueError("Power factor (pf) must be between 0 and 1.")
    if not (0.01 <= x <= 2.0):
        raise ValueError("Load factor must be between 1% and 200%.")

    # Build current and impedance phasors
    v2 = params["V2_ph"]
    i2_mag = x * params["I2_fl"]
    phi = math.acos(pf)
    i_angle_rad = -phi if lagging else +phi
    i2_phasor = i2_mag * (math.cos(i_angle_rad) + 1j * math.sin(i_angle_rad))
    z_eq = complex(params["R_eq"], params["X_eq"])

    # No-load secondary voltage phasor
    v2_nl_phasor = v2 + i2_phasor * z_eq
    v2_nl_mag = abs(v2_nl_phasor)
    v2_nl_deg = math.degrees(np.angle(v2_nl_phasor))

    # Exact vs. approximate voltage regulation
    vr_exact = ((v2_nl_mag - v2) / v2) * 100.0
    sin_phi = math.sqrt(max(0.0, 1.0 - pf ** 2))
    sign = +1.0 if lagging else -1.0
    vr_approx = x * (params["R_pu"] * pf + sign * params["X_pu"] * sin_phi) * 100.0

    # Output power, losses, and efficiency
    p_out = x * params["S_total"] * pf
    p_cu = (x ** 2) * params["P_sc"]
    p_core = params["P_oc"]
    eta = (p_out / (p_out + p_cu + p_core)) * 100.0

    return {
        "x": x,
        "pf": pf,
        "lagging": lagging,
        "I2_mag": i2_mag,
        "I2_deg": math.degrees(i_angle_rad),
        "V2_nl_ph": v2_nl_mag,
        "V2_nl_line": v2_nl_mag * math.sqrt(3.0),
        "V2_nl_deg": v2_nl_deg,
        "VR_exact": vr_exact,
        "VR_approx": vr_approx,
        "P_out_W": p_out,
        "P_cu_W": p_cu,
        "P_core_W": p_core,
        "eta_pct": eta,
    }


# Vectorized exact phasor VR% curve
def calc_vr_curve(x_arr, pf, lagging, params):
    v2 = params["V2_ph"]
    i2_mag = x_arr * params["I2_fl"]
    phi = math.acos(pf)
    angle = -phi if lagging else +phi
    i2_phasor = i2_mag * (math.cos(angle) + 1j * math.sin(angle))
    z_eq = params["R_eq"] + 1j * params["X_eq"]
    v2_nl_mag = np.abs(v2 + i2_phasor * z_eq)
    return ((v2_nl_mag - v2) / v2) * 100.0


# Compute 24-hour all-day efficiency
def calc_all_day_efficiency(params):
    schedule = [
        ("00:00-06:00", 6, 0.25, 0.90),
        ("06:00-09:00", 3, 0.60, 0.85),
        ("09:00-17:00", 8, 0.80, 0.82),
        ("17:00-21:00", 4, 1.05, 0.78),
        ("21:00-24:00", 3, 0.45, 0.88),
    ]
    e_out = sum((x * params["S_total"] * pf * h) / 1000.0 for _, h, x, pf in schedule)
    e_cu = sum(((x ** 2) * params["P_sc"] * h) / 1000.0 for _, h, x, _ in schedule)
    e_core = (params["P_oc"] * 24.0) / 1000.0
    eta_24h = (e_out / (e_out + e_core + e_cu)) * 100.0
    return e_out, e_core, e_cu, eta_24h


# Evaluate capacitor bank power factor correction
def evaluate_pfc(op, target_pf, params):
    p_kw = op["P_out_W"] / 1000.0
    if not op["lagging"] or op["pf"] >= target_pf:
        return {
            "applicable": False,
            "Q_cap_kVAr": 0.0,
            "before": op,
            "after": op,
            "cu_saving_pct": 0.0,
        }

    # Required reactive power Q_c [kVAr]
    phi1 = math.acos(op["pf"])
    phi2 = math.acos(target_pf)
    q_cap = p_kw * (math.tan(phi1) - math.tan(phi2))

    # Recalculate operating point after compensation
    x_after = (op["P_out_W"] / target_pf) / params["S_total"]
    op_after = calc_operating_point(x_after, target_pf, True, params)
    cu_saving = (1.0 - op_after["P_cu_W"] / op["P_cu_W"]) * 100.0

    return {
        "applicable": True,
        "Q_cap_kVAr": q_cap,
        "before": op,
        "after": op_after,
        "cu_saving_pct": cu_saving,
    }
