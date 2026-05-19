"""
tools/system_tools.py
Safe, lightweight system tools for OpenClaw function calling.
Uses psutil for system metrics and basic file I/O.
"""

import psutil
import os
import logging
from config.settings import settings

logger = logging.getLogger(settings.APP_NAME)

# Max chars to read from a file to prevent RAM overload
_MAX_FILE_READ = 2000

# Allowed file extensions (safety guardrail)
_SAFE_EXTENSIONS = {
    ".txt", ".md", ".py", ".json", ".yaml", ".yml", ".toml",
    ".cfg", ".ini", ".log", ".csv", ".html", ".css", ".js",
    ".env", ".bat", ".ps1", ".sh",
}

# Blocked paths (never read from these)
_BLOCKED_PATHS = {"C:\\Windows\\System32", "C:\\Windows\\SysWOW64"}


def get_system_status() -> str:
    """Return CPU, RAM, battery, and disk usage as a formatted string."""
    try:
        cpu = psutil.cpu_percent(interval=0.5)
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage("C:\\")

        lines = [
            f"CPU Usage: {cpu}%",
            f"RAM: {mem.used // (1024**2)}MB / {mem.total // (1024**2)}MB ({mem.percent}%)",
            f"Disk (C:): {disk.used // (1024**3)}GB / {disk.total // (1024**3)}GB ({disk.percent}%)",
        ]

        battery = psutil.sensors_battery()
        if battery:
            plug = "Plugged In" if battery.power_plugged else "On Battery"
            lines.append(f"Battery: {battery.percent}% ({plug})")
        else:
            lines.append("Battery: N/A (Desktop or not detected)")

        return "\n".join(lines)
    except Exception as e:
        logger.error(f"get_system_status error: {e}")
        return f"Error reading system status: {e}"


def read_local_file(filepath: str) -> str:
    """
    Read a text file safely.
    - Path must exist and be a file.
    - Extension must be in the safe list.
    - Content is truncated to _MAX_FILE_READ chars.
    """
    try:
        filepath = os.path.abspath(filepath)

        # Block dangerous directories
        for blocked in _BLOCKED_PATHS:
            if filepath.startswith(blocked):
                return f"Access denied: {blocked} is a protected system directory."

        # Extension check
        _, ext = os.path.splitext(filepath)
        if ext.lower() not in _SAFE_EXTENSIONS:
            return f"Cannot read files with extension '{ext}'. Allowed: {', '.join(sorted(_SAFE_EXTENSIONS))}"

        if not os.path.isfile(filepath):
            return f"File not found: {filepath}"

        size = os.path.getsize(filepath)
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            content = f.read(_MAX_FILE_READ)

        truncated = " [TRUNCATED]" if size > _MAX_FILE_READ else ""
        return f"--- {os.path.basename(filepath)} ({size} bytes){truncated} ---\n{content}"

    except Exception as e:
        logger.error(f"read_local_file error: {e}")
        return f"Error reading file: {e}"


def execute_safe_powershell(command: str) -> str:
    """
    Execute a non-destructive PowerShell command.
    Blocked patterns prevent file deletion, registry edits, etc.
    """
    import subprocess

    # Destructive command blocklist
    _BLOCKED_COMMANDS = [
        "remove-item", "del ", "rmdir", "format ", "reg delete",
        "stop-process", "kill ", "shutdown", "restart-computer",
        "set-executionpolicy", "invoke-webrequest", "invoke-expression",
        "iex ", "new-service", "sc delete",
    ]

    lower = command.lower().strip()
    for blocked in _BLOCKED_COMMANDS:
        if blocked in lower:
            return f"Blocked: '{blocked}' is a destructive command and cannot be executed."

    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", command],
            capture_output=True,
            text=True,
            timeout=10,
            cwd=os.path.expanduser("~"),
        )
        output = result.stdout.strip() or result.stderr.strip() or "(No output)"
        # Truncate long outputs
        if len(output) > 1500:
            output = output[:1500] + "\n... [TRUNCATED]"
        return output
    except subprocess.TimeoutExpired:
        return "Command timed out (10s limit)."
    except Exception as e:
        logger.error(f"execute_safe_powershell error: {e}")
        return f"Error executing command: {e}"


def search_documents(query: str) -> str:
    """
    Search ingested documents stored in ChromaDB using semantic similarity.

    CoVe guarantee: top_k is capped at 3 to stay within the 7B model's
    8192-token context window. Each chunk is max ~400 chars, so 3 chunks
    = ~1200 chars, well within safe limits.

    Args:
        query: Natural language question or keyword string.

    Returns:
        Formatted string of matching document excerpts, or a not-found message.
    """
    try:
        from memory.vector_store import VectorStore
        vs = VectorStore()
        results = vs.query_similarity(query, n_results=3)

        if not results:
            return "No relevant documents found. You may need to upload a document first."

        lines = [f"[Document Search Results for: '{query}']", ""]
        for i, chunk in enumerate(results, 1):
            lines.append(f"Excerpt {i}:\n{chunk.strip()}")
            lines.append("")

        return "\n".join(lines)

    except Exception as e:
        logger.error(f"search_documents error: {e}")
        return f"Document search failed: {e}"


def save_memory(fact: str, category: str = "general") -> str:
    """
    Save a permanent fact about the user or the environment to long-term memory.
    
    This function stores the fact in both the SQLite database (for fast lookup) 
    and ChromaDB (for semantic similarity queries), ensuring the AI remembers it 
    across all future conversations.

    Args:
        fact: The specific piece of information to remember (e.g., "The user loves Python", "The project is called Aurora").
        category: An optional category for the fact (e.g., "preferences", "identity", "project"). Defaults to "general".

    Returns:
        A confirmation message indicating successful storage.
    """
    try:
        from memory.vector_store import VectorStore
        from memory.long_term_store import LongTermStore
        from memory.db_session import AsyncSessionLocal
        import asyncio

        # 1. Save to VectorStore (ChromaDB)
        vs = VectorStore()
        vs.add_memory(
            text=fact,
            metadata={"category": category, "confirmed": True, "type": "user_fact"}
        )

        # 2. Save to LongTermStore (SQLite)
        async def _save_lt():
            async with AsyncSessionLocal() as db:
                lt_store = LongTermStore(db)
                await lt_store.add_fact(fact, category)

        # Handle async execution from synchronous tool context
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(_save_lt())
        except RuntimeError:
            asyncio.run(_save_lt())

        logger.info(f"Memory saved: [{category}] {fact}")
        return f"Successfully saved to permanent memory: '{fact}'."

    except Exception as e:
        logger.error(f"save_memory error: {e}")
        return f"Failed to save memory: {e}"
