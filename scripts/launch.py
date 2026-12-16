"""Start PianoEffect from the Windows batch file and capture startup errors."""

import subprocess
import sys
from pathlib import Path


def main() -> int:
    project_dir = Path(__file__).resolve().parents[1]
    log_path = project_dir / "piano_effect_run.log"
    command = [sys.executable, "-X", "utf8", "-u", str(project_dir / "main.py"), *sys.argv[1:]]

    try:
        with log_path.open("a", encoding="utf-8") as log:
            print("[launcher] Starting PianoEffect", file=log, flush=True)
            process = subprocess.Popen(
                command,
                cwd=project_dir,
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            try:
                exit_code = process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                return 0
    except OSError as error:
        print(f"PianoEffect could not start: {error}", file=sys.stderr)
        return 1

    if exit_code:
        print(f"PianoEffect exited with code {exit_code}. See {log_path}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
