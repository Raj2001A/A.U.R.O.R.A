from pathlib import Path
from datetime import datetime
import json

NOTES_DIR = Path("user_data/notes")
NOTES_DIR.mkdir(parents=True, exist_ok=True)

class NoteManager:
    def create_note(self, title: str, content: str, tags: list = None) -> str:
        note = {
            "title": title,
            "content": content,
            "tags": tags or [],
            "created": datetime.now().isoformat()
        }
        safe_title = title.replace(' ', '_').replace('/', '_')[:50]
        filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{safe_title}.json"
        (NOTES_DIR / filename).write_text(json.dumps(note, indent=2))
        return f"Note '{title}' saved."

    def search_notes(self, query: str) -> str:
        results = []
        for f in NOTES_DIR.glob("*.json"):
            try:
                note = json.loads(f.read_text())
                if query.lower() in note.get("content", "").lower() or \
                   query.lower() in note.get("title", "").lower() or \
                   query.lower() in " ".join(note.get("tags", [])).lower():
                    results.append(f"- {note['title']} ({note['created'][:10]})")
            except json.JSONDecodeError:
                continue
        return "\n".join(results) if results else "No matching notes found."

    def list_notes(self) -> str:
        notes = []
        for f in sorted(NOTES_DIR.glob("*.json"), reverse=True)[:10]:
            try:
                note = json.loads(f.read_text())
                notes.append(f"- {note['title']} ({note['created'][:10]})")
            except json.JSONDecodeError:
                continue
        # Fallback to .txt files from old format
        for f in sorted(NOTES_DIR.glob("*.txt"), reverse=True)[:5]:
            notes.append(f"- {f.stem}")
        return "\n".join(notes) if notes else "No notes yet."

    def read_note(self, title_query: str) -> str:
        for f in sorted(NOTES_DIR.glob("*.json"), reverse=True):
            try:
                note = json.loads(f.read_text())
                if title_query.lower() in note.get("title", "").lower():
                    return f"**{note['title']}**\n{note['content']}"
            except json.JSONDecodeError:
                continue
        return f"No note matching '{title_query}' found."
