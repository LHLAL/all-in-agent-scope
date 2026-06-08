# -*- coding: utf-8 -*-
"""Simple Deep Research API endpoint"""
import asyncio
import subprocess
from agentscope.message import Msg, TextBlock


async def deep_research(query: str) -> str:
    """Perform deep research on a query using agent-browser skill.
    
    Args:
        query: Research query
        
    Returns:
        Research result
    """
    results = []
    
    # Step 1: Search for relevant URLs using DuckDuckGo
    search_cmd = f'curl -s "https://duckduckgo.com/?q={query}&t=h_&ia=web" | grep -oP "href=\\\"https?://[^\\\"]*" | head -5'
    try:
        search_result = subprocess.run(
            search_cmd, shell=True, capture_output=True, text=True, timeout=30
        )
        urls = [line.split('"')[1] if '"' in line else line for line in search_result.stdout.strip().split('\n') if line]
    except Exception as e:
        urls = []
    
    # Step 2: Try to use agent-browser if available
    if urls:
        results.append(f"Found relevant sources:")
        for i, url in enumerate(urls[:3]):
            results.append(f"  {i+1}. {url}")
    
    # Step 3: Try to get content from Wikipedia
    wiki_query = query.replace(" ", "_")
    wiki_url = f"https://en.wikipedia.org/wiki/{wiki_query}"
    
    try:
        # Use curl to get Wikipedia content
        wiki_result = subprocess.run(
            ["curl", "-s", f"https://en.wikipedia.org/w/api.php?action=query&titles={wiki_query}&prop=extracts&exintro&format=json"],
            capture_output=True, text=True, timeout=10
        )
        if wiki_result.returncode == 0:
            import json
            data = json.loads(wiki_result.stdout)
            pages = data.get("query", {}).get("pages", {})
            for page_id, page_data in pages.items():
                if "extract" in page_data:
                    extract = page_data["extract"]
                    results.append(f"\nWikipedia Summary:")
                    results.append(extract[:500])
    except Exception as e:
        pass
    
    return "\n".join(results) if results else "No results found. Please try a different query."


async def simple_research(query: str) -> Msg:
    """Simple research using web search API.
    
    Args:
        query: Research query
        
    Returns:
        Msg with research results
    """
    from agentscope.skill import RemoteSkillLoader
    
    # Load agent-browser skill
    loader = RemoteSkillLoader(cache_dir="/tmp/skill_cache")
    skills = await loader.list_skills_by_keyword("agent-browser")
    
    if skills:
        await loader.install_skill(skills[0].dir)
    
    # Perform search using DuckDuckGo
    search_url = f"https://html.duckduckgo.com/html/?q={query}"
    try:
        result = subprocess.run(
            ["curl", "-s", search_url],
            capture_output=True, text=True, timeout=30
        )
        html = result.stdout
        
        # Parse results (simple extraction)
        import re
        titles = re.findall(r'<a class="result__a"[^>]*>([^<]+)</a>', html)
        snippets = re.findall(r'<a class="result__snippet"[^>]*>([^<]+)</a>', html)
        
        response = "Search results for: " + query + "\n\n"
        for i, (title, snippet) in enumerate(zip(titles[:5], snippets[:5])):
            response += f"{i+1}. {title}\n   {snippet}\n\n"
        
    except Exception as e:
        response = f"Search failed: {str(e)}"
    
    return Msg(
        name="assistant",
        content=[TextBlock(type="text", text=response)],
        role="assistant"
    )