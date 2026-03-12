from pathlib import Path
from typing import Any

import jinja2

from chatbot_forge.config.schema import ChatbotConfig

TEMPLATES_DIR = Path(__file__).parent.parent / "templates"


def build_jinja_env() -> jinja2.Environment:
    """Build Jinja2 environment with Python-safe custom delimiters.

    Uses [[ ]] for variables and [% %] for blocks so Python source code
    (f-strings, dict literals, format strings) passes through untouched.
    """
    return jinja2.Environment(
        loader=jinja2.FileSystemLoader(str(TEMPLATES_DIR)),
        block_start_string="[%",
        block_end_string="%]",
        variable_start_string="[[",
        variable_end_string="]]",
        comment_start_string="[#",
        comment_end_string="#]",
        autoescape=False,
        keep_trailing_newline=True,
        undefined=jinja2.StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )


def build_context(config: ChatbotConfig) -> dict[str, Any]:
    # mode="json" serializes all StrEnum fields (llm_provider, source_type, auth_mode, …)
    # to their plain string values so templates never see "DataSourceType.PDF" etc.
    ctx = config.model_dump(mode="json")
    # Computed properties are not in model_dump(); add them explicitly
    ctx["api_key_env_var"] = config.api_key_env_var
    ctx["has_web_ui"] = config.has_web_ui
    ctx["has_terminal_ui"] = config.has_terminal_ui
    ctx["has_pdf"] = config.has_pdf
    ctx["has_csv"] = config.has_csv
    ctx["has_text"] = config.has_text
    ctx["has_json"] = config.has_json
    ctx["has_markdown"] = config.has_markdown
    ctx["has_url"] = config.has_url
    ctx["has_api_source"] = config.has_api_source
    ctx["has_file_sources"] = config.has_file_sources
    ctx["is_single_shot"] = config.is_single_shot
    ctx["requires_auth"] = config.requires_auth
    return ctx


class Renderer:
    def __init__(self) -> None:
        self.env = build_jinja_env()

    def render(self, template_path: str, context: dict[str, Any]) -> str:
        template = self.env.get_template(template_path)
        return template.render(**context)

    def render_to_file(
        self, template_path: str, output_path: Path, context: dict[str, Any]
    ) -> None:
        content = self.render(template_path, context)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(content, encoding="utf-8")
