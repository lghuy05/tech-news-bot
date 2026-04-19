import requests
import re
import time
from typing import Dict, List

def fetch_keywords(period: str, api_category_name: str, sort: str) -> List[Dict]:
    """Fetch keywords from Safron API for a specific category and sort type."""
    try:
        url = "https://public.api.safron.io/v2/keywords"
        params = {"period": period, "category": api_category_name, "sort": sort, "slim": "false"}
        r = requests.get(url, params=params, timeout=45)
        r.raise_for_status()
        data = r.json() or {}
        keywords = []
        for item in data.get("keywords", []):
            if item.get("keyword"):
                keyword_data = {
                    "keyword": item.get("keyword"),
                    "trending": item.get("trending", False),
                    "count": item.get("count", 0),
                    "change_in_count": item.get("change_in_count", 0),
                    "engagement": item.get("engagement", 0),
                    "change_in_engagement": item.get("change_in_engagement", 0),
                    "sentiment": item.get("sentiment", "neutral"),
                    "sources": item.get("sources", [])
                }
                keywords.append(keyword_data)
        return keywords
    except Exception:
        import traceback
        print("Keyword fetch failed:", period, api_category_name, sort)
        print(traceback.format_exc())
        return []

def fetch_keyword_facts(keyword: str, period: str, max_retries: int = 3) -> Dict:
    """Fetch citation-backed facts for a specific keyword from Safron."""
    for attempt in range(max_retries):
        try:
            print(f"Fetching facts for: {keyword} (attempt {attempt + 1}/{max_retries})")
            url = "https://public.api.safron.io/v2/ai-keyword-facts"
            payload = {"keywords": keyword, "period": period}
            r = requests.post(url, json=payload, timeout=60)
            r.raise_for_status()
            data = r.json() or {}
            
            summary = data.get("summary", "")
            interesting = data.get("interesting", [])
            all_citations = data.get("citations", [])
            
            if not summary and not interesting:
                facts = data.get("facts", [])
                if facts:
                    if len(facts) >= 3:
                        summary = " ".join(facts[:3])
                        interesting = facts[3:]
                    else:
                        summary = " ".join(facts)
                        interesting = []
            
            if not summary and not interesting and not all_citations:
                return _fetch_keyword_stats(keyword, period)
            
            referenced_citations = set()
            for text in [summary, *interesting]:
                for match in re.finditer(r'\[(\d+)\]', text):
                    referenced_citations.add(int(match.group(1)))
            
            filtered_citations = []
            for citation in all_citations:
                citation_number = citation.get("n")
                try:
                    citation_number = int(citation_number)
                except (TypeError, ValueError):
                    pass
                if not referenced_citations or citation_number in referenced_citations:
                    normalized_citation = dict(citation)
                    normalized_citation["n"] = citation_number
                    filtered_citations.append(normalized_citation)
            
            return {
                "summary": summary,
                "interesting": interesting,
                "citations": filtered_citations
            }
            
        except Exception as e:
            print(f"Keyword facts fetch failed: {keyword} (attempt {attempt + 1}/{max_retries}) - {e}")
            if attempt < max_retries - 1:
                print(f"Retrying {keyword} in 2 seconds...")
                time.sleep(2)
            else:
                print(f"Falling back to keyword source ids for: {keyword}")
    
    try:
        return _fetch_keyword_stats(keyword, period)
    except Exception:
        import traceback
        print(f"Keyword stats fallback failed: {keyword}")
        print(traceback.format_exc())
        return {}


def _fetch_keyword_stats(keyword: str, period: str) -> Dict:
    """Fallback to keyword stats and resolve source ids into citation URLs."""
    url = "https://public.api.safron.io/v2/keywords"
    params = {
        "period": period,
        "sort": "trending",
        "search": keyword,
        "slim": "false"
    }
    try:
        r = requests.get(url, params=params, timeout=60)
        r.raise_for_status()
        data = r.json() or {}
    except Exception as e:
        print(f"Keyword stats lookup failed for {keyword}; trying sources search: {e}")
        return _fetch_sources_as_facts(keyword, period)

    keyword_data = None
    for item in data.get("keywords", []):
        if item.get("keyword", "").lower() == keyword.lower():
            keyword_data = item
            break
    if not keyword_data:
        keyword_data = next((item for item in data.get("keywords", []) if item.get("keyword")), None)

    if not keyword_data:
        print(f"Keyword '{keyword}' not found in keyword stats; trying sources search")
        return _fetch_sources_as_facts(keyword, period)

    count = keyword_data.get("count", 0)
    change = keyword_data.get("change_in_count", 0)
    engagement = keyword_data.get("engagement", "N/A")
    engagement_change = keyword_data.get("change_in_engagement", "no change")
    sentiment = keyword_data.get("sentiment", "neutral")
    trending = keyword_data.get("trending", False)
    source_ids = keyword_data.get("sources", []) or []
    source_articles = []
    try:
        source_articles = _fetch_sources_by_ids(source_ids[:10], period)
    except Exception as e:
        print(f"Source id lookup failed for {keyword}: {e}")
    if not source_articles:
        source_articles = _fetch_sources_for_keyword(keyword_data.get("keyword") or keyword, period)
    citations = _articles_to_citations(source_articles)

    summary = f"{keyword}: {count} mentions, {change}% change in count. Engagement: {engagement} ({engagement_change}). Sentiment: {sentiment}."
    if citations:
        cited_examples = []
        for i, article in enumerate(source_articles[:3], 1):
            text = _article_text(article)
            if text:
                cited_examples.append(f"{text} [{i}]")
        if cited_examples:
            summary = f"{summary} Recent source examples: {' '.join(cited_examples)}"

    interesting = []
    if trending:
        interesting.append(f"🔥 {keyword} is currently trending")
    if change > 50:
        interesting.append(f"📈 {keyword} mentions surged by {change}%")
    elif change < -30:
        interesting.append(f"📉 {keyword} mentions dropped by {abs(change)}%")
    if engagement == "high" and engagement_change == "positive":
        interesting.append(f"💬 High engagement with {keyword} is growing")
    for i, article in enumerate(source_articles[3:6], 4):
        text = _article_text(article)
        if text:
            interesting.append(f"{text} [{i}]")

    return {
        "summary": summary,
        "interesting": interesting,
        "citations": citations
    }


def _fetch_sources_as_facts(keyword: str, period: str) -> Dict:
    """Build a cited fallback directly from the sources endpoint."""
    source_articles = _fetch_sources_for_keyword(keyword, period)
    citations = _articles_to_citations(source_articles)
    if not source_articles:
        return {}

    cited_examples = []
    for i, article in enumerate(source_articles[:3], 1):
        text = _article_text(article)
        if text:
            cited_examples.append(f"{text} [{i}]")

    interesting = []
    for i, article in enumerate(source_articles[3:6], 4):
        text = _article_text(article)
        if text:
            interesting.append(f"{text} [{i}]")

    return {
        "summary": f"{keyword}: Recent source examples: {' '.join(cited_examples)}" if cited_examples else f"{keyword}: recent sources found.",
        "interesting": interesting,
        "citations": citations
    }


def _fetch_sources_by_ids(source_ids: List[str], period: str) -> List[Dict]:
    if not source_ids:
        return []

    url = "https://public.api.safron.io/v2/sources"
    payload = {
        "ids": source_ids,
        "period": period,
        "slim": False,
        "limit": len(source_ids)
    }
    r = requests.post(url, json=payload, timeout=60)
    r.raise_for_status()
    data = r.json() or {}
    articles = data.get("articles", [])
    return articles if isinstance(articles, list) else []


def _fetch_sources_for_keyword(keyword: str, period: str) -> List[Dict]:
    if not keyword:
        return []

    url = "https://public.api.safron.io/v2/sources"
    payload = {
        "keywords": [keyword],
        "period": period,
        "sort": "engagement",
        "limit": 10
    }
    r = requests.post(url, json=payload, timeout=60)
    r.raise_for_status()
    data = r.json() or {}
    articles = data.get("articles", [])
    if isinstance(articles, list) and articles:
        return articles

    payload = {
        "search": keyword,
        "period": period,
        "sort": "engagement",
        "limit": 10
    }
    r = requests.post(url, json=payload, timeout=60)
    r.raise_for_status()
    data = r.json() or {}
    articles = data.get("articles", [])
    return articles if isinstance(articles, list) else []


def _articles_to_citations(articles: List[Dict]) -> List[Dict]:
    citations = []
    for i, article in enumerate(articles, 1):
        url = article.get("link") or article.get("url")
        if url:
            citations.append({"n": i, "url": url})
    return citations


def _article_text(article: Dict) -> str:
    text = article.get("title") or article.get("text") or ""
    text = " ".join(str(text).split())
    if len(text) > 180:
        return text[:177].rstrip() + "..."
    return text
