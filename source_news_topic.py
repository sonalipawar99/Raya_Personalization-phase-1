# source_news_topic.py
import requests
import feedparser

# Try multiple sources: NDTV, BBC, CNN, Al Jazeera
NEWS_FEEDS = {
    "ndtv": "https://feeds.feedburner.com/ndtvnews-top-stories",
    "bbc": "http://feeds.bbci.co.uk/news/rss.xml",
    "cnn": "https://feeds.cnn.com/feed/kaikai/non-news.rss",
    "aljazeera": "https://www.aljazeera.com/xml/rss/all.xml",
}

def _fetch_from_feed(url: str, topic: str, max_items: int = 10):
    try:
        feed = feedparser.parse(url)
        results = []
        for entry in feed.entries[:30]:  # take more, filter later
            title = entry.get("title", "")
            if topic.lower() in title.lower():
                results.append(title.strip())
            if len(results) >= max_items:
                break
        return results
    except Exception as e:
        print(f"[WARN] Failed fetching from {url}: {e}")
        return []

def search_topic_news(topic: str, max_items: int = 10):
    """
    Search topic-related news from multiple feeds.
    If no matches → fallback to Wikipedia summary lines.
    """
    topic = topic.strip()
    if not topic:
        return []

    results = []
    for name, url in NEWS_FEEDS.items():
        hits = _fetch_from_feed(url, topic, max_items)
        if hits:
            results.extend(hits)
        if len(results) >= max_items:
            break

    # Deduplicate + trim
    results = list(dict.fromkeys(results))[:max_items]

        # Wikipedia API fallback if no live news found
    if not results:
        try:
            print(f"[DEBUG] Falling back to Wikipedia API for topic: {topic}")

            response = requests.get(
                "https://en.wikipedia.org/w/api.php",
                params={
                    "action": "query",
                    "format": "json",
                    "prop": "extracts",
                    "exintro": True,
                    "explaintext": True,
                    "titles": topic,
                },
                headers={"User-Agent": "RAYA/1.0"},
                timeout=15,
            )

            response.raise_for_status()
            data = response.json()

            pages = data.get("query", {}).get("pages", {})
            summary = next(
                (page.get("extract", "") for page in pages.values()),
                ""
            )

            if summary:
                results = [
                    line.strip()
                    for line in summary.split(". ")
                    if line.strip()
                ][:max_items]

        except Exception as e:
            print(f"[WARN] Wikipedia API fallback failed for {topic}: {e}")
            results = []
    return results