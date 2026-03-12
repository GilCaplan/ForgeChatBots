from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field, model_validator


class LLMProvider(str, Enum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    GEMINI = "gemini"
    OLLAMA = "ollama"


DEFAULT_MODELS: dict[LLMProvider, str] = {
    LLMProvider.OPENAI: "gpt-4o-mini",
    LLMProvider.ANTHROPIC: "claude-3-5-haiku-20241022",
    LLMProvider.GEMINI: "gemini-2.0-flash",
    LLMProvider.OLLAMA: "llama3.2",
}

MODEL_OPTIONS: dict[LLMProvider, list[str]] = {
    LLMProvider.OPENAI: ["gpt-4o", "gpt-4o-mini", "gpt-3.5-turbo"],
    LLMProvider.ANTHROPIC: [
        "claude-opus-4-6",
        "claude-sonnet-4-6",
        "claude-3-5-haiku-20241022",
    ],
    LLMProvider.GEMINI: ["gemini-2.0-flash", "gemini-1.5-pro", "gemini-1.5-flash"],
    LLMProvider.OLLAMA: ["llama3.2", "llama3.1", "mistral", "gemma2", "phi3", "codellama"],
}

API_KEY_ENV_VARS: dict[LLMProvider, Optional[str]] = {
    LLMProvider.OPENAI: "OPENAI_API_KEY",
    LLMProvider.ANTHROPIC: "ANTHROPIC_API_KEY",
    LLMProvider.GEMINI: "GEMINI_API_KEY",
    LLMProvider.OLLAMA: None,
}

RESPONSE_STYLES = ["friendly", "professional", "technical", "concise"]
CHAT_MODES = ["conversation", "single_shot"]
WEB_THEMES = ["dark", "light"]
AUTH_MODES = ["none", "name_only", "name_password"]
ACCENT_PRESETS = {
    "blue":   "#3b82f6",
    "purple": "#8b5cf6",
    "green":  "#10b981",
    "orange": "#f97316",
    "pink":   "#ec4899",
    "red":    "#ef4444",
    "teal":   "#14b8a6",
}


class DataSourceType(str, Enum):
    PDF = "pdf"
    CSV = "csv"
    TEXT = "text"
    JSON = "json"
    MARKDOWN = "markdown"
    URL = "url"
    API = "api"


class DataSource(BaseModel):
    source_type: DataSourceType
    path_or_url: str = Field(..., description="Local file path or HTTP URL")
    description: Optional[str] = None
    source_filename: Optional[str] = Field(
        default=None,
        description="Original filename when file was uploaded (engine copies it to ./data/)",
    )
    api_headers: Optional[dict] = None
    api_payload: Optional[dict] = None


class ChatbotConfig(BaseModel):
    # ── Identity ──────────────────────────────────────────────────────────────
    project_name: str = Field(
        ...,
        pattern=r"^[a-zA-Z][a-zA-Z0-9_]{1,39}$",
        description="Snake_case identifier (used as directory & package name)",
    )
    chatbot_display_name: str = Field(..., description="Human-readable chatbot name")
    system_prompt: str = Field(..., min_length=10, description="AI behaviour instructions")
    output_dir: str = Field(default="./output", description="Where to create the project")

    # ── LLM ───────────────────────────────────────────────────────────────────
    llm_provider: LLMProvider = Field(default=LLMProvider.OPENAI)
    model_name: str = Field(default="", description="Model ID (blank = use default)")
    ollama_base_url: str = Field(default="http://localhost:11434")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int = Field(default=1024, ge=128, le=16384)
    streaming: bool = Field(default=True)
    history_window: int = Field(default=10, ge=0, le=100)

    # ── Personality ───────────────────────────────────────────────────────────
    response_language: str = Field(
        default="English",
        description="Language the bot always replies in (e.g. Hebrew, French)",
    )
    response_style: str = Field(
        default="friendly",
        description="friendly | professional | technical | concise",
    )
    chat_mode: str = Field(
        default="conversation",
        description="conversation (multi-turn with history) | single_shot (each query independent)",
    )
    enable_safety_prompt: bool = Field(
        default=True,
        description="Inject prompt-injection protection into the system prompt",
    )

    # ── Web UI customisation ──────────────────────────────────────────────────
    web_theme: str = Field(default="dark", description="dark | light")
    accent_color: str = Field(default="#3b82f6", description="CSS hex accent colour")
    chatbot_avatar: str = Field(default="🤖", description="Emoji or 2-char initials shown in UI")
    welcome_message: str = Field(
        default="",
        description="Greeting card shown before the first message (optional)",
    )
    starter_prompts: list[str] = Field(
        default_factory=list,
        description="Clickable example questions shown at chat start",
    )

    # ── Authentication ────────────────────────────────────────────────────────
    auth_mode: str = Field(
        default="none",
        description="none | name_only (enter name to identify session) | name_password (static user list)",
    )
    auth_users: list[dict] = Field(
        default_factory=list,
        description="For name_password mode: [{'username': 'alice', 'password': 'secret'}, ...]",
    )

    # ── Data & RAG ────────────────────────────────────────────────────────────
    enable_rag: bool = Field(default=False)
    data_sources: list[DataSource] = Field(default_factory=list)
    chunk_size: int = Field(default=512, ge=64, le=4096)
    chunk_overlap: int = Field(default=64, ge=0, le=512)
    chroma_collection_name: str = Field(default="")
    chroma_persist_dir: str = Field(default="./chroma_db")

    # ── Output ────────────────────────────────────────────────────────────────
    output_ui: str = Field(default="both", description="web | terminal | both")
    port: int = Field(default=8000, ge=1024, le=65535)
    host: str = Field(default="0.0.0.0")

    # ── Automation ────────────────────────────────────────────────────────────
    auto_install: bool = Field(default=True)
    auto_index: bool = Field(default=True)
    auto_launch: bool = Field(default=False)

    @model_validator(mode="after")
    def _apply_defaults(self) -> "ChatbotConfig":
        if not self.model_name:
            self.model_name = DEFAULT_MODELS[self.llm_provider]
        if not self.chroma_collection_name:
            self.chroma_collection_name = f"{self.project_name}_collection"
        if self.data_sources and not self.enable_rag:
            self.enable_rag = True
        if self.output_ui not in ("web", "terminal", "both"):
            self.output_ui = "both"
        if self.response_style not in RESPONSE_STYLES:
            self.response_style = "friendly"
        if self.chat_mode not in CHAT_MODES:
            self.chat_mode = "conversation"
        if self.web_theme not in WEB_THEMES:
            self.web_theme = "dark"
        if self.auth_mode not in AUTH_MODES:
            self.auth_mode = "none"
        return self

    # ── Computed properties ───────────────────────────────────────────────────
    @property
    def api_key_env_var(self) -> Optional[str]:
        return API_KEY_ENV_VARS[self.llm_provider]

    @property
    def has_web_ui(self) -> bool:
        return self.output_ui in ("web", "both")

    @property
    def has_terminal_ui(self) -> bool:
        return self.output_ui in ("terminal", "both")

    @property
    def has_pdf(self) -> bool:
        return any(d.source_type == DataSourceType.PDF for d in self.data_sources)

    @property
    def has_csv(self) -> bool:
        return any(d.source_type == DataSourceType.CSV for d in self.data_sources)

    @property
    def has_text(self) -> bool:
        return any(d.source_type == DataSourceType.TEXT for d in self.data_sources)

    @property
    def has_url(self) -> bool:
        return any(d.source_type == DataSourceType.URL for d in self.data_sources)

    @property
    def has_api_source(self) -> bool:
        return any(d.source_type == DataSourceType.API for d in self.data_sources)

    @property
    def has_json(self) -> bool:
        return any(d.source_type == DataSourceType.JSON for d in self.data_sources)

    @property
    def has_markdown(self) -> bool:
        return any(d.source_type == DataSourceType.MARKDOWN for d in self.data_sources)

    @property
    def has_file_sources(self) -> bool:
        return self.has_pdf or self.has_csv or self.has_text or self.has_json or self.has_markdown

    @property
    def is_single_shot(self) -> bool:
        return self.chat_mode == "single_shot"

    @property
    def requires_auth(self) -> bool:
        return self.auth_mode != "none"
