from dataclasses import dataclass

from chatbot_forge.config.schema import ChatbotConfig


@dataclass
class TemplateFile:
    template: str   # path relative to templates/ dir
    output: str     # path relative to generated project root


def get_manifest(config: ChatbotConfig) -> list[TemplateFile]:
    files: list[TemplateFile] = []

    # ── Base scaffolding (always) ─────────────────────────────────────────────
    files += [
        TemplateFile("_base/env_example.j2", ".env.example"),
        TemplateFile("_base/gitignore.j2", ".gitignore"),
        TemplateFile("_base/README.md.j2", "README.md"),
        TemplateFile("pyproject.toml.j2", "pyproject.toml"),
        TemplateFile("requirements.txt.j2", "requirements.txt"),
    ]

    # ── Backend (always) ─────────────────────────────────────────────────────
    files += [
        TemplateFile("backend/run.py.j2", "run.py"),
        TemplateFile("backend/main.py.j2", "app/main.py"),
        TemplateFile("backend/init.py.j2", "app/__init__.py"),
        TemplateFile("backend/routers/chat.py.j2", "app/routers/chat.py"),
        TemplateFile("backend/routers/health.py.j2", "app/routers/health.py"),
    ]
    if config.auth_mode == "name_password":
        files.append(TemplateFile("backend/routers/auth.py.j2", "app/routers/auth.py"))
    files.append(TemplateFile("backend/routers/settings.py.j2", "app/routers/settings.py"))
    files += [
        TemplateFile("backend/services/llm_service.py.j2", "app/services/llm_service.py"),
        TemplateFile("backend/services/settings_service.py.j2", "app/services/settings_service.py"),
        TemplateFile("backend/services/chat_history.py.j2", "app/services/chat_history.py"),
        TemplateFile("backend/models/schemas.py.j2", "app/models/schemas.py"),
        TemplateFile("backend/core/config.py.j2", "app/core/config.py"),
    ]

    # ── RAG (conditional) ────────────────────────────────────────────────────
    if config.enable_rag:
        files += [
            TemplateFile("backend/services/rag_service.py.j2", "app/services/rag_service.py"),
            TemplateFile("backend/core/database.py.j2", "app/core/database.py"),
            TemplateFile("backend/routers/manage.py.j2", "app/routers/manage.py"),
            TemplateFile("data_ingest/ingest.py.j2", "ingest/ingest.py"),
            TemplateFile("data_ingest/chunker.py.j2", "ingest/chunker.py"),
            TemplateFile("data_ingest/init.py.j2", "ingest/__init__.py"),
            TemplateFile("data_ingest/loaders/init.py.j2", "ingest/loaders/__init__.py"),
        ]
        if config.has_pdf:
            files.append(TemplateFile("data_ingest/loaders/pdf_loader.py.j2", "ingest/loaders/pdf_loader.py"))
        if config.has_csv:
            files.append(TemplateFile("data_ingest/loaders/csv_loader.py.j2", "ingest/loaders/csv_loader.py"))
        if config.has_text or config.has_markdown:
            files.append(TemplateFile("data_ingest/loaders/text_loader.py.j2", "ingest/loaders/text_loader.py"))
        if config.has_json:
            files.append(TemplateFile("data_ingest/loaders/json_loader.py.j2", "ingest/loaders/json_loader.py"))
        if config.has_url:
            files.append(TemplateFile("data_ingest/loaders/url_loader.py.j2", "ingest/loaders/url_loader.py"))
        if config.has_api_source:
            files.append(TemplateFile("data_ingest/loaders/api_loader.py.j2", "ingest/loaders/api_loader.py"))

    # ── Web UI (conditional) ─────────────────────────────────────────────────
    if config.has_web_ui:
        files.append(TemplateFile("frontend/web/index.html.j2", "static/index.html"))

    # ── Terminal client (conditional) ────────────────────────────────────────
    if config.has_terminal_ui:
        files.append(TemplateFile("frontend/terminal/client.py.j2", "client.py"))

    return files
