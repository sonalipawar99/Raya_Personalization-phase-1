import re
import ssl
import certifi
import feedparser

from urllib.parse import urlencode
from urllib.request import Request, urlopen


STOP_WORDS = {
    "find", "search", "recent", "latest", "new",
    "research", "paper", "papers", "arxiv",
    "study", "studies", "academic", "scientific",
    "on", "about", "for", "the", "a", "an",
    "of", "in", "to", "me", "show"
}


def _build_search_query(query: str) -> str:
    """
    Convert natural-language queries into arXiv search terms.
    Example:
    'Find recent AI research papers' -> 'all:AI'
    """

    words = re.findall(r"[A-Za-z0-9]+", query or "")

    keywords = [
        word for word in words
        if word.lower() not in STOP_WORDS
    ]

    keywords = keywords[:5]

    if not keywords:
        return ""

    return " AND ".join(
        f"all:{word}" for word in keywords
    )


def search_arxiv(query: str, max_results: int = 3) -> str | None:
    """
    Search arXiv for recent research papers.

    Returns:
        Formatted paper titles, dates and links.
        Returns None if no usable results are found.
    """

    if not query or not query.strip():
        print("[ArXiv] Empty search query.")
        return None

    search_query = _build_search_query(query)

    if not search_query:
        print("[ArXiv] No usable search keywords found.")
        return None

    try:
        max_results = max(1, min(int(max_results), 10))

        params = {
            "search_query": search_query,
            "sortBy": "lastUpdatedDate",
            "sortOrder": "descending",
            "max_results": max_results,
        }

        url = (
            "https://export.arxiv.org/api/query?"
            + urlencode(params)
        )

        request = Request(
            url,
            headers={
                "User-Agent": "RAYA-Companion/1.0"
            }
        )

        # Use Certifi CA certificates for secure HTTPS.
        ssl_context = ssl.create_default_context(
            cafile=certifi.where()
        )

        with urlopen(
            request,
            context=ssl_context,
            timeout=20
        ) as response:
            data = response.read()

        feed = feedparser.parse(data)

        if not feed.entries:
            if getattr(feed, "bozo", False):
                print(
                    "[ArXiv] Feed parsing issue:",
                    feed.bozo_exception
                )
            else:
                print("[ArXiv] No papers found.")

            return None

        items = []

        for entry in feed.entries[:max_results]:

            title = (
                getattr(entry, "title", "") or ""
            ).strip().replace("\n", " ")

            published = (
                getattr(entry, "published", "")
                or getattr(entry, "updated", "")
                or ""
            ).strip()

            link = (
                getattr(entry, "link", "") or ""
            ).strip()

            if not title:
                continue

            items.append(
                f"Title: {title}\n"
                f"Date: {published}\n"
                f"Link: {link}"
            )

        if not items:
            print("[ArXiv] No usable paper entries.")
            return None

        print(
            f"[ArXiv] Found {len(items)} paper(s)."
        )

        return "\n\n".join(items)

    except Exception as e:
        print(
            f"[ArXiv] Search failed: "
            f"{type(e).__name__}: {e}"
        )
        return None
