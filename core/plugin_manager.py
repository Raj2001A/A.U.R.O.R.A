import importlib.util
import os
import sys
from pathlib import Path
from logs.logger import logger
from typing import Optional

class PluginManager:
    """
    Dynamically loads tool plugins from the 'plugins' directory.
    Plugins should be python files containing a function:
    async def execute(intent: str, user_input: str) -> Optional[str]
    """

    def __init__(self, plugins_dir: str = "plugins"):
        self.plugins_dir = Path(plugins_dir)
        self.plugins_dir.mkdir(parents=True, exist_ok=True)
        self.plugins = {}
        self._load_plugins()

    def _load_plugins(self):
        """Discovers and loads all .py files in plugins directory."""
        if self.plugins_dir.name not in sys.path:
            sys.path.insert(0, str(self.plugins_dir.parent))

        for file_path in self.plugins_dir.glob("*.py"):
            if file_path.name == "__init__.py":
                continue
            
            module_name = file_path.stem
            try:
                spec = importlib.util.spec_from_file_location(module_name, file_path)
                if spec and spec.loader:
                    module = importlib.util.module_from_spec(spec)
                    sys.modules[module_name] = module
                    spec.loader.exec_module(module)
                    
                    if hasattr(module, "execute"):
                        self.plugins[module_name] = module.execute
                        logger.info(f"Loaded plugin: {module_name}")
                    else:
                        logger.warning(f"Plugin {module_name} missing 'async def execute(intent, user_input)' function.")
            except Exception as e:
                logger.error(f"Failed to load plugin {module_name}: {e}")

    async def execute_plugin(self, intent: str, user_input: str) -> Optional[str]:
        """Tries to execute intent across all loaded plugins."""
        for name, execute_fn in self.plugins.items():
            try:
                # Assuming plugin returns a valid string result if it handles the intent, else None
                result = await execute_fn(intent, user_input)
                if result:
                    logger.info(f"Plugin {name} handled intent '{intent}'")
                    return result
            except Exception as e:
                logger.error(f"Plugin {name} execution failed: {e}")
        return None

_plugin_manager_instance = None

def get_plugin_manager():
    global _plugin_manager_instance
    if _plugin_manager_instance is None:
        _plugin_manager_instance = PluginManager()
    return _plugin_manager_instance
