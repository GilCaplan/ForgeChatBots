"""Streamlit web wizard UI."""
from __future__ import annotations

import json
from pathlib import Path


def run_streamlit() -> None:
    """Entry point called by __main__ when --ui web is chosen."""
    import streamlit.web.cli as stcli
    import sys

    sys.argv = ["streamlit", "run", __file__, "--server.headless", "true"]
    stcli.main()


# ── Streamlit page (executed by streamlit run) ────────────────────────────────

ACCENT_PRESETS = {
    "Blue": "#3b82f6",
    "Purple": "#8b5cf6",
    "Green": "#10b981",
    "Orange": "#f59e0b",
    "Red": "#ef4444",
    "Pink": "#ec4899",
    "Teal": "#14b8a6",
    "Custom": None,
}

LANGUAGES = [
    "English", "Spanish", "French", "German", "Italian", "Portuguese",
    "Dutch", "Russian", "Chinese (Simplified)", "Japanese", "Korean",
    "Arabic", "Hindi", "Turkish", "Polish", "Swedish", "Danish", "Norwegian",
]

AVATARS = ["🤖", "🧠", "💬", "🦾", "🎯", "🌟", "🔮", "🦊", "🐉", "👾",
           "🧙", "🦸", "🏆", "🌈", "⚡", "🔬", "📚", "🎓", "💡", "🛡️"]


def _get_ollama_models() -> list[str]:
    """Return list of locally available Ollama model names, or [] if Ollama isn't running."""
    try:
        import urllib.request, json
        with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=2) as r:
            data = json.loads(r.read())
        return [m["name"] for m in data.get("models", [])]
    except Exception:
        return []


def _generate_system_prompt(
    brief: str,
    bot_name: str,
    provider: str,
    api_key: str,
    ollama_model: str = "",
) -> tuple[str | None, str | None]:
    """Call the chosen LLM to draft a system prompt.

    Returns (result_text, error_message).
    """
    meta_prompt = (
        f"You are a professional AI assistant designer. "
        f"Write a concise, effective system prompt for a chatbot named '{bot_name or 'the chatbot'}'. "
        f"The system prompt should clearly define the bot's role, tone, scope, and any important rules. "
        f"Output ONLY the system prompt text — no explanations, no quotes, no markdown headers.\n\n"
        f"Bot description: {brief}"
    )

    try:
        if provider == "Anthropic":
            import anthropic
            client = anthropic.Anthropic(api_key=api_key)
            msg = client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=512,
                messages=[{"role": "user", "content": meta_prompt}],
            )
            return msg.content[0].text.strip(), None

        elif provider == "OpenAI":
            from openai import OpenAI
            client = OpenAI(api_key=api_key)
            resp = client.chat.completions.create(
                model="gpt-4o-mini",
                max_tokens=512,
                messages=[{"role": "user", "content": meta_prompt}],
            )
            return (resp.choices[0].message.content or "").strip(), None

        elif provider == "Gemini":
            import google.generativeai as genai
            genai.configure(api_key=api_key)
            model = genai.GenerativeModel("gemini-1.5-flash")
            resp = model.generate_content(meta_prompt)
            return resp.text.strip(), None

        elif provider == "Ollama":
            import ollama
            resp = ollama.chat(
                model=ollama_model,
                messages=[{"role": "user", "content": meta_prompt}],
            )
            return resp["message"]["content"].strip(), None

    except Exception as e:
        return None, str(e)

    return None, "Unknown provider"


def _streamlit_app() -> None:
    import streamlit as st
    from chatbot_forge.config.schema import (
        ChatbotConfig, DataSource, DataSourceType, LLMProvider,
        MODEL_OPTIONS, DEFAULT_MODELS,
    )
    from chatbot_forge.generator.engine import GeneratorEngine
    from chatbot_forge.setup_runner.installer import install_deps
    from chatbot_forge.setup_runner.indexer import index_data
    from chatbot_forge.setup_runner.launcher import launch_chatbot

    st.set_page_config(page_title="ChatbotForge", page_icon="🤖", layout="wide")

    st.title("🤖 ChatbotForge")
    st.caption("Generate a complete chatbot project from your configuration")

    if "step" not in st.session_state:
        st.session_state.step = 1
    if "config_data" not in st.session_state:
        st.session_state.config_data = {}
    if "generated_path" not in st.session_state:
        st.session_state.generated_path = None
    if "_uploader_key" not in st.session_state:
        st.session_state["_uploader_key"] = 0

    # ── Sidebar progress ─────────────────────────────────────────────────────
    steps = [
        "Identity", "LLM", "Personality", "Appearance & Auth",
        "Interface", "Data Sources", "Automation", "Review", "Done",
    ]
    with st.sidebar:
        st.markdown("### Progress")
        for i, s in enumerate(steps, 1):
            icon = "✅" if i < st.session_state.step else ("▶️" if i == st.session_state.step else "⬜")
            if i < st.session_state.step:
                # Completed steps are clickable — navigate back to edit
                if st.button(f"{icon} {i}. {s}", key=f"nav_{i}", use_container_width=True):
                    st.session_state.step = i
                    st.rerun()
            else:
                st.markdown(f"{icon} {i}. {s}")
        st.divider()
        if st.session_state.get("config_data"):
            st.download_button(
                "💾 Export config JSON",
                data=json.dumps(st.session_state.config_data, indent=2),
                file_name="chatbot_config.json",
                mime="application/json",
            )
        uploaded = st.file_uploader("📂 Import config JSON", type="json")
        if uploaded is not None:
            file_id = f"{uploaded.name}:{uploaded.size}"
            if st.session_state.get("_config_import_id") != file_id:
                try:
                    data = json.loads(uploaded.getvalue())
                    cfg = ChatbotConfig(**data)
                    # mode="json" serializes enums as plain strings so form
                    # widgets (which compare against string values) work correctly
                    st.session_state.config_data = cfg.model_dump(mode="json")
                    st.session_state._config_import_id = file_id
                    st.session_state.step = 1  # start at step 1 so user sees populated fields
                    st.success(f"Config '{uploaded.name}' loaded — review and edit each step.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Invalid config: {e}")

    step = st.session_state.step
    cd = st.session_state.config_data

    # ── Step 1: Identity ─────────────────────────────────────────────────────
    if step == 1:
        st.header("Step 1 · Identity")
        project_name = st.text_input(
            "Project name", value=cd.get("project_name", ""),
            placeholder="my_chatbot (lowercase_snake_case)",
            help="Used as the directory and Python package name",
        )
        display_name = st.text_input(
            "Display name", value=cd.get("chatbot_display_name", ""),
            placeholder="My Chatbot",
        )
        # ── System prompt — manual or AI-assisted ────────────────────────
        # If a generated suggestion is waiting, use it as the default value
        sp_default = st.session_state.pop("_generated_sp", None) or cd.get("system_prompt", "")

        system_prompt = st.text_area(
            "System prompt",
            value=sp_default,
            height=200,
            placeholder="You are a helpful assistant that specialises in...",
            help="Write your own or use the AI assistant below to generate one",
        )

        with st.expander("✨ Not sure what to write? Let AI draft it for you"):
            import os as _os
            brief = st.text_area(
                "Briefly describe what your chatbot should do",
                placeholder="e.g. A customer support bot for a SaaS product that helps users troubleshoot billing issues and account settings in a friendly, concise tone.",
                height=80,
                key="sp_brief",
            )

            _PROVIDERS = ["Anthropic", "OpenAI", "Gemini", "Ollama"]
            _ENV_KEYS = {"Anthropic": "ANTHROPIC_API_KEY", "OpenAI": "OPENAI_API_KEY", "Gemini": "GEMINI_API_KEY"}

            sp_provider = st.selectbox("Provider", _PROVIDERS, key="sp_provider")

            sp_api_key = ""
            sp_ollama_model = ""

            if sp_provider == "Ollama":
                _ollama_models = _get_ollama_models()
                if _ollama_models:
                    sp_ollama_model = st.selectbox("Model", _ollama_models, key="sp_ollama_model")
                else:
                    st.warning("Ollama is not running or has no models. Start Ollama and try again.")
            else:
                _env_var = _ENV_KEYS[sp_provider]
                _saved_key = st.session_state.get(f"_sp_apikey_{sp_provider}", _os.getenv(_env_var, ""))
                sp_api_key = st.text_input(
                    f"{sp_provider} API key",
                    value=_saved_key,
                    type="password",
                    placeholder=f"Paste your {sp_provider} key or set {_env_var}",
                    key=f"sp_keyinput_{sp_provider}",
                )
                if sp_api_key:
                    st.session_state[f"_sp_apikey_{sp_provider}"] = sp_api_key

            _can_generate = bool(brief.strip()) and (
                (sp_provider == "Ollama" and sp_ollama_model) or
                (sp_provider != "Ollama" and sp_api_key)
            )
            if st.button("✨ Generate system prompt", disabled=not _can_generate):
                with st.spinner("Generating..."):
                    generated, err = _generate_system_prompt(
                        brief.strip(), display_name.strip(),
                        sp_provider, sp_api_key, sp_ollama_model,
                    )
                if generated:
                    st.session_state["_generated_sp"] = generated
                    st.rerun()
                else:
                    st.error(f"Generation failed: {err}")

        output_dir = st.text_input("Output directory", value=cd.get("output_dir", "./output"))

        if st.button("Next →", type="primary"):
            import re
            if not re.match(r"^[a-zA-Z][a-zA-Z0-9_]{1,39}$", project_name):
                st.error("Project name must start with a letter, use only letters/digits/underscores (2–40 chars)")
            elif not display_name.strip():
                st.error("Display name is required")
            elif len(system_prompt.strip()) < 10:
                st.error("System prompt must be at least 10 characters")
            else:
                cd.update(
                    project_name=project_name, chatbot_display_name=display_name,
                    system_prompt=system_prompt, output_dir=output_dir,
                )
                st.session_state.step = 2
                st.rerun()

    # ── Step 2: LLM ──────────────────────────────────────────────────────────
    elif step == 2:
        st.header("Step 2 · LLM Configuration")
        col1, col2 = st.columns(2)
        with col1:
            provider_str = st.selectbox(
                "Provider", [p.value for p in LLMProvider],
                index=[p.value for p in LLMProvider].index(cd.get("llm_provider", "openai")),
            )
            provider = LLMProvider(provider_str)
            default_model = cd.get("model_name") or DEFAULT_MODELS[provider]
            model_options = MODEL_OPTIONS[provider]
            if default_model not in model_options:
                model_options = [default_model] + model_options
            model = st.selectbox("Model", model_options, index=model_options.index(default_model))
            if provider == LLMProvider.OLLAMA:
                st.info("Ollama runs locally — no API key required. Make sure Ollama is running.")
        with col2:
            temperature = st.slider("Temperature", 0.0, 2.0, value=float(cd.get("temperature", 0.7)), step=0.05)
            max_tokens = st.slider("Max tokens", 128, 8192, value=int(cd.get("max_tokens", 1024)), step=128)
            history_window = st.slider("History window (messages)", 0, 50, value=int(cd.get("history_window", 10)))
            streaming = st.toggle("Streaming responses", value=cd.get("streaming", True))

        col_back, col_next = st.columns([1, 4])
        with col_back:
            if st.button("← Back"):
                st.session_state.step = 1; st.rerun()
        with col_next:
            if st.button("Next →", type="primary"):
                cd.update(
                    llm_provider=provider_str, model_name=model,
                    temperature=temperature, max_tokens=max_tokens,
                    history_window=history_window, streaming=streaming,
                )
                st.session_state.step = 3; st.rerun()

    # ── Step 3: Personality ───────────────────────────────────────────────────
    elif step == 3:
        st.header("Step 3 · Personality")

        col1, col2 = st.columns(2)
        with col1:
            lang_options = LANGUAGES
            default_lang = cd.get("response_language", "English")
            if default_lang not in lang_options:
                lang_options = [default_lang] + lang_options
            response_language = st.selectbox(
                "Response language",
                lang_options,
                index=lang_options.index(default_lang),
                help="The chatbot will always respond in this language",
            )

            style_options = ["friendly", "professional", "technical", "concise"]
            response_style = st.radio(
                "Response style",
                style_options,
                index=style_options.index(cd.get("response_style", "friendly")),
                horizontal=True,
                help="Sets the tone for how the chatbot writes its replies",
            )

        with col2:
            chat_mode = st.radio(
                "Chat mode",
                ["conversation", "single_shot"],
                index=["conversation", "single_shot"].index(cd.get("chat_mode", "conversation")),
                horizontal=True,
                help=(
                    "**Conversation** — remembers history across messages.\n"
                    "**Single-shot** — each message is answered independently."
                ),
            )
            if chat_mode == "conversation":
                st.info("💬 The chatbot keeps a rolling history of the last N messages (set in LLM step).")
            else:
                st.info("⚡ Each question is answered in isolation — no memory of previous messages.")

            enable_safety_prompt = st.toggle(
                "Enable prompt-injection protection",
                value=cd.get("enable_safety_prompt", True),
                help="Appends security instructions to the system prompt to resist jailbreaks",
            )
            if enable_safety_prompt:
                st.success("🛡️ Safety instructions will be added to the system prompt.")

        col_back, col_next = st.columns([1, 4])
        with col_back:
            if st.button("← Back"):
                st.session_state.step = 2; st.rerun()
        with col_next:
            if st.button("Next →", type="primary"):
                cd.update(
                    response_language=response_language,
                    response_style=response_style,
                    chat_mode=chat_mode,
                    enable_safety_prompt=enable_safety_prompt,
                )
                st.session_state.step = 4; st.rerun()

    # ── Step 4: Appearance & Auth ─────────────────────────────────────────────
    elif step == 4:
        st.header("Step 4 · Appearance & Auth")

        st.subheader("🎨 Theme & Style")
        col1, col2, col3 = st.columns(3)
        with col1:
            web_theme = st.radio(
                "Color theme",
                ["dark", "light"],
                index=["dark", "light"].index(cd.get("web_theme", "dark")),
                horizontal=True,
            )
        with col2:
            preset_names = list(ACCENT_PRESETS.keys())
            current_accent = cd.get("accent_color", "#3b82f6")
            # Find which preset matches
            reverse_presets = {v: k for k, v in ACCENT_PRESETS.items() if v}
            default_preset = reverse_presets.get(current_accent, "Custom")
            chosen_preset = st.selectbox(
                "Accent color",
                preset_names,
                index=preset_names.index(default_preset),
            )
            if chosen_preset == "Custom":
                accent_color = st.color_picker("Pick accent color", value=current_accent)
            else:
                accent_color = ACCENT_PRESETS[chosen_preset]
                st.markdown(
                    f"<div style='width:32px;height:32px;background:{accent_color};border-radius:6px;margin-top:8px'></div>",
                    unsafe_allow_html=True,
                )
        with col3:
            avatar_idx = AVATARS.index(cd.get("chatbot_avatar", "🤖")) if cd.get("chatbot_avatar", "🤖") in AVATARS else 0
            chatbot_avatar = st.selectbox("Chatbot avatar", AVATARS, index=avatar_idx)

        st.subheader("💬 Chat Defaults")
        welcome_message = st.text_area(
            "Welcome message",
            value=cd.get("welcome_message", ""),
            placeholder="Hello! How can I help you today?",
            help="Shown as a card at the top of the chat. Leave blank to disable.",
            height=80,
        )

        starter_raw = "\n".join(cd.get("starter_prompts", []))
        starter_input = st.text_area(
            "Starter prompts (one per line)",
            value=starter_raw,
            placeholder="What can you help me with?\nTell me a fun fact\nExplain quantum computing simply",
            help="Clickable suggestion chips shown to the user before they start typing.",
            height=100,
        )
        starter_prompts = [s.strip() for s in starter_input.splitlines() if s.strip()]

        st.subheader("🔐 Authentication")
        auth_mode = st.radio(
            "Login mode",
            ["none", "name_only", "name_password"],
            index=["none", "name_only", "name_password"].index(cd.get("auth_mode", "none")),
            horizontal=True,
            captions=[
                "Anyone can chat",
                "User enters a name (scopes history)",
                "Username + password required",
            ],
        )

        auth_users = cd.get("auth_users", [])
        if auth_mode == "name_password":
            st.markdown("**User accounts** — define allowed username/password pairs")
            with st.expander("➕ Add user account", expanded=not auth_users):
                new_username = st.text_input("Username")
                new_password = st.text_input("Password", type="password")
                if st.button("Add user"):
                    if new_username.strip() and new_password.strip():
                        auth_users = [u for u in auth_users if u.get("username") != new_username.strip().lower()]
                        auth_users.append({"username": new_username.strip().lower(), "password": new_password})
                        cd["auth_users"] = auth_users
                        st.rerun()
                    else:
                        st.warning("Both username and password are required")

            if auth_users:
                st.markdown("**Configured users:**")
                for i, u in enumerate(auth_users):
                    cols = st.columns([3, 1])
                    cols[0].markdown(f"👤 `{u['username']}`")
                    if cols[1].button("Remove", key=f"rm_user_{i}"):
                        auth_users.pop(i)
                        cd["auth_users"] = auth_users
                        st.rerun()
            else:
                st.warning("Add at least one user account.")
        else:
            auth_users = []

        col_back, col_next = st.columns([1, 4])
        with col_back:
            if st.button("← Back"):
                st.session_state.step = 3; st.rerun()
        with col_next:
            if st.button("Next →", type="primary"):
                if auth_mode == "name_password" and not auth_users:
                    st.error("Add at least one user account, or choose a different auth mode.")
                else:
                    cd.update(
                        web_theme=web_theme,
                        accent_color=accent_color,
                        chatbot_avatar=chatbot_avatar,
                        welcome_message=welcome_message,
                        starter_prompts=starter_prompts,
                        auth_mode=auth_mode,
                        auth_users=auth_users,
                    )
                    st.session_state.step = 5; st.rerun()

    # ── Step 5: Interface ─────────────────────────────────────────────────────
    elif step == 5:
        st.header("Step 5 · Interface")
        ui_choice = st.radio(
            "Generated chatbot UI",
            ["web", "terminal", "both"],
            index=["web", "terminal", "both"].index(cd.get("output_ui", "both")),
            horizontal=True,
        )
        port = st.number_input("Web port", min_value=1024, max_value=65535, value=int(cd.get("port", 8000)))

        col_back, col_next = st.columns([1, 4])
        with col_back:
            if st.button("← Back"):
                st.session_state.step = 4; st.rerun()
        with col_next:
            if st.button("Next →", type="primary"):
                cd.update(output_ui=ui_choice, port=port)
                st.session_state.step = 6; st.rerun()

    # ── Step 6: Data Sources ──────────────────────────────────────────────────
    elif step == 6:
        import tempfile
        st.header("Step 6 · Data Sources (RAG)")
        enable_rag = st.toggle("Enable RAG (Retrieval-Augmented Generation)", value=cd.get("enable_rag", False))

        # Auto-detect source type from file extension
        EXT_TO_TYPE = {
            ".pdf": "pdf", ".csv": "csv",
            ".txt": "text", ".rst": "text",
            ".json": "json",
            ".md": "markdown", ".markdown": "markdown",
        }
        ALL_FILE_EXTENSIONS = ["pdf", "csv", "txt", "rst", "json", "md", "markdown"]
        URL_TYPES = ("web_url", "api_endpoint")

        sources = cd.get("data_sources", [])
        if enable_rag:
            st.markdown("**Add data sources** — upload files or enter paths/URLs.")
            with st.expander("➕ Add data sources", expanded=not sources):
                add_method = st.radio(
                    "Add via",
                    ["📁 Upload files", "🗂 Enter local path", "🌐 URL / API endpoint"],
                    horizontal=True,
                    key="add_method",
                )

                pending: list[dict] = []  # sources ready to be committed

                if add_method == "📁 Upload files":
                    uploaded_files = st.file_uploader(
                        "Choose one or more files (any supported type)",
                        type=ALL_FILE_EXTENSIONS,
                        accept_multiple_files=True,
                        key=f"src_uploader_{st.session_state['_uploader_key']}",
                    )
                    if uploaded_files:
                        for uf in uploaded_files:
                            ext = Path(uf.name).suffix.lower()
                            detected = EXT_TO_TYPE.get(ext, "text")
                            suffix = Path(uf.name).suffix
                            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
                            tmp.write(uf.getbuffer())
                            tmp.close()
                            pending.append({
                                "source_type": detected,
                                "path_or_url": tmp.name,
                                "description": None,
                                "source_filename": uf.name,
                            })
                            st.caption(f"📄 **{uf.name}** → `{detected}` ({len(uf.getbuffer()):,} bytes)")

                elif add_method == "🗂 Enter local path":
                    src_type = st.selectbox(
                        "File type", [t.value for t in DataSourceType if t.value not in URL_TYPES],
                        key="new_src_type_path",
                    )
                    src_path = st.text_input(
                        "Local file path",
                        placeholder="/Users/you/documents/data.pdf",
                        key="src_path_input",
                    ).strip()
                    src_desc = st.text_input("Description (optional)", key="new_src_desc_path")
                    if src_path:
                        pending.append({
                            "source_type": src_type,
                            "path_or_url": src_path,
                            "description": src_desc or None,
                            "source_filename": Path(src_path).name,
                        })

                else:  # URL / API
                    src_type = st.selectbox(
                        "Type", [t.value for t in DataSourceType if t.value in URL_TYPES],
                        key="new_src_type_url",
                    )
                    src_path = st.text_input(
                        "URL or endpoint",
                        placeholder="https://example.com/page  or  https://api.example.com/data",
                        key="src_url_input",
                    ).strip()
                    src_desc = st.text_input("Description (optional)", key="new_src_desc_url")
                    if src_path:
                        pending.append({
                            "source_type": src_type,
                            "path_or_url": src_path,
                            "description": src_desc or None,
                            "source_filename": None,
                        })

                btn_label = f"Add {len(pending)} source{'s' if len(pending) != 1 else ''}" if pending else "Add source"
                if st.button(btn_label, disabled=not pending):
                    for entry in pending:
                        sources.append(entry)
                    cd["data_sources"] = sources
                    # Bump uploader key to clear the file widget after adding
                    st.session_state["_uploader_key"] += 1
                    st.rerun()

            if sources:
                st.markdown("**Current sources:**")
                for i, s in enumerate(sources):
                    # Display the original filename (if uploaded) or the path/URL
                    display_name = s.get("source_filename") or s["path_or_url"]
                    cols = st.columns([4, 1])
                    label = f"`{s['source_type']}` — **{Path(display_name).name}**"
                    if s.get("description"):
                        label += f"  _{s['description']}_"
                    cols[0].markdown(label)
                    if cols[1].button("✕ Remove", key=f"rm_{i}"):
                        sources.pop(i)
                        cd["data_sources"] = sources
                        st.rerun()

            col1, col2 = st.columns(2)
            with col1:
                cd["chunk_size"] = st.number_input("Chunk size (tokens)", 64, 4096, value=int(cd.get("chunk_size", 512)))
            with col2:
                cd["chunk_overlap"] = st.number_input("Chunk overlap (tokens)", 0, 512, value=int(cd.get("chunk_overlap", 64)))
        else:
            sources = []

        col_back, col_next = st.columns([1, 4])
        with col_back:
            if st.button("← Back"):
                st.session_state.step = 5; st.rerun()
        with col_next:
            if st.button("Next →", type="primary"):
                cd.update(enable_rag=enable_rag, data_sources=sources)
                st.session_state.step = 7; st.rerun()

    # ── Step 7: Automation ────────────────────────────────────────────────────
    elif step == 7:
        st.header("Step 7 · Automation")
        auto_install = st.toggle("Auto-install dependencies", value=cd.get("auto_install", True))
        auto_index = st.toggle(
            "Auto-index data (run ingest)", value=cd.get("auto_index", True),
            disabled=not cd.get("enable_rag"),
        )
        auto_launch = st.toggle("Auto-launch chatbot after setup", value=cd.get("auto_launch", False))

        col_back, col_next = st.columns([1, 4])
        with col_back:
            if st.button("← Back"):
                st.session_state.step = 6; st.rerun()
        with col_next:
            if st.button("Review →", type="primary"):
                cd.update(auto_install=auto_install, auto_index=auto_index, auto_launch=auto_launch)
                st.session_state.step = 8; st.rerun()

    # ── Step 8: Review & Generate ─────────────────────────────────────────────
    elif step == 8:
        st.header("Step 8 · Review & Generate")
        try:
            config = ChatbotConfig(**cd)
        except Exception as e:
            st.error(f"Configuration error: {e}")
            if st.button("← Back to fix"):
                st.session_state.step = 1; st.rerun()
            return

        col1, col2 = st.columns(2)
        with col1:
            st.markdown(f"**Project:** `{config.project_name}`")
            st.markdown(f"**Display:** {config.chatbot_avatar} {config.chatbot_display_name}")
            st.markdown(f"**LLM:** {config.llm_provider.value} / `{config.model_name}`")
            st.markdown(f"**Temperature:** {config.temperature}  |  **Max tokens:** {config.max_tokens}")
            st.markdown(f"**Streaming:** {config.streaming}  |  **History:** {config.history_window} msgs")
            st.markdown(f"**Chat mode:** {config.chat_mode}  |  **Style:** {config.response_style}")
            st.markdown(f"**Language:** {config.response_language}")
            st.markdown(f"**Safety prompt:** {'✅' if config.enable_safety_prompt else '❌'}")
        with col2:
            st.markdown(f"**UI:** {config.output_ui}  |  **Port:** {config.port}")
            st.markdown(f"**Theme:** {config.web_theme}  |  **Accent:** {config.accent_color}")
            st.markdown(f"**Auth mode:** {config.auth_mode}")
            if config.auth_users:
                st.markdown(f"**Users:** {', '.join(u['username'] for u in config.auth_users)}")
            st.markdown(f"**RAG:** {'✅ enabled' if config.enable_rag else '❌ disabled'}")
            st.markdown(f"**Data sources:** {len(config.data_sources)}")
            st.markdown(f"**Output:** `{config.output_dir}/{config.project_name}`")

        with st.expander("System prompt"):
            st.code(config.system_prompt, language="text")

        if config.welcome_message:
            with st.expander("Welcome message"):
                st.info(config.welcome_message)

        if config.starter_prompts:
            with st.expander(f"Starter prompts ({len(config.starter_prompts)})"):
                for sp in config.starter_prompts:
                    st.markdown(f"- {sp}")

        if config.data_sources:
            with st.expander("Data sources"):
                for ds in config.data_sources:
                    st.markdown(f"- `{ds.source_type.value}` — {ds.path_or_url}")

        col_back, col_gen = st.columns([1, 4])
        with col_back:
            if st.button("← Back"):
                st.session_state.step = 7; st.rerun()
        with col_gen:
            if st.button("🚀 Generate Project", type="primary"):
                progress_bar = st.progress(0.0, text="Starting...")
                log = st.empty()
                messages: list[str] = []

                def on_progress(msg: str, pct: float) -> None:
                    progress_bar.progress(pct, text=msg)
                    messages.append(msg)
                    log.code("\n".join(messages[-10:]))

                try:
                    engine = GeneratorEngine(config, on_progress=on_progress)
                    out = engine.generate()
                    st.session_state.generated_path = str(out)
                    st.session_state.config_generated = config

                    if config.auto_install:
                        with st.spinner("Installing dependencies..."):
                            install_deps(out)
                    if config.auto_index and config.enable_rag:
                        with st.spinner("Indexing data sources..."):
                            index_data(out)

                    st.session_state.step = 9
                    st.rerun()
                except Exception as e:
                    st.error(f"Generation failed: {e}")

    # ── Step 9: Done ──────────────────────────────────────────────────────────
    elif step == 9:
        config = st.session_state.get("config_generated")
        out = st.session_state.generated_path
        st.success(f"✅ Project generated at `{out}`")
        st.balloons()

        if config:
            st.markdown("### Next steps")
            cmd = f"cd {out}\n"
            if config.api_key_env_var:
                cmd += f"cp .env.example .env  # fill in your {config.api_key_env_var}\n"
            cmd += "python run.py"
            if config.has_web_ui:
                cmd += f"\n# Then open http://localhost:{config.port}"
            if config.has_terminal_ui:
                cmd += "\n# In another terminal: python client.py"
            st.code(cmd, language="bash")

            if config.enable_rag:
                st.info(f"**Data indexing:** run `python ingest/ingest.py` inside `{out}` to build the vector index.")

            if config.welcome_message:
                st.info(f"**Welcome message:** \"{config.welcome_message}\"")

            if config.auth_mode != "none":
                st.info(f"**Auth mode:** {config.auth_mode} — users must identify themselves to chat.")

            if config.auto_launch:
                # Launch once per session — guard against re-runs re-launching
                if not st.session_state.get("_server_launched"):
                    st.warning("Auto-launch is enabled — starting server...")
                    try:
                        port = launch_chatbot(Path(out), config)
                        st.session_state["_server_launched"] = True
                        st.session_state["_server_port"] = port
                    except Exception as e:
                        st.error(f"Launch failed: {e}")
                if st.session_state.get("_server_launched"):
                    port = st.session_state.get("_server_port", config.port)
                    st.success(f"Server running at [http://localhost:{port}](http://localhost:{port})")

        if st.button("🔄 Build another chatbot"):
            st.session_state.step = 1
            st.session_state.config_data = {}
            st.session_state.generated_path = None
            st.session_state.pop("_server_launched", None)
            st.session_state.pop("_server_port", None)
            st.rerun()


# ── Dual-mode: importable entry point + direct streamlit execution ─────────────
# Only run the app when streamlit actually executes this file (not on import).
try:
    from streamlit.runtime.scriptrunner import get_script_run_ctx as _get_ctx
    if _get_ctx() is not None:
        _streamlit_app()
except ImportError:
    pass


class WebUI:
    def run(self) -> None:
        import subprocess
        import sys
        subprocess.run(
            [sys.executable, "-m", "streamlit", "run", __file__,
             "--server.headless", "false"],
            check=False,
        )
