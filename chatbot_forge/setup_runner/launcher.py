import subprocess
import sys
from pathlib import Path

from chatbot_forge.config.schema import ChatbotConfig


def launch_chatbot(project_path: Path, config: ChatbotConfig) -> None:
    """Launch the generated chatbot server (blocking)."""
    subprocess.run(
        [
            sys.executable, "-m", "uvicorn",
            "app.main:app",
            "--host", config.host,
            "--port", str(config.port),
            "--reload",
        ],
        cwd=str(project_path),
        check=True,
    )
