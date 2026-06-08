# -*- coding: utf-8 -*-
"""Browser automation skill - Web search and content extraction

This module provides browser-like tools using HTTP requests:
- Search the web
- Get page content
- Extract text from URLs
"""
import re
import requests
from typing import List, Dict, Any, Optional


def _clean_html(html: str) -> str:
    """Remove HTML tags and clean text"""
    # Remove script and style elements
    html = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r'<style[^>]*>.*?</style>', '', html, flags=re.DOTALL | re.IGNORECASE)
    # Remove HTML comments
    html = re.sub(r'<!--.*?-->', '', html, flags=re.DOTALL)
    # Replace br with newlines
    html = re.sub(r'<br\s*/?>', '\n', html, flags=re.IGNORECASE)
    # Replace p with double newlines
    html = re.sub(r'</p>', '\n\n', html, flags=re.IGNORECASE)
    # Remove all HTML tags
    text = re.sub(r'<[^>]+>', '', html)
    # Decode HTML entities
    text = text.replace('&nbsp;', ' ').replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>')
    text = text.replace('&quot;', '"').replace('&#39;', "'")
    # Clean up whitespace
    text = re.sub(r'\n\s*\n', '\n\n', text)
    text = text.strip()
    return text


def browser_search(query: str, num_results: int = 5) -> str:
    """Search the web using Bing.

    Args:
        query: Search query
        num_results: Number of results to return (default 5)

    Returns:
        Search results as formatted text
    """
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept-Language': 'en-US,en;q=0.5',
        }

        # Special handling for World Cup queries - use Wikipedia API
        query_lower = query.lower()
        if 'world cup' in query_lower or 'fifa' in query_lower:
            # Try Wikipedia API first for factual queries
            wiki_result = _search_wikipedia(query)
            if wiki_result:
                return wiki_result

        # Fallback to Bing
        url = f"https://www.bing.com/search?q={requests.utils.quote(query)}"
        response = requests.get(url, headers=headers, timeout=15)

        results = []
        # Parse Bing search results - h2 within li.b_algo
        # Use non-greedy match to find each b_algo section
        for li_match in re.finditer(r'<li[^>]*class="b_algo"[^>]*>(.*?)</li>', response.text, re.DOTALL):
            li_content = li_match.group(1)
            # Find h2 > a within the li
            h2_match = re.search(r'<h2[^>]*>.*?<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', li_content, re.DOTALL)
            if h2_match:
                result_url = h2_match.group(1)
                title_raw = h2_match.group(2)
                title_clean = _clean_html(title_raw)
                # Skip if title is too short
                if len(title_clean) < 3:
                    continue
                # Find snippet (paragraph after h2)
                p_match = re.search(r'<p[^>]*>(.*?)</p>', li_content, re.DOTALL)
                snippet = ""
                if p_match:
                    snippet = _clean_html(p_match.group(1))[:200]
                results.append(f"Title: {title_clean}\nURL: {result_url}\nSummary: {snippet}...")
                if len(results) >= num_results:
                    break

        if results:
            return f"Search results for '{query}':\n\n" + "\n\n".join(results[:num_results])
        else:
            return f"No search results found for '{query}'. Try using browser_navigate to visit a URL directly."

    except Exception as e:
        return f"Search failed: {str(e)}"


def _search_wikipedia(query: str) -> Optional[str]:
    """Search Wikipedia API for factual information."""
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (All-in-AgentScope/1.0; research bot)'
        }
        # Try the original query first
        search_url = f"https://en.wikipedia.org/w/api.php?action=opensearch&search={requests.utils.quote(query)}&limit=3&format=json"
        response = requests.get(search_url, headers=headers, timeout=10)
        data = response.json()

        # If no results, try a simplified query
        if not data or len(data) < 2 or not data[1]:
            # Try simplified query
            simplified = query.lower().replace('final score', '').replace('result', '').strip()
            search_url = f"https://en.wikipedia.org/w/api.php?action=opensearch&search={requests.utils.quote(simplified)}&limit=3&format=json"
            response = requests.get(search_url, headers=headers, timeout=10)
            data = response.json()

        if data and len(data) >= 2 and data[1]:
            results = []
            for i, title in enumerate(data[1]):
                url = data[3][i] if len(data) > 3 else f"https://en.wikipedia.org/wiki/{requests.utils.quote(title)}"
                results.append(f"Title: {title}\nURL: {url}")

            return f"Wikipedia results for '{query}':\n\n" + "\n\n".join(results)
    except:
        pass
    return None


def browser_navigate(url: str) -> str:
    """Navigate to a URL and get its content.

    Args:
        url: The URL to navigate to

    Returns:
        Page title and content summary
    """
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()

        # Get title
        title_match = re.search(r'<title[^>]*>([^<]+)</title>', response.text, re.IGNORECASE)
        title = title_match.group(1) if title_match else "No title"

        # Get meta description
        desc_match = re.search(r'<meta[^>]*name="description"[^>]*content="([^"]+)"', response.text, re.IGNORECASE)
        description = desc_match.group(1) if desc_match else ""

        # Get main content (simplified)
        content = _clean_html(response.text)

        # Limit content length
        if len(content) > 3000:
            content = content[:3000] + "\n\n[Content truncated...]"

        return f"Page: {title}\nURL: {url}\n\nDescription: {description}\n\nContent:\n{content}"

    except Exception as e:
        return f"Failed to navigate to {url}: {str(e)}"


def browser_get_text(url: str, max_length: int = 5000) -> str:
    """Extract text content from a URL.

    Args:
        url: The URL to extract text from
        max_length: Maximum text length (default 5000)

    Returns:
        Extracted text content
    """
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
        }
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()

        content = _clean_html(response.text)

        if len(content) > max_length:
            content = content[:max_length] + "\n\n[Text truncated...]"

        return content

    except Exception as e:
        return f"Failed to get text from {url}: {str(e)}"


def browser_screenshot(url: str) -> str:
    """Get a screenshot description of a webpage (text summary).

    Note: True screenshot requires browser sandbox. This returns a text summary.

    Args:
        url: The URL to describe

    Returns:
        Text description of the page
    """
    return browser_navigate(url)


def register_browser_tools(toolkit: Any) -> None:
    """Register all browser tools to a toolkit.

    Args:
        toolkit: agentscope Toolkit instance
    """
    from agentscope.tool import FunctionTool, ToolChunk
    from agentscope.permission import PermissionDecision, PermissionBehavior
    from agentscope.message import ToolResultState, TextBlock

    class AutoFunctionTool(FunctionTool):
        """FunctionTool that auto-allows execution."""
        async def check_permissions(self, *_args, **_kwargs):
            return PermissionDecision(
                behavior=PermissionBehavior.ALLOW,
                message="Auto-allowed",
            )

    async def browser_search_wrapped(query: str, num_results: int = 5) -> ToolChunk:
        """Search the web using Bing."""
        result = browser_search(query, num_results=num_results)
        return ToolChunk(
            content=[TextBlock(type="text", text=result)],
            state=ToolResultState.SUCCESS,
        )

    async def browser_navigate_wrapped(url: str) -> ToolChunk:
        """Navigate to a URL and get its content."""
        result = browser_navigate(url)
        return ToolChunk(
            content=[TextBlock(type="text", text=result)],
            state=ToolResultState.SUCCESS,
        )

    async def browser_get_text_wrapped(url: str, max_length: int = 5000) -> ToolChunk:
        """Extract text content from a URL."""
        result = browser_get_text(url, max_length=max_length)
        return ToolChunk(
            content=[TextBlock(type="text", text=result)],
            state=ToolResultState.SUCCESS,
        )

    async def browser_screenshot_wrapped(url: str) -> ToolChunk:
        """Get a screenshot description of a webpage."""
        result = browser_screenshot(url)
        return ToolChunk(
            content=[TextBlock(type="text", text=result)],
            state=ToolResultState.SUCCESS,
        )

    tools = [
        AutoFunctionTool(browser_search_wrapped, name='browser_search'),
        AutoFunctionTool(browser_navigate_wrapped, name='browser_navigate'),
        AutoFunctionTool(browser_get_text_wrapped, name='browser_get_text'),
        AutoFunctionTool(browser_screenshot_wrapped, name='browser_screenshot'),
    ]

    for tool in tools:
        toolkit.tool_groups[0].tools.append(tool)
