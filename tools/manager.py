from tools.search import get_web_search
from tools.computer_control import get_computer_control
from tools.note_management import NoteManager
from tools.summarisation import Summarizer
from llm.ollama_client import OllamaClient
from typing import Optional
import logging
from config.settings import settings
import re

logger = logging.getLogger(settings.APP_NAME)

class ToolManager:
    """Routes high-level intents to specific tools."""

    def __init__(self):
        self.search_tool = get_web_search()
        self.computer_tool = get_computer_control()
        self.note_tool = NoteManager()
        self.summarizer = Summarizer(OllamaClient())

    async def execute_tool(self, intent: str, user_input: str) -> Optional[str]:
        """
        Executes a tool based on intent and input.
        Returns the output string if a tool was executed, or None.
        """
        lower_input = user_input.lower()
        
        try:
            # 1. Search Intent
            if intent == "search_web":
                query = re.sub(r"(search for|google|look up|find info about)", "", lower_input, flags=re.IGNORECASE).strip()
                if not query:
                    return "What should I search for?"
                return self.search_tool.search(query)

            # 2. Computer Control Intent
            if intent == "computer_control":
                if any(x in lower_input for x in ["close ", "quit ", "exit ", "shut down"]):
                    app_name = re.sub(r"(close|quit|exit|shut down)", "", lower_input, flags=re.IGNORECASE).strip()
                    if app_name:
                        return self.computer_tool.close_app(app_name)
                else:
                    app_name = re.sub(r"(open|launch|start|run)", "", lower_input, flags=re.IGNORECASE).strip()
                    if not app_name:
                        return "Which application?"
                    return self.computer_tool.open_app(app_name)

            # 3. Note Management
            if intent == "manage_notes":
                if "read" in lower_input or "list" in lower_input:
                    return self.note_tool.list_notes()
                elif "take a note" in lower_input or "save" in lower_input:
                    content = re.sub(r"(take a note|save note|write down)", "", lower_input, flags=re.IGNORECASE).strip()
                    return self.note_tool.create_note("quick_note", content)

            # 4. Summarize
            if intent == "summarize":
                text = re.sub(r"(summarize|summarise|sum up|tldr)", "", lower_input, flags=re.IGNORECASE).strip()
                if text:
                    return await self.summarizer.summarize_text(text)
                return "What would you like me to summarize?"

            # 5. Fallback to Dynamic Plugins
            # We defer loading the plugin manager to avoid circular imports if plugins use tools
            from core.plugin_manager import get_plugin_manager
            plugin_result = await get_plugin_manager().execute_plugin(intent, user_input)
            if plugin_result:
                return plugin_result

        except Exception as e:
            logger.error(f"Error executing tool for intent '{intent}': {e}")
            return f"❌ Tool execution failed: {str(e)}"

        return None

_tool_manager_instance = None

def get_tool_manager():
    global _tool_manager_instance
    if _tool_manager_instance is None:
        _tool_manager_instance = ToolManager()
    return _tool_manager_instance

