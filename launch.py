from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import venv

PROJECT_ROOT: Path = Path(__file__).resolve().parent
DEFAULT_VENV_DIR: Path = PROJECT_ROOT / ".venv"
DEFAULT_REQUIREMENTS: Path = PROJECT_ROOT / "requirements.txt"
STAMP_FILENAME: str = ".requirements.sha256"
ENV_OPT_OUT: str = "NARRATRIX_NO_VENV"
ENV_ACTIVE_GUARD: str = "NARRATRIX_IN_VENV"
NO_VENV_FLAG: str = "--no-venv"
_PREFERRED_VERSIONS: tuple[str, ...] = ("3.10", "3.11", "3.12", "3.13")


def get_venv_python(venv_dir: Path = DEFAULT_VENV_DIR) -> Path:
    """Return the platform-specific Python executable path inside a virtual environment."""
    if os.name == "nt":
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


def _is_in_venv(venv_dir: Path) -> bool:
    if os.environ.get(ENV_ACTIVE_GUARD) == "1":
        return True
    try:
        return Path(sys.prefix).resolve() == venv_dir.resolve()
    except OSError:
        return False


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _probe_python_310_plus(command: list[str]) -> Path | None:
    """Return resolved executable path if `command` runs Python 3.10+, else None."""
    try:
        result = subprocess.run(
            [*command, "-c", "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}|{sys.executable}')"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    line = result.stdout.strip().splitlines()[-1] if result.stdout.strip() else ""
    if "|" not in line:
        return None
    version_str, exe_str = line.split("|", 1)
    try:
        major_str, minor_str = version_str.split(".", 1)
        if (int(major_str), int(minor_str)) < (3, 10):
            return None
    except ValueError:
        return None
    exe_path = Path(exe_str.strip())
    return exe_path if exe_path.exists() else None


def find_base_python() -> Path | None:
    """Find a Python 3.10+ interpreter (current one first, then platform candidates)."""
    if sys.version_info >= (3, 10):
        return Path(sys.executable)

    candidates: list[list[str]] = []
    if os.name == "nt":
        py_launcher = shutil.which("py")
        if py_launcher:
            for ver in _PREFERRED_VERSIONS:
                candidates.append([py_launcher, f"-{ver}"])
    for name in (*(f"python{ver}" for ver in _PREFERRED_VERSIONS), "python3"):
        found = shutil.which(name)
        if found:
            candidates.append([found])

    for cmd in candidates:
        exe = _probe_python_310_plus(cmd)
        if exe is not None:
            return exe
    return None


def ensure_venv_ready(
    venv_dir: Path = DEFAULT_VENV_DIR,
    requirements_file: Path = DEFAULT_REQUIREMENTS,
) -> Path:
    """Create the local .venv and install/sync dependencies when needed."""
    venv_python = get_venv_python(venv_dir)
    if not venv_python.exists():
        base_python = find_base_python()
        if base_python is None:
            print(
                f"[Narratrix] Python 3.10+ wird benötigt (gefunden: {sys.version.split()[0]}, "
                "kein Python 3.10+ im System gefunden).",
                file=sys.stderr,
            )
            raise SystemExit(1)

        print(f"[Narratrix] Erstelle virtuelle Umgebung in {venv_dir} ({base_python}) ...")
        if base_python == Path(sys.executable):
            builder = venv.EnvBuilder(with_pip=True)
            builder.create(venv_dir)
        else:
            create_result = subprocess.run(
                [str(base_python), "-m", "venv", str(venv_dir)],
                cwd=str(PROJECT_ROOT),
                check=False,
            )
            if create_result.returncode != 0:
                print(
                    "[Narratrix] Erstellung der virtuellen Umgebung fehlgeschlagen.",
                    file=sys.stderr,
                )
                raise SystemExit(create_result.returncode)
    elif _probe_python_310_plus([str(venv_python)]) is None:
        print(
            f"[Narratrix] Vorhandene Umgebung {venv_dir} ist nicht Python 3.10+. "
            "Bitte .venv löschen und erneut starten.",
            file=sys.stderr,
        )
        raise SystemExit(1)

    if not requirements_file.exists():
        return venv_python

    expected_hash = _file_sha256(requirements_file)
    stamp_path = venv_dir / STAMP_FILENAME
    installed_hash = stamp_path.read_text(encoding="utf-8").strip() if stamp_path.exists() else ""

    if installed_hash != expected_hash:
        print(f"[Narratrix] Installiere Abhängigkeiten aus {requirements_file.name} ...")
        result = subprocess.run(
            [str(venv_python), "-m", "pip", "install", "-r", str(requirements_file)],
            cwd=str(PROJECT_ROOT),
            check=False,
        )
        if result.returncode != 0:
            print(
                "[Narratrix] Installation der Abhängigkeiten fehlgeschlagen.",
                file=sys.stderr,
            )
            raise SystemExit(result.returncode)
        stamp_path.write_text(expected_hash, encoding="utf-8")

    return venv_python


def should_skip_venv(argv: list[str]) -> bool:
    """Return True when the user opted out of automatic .venv bootstrapping."""
    if NO_VENV_FLAG in argv:
        return True
    raw = os.environ.get(ENV_OPT_OUT, "").strip().lower()
    return raw in {"1", "true", "yes", "on"}


def ensure_venv_and_reexec(
    argv: list[str] | None = None,
    *,
    script_path: Path | None = None,
    venv_dir: Path = DEFAULT_VENV_DIR,
    requirements_file: Path = DEFAULT_REQUIREMENTS,
) -> None:
    """Ensure the local .venv is ready and re-launch the target script inside it."""
    args = list(sys.argv[1:] if argv is None else argv)
    if should_skip_venv(args) or _is_in_venv(venv_dir):
        return

    venv_python = ensure_venv_ready(venv_dir=venv_dir, requirements_file=requirements_file)
    target = Path(sys.argv[0] if script_path is None else script_path).resolve()

    env = os.environ.copy()
    env[ENV_ACTIVE_GUARD] = "1"
    try:
        completed = subprocess.run(
            [str(venv_python), str(target), *args],
            env=env,
            check=False,
        )
    except KeyboardInterrupt:
        raise SystemExit(130) from None
    raise SystemExit(completed.returncode)


def main(argv: list[str] | None = None) -> None:
    """Entry point for running Narratrix directly via `python launch.py`."""
    args = list(sys.argv[1:] if argv is None else argv)
    main_script = PROJECT_ROOT / "main_gui.py"
    if should_skip_venv(args) or _is_in_venv(DEFAULT_VENV_DIR):
        completed = subprocess.run(
            [sys.executable, str(main_script), *args],
            check=False,
        )
        raise SystemExit(completed.returncode)

    ensure_venv_and_reexec(args, script_path=main_script)


if __name__ == "__main__":
    main()
