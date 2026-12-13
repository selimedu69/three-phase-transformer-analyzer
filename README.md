# Three-Phase Distribution Transformer Analyzer

An interactive Python desktop application for analyzing **efficiency**, **exact phasor voltage regulation ($VR\%$)**, **24-hour all-day efficiency**, and **power factor correction (PFC)** of three-phase distribution transformers (`D-Y`, `Y-Y`, `D-D`, `Y-D`).

## Features

- **Connection & Vector Group Modeling:** Supports `D-Y (Dyn11)`, `Y-Y (Yy0)`, `D-D (Dd0)`, and `Y-D (Yd1)` with automatic turns ratio ($a$), phase shift, winding voltages/currents, and actual vs. Y-equivalent impedances.
- **OC/SC Equivalent Circuit Extraction:** Computes per-phase LV-referred $R_c$, $X_m$, $R_{eq}$, $X_{eq}$, per-unit impedance, and the maximum-efficiency load fraction ($x_{\max}$).
- **Interactive Real-Time GUI:** Smooth load-factor (`5%–125%`) and power-factor (`0.50–1.00`, lagging/leading) sliders with live embedded Matplotlib plots.
- **Grid Compliance & PFC Evaluator:** Flags operating points exceeding the $\pm 5\%$ voltage regulation limit and sizes a shunt capacitor bank ($Q_c$ in kVAr) to restore voltage stability and reduce copper losses.
- **24-Hour All-Day Efficiency:** Evaluates daily energy efficiency across a representative residential/commercial load cycle.
- **Report-Ready Export:** One-click export of high-resolution (`300 DPI`) PNG figures into `results/`.

## Project Structure

```text
three-phase-transformer-analyzer/
├── main.py              # Entry point & automatic .venv dependency bootstrap
├── src/
│   ├── __init__.py      # Package initializer
│   ├── calculations.py  # OC/SC extraction, efficiency, phasor VR%, 24h & PFC math
│   ├── plots.py         # Matplotlib figure builders (Efficiency, VR%, PFC)
│   └── gui.py           # Tkinter interactive desktop interface
├── requirements.txt     # Python dependencies (numpy, matplotlib)
├── .gitignore           # Git ignore rules (.venv, __pycache__, results, .DS_Store)
└── README.md            # Project documentation
```

## Quick Start

### Prerequisites
- Python 3.9+
- **macOS (Homebrew Python):** If Tkinter is not linked yet, install it once:
  ```bash
  brew install python-tk@$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
  ```

### Run the Application
Clone the repository and run `main.py` — missing packages (`numpy`, `matplotlib`) are automatically installed into a local `.venv` folder (PEP 668 safe):

```bash
git clone https://github.com/selimedu69/three-phase-transformer-analyzer.git
cd three-phase-transformer-analyzer
python3 main.py
```

Or install dependencies manually:

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python3 main.py
```

## Mathematical Model

**Efficiency:**
```math
\eta(x, \cos\phi) = \frac{x \cdot S_{\text{rated}} \cos\phi}{x \cdot S_{\text{rated}} \cos\phi + P_c + x^2 P_{cu,\text{fl}}} \times 100\%
```
**Maximum Efficiency Condition:**
```math
x_{\max} = \sqrt{\frac{P_c}{P_{cu,\text{fl}}}}
```
**Exact Phasor Voltage Regulation:**
```math
VR\% = \frac{\left|\mathbf{V}_{2,\text{L}} + \mathbf{I}_2 (R_{eq} + j X_{eq})\right| - \left|\mathbf{V}_{2,\text{L}}\right|}{\left|\mathbf{V}_{2,\text{L}}\right|} \times 100\%
```
**Capacitor Bank Sizing (PFC):**
```math
Q_c = P_{\text{load}} \left(\tan\phi_1 - \tan\phi_2\right)
```

## Default Case Study (250 kVA, 10 kV / 400 V, 50 Hz, Dyn11)

| Scenario | Load | Power Factor | Efficiency ($\eta$) | Voltage Regulation ($VR\%$) | Status |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Nominal Full Load | 100.0% | 0.80 Lagging | 98.20% | 3.98% | Within $\pm 5\%$ |
| Peak Overload (Before PFC) | 116.7% | 0.72 Lagging | 97.74% | 5.04% | Exceeds 5% |
| Peak Overload (After 133.4 kVAr PFC) | 88.4% | 0.95 Lagging | 98.61% | 2.49% | Within $\pm 5\%$ (-42.6% $P_{cu}$) |
