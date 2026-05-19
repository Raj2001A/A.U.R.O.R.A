import asyncio
from datetime import datetime, timedelta
from typing import List, Dict, Callable, Optional
import json
from pathlib import Path
from logs.logger import logger

class TaskScheduler:
    """Background scheduler for reminders and timed tasks."""

    def __init__(self):
        self.tasks: List[Dict] = []
        self.storage = Path("user_data/scheduled_tasks.json")
        self.storage.parent.mkdir(parents=True, exist_ok=True)
        self._callbacks: List[Callable] = []
        self._running = False
        self._load_tasks()

    def _load_tasks(self):
        if self.storage.exists():
            try:
                self.tasks = json.loads(self.storage.read_text())
            except json.JSONDecodeError:
                self.tasks = []

    def _save_tasks(self):
        self.storage.write_text(json.dumps(self.tasks, indent=2, default=str))

    def add_reminder(self, message: str, remind_at: datetime) -> str:
        task = {
            "id": len(self.tasks) + 1,
            "message": message,
            "remind_at": remind_at.isoformat(),
            "completed": False,
            "created_at": datetime.now().isoformat()
        }
        self.tasks.append(task)
        self._save_tasks()
        return f"Reminder set: '{message}' at {remind_at.strftime('%I:%M %p on %b %d')}"

    def add_reminder_relative(self, message: str, minutes: int) -> str:
        """Add a reminder N minutes from now."""
        remind_at = datetime.now() + timedelta(minutes=minutes)
        return self.add_reminder(message, remind_at)

    def on_reminder(self, callback: Callable):
        """Register a callback for when reminders fire."""
        self._callbacks.append(callback)

    async def run_loop(self):
        """Background loop — check for due reminders every 30 seconds."""
        self._running = True
        while self._running:
            now = datetime.now()
            for task in self.tasks:
                if task["completed"]:
                    continue
                try:
                    remind_at = datetime.fromisoformat(task["remind_at"])
                    if now >= remind_at:
                        task["completed"] = True
                        self._save_tasks()
                        for cb in self._callbacks:
                            try:
                                await cb(task["message"])
                            except Exception as e:
                                logger.error(f"Reminder callback failed: {e}")
                        logger.info(f"Reminder fired: {task['message']}")
                except (ValueError, KeyError) as e:
                    logger.warning(f"Invalid task entry: {e}")
            await asyncio.sleep(30)

    def stop(self):
        self._running = False

    def list_upcoming(self) -> str:
        active = [t for t in self.tasks if not t["completed"]]
        if not active:
            return "No upcoming reminders."
        lines = []
        for t in sorted(active, key=lambda x: x["remind_at"]):
            lines.append(f"- {t['message']} at {t['remind_at'][:16]}")
        return "\n".join(lines)

    def clear_completed(self) -> int:
        """Remove completed tasks from storage."""
        before = len(self.tasks)
        self.tasks = [t for t in self.tasks if not t["completed"]]
        self._save_tasks()
        return before - len(self.tasks)


_scheduler_instance = None

def get_scheduler():
    global _scheduler_instance
    if _scheduler_instance is None:
        _scheduler_instance = TaskScheduler()
    return _scheduler_instance
