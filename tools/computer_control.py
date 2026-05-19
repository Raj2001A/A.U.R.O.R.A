import logging
import subprocess
import os
import sys
from config.settings import settings

logger = logging.getLogger(settings.APP_NAME)

# AppOpener is a Windows-only convenience library.
# On cloud / Linux deployments this tool is simply disabled.
_APPOPENER_AVAILABLE = False
if sys.platform == "win32":
    try:
        from AppOpener import open as app_open, close as app_close
        _APPOPENER_AVAILABLE = True
    except ImportError:
        pass

class ComputerControl:
    """Controls local computer applications (Windows only)."""
    
    def open_app(self, app_name: str) -> str:
        if not _APPOPENER_AVAILABLE:
            return "App control is only available on the local Windows desktop build."
        logger.info(f"Opening app: {app_name}")
        try:
            app_open(app_name, match_closest=True, output=False)
            return f"Opening {app_name}..."
        except Exception as e:
            logger.warning(f"AppOpener failed: {e}. Trying system command.")
            try:
                os.startfile(app_name)
                return f"Launched {app_name} via system command."
            except Exception as e2:
                return f"Failed to open {app_name}: {e2}"

    def close_app(self, app_name: str) -> str:
        if not _APPOPENER_AVAILABLE:
            return "App control is only available on the local Windows desktop build."
        logger.info(f"Closing app: {app_name}")
        try:
            app_close(app_name, match_closest=True, output=False)
            return f"Closing {app_name}..."
        except Exception as e:
            return f"Failed to close {app_name}: {e}"

_comp_control_instance = None

def get_computer_control():
    global _comp_control_instance
    if _comp_control_instance is None:
        _comp_control_instance = ComputerControl()
    return _comp_control_instance
