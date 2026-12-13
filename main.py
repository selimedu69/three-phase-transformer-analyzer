"""Entry point with automatic local .venv dependency setup."""

import importlib
import os
import subprocess
import sys


# Auto-check and install missing packages inside local .venv
def ensure_dependencies(packages=("numpy", "matplotlib")):
    missing = []
    for pkg in packages:
        try:
            importlib.import_module(pkg)
        except ImportError:
            missing.append(pkg)

    if not missing:
        return

    project_dir = os.path.dirname(os.path.abspath(__file__))
    venv_dir = os.path.join(project_dir, ".venv")
    venv_python = (
        os.path.join(venv_dir, "Scripts", "python.exe")
        if os.name == "nt"
        else os.path.join(venv_dir, "bin", "python")
    )

    # Install directly if already inside .venv
    if os.path.abspath(sys.executable) == os.path.abspath(venv_python):
        print(f"[Setup] Installing missing packages in .venv: {', '.join(missing)}")
        subprocess.check_call([venv_python, "-m", "pip", "install", *missing])
        return

    # Create local virtual environment
    if not os.path.exists(venv_python):
        print(f"[Setup] Creating local virtual environment at: {venv_dir}")
        subprocess.check_call([sys.executable, "-m", "venv", venv_dir])

    # Install packages and re-launch script
    print(f"[Setup] Installing {', '.join(missing)} into local .venv...")
    subprocess.check_call([venv_python, "-m", "pip", "install", *missing])
    print("[Setup] Re-launching application inside .venv...\n")
    sys.exit(subprocess.call([venv_python, os.path.abspath(__file__), *sys.argv[1:]]))


def main():
    ensure_dependencies()
    from src.gui import ThreePhaseTransformerApp

    app = ThreePhaseTransformerApp()
    app.mainloop()


if __name__ == "__main__":
    main()
