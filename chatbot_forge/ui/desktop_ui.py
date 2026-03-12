"""Tkinter desktop wizard UI."""
from __future__ import annotations

import json
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk
from pathlib import Path

from chatbot_forge.config.schema import (
    ChatbotConfig, DataSource, DataSourceType, LLMProvider,
    MODEL_OPTIONS, DEFAULT_MODELS,
)
from chatbot_forge.generator.engine import GeneratorEngine
from chatbot_forge.setup_runner.installer import install_deps
from chatbot_forge.setup_runner.indexer import index_data
from chatbot_forge.setup_runner.launcher import launch_chatbot

FONT = ("Helvetica", 11)
FONT_BOLD = ("Helvetica", 11, "bold")
FONT_TITLE = ("Helvetica", 14, "bold")
PAD = {"padx": 12, "pady": 6}


def _label_entry(parent, label: str, default: str = "", width: int = 40) -> tk.StringVar:
    var = tk.StringVar(value=default)
    tk.Label(parent, text=label, font=FONT_BOLD, anchor="w").pack(fill="x", **PAD)
    tk.Entry(parent, textvariable=var, width=width, font=FONT).pack(fill="x", **PAD)
    return var


class DesktopUI:
    def run(self) -> None:
        self.root = tk.Tk()
        self.root.title("ChatbotForge")
        self.root.geometry("860x700")
        self.root.resizable(True, True)

        self._data_sources: list[DataSource] = []
        self._auth_users: list[dict] = []
        self._build_ui()
        self.root.mainloop()

    def _build_ui(self) -> None:
        root = self.root

        # Header
        tk.Label(root, text="🤖  ChatbotForge", font=("Helvetica", 18, "bold"),
                 fg="#2563eb").pack(pady=(16, 4))
        tk.Label(root, text="Generate a complete chatbot project from configuration",
                 font=FONT, fg="#6b7280").pack(pady=(0, 8))

        # Notebook
        nb = ttk.Notebook(root)
        nb.pack(fill="both", expand=True, padx=16, pady=8)

        self._tab_identity(nb)
        self._tab_llm(nb)
        self._tab_personality(nb)
        self._tab_appearance(nb)
        self._tab_interface(nb)
        self._tab_data(nb)
        self._tab_automation(nb)

        # Bottom bar
        bar = tk.Frame(root)
        bar.pack(fill="x", padx=16, pady=8)
        tk.Button(bar, text="Import JSON", command=self._import_config, font=FONT).pack(side="left")
        tk.Button(bar, text="Export JSON", command=self._export_config, font=FONT).pack(side="left", padx=8)
        tk.Button(bar, text="🚀  Generate", command=self._generate,
                  font=FONT_BOLD, bg="#2563eb", fg="white",
                  activebackground="#1d4ed8").pack(side="right")

        # Progress
        self.progress_var = tk.DoubleVar()
        self.progress_label = tk.StringVar(value="Ready")
        ttk.Progressbar(root, variable=self.progress_var, maximum=1.0).pack(
            fill="x", padx=16, pady=(0, 4))
        tk.Label(root, textvariable=self.progress_label, font=("Helvetica", 9),
                 fg="#6b7280").pack()

    # ── Tabs ──────────────────────────────────────────────────────────────────

    def _tab_identity(self, nb: ttk.Notebook) -> None:
        f = ttk.Frame(nb); nb.add(f, text="1 · Identity")
        self.v_project_name = _label_entry(f, "Project name (lowercase_snake_case)", "my_chatbot")
        self.v_display_name = _label_entry(f, "Display name", "My Chatbot")

        tk.Label(f, text="System prompt", font=FONT_BOLD, anchor="w").pack(fill="x", **PAD)
        self.w_system_prompt = scrolledtext.ScrolledText(f, height=8, font=FONT, wrap="word")
        self.w_system_prompt.pack(fill="both", expand=True, **PAD)
        self.w_system_prompt.insert("1.0", "You are a helpful assistant.")

        self.v_output_dir = _label_entry(f, "Output directory", "./output")
        tk.Button(f, text="Browse…", command=self._browse_output, font=FONT).pack(anchor="w", padx=12)

    def _tab_llm(self, nb: ttk.Notebook) -> None:
        f = ttk.Frame(nb); nb.add(f, text="2 · LLM")

        tk.Label(f, text="Provider", font=FONT_BOLD, anchor="w").pack(fill="x", **PAD)
        self.v_provider = tk.StringVar(value="openai")
        cb_provider = ttk.Combobox(f, textvariable=self.v_provider,
                                   values=[p.value for p in LLMProvider], state="readonly")
        cb_provider.pack(fill="x", **PAD)
        cb_provider.bind("<<ComboboxSelected>>", self._on_provider_change)

        tk.Label(f, text="Model", font=FONT_BOLD, anchor="w").pack(fill="x", **PAD)
        self.v_model = tk.StringVar(value=DEFAULT_MODELS[LLMProvider.OPENAI])
        self.cb_model = ttk.Combobox(f, textvariable=self.v_model,
                                     values=MODEL_OPTIONS[LLMProvider.OPENAI])
        self.cb_model.pack(fill="x", **PAD)

        row = tk.Frame(f); row.pack(fill="x", **PAD)
        tk.Label(row, text="Temperature", font=FONT_BOLD).grid(row=0, column=0, sticky="w")
        self.v_temperature = tk.DoubleVar(value=0.7)
        tk.Scale(row, variable=self.v_temperature, from_=0.0, to=2.0,
                 resolution=0.05, orient="horizontal", length=200).grid(row=0, column=1, padx=8)

        tk.Label(row, text="Max tokens", font=FONT_BOLD).grid(row=1, column=0, sticky="w", pady=8)
        self.v_max_tokens = tk.IntVar(value=1024)
        tk.Spinbox(row, from_=128, to=16384, increment=128,
                   textvariable=self.v_max_tokens, width=8).grid(row=1, column=1, sticky="w", padx=8)

        tk.Label(row, text="History window", font=FONT_BOLD).grid(row=2, column=0, sticky="w")
        self.v_history_window = tk.IntVar(value=10)
        tk.Spinbox(row, from_=0, to=100, textvariable=self.v_history_window, width=6).grid(
            row=2, column=1, sticky="w", padx=8)

        self.v_streaming = tk.BooleanVar(value=True)
        tk.Checkbutton(f, text="Streaming responses", variable=self.v_streaming,
                       font=FONT).pack(anchor="w", **PAD)

    def _tab_personality(self, nb: ttk.Notebook) -> None:
        f = ttk.Frame(nb); nb.add(f, text="3 · Personality")

        tk.Label(f, text="Response language", font=FONT_BOLD, anchor="w").pack(fill="x", **PAD)
        self.v_response_language = tk.StringVar(value="English")
        ttk.Combobox(f, textvariable=self.v_response_language, values=[
            "English", "Spanish", "French", "German", "Italian", "Portuguese",
            "Dutch", "Russian", "Chinese (Simplified)", "Japanese", "Korean",
            "Arabic", "Hindi", "Turkish", "Polish",
        ]).pack(fill="x", **PAD)

        tk.Label(f, text="Response style", font=FONT_BOLD, anchor="w").pack(fill="x", **PAD)
        self.v_response_style = tk.StringVar(value="friendly")
        style_frame = tk.Frame(f); style_frame.pack(anchor="w", **PAD)
        for val in ["friendly", "professional", "technical", "concise"]:
            tk.Radiobutton(style_frame, text=val.capitalize(), variable=self.v_response_style,
                           value=val, font=FONT).pack(side="left", padx=8)

        tk.Label(f, text="Chat mode", font=FONT_BOLD, anchor="w").pack(fill="x", **PAD)
        self.v_chat_mode = tk.StringVar(value="conversation")
        mode_frame = tk.Frame(f); mode_frame.pack(anchor="w", **PAD)
        tk.Radiobutton(mode_frame, text="Conversation (multi-turn with history)",
                       variable=self.v_chat_mode, value="conversation", font=FONT).pack(anchor="w")
        tk.Radiobutton(mode_frame, text="Single-shot (each query is independent)",
                       variable=self.v_chat_mode, value="single_shot", font=FONT).pack(anchor="w")

        self.v_enable_safety_prompt = tk.BooleanVar(value=True)
        tk.Checkbutton(f, text="Enable prompt-injection protection (recommended)",
                       variable=self.v_enable_safety_prompt, font=FONT).pack(anchor="w", **PAD)
        tk.Label(f, text="Appends security instructions to the system prompt to resist jailbreaks.",
                 font=("Helvetica", 9), fg="#6b7280").pack(anchor="w", padx=12)

    def _tab_appearance(self, nb: ttk.Notebook) -> None:
        f = ttk.Frame(nb); nb.add(f, text="4 · Appearance & Auth")

        # Theme
        tk.Label(f, text="Web UI theme", font=FONT_BOLD, anchor="w").pack(fill="x", **PAD)
        self.v_web_theme = tk.StringVar(value="dark")
        theme_frame = tk.Frame(f); theme_frame.pack(anchor="w", **PAD)
        for val in ["dark", "light"]:
            tk.Radiobutton(theme_frame, text=val.capitalize(), variable=self.v_web_theme,
                           value=val, font=FONT).pack(side="left", padx=8)

        # Accent color
        tk.Label(f, text="Accent color (CSS hex)", font=FONT_BOLD, anchor="w").pack(fill="x", **PAD)
        accent_row = tk.Frame(f); accent_row.pack(fill="x", **PAD)
        self.v_accent_color = tk.StringVar(value="#3b82f6")
        tk.Entry(accent_row, textvariable=self.v_accent_color, width=12, font=FONT).pack(side="left")
        tk.Label(accent_row, text=" Presets:", font=FONT).pack(side="left", padx=4)
        for name, hex_val in [("Blue", "#3b82f6"), ("Purple", "#8b5cf6"), ("Green", "#10b981"),
                               ("Orange", "#f59e0b"), ("Pink", "#ec4899")]:
            tk.Button(accent_row, text=name, font=("Helvetica", 9),
                      command=lambda v=hex_val: self.v_accent_color.set(v)).pack(side="left", padx=2)

        # Avatar & welcome
        row = tk.Frame(f); row.pack(fill="x", **PAD)
        tk.Label(row, text="Avatar emoji", font=FONT_BOLD).pack(side="left")
        self.v_chatbot_avatar = tk.StringVar(value="🤖")
        tk.Entry(row, textvariable=self.v_chatbot_avatar, width=5, font=("Helvetica", 14)).pack(side="left", padx=8)

        tk.Label(f, text="Welcome message (leave blank to disable)", font=FONT_BOLD, anchor="w").pack(fill="x", **PAD)
        self.v_welcome_message = tk.StringVar(value="")
        tk.Entry(f, textvariable=self.v_welcome_message, width=60, font=FONT).pack(fill="x", **PAD)

        tk.Label(f, text="Starter prompts (one per line)", font=FONT_BOLD, anchor="w").pack(fill="x", **PAD)
        self.w_starters = scrolledtext.ScrolledText(f, height=4, font=FONT, wrap="word")
        self.w_starters.pack(fill="x", **PAD)

        # Auth
        tk.Label(f, text="Authentication mode", font=FONT_BOLD, anchor="w").pack(fill="x", **PAD)
        self.v_auth_mode = tk.StringVar(value="none")
        auth_frame = tk.Frame(f); auth_frame.pack(anchor="w", **PAD)
        for val, label in [("none", "None (open)"), ("name_only", "Name only"), ("name_password", "Name + Password")]:
            tk.Radiobutton(auth_frame, text=label, variable=self.v_auth_mode,
                           value=val, font=FONT, command=self._on_auth_change).pack(side="left", padx=8)

        # User list (for name_password)
        self.auth_user_frame = tk.LabelFrame(f, text="User accounts (name_password mode)", font=FONT)
        self.auth_user_frame.pack(fill="x", **PAD)
        add_row = tk.Frame(self.auth_user_frame); add_row.pack(fill="x", pady=4)
        tk.Label(add_row, text="Username", font=FONT).pack(side="left", padx=4)
        self.v_new_username = tk.StringVar()
        tk.Entry(add_row, textvariable=self.v_new_username, width=16, font=FONT).pack(side="left")
        tk.Label(add_row, text="Password", font=FONT).pack(side="left", padx=4)
        self.v_new_password = tk.StringVar()
        tk.Entry(add_row, textvariable=self.v_new_password, width=16, show="*", font=FONT).pack(side="left")
        tk.Button(add_row, text="Add", command=self._add_auth_user,
                  bg="#059669", fg="white").pack(side="left", padx=6)
        self.auth_users_list = tk.Listbox(self.auth_user_frame, height=4, font=FONT)
        self.auth_users_list.pack(fill="x", padx=4, pady=4)
        tk.Button(self.auth_user_frame, text="Remove selected",
                  command=self._remove_auth_user).pack(anchor="w", padx=4, pady=2)
        self._on_auth_change()  # set initial state

    def _tab_interface(self, nb: ttk.Notebook) -> None:
        f = ttk.Frame(nb); nb.add(f, text="5 · Interface")
        tk.Label(f, text="Generated chatbot UI", font=FONT_BOLD).pack(**PAD)
        self.v_ui = tk.StringVar(value="both")
        for val, label in [("web", "Web (browser)"), ("terminal", "Terminal"), ("both", "Both")]:
            tk.Radiobutton(f, text=label, variable=self.v_ui, value=val, font=FONT).pack(anchor="w", padx=24)

        row = tk.Frame(f); row.pack(fill="x", **PAD)
        tk.Label(row, text="Port", font=FONT_BOLD).pack(side="left")
        self.v_port = tk.IntVar(value=8000)
        tk.Spinbox(row, from_=1024, to=65535, textvariable=self.v_port, width=8).pack(side="left", padx=8)

    def _tab_data(self, nb: ttk.Notebook) -> None:
        f = ttk.Frame(nb); nb.add(f, text="6 · Data Sources")
        self.v_enable_rag = tk.BooleanVar(value=False)
        tk.Checkbutton(f, text="Enable RAG (Retrieval-Augmented Generation)",
                       variable=self.v_enable_rag, font=FONT_BOLD).pack(anchor="w", **PAD)

        add_frame = tk.LabelFrame(f, text="Add data source", font=FONT); add_frame.pack(fill="x", **PAD)
        row = tk.Frame(add_frame); row.pack(fill="x", pady=4)

        tk.Label(row, text="Type", font=FONT).pack(side="left", padx=4)
        self.v_src_type = tk.StringVar(value="pdf")
        ttk.Combobox(row, textvariable=self.v_src_type,
                     values=[t.value for t in DataSourceType], width=10,
                     state="readonly").pack(side="left", padx=4)

        self.v_src_path = tk.StringVar()
        tk.Entry(row, textvariable=self.v_src_path, width=36, font=FONT).pack(side="left", padx=4)
        tk.Button(row, text="Browse…", command=self._browse_source).pack(side="left", padx=2)
        tk.Button(row, text="Add", command=self._add_source,
                  bg="#059669", fg="white").pack(side="left", padx=4)

        tk.Label(f, text="Added sources:", font=FONT_BOLD).pack(anchor="w", **PAD)
        self.sources_list = tk.Listbox(f, height=8, font=FONT)
        self.sources_list.pack(fill="both", expand=True, **PAD)
        tk.Button(f, text="Remove selected", command=self._remove_source).pack(anchor="w", padx=12)

        row2 = tk.Frame(f); row2.pack(fill="x", **PAD)
        tk.Label(row2, text="Chunk size", font=FONT).pack(side="left")
        self.v_chunk_size = tk.IntVar(value=512)
        tk.Spinbox(row2, from_=64, to=4096, increment=64, textvariable=self.v_chunk_size, width=6).pack(side="left", padx=4)
        tk.Label(row2, text="Overlap", font=FONT).pack(side="left", padx=8)
        self.v_chunk_overlap = tk.IntVar(value=64)
        tk.Spinbox(row2, from_=0, to=512, increment=16, textvariable=self.v_chunk_overlap, width=6).pack(side="left", padx=4)

    def _tab_automation(self, nb: ttk.Notebook) -> None:
        f = ttk.Frame(nb); nb.add(f, text="7 · Automation")
        self.v_auto_install = tk.BooleanVar(value=True)
        self.v_auto_index = tk.BooleanVar(value=True)
        self.v_auto_launch = tk.BooleanVar(value=False)
        tk.Checkbutton(f, text="Auto-install dependencies after generation",
                       variable=self.v_auto_install, font=FONT).pack(anchor="w", **PAD)
        tk.Checkbutton(f, text="Auto-index data after generation (runs ingest script)",
                       variable=self.v_auto_index, font=FONT).pack(anchor="w", **PAD)
        tk.Checkbutton(f, text="Auto-launch chatbot after setup (blocking)",
                       variable=self.v_auto_launch, font=FONT).pack(anchor="w", **PAD)

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _on_provider_change(self, _=None) -> None:
        provider = LLMProvider(self.v_provider.get())
        self.cb_model["values"] = MODEL_OPTIONS[provider]
        self.v_model.set(DEFAULT_MODELS[provider])

    def _on_auth_change(self) -> None:
        state = "normal" if self.v_auth_mode.get() == "name_password" else "disabled"
        for w in self.auth_user_frame.winfo_children():
            try:
                w.configure(state=state)
            except tk.TclError:
                pass
            for ww in w.winfo_children():
                try:
                    ww.configure(state=state)
                except tk.TclError:
                    pass

    def _browse_output(self) -> None:
        d = filedialog.askdirectory()
        if d:
            self.v_output_dir.set(d)

    def _browse_source(self) -> None:
        f = filedialog.askopenfilename()
        if f:
            self.v_src_path.set(f)

    def _add_source(self) -> None:
        path = self.v_src_path.get().strip()
        if not path:
            messagebox.showwarning("Missing", "Enter a file path or URL")
            return
        src = DataSource(source_type=DataSourceType(self.v_src_type.get()), path_or_url=path)
        self._data_sources.append(src)
        self.sources_list.insert("end", f"[{src.source_type.value}] {path}")
        self.v_src_path.set("")

    def _remove_source(self) -> None:
        sel = self.sources_list.curselection()
        if sel:
            idx = sel[0]
            self._data_sources.pop(idx)
            self.sources_list.delete(idx)

    def _add_auth_user(self) -> None:
        uname = self.v_new_username.get().strip().lower()
        pwd = self.v_new_password.get().strip()
        if not uname or not pwd:
            messagebox.showwarning("Missing", "Both username and password are required")
            return
        self._auth_users = [u for u in self._auth_users if u["username"] != uname]
        self._auth_users.append({"username": uname, "password": pwd})
        self.auth_users_list.delete(0, "end")
        for u in self._auth_users:
            self.auth_users_list.insert("end", f"👤 {u['username']}")
        self.v_new_username.set("")
        self.v_new_password.set("")

    def _remove_auth_user(self) -> None:
        sel = self.auth_users_list.curselection()
        if sel:
            idx = sel[0]
            self._auth_users.pop(idx)
            self.auth_users_list.delete(idx)

    def _get_starter_prompts(self) -> list[str]:
        raw = self.w_starters.get("1.0", "end")
        return [line.strip() for line in raw.splitlines() if line.strip()]

    def _build_config(self) -> ChatbotConfig:
        return ChatbotConfig(
            project_name=self.v_project_name.get().strip(),
            chatbot_display_name=self.v_display_name.get().strip(),
            system_prompt=self.w_system_prompt.get("1.0", "end").strip(),
            output_dir=self.v_output_dir.get().strip(),
            llm_provider=LLMProvider(self.v_provider.get()),
            model_name=self.v_model.get(),
            temperature=self.v_temperature.get(),
            max_tokens=self.v_max_tokens.get(),
            streaming=self.v_streaming.get(),
            history_window=self.v_history_window.get(),
            response_language=self.v_response_language.get(),
            response_style=self.v_response_style.get(),
            chat_mode=self.v_chat_mode.get(),
            enable_safety_prompt=self.v_enable_safety_prompt.get(),
            web_theme=self.v_web_theme.get(),
            accent_color=self.v_accent_color.get().strip(),
            chatbot_avatar=self.v_chatbot_avatar.get().strip() or "🤖",
            welcome_message=self.v_welcome_message.get().strip(),
            starter_prompts=self._get_starter_prompts(),
            auth_mode=self.v_auth_mode.get(),
            auth_users=self._auth_users if self.v_auth_mode.get() == "name_password" else [],
            output_ui=self.v_ui.get(),
            port=self.v_port.get(),
            enable_rag=self.v_enable_rag.get(),
            data_sources=self._data_sources,
            chunk_size=self.v_chunk_size.get(),
            chunk_overlap=self.v_chunk_overlap.get(),
            auto_install=self.v_auto_install.get(),
            auto_index=self.v_auto_index.get(),
            auto_launch=self.v_auto_launch.get(),
        )

    def _generate(self) -> None:
        try:
            config = self._build_config()
        except Exception as e:
            messagebox.showerror("Configuration error", str(e))
            return

        def run() -> None:
            def on_progress(msg: str, pct: float) -> None:
                self.root.after(0, lambda: self.progress_var.set(pct))
                self.root.after(0, lambda: self.progress_label.set(msg))

            try:
                engine = GeneratorEngine(config, on_progress=on_progress)
                out = engine.generate()

                if config.auto_install:
                    on_progress("Installing dependencies…", 0.9)
                    install_deps(out)
                if config.auto_index and config.enable_rag:
                    on_progress("Indexing data…", 0.95)
                    index_data(out)

                self.root.after(0, lambda: self._on_done(out, config))
            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror("Error", str(e)))

        threading.Thread(target=run, daemon=True).start()

    def _on_done(self, out: Path, config: ChatbotConfig) -> None:
        self.progress_var.set(1.0)
        self.progress_label.set(f"Done! → {out}")
        msg = f"Project generated at:\n{out}\n\nNext:\n  cd {out}\n  python run.py"
        if config.has_web_ui:
            msg += f"\n\nOpen http://localhost:{config.port}"
        if config.auth_mode != "none":
            msg += f"\n\nAuth mode: {config.auth_mode}"
        messagebox.showinfo("Success 🎉", msg)
        if config.auto_launch:
            launch_chatbot(out, config)

    def _export_config(self) -> None:
        try:
            config = self._build_config()
        except Exception as e:
            messagebox.showerror("Error", str(e)); return
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON", "*.json")])
        if path:
            Path(path).write_text(config.model_dump_json(indent=2))
            messagebox.showinfo("Saved", f"Config saved to {path}")

    def _import_config(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("JSON", "*.json")])
        if not path:
            return
        try:
            config = ChatbotConfig.model_validate_json(Path(path).read_text())
            self.v_project_name.set(config.project_name)
            self.v_display_name.set(config.chatbot_display_name)
            self.w_system_prompt.delete("1.0", "end")
            self.w_system_prompt.insert("1.0", config.system_prompt)
            self.v_output_dir.set(config.output_dir)
            self.v_provider.set(config.llm_provider.value)
            self._on_provider_change()
            self.v_model.set(config.model_name)
            self.v_temperature.set(config.temperature)
            self.v_max_tokens.set(config.max_tokens)
            self.v_streaming.set(config.streaming)
            self.v_history_window.set(config.history_window)
            self.v_response_language.set(config.response_language)
            self.v_response_style.set(config.response_style)
            self.v_chat_mode.set(config.chat_mode)
            self.v_enable_safety_prompt.set(config.enable_safety_prompt)
            self.v_web_theme.set(config.web_theme)
            self.v_accent_color.set(config.accent_color)
            self.v_chatbot_avatar.set(config.chatbot_avatar)
            self.v_welcome_message.set(config.welcome_message)
            self.w_starters.delete("1.0", "end")
            self.w_starters.insert("1.0", "\n".join(config.starter_prompts))
            self.v_auth_mode.set(config.auth_mode)
            self._auth_users = list(config.auth_users)
            self.auth_users_list.delete(0, "end")
            for u in self._auth_users:
                self.auth_users_list.insert("end", f"👤 {u['username']}")
            self._on_auth_change()
            self.v_ui.set(config.output_ui)
            self.v_port.set(config.port)
            self.v_enable_rag.set(config.enable_rag)
            self._data_sources = list(config.data_sources)
            self.sources_list.delete(0, "end")
            for s in self._data_sources:
                self.sources_list.insert("end", f"[{s.source_type.value}] {s.path_or_url}")
            messagebox.showinfo("Imported", f"Config loaded: {config.project_name}")
        except Exception as e:
            messagebox.showerror("Import failed", str(e))
