"""Stage a self-contained Windows x64 runtime from a clean uv-managed CPython."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys

project = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project))
import modelo


def run(*args):
    subprocess.run(args, check=True, cwd=project)


def stage(out):
    if (
        sys.platform != "win32"
        or sys.version_info[:2] != (3, 12)
        or sys.maxsize < 2**32
    ):
        raise RuntimeError("Use CPython 3.12 x64 on Windows")
    out.mkdir(parents=True, exist_ok=False)
    runtime = out / "runtime"
    runtime.mkdir()
    base = Path(sys.base_prefix)
    for f in [
        "pythonw.exe",
        "python.exe",
        "python3.dll",
        "python312.dll",
        "LICENSE.txt",
    ]:
        shutil.copy2(base / f, runtime / f)
    for f in ["DLLs", "Lib", "tcl"]:
        shutil.copytree(
            base / f,
            runtime / f,
            ignore=shutil.ignore_patterns(
                "site-packages",
                "__pycache__",
                "*.pyc",
                "*.pdb",
                "*.lib",
                "ensurepip",
                "idlelib",
                "venv",
            ),
        )
    site = runtime / "Lib/site-packages"
    run(
        "uv",
        "pip",
        "install",
        "--python",
        sys.executable,
        "--link-mode",
        "copy",
        "--target",
        str(site),
        "--only-binary",
        ":all:",
        "-r",
        "requirements.txt",
    )
    # No command-line entry points, local launcher paths or numpy test fixtures.
    for f in (site / "bin").glob("*.exe"):
        f.unlink()
    for f in (site / "numpy/lib/tests/data").glob("*.np[yz]"):
        f.unlink()
    (site / ".lock").unlink(missing_ok=True)
    crt = out.parent / (out.name + "-crt")
    run(
        "uv",
        "pip",
        "install",
        "--python",
        sys.executable,
        "--link-mode",
        "copy",
        "--target",
        str(crt),
        "--only-binary",
        ":all:",
        "msvc-runtime==14.51.36231",
    )
    for name in [
        "vcruntime140",
        "vcruntime140_1",
        "msvcp140",
        "msvcp140_1",
        "msvcp140_2",
        "msvcp140_atomic_wait",
        "msvcp140_codecvt_ids",
        "concrt140",
    ]:
        f = next(crt.rglob(name + ".dll"))
        shutil.copy2(f, runtime / f.name)
    shutil.copy2(next(crt.rglob("LICENSE")), runtime / "VC-RUNTIME-LICENSE.txt")
    (runtime / "python312._pth").write_text(
        "Lib\nDLLs\n.\nLib/site-packages\n..\n", encoding="ascii"
    )
    for f in [
        "listener.py",
        "commands.py",
        "calibrar.py",
        "confirmar.py",
        "frases.py",
        "Chamadas.txt",
        "LICENSE",
        "README.md",
        "SkyListener.exe",
    ]:
        shutil.copy2(project / f, out / f)
    models = out / ".local/model"
    models.mkdir(parents=True)
    for name, digest in modelo.FILES.items():
        if not modelo.valid(modelo.DEST / name, digest):
            raise ValueError(name)
        shutil.copy2(modelo.DEST / name, models / name)
    shutil.copy2(project / "packaging/WHISPER-LICENSE.txt", models / "LICENSE.txt")
    # Render the same original microphone artwork used in the tray.
    run(
        str(runtime / "python.exe"),
        "-B",
        "-c",
        "import listener as l; l.picture('#086483').save(l.project/'sky.ico')",
    )
    for f in out.rglob("*"):
        if f.is_file() and (
            f.suffix.lower() in {".npz", ".wav", ".npy", ".lnk", ".pyc", ".pyo", ".log"}
            or f.name in {"frases.json", "Diagnostico.txt", "estado.txt"}
        ):
            raise RuntimeError("Unexpected local data: " + str(f))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    stage(parser.parse_args().path.resolve())
