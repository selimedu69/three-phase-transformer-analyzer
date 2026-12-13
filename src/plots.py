"""Matplotlib chart builders for efficiency, VR%, and PFC comparison."""

import numpy as np
from src.calculations import calc_efficiency, calc_vr_curve


# Draw efficiency curves and return operating point artist
def draw_efficiency_plot(fig, params, op):
    x_grid = np.linspace(0.03, 1.25, 200)
    fig.clear()
    ax = fig.add_subplot(111)
    for label, pf_val, ls in [
        ("PF = 1.00", 1.0, "-"),
        ("PF = 0.90", 0.9, "--"),
        ("PF = 0.80", 0.8, "-."),
        ("PF = 0.70", 0.7, ":"),
    ]:
        ax.plot(x_grid * 100, calc_efficiency(x_grid, pf_val, params), linestyle=ls, lw=1.9, label=label)
    ax.axvline(params["x_max"] * 100, color="gray", linestyle="--", lw=1.0, label=f"x_max = {params['x_max']*100:.1f}%")
    dot = ax.scatter([op["x"] * 100], [op["eta_pct"]], color="crimson", s=65, zorder=6, label="Operating Point")
    ax.set_title(f"Efficiency vs. Load Factor ({params['connection']} / {params['vector_group']})", fontweight="bold")
    ax.set_xlabel("Load Factor [%]")
    ax.set_ylabel("Efficiency [%]")
    ax.set_xlim(0, 125)
    min_eff = float(calc_efficiency(0.10, 0.70, params))
    ax.set_ylim(max(0.0, min(85.0, min_eff - 3.0)), 100.0)
    ax.grid(True, alpha=0.35)
    ax.legend(loc="lower right", fontsize=8.5)
    fig.tight_layout()
    return dot


# Draw VR% curves and return operating point artist
def draw_vr_plot(fig, params, op):
    x_grid = np.linspace(0.03, 1.25, 200)
    fig.clear()
    ax = fig.add_subplot(111)
    for label, pf_val, lag, ls in [
        ("PF = 0.70 Lag", 0.70, True, ":"),
        ("PF = 0.80 Lag", 0.80, True, "-."),
        ("PF = 0.90 Lag", 0.90, True, "--"),
        ("PF = 1.00 Unity", 1.00, True, "-"),
        ("PF = 0.90 Lead", 0.90, False, (0, (3, 1, 1, 1))),
    ]:
        ax.plot(x_grid * 100, calc_vr_curve(x_grid, pf_val, lag, params), linestyle=ls, lw=1.9, label=label)
    ax.axhline(5.0, color="crimson", linestyle="--", lw=1.2, label="±5% Grid Limit")
    ax.axhline(-5.0, color="crimson", linestyle="--", lw=1.2)
    ax.axhline(0.0, color="black", lw=0.7)
    dot = ax.scatter([op["x"] * 100], [op["VR_exact"]], color="crimson", s=65, zorder=6, label="Operating Point")
    ax.set_title(f"Exact Phasor Voltage Regulation ({params['connection']} / {params['vector_group']})", fontweight="bold")
    ax.set_xlabel("Load Factor [%]")
    ax.set_ylabel("Voltage Regulation VR [%]")
    ax.set_xlim(0, 125)
    ax.grid(True, alpha=0.35)
    ax.legend(loc="upper left", fontsize=8.5)
    fig.tight_layout()
    return dot


# Draw before vs. after PFC bar charts
def draw_pfc_plot(fig, pfc):
    fig.clear()
    ax1 = fig.add_subplot(121)
    ax2 = fig.add_subplot(122)
    b, a = pfc["before"], pfc["after"]
    labels = [f"Before\n(PF={b['pf']:.2f})", f"After PFC\n(PF={a['pf']:.2f})"]

    vr_vals = [b["VR_exact"], a["VR_exact"]]
    bars1 = ax1.bar(labels, vr_vals, color=["#b83a3a", "#2e7d32"], width=0.5, edgecolor="black")
    ax1.axhline(5.0, color="black", linestyle="--", lw=1.0, label="5% Limit")
    for bar, val in zip(bars1, vr_vals):
        y_pos = val + 0.15 if val >= 0 else val - 0.35
        ax1.text(bar.get_x() + bar.get_width() / 2, y_pos, f"{val:.2f}%", ha="center", fontweight="bold")
    ax1.set_title("Voltage Regulation", fontweight="bold")
    ax1.set_ylabel("VR [%]")
    ax1.set_ylim(min(0, min(vr_vals) - 1), max(5.8, max(vr_vals) + 1.2))
    ax1.grid(True, axis="y", alpha=0.35)
    ax1.legend(loc="upper right", fontsize=8)

    pcu_vals = [b["P_cu_W"], a["P_cu_W"]]
    bars2 = ax2.bar(labels, pcu_vals, color=["#b83a3a", "#2e7d32"], width=0.5, edgecolor="black")
    for bar, val in zip(bars2, pcu_vals):
        ax2.text(bar.get_x() + bar.get_width() / 2, val + max(pcu_vals) * 0.03, f"{val:.0f} W", ha="center", fontweight="bold")
    ax2.set_title("Copper Loss (P_cu)", fontweight="bold")
    ax2.set_ylabel("Copper Loss [W]")
    ax2.set_ylim(0, max(pcu_vals) * 1.2 + 100)
    ax2.grid(True, axis="y", alpha=0.35)

    fig.suptitle(f"Power Factor Correction (Q_cap = {pfc['Q_cap_kVAr']:.1f} kVAr)", fontweight="bold")
    fig.tight_layout()
