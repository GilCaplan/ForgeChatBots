"""Terminal wizard UI using questionary + rich."""
from __future__ import annotations

from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from chatbot_forge.config.schema import (
    ChatbotConfig,
    DataSource,
    DataSourceType,
    LLMProvider,
    MODEL_OPTIONS,
    DEFAULT_MODELS,
)
from chatbot_forge.generator.engine import GeneratorEngine
from chatbot_forge.setup_runner.installer import install_deps
from chatbot_forge.setup_runner.indexer import index_data
from chatbot_forge.setup_runner.launcher import launch_chatbot

console = Console()


def _ask(prompt: str, default: str = "") -> str:
    try:
        import questionary
        return questionary.text(prompt, default=default).ask() or default
    except ImportError:
        val = input(f"{prompt} [{default}]: ").strip()
        return val or default


def _select(prompt: str, choices: list[str], default: str = "") -> str:
    try:
        import questionary
        return questionary.select(prompt, choices=choices, default=default or choices[0]).ask()
    except ImportError:
        console.print(f"\n{prompt}")
        for i, c in enumerate(choices, 1):
            console.print(f"  {i}) {c}")
        while True:
            val = input(f"Choice [{default or choices[0]}]: ").strip()
            if not val:
                return default or choices[0]
            if val.isdigit() and 1 <= int(val) <= len(choices):
                return choices[int(val) - 1]
            if val in choices:
                return val


def _confirm(prompt: str, default: bool = True) -> bool:
    try:
        import questionary
        return questionary.confirm(prompt, default=default).ask()
    except ImportError:
        hint = "Y/n" if default else "y/N"
        val = input(f"{prompt} [{hint}]: ").strip().lower()
        if not val:
            return default
        return val in ("y", "yes")


def _multiline(prompt: str) -> str:
    console.print(f"[bold]{prompt}[/bold]")
    console.print("[dim](Enter your text. Type a line with just '.' to finish)[/dim]")
    lines = []
    while True:
        line = input()
        if line.strip() == ".":
            break
        lines.append(line)
    return "\n".join(lines)


class TerminalUI:
    def run(self) -> None:
        console.print(Panel.fit(
            "[bold cyan]ChatbotForge[/bold cyan] — Terminal Wizard",
            subtitle="Build a custom chatbot in minutes",
        ))

        config = self._collect_config()
        self._show_summary(config)

        if not _confirm("\nGenerate this project?", default=True):
            console.print("[yellow]Cancelled.[/yellow]")
            return

        self._generate(config)

    def _collect_config(self) -> ChatbotConfig:
        console.rule("[bold]Step 1 · Identity[/bold]")
        project_name = _ask("Project name (lowercase_snake_case)", "my_chatbot")
        display_name = _ask("Display name", project_name.replace("_", " ").title())
        console.print("[bold]System prompt[/bold] — describe your bot's personality and purpose:")
        system_prompt = _multiline("System prompt")
        output_dir = _ask("Output directory", "./output")

        console.rule("[bold]Step 2 · LLM Provider[/bold]")
        provider_str = _select(
            "LLM provider",
            [p.value for p in LLMProvider],
            default=LLMProvider.OPENAI.value,
        )
        provider = LLMProvider(provider_str)
        model = _select(
            f"Model ({provider.value})",
            MODEL_OPTIONS[provider],
            default=DEFAULT_MODELS[provider],
        )
        temperature = float(_ask("Temperature (0.0–2.0)", "0.7"))
        max_tokens = int(_ask("Max tokens", "1024"))
        streaming = _confirm("Enable streaming responses?", default=True)

        console.rule("[bold]Step 3 · Personality[/bold]")
        response_language = _select(
            "Response language",
            [
                "English", "Spanish", "French", "German", "Italian", "Portuguese",
                "Dutch", "Russian", "Chinese (Simplified)", "Japanese", "Korean",
                "Arabic", "Hindi", "Turkish", "Polish",
            ],
            default="English",
        )
        response_style = _select(
            "Response style",
            ["friendly", "professional", "technical", "concise"],
            default="friendly",
        )
        chat_mode = _select(
            "Chat mode",
            ["conversation", "single_shot"],
            default="conversation",
        )
        console.print("[dim]conversation = multi-turn with history / single_shot = each query is independent[/dim]")
        enable_safety_prompt = _confirm("Enable prompt-injection protection?", default=True)

        console.rule("[bold]Step 4 · Appearance & Auth[/bold]")
        web_theme = _select("Web UI theme", ["dark", "light"], default="dark")
        accent_color = _select(
            "Accent color",
            ["#3b82f6 (blue)", "#8b5cf6 (purple)", "#10b981 (green)",
             "#f59e0b (orange)", "#ef4444 (red)", "#ec4899 (pink)", "custom"],
            default="#3b82f6 (blue)",
        )
        if accent_color == "custom":
            accent_color = _ask("Enter CSS hex color (e.g. #ff5733)", "#3b82f6")
        else:
            accent_color = accent_color.split()[0]  # strip label
        chatbot_avatar = _ask("Chatbot avatar (emoji)", "🤖")
        welcome_message = _ask("Welcome message (leave blank to disable)", "")
        console.print("[dim]Starter prompts — clickable example questions. Enter one per line, blank line to finish.[/dim]")
        starter_prompts: list[str] = []
        while True:
            sp = input("  Starter prompt (blank to stop): ").strip()
            if not sp:
                break
            starter_prompts.append(sp)

        auth_mode = _select(
            "Authentication mode",
            ["none", "name_only", "name_password"],
            default="none",
        )
        console.print("[dim]none=open / name_only=enter name (scopes history) / name_password=credentials required[/dim]")
        auth_users: list[dict] = []
        if auth_mode == "name_password":
            console.print("[bold]Add user accounts (blank username to finish):[/bold]")
            while True:
                uname = input("  Username: ").strip().lower()
                if not uname:
                    break
                pwd = input("  Password: ").strip()
                if pwd:
                    auth_users.append({"username": uname, "password": pwd})

        console.rule("[bold]Step 5 · Interface[/bold]")
        ui_choice = _select("Generated chatbot UI", ["web", "terminal", "both"], default="both")
        port = int(_ask("Port", "8000"))

        console.rule("[bold]Step 6 · Data Sources (RAG)[/bold]")
        data_sources: list[DataSource] = []
        use_rag = _confirm("Add data sources for RAG?", default=False)
        if use_rag:
            while True:
                src_type = _select("Source type", [t.value for t in DataSourceType])
                path = _ask("File path or URL")
                desc = _ask("Description (optional)", "")
                data_sources.append(DataSource(
                    source_type=DataSourceType(src_type),
                    path_or_url=path,
                    description=desc or None,
                ))
                if not _confirm("Add another source?", default=False):
                    break

        console.rule("[bold]Step 7 · Automation[/bold]")
        auto_install = _confirm("Auto-install dependencies after generation?", default=True)
        auto_index = _confirm("Auto-index data after generation?", default=bool(data_sources))
        auto_launch = _confirm("Auto-launch chatbot after setup?", default=False)

        return ChatbotConfig(
            project_name=project_name,
            chatbot_display_name=display_name,
            system_prompt=system_prompt,
            output_dir=output_dir,
            llm_provider=provider,
            model_name=model,
            temperature=temperature,
            max_tokens=max_tokens,
            streaming=streaming,
            response_language=response_language,
            response_style=response_style,
            chat_mode=chat_mode,
            enable_safety_prompt=enable_safety_prompt,
            web_theme=web_theme,
            accent_color=accent_color,
            chatbot_avatar=chatbot_avatar,
            welcome_message=welcome_message,
            starter_prompts=starter_prompts,
            auth_mode=auth_mode,
            auth_users=auth_users,
            output_ui=ui_choice,
            port=port,
            data_sources=data_sources,
            auto_install=auto_install,
            auto_index=auto_index,
            auto_launch=auto_launch,
        )

    def _show_summary(self, config: ChatbotConfig) -> None:
        table = Table(title="Configuration Summary", show_header=False, box=None)
        table.add_column("Key", style="bold cyan")
        table.add_column("Value")
        table.add_row("Project", config.project_name)
        table.add_row("Display name", config.chatbot_display_name)
        table.add_row("LLM", f"{config.llm_provider.value} / {config.model_name}")
        table.add_row("Temperature", str(config.temperature))
        table.add_row("Chat mode", config.chat_mode)
        table.add_row("Language", config.response_language)
        table.add_row("Style", config.response_style)
        table.add_row("Safety prompt", "yes" if config.enable_safety_prompt else "no")
        table.add_row("Theme", f"{config.web_theme} / {config.accent_color}")
        table.add_row("Avatar", config.chatbot_avatar)
        table.add_row("Auth", config.auth_mode)
        table.add_row("UI", config.output_ui)
        table.add_row("Port", str(config.port))
        table.add_row("RAG", "yes" if config.enable_rag else "no")
        table.add_row("Data sources", str(len(config.data_sources)))
        table.add_row("Output dir", f"{config.output_dir}/{config.project_name}")
        console.print(table)

    def _generate(self, config: ChatbotConfig) -> None:
        def progress(msg: str, pct: float) -> None:
            console.print(f"  [dim]{int(pct * 100):3d}%[/dim]  {msg}")

        engine = GeneratorEngine(config, on_progress=progress)
        output_path = engine.generate()
        console.print(f"\n[bold green]✓ Project generated:[/bold green] {output_path}")

        if config.auto_install:
            with console.status("Installing dependencies..."):
                install_deps(output_path)
            console.print("[bold green]✓ Dependencies installed[/bold green]")

        if config.auto_index and config.enable_rag:
            with console.status("Indexing data sources..."):
                index_data(output_path)
            console.print("[bold green]✓ Data indexed[/bold green]")

        next_steps = f"[bold]cd {output_path}[/bold]\n"
        if config.api_key_env_var:
            next_steps += f"[dim]cp .env.example .env  # fill in {config.api_key_env_var}[/dim]\n"
        next_steps += "[bold]python run.py[/bold]"
        if config.has_web_ui:
            next_steps += f"\n\nOpen [link]http://localhost:{config.port}[/link] in your browser"
        if config.has_terminal_ui:
            next_steps += "\n[bold]python client.py[/bold]  ← terminal UI"
        console.print(Panel(next_steps, title="[bold green]Next steps[/bold green]"))

        if config.auto_launch:
            console.print("[bold cyan]Launching chatbot...[/bold cyan]")
            launch_chatbot(output_path, config)
