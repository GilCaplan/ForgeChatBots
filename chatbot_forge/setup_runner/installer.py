import subprocess
import sys
from pathlib import Path


def install_deps(project_path: Path) -> None:
    """Install dependencies from the generated project's requirements.txt."""
    reqs = project_path / "requirements.txt"
    if not reqs.exists():
        raise FileNotFoundError(f"No requirements.txt found at {project_path}")

    subprocess.run(
        [sys.executable, "-m", "pip", "install", "-r", str(reqs)],
        check=True,
    )
