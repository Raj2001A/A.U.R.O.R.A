---
title: A.U.R.O.R.A
emoji: 🎙️
colorFrom: indigo
colorTo: blue
sdk: docker
app_port: 8000
pinned: false
---

# A.U.R.O.R.A — AI Voice Assistant

**Augmented Unified Reasoning & Orchestration Responsive Assistant**

A full-stack, production-grade personal AI assistant with voice interaction, long-term semantic memory, document RAG, and a native desktop wrapper — all running locally or deployable to the cloud via API inference.

---

### 🚀 Live Deployments

* **🎙️ Live Demo (Hugging Face Spaces):** [aurora-ai-assistant on Hugging Face](https://huggingface.co/spaces/Rajan2001/aurora-ai-assistant)
* **🌐 Web Application (Render):** [aurora-ai-assistant.onrender.com/ui](https://aurora-ai-assistant.onrender.com/ui)

> **Demo only:** this app uses a shared default login, so please don't upload private data.

---

## ✨ Features

- **🎙️ Real-Time Voice Pipeline** — Browser mic → Whisper STT → LLM → Edge-TTS with streaming audio output
- **🧠 Semantic Memory (RAG)** — ChromaDB vector store + SQLite for persistent long-term memory across sessions
- **📄 Document Ingestion** — Upload PDFs/TXTs and query them semantically mid-conversation
- **⚡ Streaming Responses** — Server-Sent Events for word-by-word token delivery, no waiting
- **🖥️ Native Desktop App** — Tauri v2 (Rust) wrapper with system tray, global hotkey `Ctrl+Shift+A`, and sidecar process management
- **☁️ Cloud-Ready** — Plug in a `GROQ_API_KEY` or `OPENAI_API_KEY` to run on any cloud platform without Ollama

---

## 🏗️ Architecture

```
User (Voice/Text)
    │
    ▼
FastAPI Backend (Python)
    ├── STT: Whisper (local) / Groq Whisper (cloud)
    ├── Intent Classifier: sentence-transformers (MiniLM)
    ├── Memory: SQLite (facts) + ChromaDB (embeddings)
    ├── LLM: Ollama (local) ← auto-swaps → Groq / OpenAI (cloud)
    └── TTS: Edge-TTS / ElevenLabs
    │
    ▼
Tauri Desktop Shell (Rust) ── or ── Browser at /ui
```

---

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- [Ollama](https://ollama.com) (for local inference) **or** a `GROQ_API_KEY`

### Local Setup

```bash
git clone https://github.com/your-username/aurora-ai-assistant
cd aurora-ai-assistant

python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

pip install -r requirements.txt
```

Create a `.env` file (copy from `.env.example`):

```env
# For local inference
LLM_MODEL=aurora
OLLAMA_BASE_URL=http://localhost:11434

# For cloud inference (optional — overrides local Ollama)
GROQ_API_KEY=your_groq_key_here
```

Start the app:

```bash
uvicorn aurora_app.main:app --port 8000
```

Open your browser at **http://localhost:8000/ui**

---

## ☁️ Cloud Deployment (Render / Railway / HuggingFace Spaces)

This app ships with a `Dockerfile`. Deploy in one command:

1. Set the environment variable `GROQ_API_KEY` in your cloud provider's dashboard
2. Point to this repo — the `Dockerfile` handles the rest
3. Access your live app at `https://your-app.onrender.com/ui`

The backend auto-detects whether a cloud API key is present and routes inference accordingly.

---

## 📁 Project Structure

```
aurora-ai-assistant/
├── aurora_app/         # FastAPI app, routers, schemas
├── core/               # Orchestrator, intent classifier, context builder
├── llm/                # LLM clients (Ollama, Cloud/Groq)
├── memory/             # SQLite + ChromaDB memory backends
├── voice/              # Whisper STT, Edge-TTS, ElevenLabs TTS
├── tools/              # Web search, note management, system tools
├── static/             # Web frontend (HTML/CSS/JS)
├── aurora-desktop/     # Tauri v2 desktop wrapper (Rust)
├── Dockerfile          # Cloud deployment
└── requirements.txt
```

---

## 🛠️ Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python, FastAPI, Uvicorn |
| LLM (local) | Ollama (Qwen 2.5 7B / aurora fine-tune) |
| LLM (cloud) | Groq API / OpenAI API |
| STT | faster-whisper |
| TTS | Edge-TTS, ElevenLabs |
| Memory | SQLite, ChromaDB |
| Embeddings | sentence-transformers (MiniLM-L6) |
| Desktop | Tauri v2 (Rust) |
| Frontend | Vanilla HTML/CSS/JS |

---

## 📄 License

MIT
