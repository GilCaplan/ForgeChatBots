import platform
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
    return preferred


def launch_chatbot(project_path: Path, config: ChatbotConfig) -> int:
    """Launch the generated chatbot in a fully detached new terminal.

    Returns the port the server will listen on.
    The launched process is independent of ChatbotForge — closing or
    reloading the wizard will not affect it.
    """
    port = _find_free_port(config.port)
    run_script = project_path / "run.py"

    system = platform.system()

    if system == "Darwin":
        # Open a new macOS Terminal window running the chatbot
        safe_path = str(project_path).replace("'", "\\'")
        safe_py = sys.executable.replace("'", "\\'")
        apple_script = (
            f"tell application \"Terminal\"\n"
            f"    do script \"cd '{safe_path}' && '{safe_py}' run.py\"\n"
            f"    activate\n"
            f"end tell"
        )
        subprocess.Popen(["osascript", "-e", apple_script])

    elif system == "Windows":
        # Open a new cmd window
        subprocess.Popen(
            ["cmd", "/c", "start", "cmd", "/k",
             f'cd /d "{project_path}" && "{sys.executable}" run.py'],
            shell=False,
        )

    else:
        # Linux: detach via new session so Streamlit SIGHUP doesn't reach it
        subprocess.Popen(
            [sys.executable, str(run_script)],
            cwd=str(project_path),
            start_new_session=True,
        )

    return port
