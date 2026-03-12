"""ChatbotForge entry point: python -m chatbot_forge [--ui web|terminal|desktop]"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="chatbot-forge",
        description="Generate complete chatbot codebases from configuration",
    )
    parser.add_argument(
        "--ui",
        choices=["web", "terminal", "desktop"],
        default=None,
        help="Which UI to use (default: ask)",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Load from a chatbot_config.json file (skips wizard)",
    )
    parser.add_argument(
        "--edit",
        type=Path,
        default=None,
        metavar="PROJECT_DIR",
        help="Open wizard pre-populated with an existing project's config for editing",
    )
    args = parser.parse_args()

    # --edit: load existing project config then drop into wizard
    if args.edit:
        project_dir = Path(args.edit)
        cfg_file = project_dir / "chatbot_config.json"
        if not cfg_file.exists():
            print(f"No chatbot_config.json found in {project_dir}", file=sys.stderr)
            sys.exit(1)
        print(f"Editing: {project_dir.name} — opening wizard with existing config...")
        args.config = cfg_file  # will be picked up by each UI as preload

    if args.config and not (args.ui or args.edit):
        from chatbot_forge.config.schema import ChatbotConfig
        config = ChatbotConfig.model_validate_json(args.config.read_text())
        _run_headless(config)
        return

    ui_choice = args.ui or _ask_ui_choice()

    if ui_choice == "web":
        from chatbot_forge.ui.web_ui import WebUI
        WebUI().run()
    elif ui_choice == "terminal":
        from chatbot_forge.ui.terminal_ui import TerminalUI
        TerminalUI().run()
    elif ui_choice == "desktop":
        from chatbot_forge.ui.desktop_ui import DesktopUI
        DesktopUI().run()
    else:
        print(f"Unknown UI: {ui_choice}", file=sys.stderr)
        sys.exit(1)


def _ask_ui_choice() -> str:
    print("\n╔══════════════════════════════╗")
    print("║  🤖  ChatbotForge            ║")
    print("╚══════════════════════════════╝")
    print("\nChoose your interface:\n")
    print("  1) web      — Browser wizard (Streamlit)")
    print("  2) terminal — Terminal wizard (rich + questionary)")
    print("  3) desktop  — Desktop GUI (Tkinter)\n")
    while True:
        choice = input("Enter choice [1/2/3]: ").strip()
        if choice in ("1", "web"):
            return "web"
        if choice in ("2", "terminal"):
            return "terminal"
        if choice in ("3", "desktop"):
            return "desktop"
        print("Invalid. Please enter 1, 2, or 3.")


def _run_headless(config) -> None:
    from rich.console import Console
    from chatbot_forge.generator.engine import GeneratorEngine
    from chatbot_forge.setup_runner.installer import install_deps
    from chatbot_forge.setup_runner.indexer import index_data
    from chatbot_forge.setup_runner.launcher import launch_chatbot

    console = Console()

    def on_progress(msg: str, pct: float) -> None:
        console.print(f"  [{int(pct*100):3d}%] {msg}")

    engine = GeneratorEngine(config, on_progress=on_progress)
    out = engine.generate()
    console.print(f"\n[bold green]✓ Generated:[/bold green] {out}")

    if config.auto_install:
        with console.status("Installing dependencies..."):
            install_deps(out)
        console.print("[bold green]✓ Dependencies installed[/bold green]")

    if config.auto_index and config.enable_rag:
        with console.status("Indexing data..."):
            index_data(out)
        console.print("[bold green]✓ Data indexed[/bold green]")

    if config.auto_launch:
        console.print("[cyan]Launching chatbot...[/cyan]")
        launch_chatbot(out, config)


if __name__ == "__main__":
    main()
