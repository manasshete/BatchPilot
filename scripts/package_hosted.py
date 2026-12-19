"""Build a minimal deploy directory for the hosted BatchPilot app."""

import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def main():
    target = Path(os.environ["LOCALAPPDATA"]) / "BatchPilot" / "vercel-mvp"
    target.mkdir(parents=True, exist_ok=True)
    npm = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm:
        raise SystemExit("npm was not found.")
    with TemporaryDirectory(prefix="batchpilot-hosted-web-") as directory:
        build = Path(directory)
        for name in ("package.json", "package-lock.json", "tsconfig.json", "next.config.ts"):
            shutil.copy2(ROOT / name, build / name)
        for name in ("app", "public"):
            shutil.copytree(ROOT / name, build / name)
        env = dict(os.environ, NEXT_PUBLIC_BATCHPILOT_API="/api", NEXT_PUBLIC_BATCHPILOT_AUTH_MODE="owner")
        env.pop("NEXT_PUBLIC_COGNITO_DOMAIN", None)
        env.pop("NEXT_PUBLIC_COGNITO_CLIENT_ID", None)
        subprocess.run([npm, "ci", "--no-audit", "--no-fund"], cwd=build, check=True)
        subprocess.run([npm, "run", "build"], cwd=build, env=env, check=True)
        shutil.copytree(build / "out", target / "web", dirs_exist_ok=True)
    (target / "backend").mkdir(exist_ok=True)
    for source in (ROOT / "backend").glob("*.py"):
        shutil.copy2(source, target / "backend" / source.name)
    requirements = (ROOT / "backend" / "requirements.txt").read_text(encoding="utf-8-sig")
    extras = (ROOT / "backend" / "requirements-hosted.txt").read_text(encoding="utf-8-sig").splitlines()[1:]
    (target / "requirements.txt").write_text(requirements.rstrip() + "\n" + "\n".join(extras) + "\n", encoding="utf-8")
    (target / "app.py").write_text(
        'import os\n\nos.environ.setdefault("BATCHPILOT_STATE_BACKEND", "blob")\n'
        'from backend.hosted import app\n', encoding="utf-8")
    (target / ".python-version").write_text("3.13\n", encoding="utf-8")
    (target / ".vercelignore").write_text(".env*\nproject-name.txt\n__pycache__/\n", encoding="utf-8")
    (target / "vercel.json").write_text('{"framework":"fastapi"}\n', encoding="utf-8")
    print(target)


if __name__ == "__main__":
    main()
