"""Interactive Tkinter GUI for 3-phase distribution transformer analysis."""

import os
import sys
from matplotlib.figure import Figure

# Load Tkinter GUI backend
try:
    import tkinter as tk
    from tkinter import ttk, messagebox
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
except ImportError as exc:
    print(
        "[Error] Tkinter is not available in this Python installation.\n"
        "On macOS (Homebrew), install it with:  brew install python-tk\n"
        f"Details: {exc}"
    )
    sys.exit(1)

from src.calculations import (
    calc_all_day_efficiency,
    calc_operating_point,
    compute_equivalent_circuit,
    evaluate_pfc,
)
from src.plots import draw_efficiency_plot, draw_pfc_plot, draw_vr_plot


class ThreePhaseTransformerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("3-Phase Distribution Transformer — Efficiency & Voltage Regulation")
        self.geometry("1120x700")
        self.minsize(980, 620)

        # Default 250 kVA, 10 kV / 400 V transformer inputs
        self.conn_var = tk.StringVar(value="D-Y (Delta-Wye)")
        self.s_kva_var = tk.StringVar(value="250")
        self.v1_var = tk.StringVar(value="10000")
        self.v2_var = tk.StringVar(value="400")
        self.p_oc_var = tk.StringVar(value="425")
        self.i_oc_var = tk.StringVar(value="3.60")
        self.p_sc_var = tk.StringVar(value="3250")
        self.uk_var = tk.StringVar(value="5.0")

        # Interactive load and power factor controls
        self.load_pct_var = tk.DoubleVar(value=100.0)
        self.pf_var = tk.DoubleVar(value=0.80)
        self.mode_var = tk.StringVar(value="lagging")
        self.target_pf_var = tk.StringVar(value="0.95")

        # Plot caching and debounce state
        self.last_state = None
        self._last_params_key = None
        self._slider_after_id = None
        self._eff_dot = None
        self._vr_dot = None
        self._dirty_tabs = {1, 2, 3}

        self._build_layout()
        self.on_calculate()

    # Build main window layout
    def _build_layout(self):
        header = ttk.Frame(self, padding=(14, 10, 14, 6))
        header.pack(fill="x")
        ttk.Label(
            header,
            text="Three-Phase Distribution Transformer — Efficiency & Voltage Regulation Analyzer",
            font=("Helvetica", 14, "bold"),
        ).pack(anchor="w")

        main_pane = ttk.Frame(self, padding=(12, 4, 12, 12))
        main_pane.pack(fill="both", expand=True)

        # Left panel: input controls
        left_col = ttk.Frame(main_pane, width=355)
        left_col.pack(side="left", fill="y", padx=(0, 12))
        left_col.pack_propagate(False)

        # Transformer nameplate and OC/SC test inputs
        spec_frame = ttk.LabelFrame(left_col, text="Transformer Specs & OC/SC Tests", padding=10)
        spec_frame.pack(fill="x", pady=(0, 8))
        spec_frame.columnconfigure(1, weight=1)

        ttk.Label(spec_frame, text="Connection:").grid(row=0, column=0, sticky="w", pady=3)
        conn_cb = ttk.Combobox(
            spec_frame,
            textvariable=self.conn_var,
            values=["D-Y (Delta-Wye)", "Y-Y (Wye-Wye)", "D-D (Delta-Delta)", "Y-D (Wye-Delta)"],
            state="readonly",
            width=15,
        )
        conn_cb.grid(row=0, column=1, columnspan=2, sticky="ew", pady=3, padx=(4, 4))
        conn_cb.bind("<<ComboboxSelected>>", lambda _e: self.on_calculate())

        fields = [
            ("Rated Power (S):", self.s_kva_var, "kVA"),
            ("Primary V1 (Line):", self.v1_var, "V"),
            ("Secondary V2 (Line):", self.v2_var, "V"),
            ("Core Loss (P_oc):", self.p_oc_var, "W"),
            ("No-Load Curr (I_oc):", self.i_oc_var, "A"),
            ("Copper Loss (P_sc):", self.p_sc_var, "W"),
            ("Impedance (u_k):", self.uk_var, "%"),
        ]
        for idx, (label, var, unit) in enumerate(fields, start=1):
            ttk.Label(spec_frame, text=label).grid(row=idx, column=0, sticky="w", pady=2)
            ttk.Entry(spec_frame, textvariable=var, width=10).grid(row=idx, column=1, sticky="ew", pady=2, padx=4)
            ttk.Label(spec_frame, text=unit).grid(row=idx, column=2, sticky="w", pady=2)

        # Interactive operating point sliders
        op_frame = ttk.LabelFrame(left_col, text="Operating Point (Interactive)", padding=10)
        op_frame.pack(fill="x", pady=(0, 8))

        self.load_lbl = ttk.Label(op_frame, text="Load Factor: 100.0 %")
        self.load_lbl.pack(anchor="w")
        ttk.Scale(
            op_frame, from_=5, to=125, orient="horizontal",
            variable=self.load_pct_var, command=self._on_slider_move
        ).pack(fill="x", pady=(0, 6))

        self.pf_lbl = ttk.Label(op_frame, text="Power Factor (cos φ): 0.80")
        self.pf_lbl.pack(anchor="w")
        ttk.Scale(
            op_frame, from_=0.50, to=1.00, orient="horizontal",
            variable=self.pf_var, command=self._on_slider_move
        ).pack(fill="x", pady=(0, 6))

        mode_row = ttk.Frame(op_frame)
        mode_row.pack(fill="x", pady=(2, 4))
        ttk.Label(mode_row, text="PF Type:").pack(side="left")
        ttk.Radiobutton(
            mode_row, text="Lagging", variable=self.mode_var, value="lagging", command=self.on_calculate
        ).pack(side="left", padx=(8, 4))
        ttk.Radiobutton(
            mode_row, text="Leading", variable=self.mode_var, value="leading", command=self.on_calculate
        ).pack(side="left", padx=4)

        pfc_row = ttk.Frame(op_frame)
        pfc_row.pack(fill="x", pady=(4, 0))
        ttk.Label(pfc_row, text="PFC Target PF:").pack(side="left")
        ttk.Entry(pfc_row, textvariable=self.target_pf_var, width=7).pack(side="left", padx=6)

        # Action buttons
        btn_frame = ttk.Frame(left_col)
        btn_frame.pack(fill="x", pady=(4, 0))
        ttk.Button(btn_frame, text="Calculate & Update Plots", command=self.on_calculate).pack(fill="x", pady=3)
        ttk.Button(btn_frame, text="Preset: Peak Overload (VR > 5%)", command=self.load_peak_preset).pack(fill="x", pady=3)
        ttk.Button(btn_frame, text="Save Report Figures (PNG)", command=self.save_report_figures).pack(fill="x", pady=3)

        # Right panel: tabbed results and charts
        self.notebook = ttk.Notebook(main_pane)
        self.notebook.pack(side="left", fill="both", expand=True)
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)

        # Tab 1: Text summary
        tab_text = ttk.Frame(self.notebook, padding=8)
        self.notebook.add(tab_text, text="Results & Equivalent Circuit")
        y_scroll = ttk.Scrollbar(tab_text, orient="vertical")
        y_scroll.pack(side="right", fill="y")
        self.output_text = tk.Text(
            tab_text, font=("Courier", 11), wrap="none", yscrollcommand=y_scroll.set, state="disabled"
        )
        self.output_text.pack(side="left", fill="both", expand=True)
        y_scroll.config(command=self.output_text.yview)
        self.output_text.tag_configure("bold", font=("Courier", 11, "bold"))
        self.output_text.tag_configure("ok", font=("Courier", 11, "bold"), foreground="#1b7a2f")
        self.output_text.tag_configure("warn", font=("Courier", 11, "bold"), foreground="#b82424")

        # Tab 2: Efficiency plot
        tab_eff = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(tab_eff, text="Efficiency Curve")
        self.fig_eff = Figure(figsize=(6.8, 4.8), dpi=100)
        self.canvas_eff = FigureCanvasTkAgg(self.fig_eff, master=tab_eff)
        self.canvas_eff.get_tk_widget().pack(fill="both", expand=True)

        # Tab 3: Voltage regulation plot
        tab_vr = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(tab_vr, text="Voltage Regulation Curve")
        self.fig_vr = Figure(figsize=(6.8, 4.8), dpi=100)
        self.canvas_vr = FigureCanvasTkAgg(self.fig_vr, master=tab_vr)
        self.canvas_vr.get_tk_widget().pack(fill="both", expand=True)

        # Tab 4: PFC comparison plot
        tab_pfc = ttk.Frame(self.notebook, padding=6)
        self.notebook.add(tab_pfc, text="PFC Solution Comparison")
        self.fig_pfc = Figure(figsize=(6.8, 4.8), dpi=100)
        self.canvas_pfc = FigureCanvasTkAgg(self.fig_pfc, master=tab_pfc)
        self.canvas_pfc.get_tk_widget().pack(fill="both", expand=True)

    # Debounced slider update for smooth dragging
    def _on_slider_move(self, _value=None):
        self.load_lbl.config(text=f"Load Factor: {self.load_pct_var.get():.1f} %")
        self.pf_lbl.config(text=f"Power Factor (cos φ): {self.pf_var.get():.2f}")
        if self._slider_after_id is not None:
            self.after_cancel(self._slider_after_id)
        self._slider_after_id = self.after(25, self._run_slider_update)

    def _run_slider_update(self):
        self._slider_after_id = None
        self.on_calculate(silent=True)

    # Redraw hidden plot tab when selected
    def _on_tab_changed(self, _event=None):
        if self.last_state is None:
            return
        tab_idx = self.notebook.index("current")
        if tab_idx in self._dirty_tabs:
            params, op, _all_day, pfc = self.last_state
            self._render_single_tab(tab_idx, params, op, pfc)
            self._dirty_tabs.discard(tab_idx)

    # Reset transformer specs to default and load peak overload (VR > 5%)
    def load_peak_preset(self):
        self.conn_var.set("D-Y (Delta-Wye)")
        self.s_kva_var.set("250")
        self.v1_var.set("10000")
        self.v2_var.set("400")
        self.p_oc_var.set("425")
        self.i_oc_var.set("3.60")
        self.p_sc_var.set("3250")
        self.uk_var.set("5.0")

        self.load_pct_var.set(116.7)
        self.pf_var.set(0.72)
        self.mode_var.set("lagging")
        self.target_pf_var.set("0.95")
        self.load_lbl.config(text="Load Factor: 116.7 %")
        self.pf_lbl.config(text="Power Factor (cos φ): 0.72")
        self.on_calculate()

    # Validate inputs, calculate results, update UI
    def on_calculate(self, silent=False):
        try:
            conn_code = self.conn_var.get().split()[0]
            params_key = (
                conn_code,
                self.s_kva_var.get(),
                self.v1_var.get(),
                self.v2_var.get(),
                self.p_oc_var.get(),
                self.i_oc_var.get(),
                self.p_sc_var.get(),
                self.uk_var.get(),
            )
            params = compute_equivalent_circuit(
                s_kva=float(self.s_kva_var.get()),
                v1_line=float(self.v1_var.get()),
                v2_line=float(self.v2_var.get()),
                p_oc_w=float(self.p_oc_var.get()),
                i_oc_a=float(self.i_oc_var.get()),
                p_sc_w=float(self.p_sc_var.get()),
                uk_pct=float(self.uk_var.get()),
                connection=conn_code,
            )
            x = self.load_pct_var.get() / 100.0
            pf = round(self.pf_var.get(), 3)
            lagging = self.mode_var.get() == "lagging"
            target_pf = float(self.target_pf_var.get())
            if not (0.5 <= target_pf <= 1.0):
                raise ValueError("PFC Target PF must be between 0.50 and 1.00.")

            op = calc_operating_point(x, pf, lagging, params)
            all_day = calc_all_day_efficiency(params)
            pfc = evaluate_pfc(op, target_pf, params)

            params_changed = params_key != self._last_params_key
            self._last_params_key = params_key
            self.last_state = (params, op, all_day, pfc)

            self._render_text(params, op, all_day, pfc)

            # Reset cached plot curves if specs changed
            if params_changed:
                self._eff_dot = None
                self._vr_dot = None

            # Only redraw currently visible chart tab
            self._dirty_tabs = {1, 2, 3}
            active_tab = self.notebook.index("current")
            if active_tab in self._dirty_tabs:
                self._render_single_tab(active_tab, params, op, pfc)
                self._dirty_tabs.discard(active_tab)

        except Exception as exc:
            if not silent:
                messagebox.showerror("Input Error", str(exc))

    # Populate formatted engineering summary table
    def _render_text(self, params, op, all_day, pfc):
        t = self.output_text
        t.config(state="normal")
        t.delete("1.0", "end")
        e_out, e_core, e_cu, eta_24h = all_day
        vr_ok = abs(op["VR_exact"]) <= 5.0
        pf_txt = "Lagging" if op["lagging"] else "Leading"

        t.insert("end", "=" * 68 + "\n", "bold")
        t.insert("end", "  1. OPERATING POINT RESULTS\n", "bold")
        t.insert("end", "=" * 68 + "\n", "bold")
        t.insert("end", f"  {'Connection / Vector Group':<32} {params['connection']} ({params['vector_group']}, Shift: {params['phase_shift']})\n")
        t.insert("end", f"  {'Nameplate Rating':<32} {params['S_kVA']:.0f} kVA  ({params['V1_line']:.0f} V / {params['V2_line']:.0f} V)\n")
        t.insert("end", f"  {'Load Factor / Power Factor':<32} {op['x']*100:.1f}%  |  PF = {op['pf']:.2f} ({pf_txt})\n")
        t.insert("end", f"  {'LV Phase Current (I2)':<32} {op['I2_mag']:.2f} ∠ {op['I2_deg']:.2f}° A\n")
        t.insert("end", f"  {'No-Load Voltage (V2,NL line)':<32} {op['V2_nl_line']:.2f} V  (Phase: {op['V2_nl_ph']:.2f} ∠ {op['V2_nl_deg']:.2f}° V)\n")
        t.insert("end", f"  {'Output Active Power (P_out)':<32} {op['P_out_W']/1000:.2f} kW\n")
        t.insert("end", f"  {'Losses (Core / Copper)':<32} {op['P_core_W']:.1f} W  /  {op['P_cu_W']:.1f} W\n")
        t.insert("end", f"  {'Efficiency (η)':<32} {op['eta_pct']:.2f} %\n", "bold")
        t.insert("end", f"  {'Voltage Regulation (Exact)':<32} {op['VR_exact']:.2f} %   ", "bold")
        t.insert("end", "[WITHIN ±5% LIMIT]\n" if vr_ok else "[EXCEEDS ±5% LIMIT!]\n", "ok" if vr_ok else "warn")
        t.insert("end", f"  {'Voltage Regulation (Approx)':<32} {op['VR_approx']:.2f} %   (Diff: {abs(op['VR_exact']-op['VR_approx']):.3f}%)\n\n")

        t.insert("end", "=" * 68 + "\n", "bold")
        t.insert("end", "  2. PER-PHASE EQUIVALENT CIRCUIT (REFERRED TO LV SIDE)\n", "bold")
        t.insert("end", "=" * 68 + "\n", "bold")
        t.insert("end", f"  {'Turns Ratio (a = V1,ph/V2,ph)':<32} {params['turns_ratio']:.3f}\n", "bold")
        t.insert("end", f"  {'Primary Winding (V1,ph / I1,ph)':<32} {params['V1_w_ph']:.1f} V  /  {params['I1_w_ph']*op['x']:.2f} A  (Line I1: {params['I1_line_fl']*op['x']:.2f} A)\n")
        t.insert("end", f"  {'Secondary Winding (V2,ph/I2,ph)':<32} {params['V2_w_ph']:.1f} V  /  {params['I2_w_ph']*op['x']:.2f} A  (Line I2: {op['I2_mag']:.2f} A)\n")
        t.insert("end", f"  {'Actual Winding Imp (Req / Xeq)':<32} {params['R_eq_w']:.5f} Ω  /  {params['X_eq_w']:.5f} Ω\n")
        t.insert("end", f"  {'Y-Equivalent Imp (Req / Xeq)':<32} {params['R_eq']:.5f} Ω  /  {params['X_eq']:.5f} Ω\n")
        t.insert("end", f"  {'R_pu / X_pu (Z_pu)':<32} {params['R_pu']*100:.2f}%  /  {params['X_pu']*100:.2f}%  ({params['uk_pct']:.2f}%)\n")
        t.insert("end", f"  {'Core Branch (R_c / X_m)':<32} {params['R_c']:.2f} Ω  /  {params['X_m']:.2f} Ω\n")
        t.insert("end", f"  {'Max Efficiency Load (x_max)':<32} {params['x_max']*100:.2f} % ({params['x_max']*params['S_kVA']:.1f} kVA)\n")
        t.insert("end", f"  {'24-Hour All-Day Efficiency':<32} {eta_24h:.2f} %  (Out: {e_out:.0f} kWh, Loss: {e_core+e_cu:.1f} kWh)\n\n")

        t.insert("end", "=" * 68 + "\n", "bold")
        t.insert("end", "  3. ENGINEERING SOLUTION — POWER FACTOR CORRECTION (CAPACITOR BANK)\n", "bold")
        t.insert("end", "=" * 68 + "\n", "bold")
        if pfc["applicable"]:
            b, a = pfc["before"], pfc["after"]
            t.insert("end", f"  {'Required Capacitor Bank (Q_c)':<32} {pfc['Q_cap_kVAr']:.1f} kVAr\n", "bold")
            t.insert("end", f"  {'Transformer Load Reduction':<32} {b['x']*100:.1f}%  -->  {a['x']*100:.1f}%\n")
            t.insert("end", f"  {'Voltage Regulation Improvement':<32} {b['VR_exact']:.2f}%  -->  {a['VR_exact']:.2f}%\n", "ok")
            t.insert("end", f"  {'Copper Loss Reduction':<32} {b['P_cu_W']:.0f} W  -->  {a['P_cu_W']:.0f} W  (-{pfc['cu_saving_pct']:.1f}%)\n", "ok")
            t.insert("end", f"  {'Efficiency Gain':<32} {b['eta_pct']:.2f}%  -->  {a['eta_pct']:.2f}%\n")
        else:
            t.insert("end", "  Current PF is already leading or >= Target PF (no capacitor bank needed).\n")
        t.config(state="disabled")

    # Render or fast-update a single plot tab
    def _render_single_tab(self, tab_idx, params, op, pfc):
        if tab_idx == 1:
            if self._eff_dot is None:
                self._eff_dot = draw_efficiency_plot(self.fig_eff, params, op)
            else:
                self._eff_dot.set_offsets([[op["x"] * 100, op["eta_pct"]]])  # Move operating point marker
            self.canvas_eff.draw_idle()

        elif tab_idx == 2:
            if self._vr_dot is None:
                self._vr_dot = draw_vr_plot(self.fig_vr, params, op)
            else:
                self._vr_dot.set_offsets([[op["x"] * 100, op["VR_exact"]]])  # Move operating point marker
            self.canvas_vr.draw_idle()

        elif tab_idx == 3:
            draw_pfc_plot(self.fig_pfc, pfc)
            self.canvas_pfc.draw_idle()

    # Export all 3 figures as 300 DPI PNGs
    def save_report_figures(self):
        if not self.last_state:
            return
        params, op, _all_day, pfc = self.last_state
        for idx in list(self._dirty_tabs):
            self._render_single_tab(idx, params, op, pfc)
            self._dirty_tabs.discard(idx)
        project_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        out_dir = os.path.join(project_dir, "results")
        os.makedirs(out_dir, exist_ok=True)
        self.fig_eff.savefig(os.path.join(out_dir, "fig1_efficiency_vs_load.png"), dpi=300)
        self.fig_vr.savefig(os.path.join(out_dir, "fig2_voltage_regulation_vs_load.png"), dpi=300)
        self.fig_pfc.savefig(os.path.join(out_dir, "fig3_pfc_improvement_comparison.png"), dpi=300)
        messagebox.showinfo(
            "Saved",
            f"3 high-resolution (300 DPI) report figures saved to:\n{out_dir}",
        )
