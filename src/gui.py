"""Initial Tkinter GUI for 3-phase distribution transformer calculations."""

import sys

try:
    import tkinter as tk
    from tkinter import ttk, messagebox
except ImportError as exc:
    print(f"[Error] Tkinter is not available: {exc}")
    sys.exit(1)

from src.calculations import (
    calc_all_day_efficiency,
    calc_operating_point,
    compute_equivalent_circuit,
)


class ThreePhaseTransformerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("3-Phase Distribution Transformer Analyzer (v1)")
        self.geometry("760x620")

        # Default transformer parameters
        self.conn_var = tk.StringVar(value="D-Y (Delta-Wye)")
        self.s_kva_var = tk.StringVar(value="250")
        self.v1_var = tk.StringVar(value="10000")
        self.v2_var = tk.StringVar(value="400")
        self.p_oc_var = tk.StringVar(value="425")
        self.i_oc_var = tk.StringVar(value="3.60")
        self.p_sc_var = tk.StringVar(value="3250")
        self.uk_var = tk.StringVar(value="5.0")
        self.load_pct_var = tk.StringVar(value="100")
        self.pf_var = tk.StringVar(value="0.80")
        self.mode_var = tk.StringVar(value="lagging")

        self._build_layout()
        self.on_calculate()

    # Build basic input and output layout
    def _build_layout(self):
        ttk.Label(
            self,
            text="Three-Phase Distribution Transformer — Efficiency & VR Calculator",
            font=("Helvetica", 13, "bold"),
        ).pack(pady=10)

        spec_frame = ttk.LabelFrame(self, text="Transformer Parameters", padding=10)
        spec_frame.pack(fill="x", padx=12, pady=6)

        ttk.Label(spec_frame, text="Connection:").grid(row=0, column=0, sticky="w", pady=2)
        ttk.Combobox(
            spec_frame,
            textvariable=self.conn_var,
            values=["D-Y (Delta-Wye)", "Y-Y (Wye-Wye)", "D-D (Delta-Delta)", "Y-D (Wye-Delta)"],
            state="readonly",
            width=18,
        ).grid(row=0, column=1, sticky="w", padx=4, pady=2)

        fields = [
            ("Rated Power (S) [kVA]:", self.s_kva_var),
            ("Primary V1 [V]:", self.v1_var),
            ("Secondary V2 [V]:", self.v2_var),
            ("Core Loss P_oc [W]:", self.p_oc_var),
            ("No-Load Current I_oc [A]:", self.i_oc_var),
            ("Copper Loss P_sc [W]:", self.p_sc_var),
            ("Impedance u_k [%]:", self.uk_var),
            ("Load Factor [%]:", self.load_pct_var),
            ("Power Factor:", self.pf_var),
        ]
        for idx, (label, var) in enumerate(fields):
            r, c = divmod(idx, 2)
            ttk.Label(spec_frame, text=label).grid(row=r + 1, column=c * 2, sticky="w", pady=2, padx=(0, 4))
            ttk.Entry(spec_frame, textvariable=var, width=12).grid(row=r + 1, column=c * 2 + 1, sticky="w", pady=2, padx=(0, 16))

        mode_row = ttk.Frame(spec_frame)
        mode_row.grid(row=6, column=0, columnspan=4, sticky="w", pady=(8, 0))
        ttk.Radiobutton(mode_row, text="Lagging", variable=self.mode_var, value="lagging").pack(side="left", padx=(0, 8))
        ttk.Radiobutton(mode_row, text="Leading", variable=self.mode_var, value="leading").pack(side="left", padx=(0, 16))
        ttk.Button(mode_row, text="Calculate", command=self.on_calculate).pack(side="left")

        out_frame = ttk.LabelFrame(self, text="Results", padding=8)
        out_frame.pack(fill="both", expand=True, padx=12, pady=8)
        self.output_text = tk.Text(out_frame, font=("Courier", 11))
        self.output_text.pack(fill="both", expand=True)

    # Calculate and print results
    def on_calculate(self):
        try:
            conn_code = self.conn_var.get().split()[0]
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
            op = calc_operating_point(
                x=float(self.load_pct_var.get()) / 100.0,
                pf=float(self.pf_var.get()),
                lagging=self.mode_var.get() == "lagging",
                params=params,
            )
            e_out, e_core, e_cu, eta_24h = calc_all_day_efficiency(params)

            self.output_text.delete("1.0", "end")
            self.output_text.insert("end", f"Connection      : {params['connection']} ({params['vector_group']})\n")
            self.output_text.insert("end", f"Turns Ratio (a) : {params['turns_ratio']:.3f}\n")
            self.output_text.insert("end", f"Req / Xeq (LV)  : {params['R_eq']:.5f} Ohm / {params['X_eq']:.5f} Ohm\n")
            self.output_text.insert("end", f"Rc / Xm (LV)    : {params['R_c']:.2f} Ohm / {params['X_m']:.2f} Ohm\n")
            self.output_text.insert("end", f"Current I2      : {op['I2_mag']:.2f} ∠ {op['I2_deg']:.2f}° A\n")
            self.output_text.insert("end", f"V2 No-Load Line : {op['V2_nl_line']:.2f} V\n")
            self.output_text.insert("end", f"Efficiency      : {op['eta_pct']:.2f} %\n")
            self.output_text.insert("end", f"VR (Exact)      : {op['VR_exact']:.2f} %\n")
            self.output_text.insert("end", f"VR (Approx)     : {op['VR_approx']:.2f} %\n")
            self.output_text.insert("end", f"Max Eff Load    : {params['x_max']*100:.2f} %\n")
            self.output_text.insert("end", f"24h All-Day Eff : {eta_24h:.2f} %\n")
        except Exception as exc:
            messagebox.showerror("Input Error", str(exc))
