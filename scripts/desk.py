"""Cross-platform bootstrap. No shell activation or global package changes."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
COMMANDS = {
    "run": ["-m", "streamlit", "run", "app/streamlit_app.py"],
    "test": ["-m", "pytest", "tests", "-q"],
    "evaluate": ["-m", "tests.run_final_evaluation"],
    "build": ["-m", "src.retrieval.build_index"],
    "demo": ["run_support.py"],
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", nargs="?", choices=["setup", *COMMANDS], default="run")
    parser.add_argument("--offline", action="store_true", help="Use an already cached embedding model.")
    args = parser.parse_args()
    if sys.version_info < (3, 11):
        parser.error("Use Python 3.11 or newer (tested on Python 3.12).")
    install = args.action == "setup" or not PYTHON.exists()
    if not PYTHON.exists():
        venv.create(ENV, with_pip=True)
    if install:
        for cmd in (["install", "-r", "requirements.txt"], ["check"]):
            code = subprocess.call([PYTHON, "-m", "pip", *cmd], cwd=ROOT)
            if code:
                return code
    if args.action == "setup":
        return 0
    if args.offline:
        os.environ["HF_HUB_OFFLINE"] = "1"
    if args.action == "run":
        # pip check cannot detect compiled packages left behind by a Python switch.
        check = subprocess.run(
            [PYTHON, "-c", "import sys; print(sys.version.split()[0]); import numpy, pandas, faiss, streamlit"],
            cwd=ROOT, capture_output=True, text=True,
        )
        if check.returncode:
            launcher = "py -3.12" if os.name == "nt" else "python3.12"
            print(check.stderr, file=sys.stderr)
            parser.error(
                f"Cannot load the app dependencies in .venv (Python {check.stdout.strip() or 'unknown'}). "
                f"If the Python version changed, stop the app and rename .venv to keep a backup. "
                f"Then run: {launcher} scripts/desk.py setup"
            )
    if args.action in ("evaluate", "demo") and not all(
        (ROOT / "data/index" / f).is_file() for f in ("policy.faiss", "policy_meta.json")
    ):
        parser.error("Missing policy index. Restore the pair or run python scripts/desk.py build.")
    return subprocess.call([PYTHON, *COMMANDS[args.action]], cwd=ROOT)


if __name__ == "__main__":
    raise SystemExit(main())
