import socket
import subprocess
import sys
from pathlib import Path

from chatbot_forge.config.schema import ChatbotConfig


def _find_free_port(preferred: int) -> int:
    """Return preferred port if free, otherwise find the next available one."""
    for port in range(preferred, preferred + 20):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("", port))
                return port
            except OSError:
                continue
    return preferred  # fall back; uvicorn will report the error


def launch_chatbot(project_path: Path, config: ChatbotConfig) -> None:
    """Launch the generated chatbot server (blocking)."""
    port = _find_free_port(config.port)
    if port != config.port:
        print(f"Port {config.port} is in use — using port {port} instead.")
    subprocess.run(
        [
            sys.executable, "-m", "uvicorn",
            "app.main:app",
            "--host", config.host,
            "--port", str(port),
            "--reload",
        ],
        cwd=str(project_path),
        check=True,
    )
