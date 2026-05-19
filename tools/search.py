from duckduckgo_search import DDGS
from typing import List, Dict
import logging
from config.settings import settings

logger = logging.getLogger(settings.APP_NAME)

class WebSearch:
    """Performs web searches using DuckDuckGo."""
    
    def search(self, query: str, max_results: int = 3) -> str:
        logger.info(f"Searching web for: {query}")
        try:
            results = DDGS().text(query, max_results=max_results)
            if not results:
                return "No results found."
            
            summary = "\n".join([f"- {r['title']}: {r['body']} ({r['href']})" for r in results])
            return summary
        except Exception as e:
            logger.error(f"Search failed: {e}")
            return f"Error performing search: {e}"

_search_instance = None

def get_web_search():
    global _search_instance
    if _search_instance is None:
        _search_instance = WebSearch()
    return _search_instance
