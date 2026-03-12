# ChatbotForge 🤖

Generate a complete, runnable chatbot project from a simple configuration wizard — no boilerplate, no copy-pasting.

---

## What it does

You answer a few questions (name, system prompt, which AI model, data sources, etc.) and ChatbotForge writes an entire chatbot codebase for you:

- **FastAPI backend** with SSE streaming
- **Web UI** — dark-theme chat interface that streams in the browser
- **Terminal client** — rich-styled CLI chat
- **RAG pipeline** — ChromaDB vector store + document ingestion (if you add data sources)
  - Supports PDF, CSV, plain text, Markdown, JSON, URLs, and API sources
  - Responses cite verified sources (`[Source N]`) that cannot be hallucinated
- Provider-specific LLM code for **OpenAI, Anthropic (Claude), Google Gemini, or Ollama (local)**
- **Edit mode** — re-open the wizard with an existing project's config to regenerate with changes
- **In-project settings panel** — gear icon in the chatbot's web UI lets you update appearance and add/remove data sources without regenerating

---

## Requirements

### Python

Python **3.10 or later** is required.

```bash
python --version   # must be 3.10+
```

### Install ChatbotForge itself

```bash
cd chatbot_forge
pip install -e .
```

This installs the `chatbot-forge` command and all wizard dependencies (`streamlit`, `rich`, `questionary`, `jinja2`, `pydantic`).

### For generated chatbots that use Ollama (local AI)

Install [Ollama](https://ollama.com) and pull the model you want:

```bash
# Install Ollama from https://ollama.com/download, then:
ollama pull llama3.2        # default local model
ollama pull mistral         # alternative
```

Make sure Ollama is running before starting your chatbot:

```bash
ollama serve   # or it starts automatically on macOS
```

### For generated chatbots that use cloud APIs

You will need an API key for whichever provider you choose:

| Provider  | Get a key at |
|-----------|-------------|
| OpenAI    | https://platform.openai.com/api-keys |
| Anthropic | https://console.anthropic.com |
| Google Gemini | https://aistudio.google.com/app/apikey |

---

## Running ChatbotForge

From inside the `chatbot_forge/` folder:

```bash
# Choose your preferred interface:

python -m chatbot_forge --ui terminal   # Terminal wizard  (recommended for quick start)
python -m chatbot_forge --ui web        # Browser wizard   (most visual, runs Streamlit)
python -m chatbot_forge --ui desktop    # Desktop GUI      (Tkinter window)

# Or just run it and pick at the prompt:
python -m chatbot_forge
```

### Skip the wizard with a saved config

Any config can be exported as JSON and replayed later:

```bash
python -m chatbot_forge --config my_bot_config.json
```

### Edit an existing generated project

Re-open the wizard pre-populated with an existing project's configuration. Make changes and regenerate:

```bash
python -m chatbot_forge --edit ./output/my_bot
```

### Edit a running chatbot's appearance or data sources

Click the **⚙️** gear icon in the chatbot's web UI header to open the settings panel:

- **Appearance tab** — change display name, welcome message, and starter prompts (live, no restart needed)
- **Data Sources tab** — add/remove files or URLs and reindex the vector store (RAG projects only)

---

## Step-by-step example (terminal UI)

```
$ python -m chatbot_forge --ui terminal

╔══════════════════════════════╗
║  🤖  ChatbotForge            ║
╚══════════════════════════════╝

── Step 1 · Identity ──────────────────
Project name (lowercase_snake_case) [my_chatbot]: movie_recommender
Display name [Movie Recommender]: MovieBot
System prompt (end with a line containing just '.'):
  You are MovieBot, a friendly movie recommendation assistant.
  Help users find great films based on their mood and preferences.
  .
Output directory [./output]: ./output

── Step 2 · LLM Provider ──────────────
LLM provider: ollama
Model (ollama): llama3.2
Temperature (0.0–2.0) [0.7]: 0.8
Max tokens [1024]: 512
Enable streaming responses? [Y/n]: Y

── Step 3 · Interface ─────────────────
Generated chatbot UI: both
Port [8000]: 8000

── Step 4 · Data Sources (RAG) ────────
Add data sources for RAG? [y/N]: N

── Step 5 · Automation ────────────────
Auto-install dependencies after generation? [Y/n]: Y
Auto-index data after generation? [Y/n]: N
Auto-launch chatbot after setup? [y/N]: N

Generate this project? [Y/n]: Y

  ✓ Project generated: ./output/movie_recommender
  ✓ Dependencies installed
```

---

## Running the generated chatbot

After generation, go into the project folder:

```bash
cd output/movie_recommender

# 1. Copy and fill in environment variables (skip for Ollama)
cp .env.example .env
# Edit .env and set your API key (e.g. OPENAI_API_KEY=sk-...)

# 2. Start the server
python run.py
```

### Web UI

Open **http://localhost:8000** in your browser.

### Terminal client (in a second terminal)

```bash
cd output/movie_recommender
python client.py
```

### With RAG (if you added data sources)

```bash
# First run ingest to build the vector index
python ingest/ingest.py

# Then start the server
python run.py
```

---

## What gets generated

```
output/{project_name}/
├── run.py                     ← start here: python run.py
├── app/
│   ├── main.py                ← FastAPI app
│   ├── routers/chat.py        ← /api/chat (SSE), /api/chats, history
│   ├── services/llm_service.py  ← your chosen provider only
│   ├── services/rag_service.py  ← RAG (only if data sources added)
│   ├── services/chat_history.py
│   ├── models/schemas.py
│   └── core/config.py
├── static/index.html          ← web UI (if web/both chosen)
├── client.py                  ← terminal client (if terminal/both chosen)
├── ingest/                    ← data ingestion (only if RAG enabled)
│   ├── ingest.py              ← python ingest/ingest.py to build index
│   └── loaders/               ← pdf / csv / text / markdown / json / url / api loaders
├── data/                      ← your data files copied here at generation time
├── chroma_db/                 ← ChromaDB vector store (built by ingest.py)
├── requirements.txt           ← only deps you actually need
├── pyproject.toml
├── .env.example
└── README.md
```

---

## Supported configurations

| Choice | Options |
|--------|---------|
| LLM provider | `openai`, `anthropic`, `gemini`, `ollama` |
| Generated UI | `web`, `terminal`, `both` |
| Data sources | PDF, CSV, plain text, Markdown, JSON files, URLs, API sources |
| RAG backend | ChromaDB (local, no external service needed) |

---

## API reference (generated chatbot)

| Endpoint | Method | Body / Params | Description |
|----------|--------|---------------|-------------|
| `/api/chat` | POST | `{message, chat_id?}` | Send message, returns SSE stream |
| `/api/chats` | GET | — | List all chat sessions |
| `/api/chats/{id}/history` | GET | — | Full message history |
| `/api/chats/{id}` | DELETE | — | Delete a chat session |
| `/api/manage/sources` | GET | — | List RAG data sources (RAG only) |
| `/api/manage/add-source` | POST | `{type, path/url/file}` | Add a data source (RAG only) |
| `/api/manage/sources/{index}` | DELETE | — | Remove a data source by index (RAG only) |
| `/api/manage/reindex` | POST | — | Re-run ingestion and reload vector store (RAG only) |
| `/health` | GET | — | Health check |
| `/` | GET | — | Web UI (if enabled) |

SSE events from `/api/chat`:

```json
{"text": "chunk of text", "chat_id": "uuid"}   // token chunk
{"done": true, "chat_id": "uuid"}               // stream complete
{"error": "message"}                            // on failure
```

---

## Troubleshooting

**`ModuleNotFoundError: No module named 'app'`**
→ Always run `python run.py` from the project root (where `run.py` lives), not from inside `app/`.

**Ollama connection error**
→ Make sure Ollama is running (`ollama serve`) and the model is pulled (`ollama pull llama3.2`).

**API key errors**
→ Copy `.env.example` to `.env` and fill in your key. The `.env` file must be in the project root.

**RAG returns no results**
→ Run `python ingest/ingest.py` first to build the ChromaDB index. Check that your file paths in the config are correct.

**Port already in use**
→ Change the port in `.env` (`PORT=8001`) or pass a different port when generating.
