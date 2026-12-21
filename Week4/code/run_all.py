"""Run the complete Week 4 result pipeline in a reproducible order."""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CODE_DIR = Path(__file__).resolve().parent
LOG_DIR = PROJECT_ROOT / "logs"
SCRIPTS = [
    "task1_extract.py",
    "task2_match.py",
    "task3_compare.py",
    "pilot_tie_audit.py",
    "verify_readback.py",
]


def main() -> int:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    run_log = LOG_DIR / "run_all.log"
    with run_log.open("w", encoding="utf-8", newline="\n") as log:
        def emit(text: str) -> None:
            print(text, flush=True)
            log.write(text + "\n")
            log.flush()

        emit(f"Run started {time.strftime('%Y-%m-%d %H:%M:%S')}")
        emit(f"Python: {sys.executable}")
        emit(f"Project root: {PROJECT_ROOT}")
        for script in SCRIPTS:
            emit("")
            emit(f"=== RUN {script} ===")
            started = time.time()
            completed = subprocess.run(
                [sys.executable, str(CODE_DIR / script)],
                cwd=str(PROJECT_ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            if completed.stdout:
                emit(completed.stdout.rstrip())
            emit(f"=== END {script} (exit {completed.returncode}, {time.time() - started:.2f} s) ===")
            if completed.returncode != 0:
                emit("Pipeline stopped on failure.")
                return completed.returncode
        emit("")
        emit(f"Run finished {time.strftime('%Y-%m-%d %H:%M:%S')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
