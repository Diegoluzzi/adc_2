import logging
from typing import Any

logger = logging.getLogger(__name__)


def web_search(query: str, max_results: int = 10, tavily_api_key: str | None = None) -> list[dict[str, Any]]:
    """Search the web for reseller candidates. Uses Tavily if key is available, otherwise DuckDuckGo."""
    if tavily_api_key:
        return _search_tavily(query, max_results, tavily_api_key)
    return _search_duckduckgo(query, max_results)


def _search_tavily(query: str, max_results: int, api_key: str) -> list[dict[str, Any]]:
    try:
        from tavily import TavilyClient
        client = TavilyClient(api_key=api_key)
        response = client.search(query=query, max_results=max_results, search_depth="advanced")
        results = []
        for item in response.get("results", []):
            results.append({
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "content": item.get("content", ""),
                "source": "tavily",
            })
        logger.debug("Tavily returned %d results for: %s", len(results), query)
        return results
    except Exception as exc:
        logger.warning("Tavily search failed (%s), falling back to DuckDuckGo", exc)
        return _search_duckduckgo(query, max_results)


def _search_duckduckgo(query: str, max_results: int) -> list[dict[str, Any]]:
    try:
        from duckduckgo_search import DDGS
        results = []
        with DDGS() as ddgs:
            for item in ddgs.text(query, max_results=max_results):
                results.append({
                    "title": item.get("title", ""),
                    "url": item.get("href", ""),
                    "content": item.get("body", ""),
                    "source": "duckduckgo",
                })
        logger.debug("DuckDuckGo returned %d results for: %s", len(results), query)
        return results
    except Exception as exc:
        logger.error("DuckDuckGo search failed: %s", exc)
        return []
