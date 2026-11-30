# RAYA.py
# Cleaned CLI with utilities and RAYA Core orchestration.
import os
import re
import json
import csv
import time
import random
import sqlite3
import sys
from datetime import datetime, date
from heapq import nlargest
import requests
import feedparser
import pywhatkit
import wikipedia
import pyfiglet
import pygame
from PIL import Image, ExifTags
from bs4 import BeautifulSoup
from colorama import init, Fore
import PyPDF2

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# RAYA Core imports
from raya_core.orchestrator import ask_raya

respond_to_query = None
answer_question_func = None
detect_intents = None
search_topic_news = None

try:
    from raya_core.qa_engine import answer_question as answer_question_func
except Exception as exc:
    print(f"[INIT] QA engine unavailable: {exc}")

try:
    from raya_core.engine import respond_to_query
except Exception as exc:
    print(f"[INIT] Query engine unavailable: {exc}")

try:
    from raya_core.intent import detect_intents
except Exception as exc:
    print(f"[INIT] Intent detector unavailable: {exc}")

try:
    from raya_core.source_news_topic import search_topic_news
except Exception as exc:
    print(f"[INIT] Topic news module unavailable: {exc}")

# =========================
# CONFIG
# =========================
USER_ID = "local_user"
DB_FILE = os.path.join(BASE_DIR, "raya_conversation.db")
CACHE_PATH = os.path.join(BASE_DIR, "final_raya_cache.json")

init(autoreset=True)
DEV_MODE = True

os.makedirs(os.path.join(BASE_DIR, "assets", "images"), exist_ok=True)
os.makedirs(os.path.join(BASE_DIR, "assets", "pdfs"), exist_ok=True)
os.makedirs(os.path.join(BASE_DIR, "exports"), exist_ok=True)

# =========================
# DATABASE
# =========================
def init_db():
    with sqlite3.connect(DB_FILE) as conn:
        c = conn.cursor()

        c.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_input TEXT,
                ai_output TEXT,
                message_type TEXT DEFAULT 'text',
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS raya_data (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                user_id TEXT,
                data_type TEXT,
                content TEXT,
                tags TEXT
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS image_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                image_name TEXT,
                detected_objects TEXT,
                ai_description TEXT
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS pdf_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                pdf_name TEXT,
                extracted_text TEXT,
                summary TEXT
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS search_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                search_query TEXT,
                search_results TEXT
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS entity_aliases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entity_name TEXT,
                alias TEXT
            )
        """)

def store_data(user_id, data_type, content, tags=""):
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute(
                """INSERT INTO raya_data
                (timestamp, user_id, data_type, content, tags)
                VALUES (?, ?, ?, ?, ?)""",
                (
                    datetime.now().isoformat(),
                    user_id,
                    data_type,
                    str(content),
                    tags
                )
            )
    except Exception as exc:
        print(f"[DB] store_data error: {exc}")


def save_conversation(user_input, ai_output, message_type="text"):
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute(
                """INSERT INTO conversations
                (user_input, ai_output, message_type)
                VALUES (?, ?, ?)""",
                (str(user_input), str(ai_output), message_type)
            )
    except Exception as exc:
        print(f"[DB] save_conversation error: {exc}")

def log_image_db(image_name, detected_objects, ai_description):
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute(
                """INSERT INTO image_logs
                (timestamp, image_name, detected_objects, ai_description)
                VALUES (?, ?, ?, ?)""",
                (
                    datetime.now().isoformat(),
                    image_name,
                    json.dumps(detected_objects),
                    ai_description
                )
            )
    except Exception as exc:
        print(f"[DB] log_image_db error: {exc}")


def log_pdf_db(pdf_name, extracted_text, summary):
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute(
                """INSERT INTO pdf_logs
                (timestamp, pdf_name, extracted_text, summary)
                VALUES (?, ?, ?, ?)""",
                (
                    datetime.now().isoformat(),
                    pdf_name,
                    extracted_text,
                    summary
                )
            )
    except Exception as exc:
        print(f"[DB] log_pdf_db error: {exc}")

# =========================
# ALIASES
# =========================
def generate_aliases(entity_name):
    aliases = {
        entity_name.lower(),
        entity_name.replace(" ", "").lower()
    }

    parts = entity_name.split()

    if len(parts) > 1:
        aliases.add("".join(part[0] for part in parts).lower())

    return list(aliases)


def save_entity(entity_name: str):
    try:
        with sqlite3.connect(DB_FILE) as conn:
            for alias in generate_aliases(entity_name):
                conn.execute(
                    """INSERT INTO entity_aliases
                    (entity_name, alias) VALUES (?, ?)""",
                    (entity_name, alias)
                )
    except Exception as exc:
        print(f"[DB] save_entity error: {exc}")


def resolve_entity(word: str) -> str:
    try:
        with sqlite3.connect(DB_FILE) as conn:
            row = conn.execute(
                """SELECT entity_name FROM entity_aliases
                WHERE alias = ? LIMIT 1""",
                (word.lower(),)
            ).fetchone()

        return row[0] if row else word

    except Exception as exc:
        print(f"[DB] resolve_entity error: {exc}")
        return word

# =========================
# IMAGE HANDLING
# =========================
def is_valid_image(path):
    try:
        with Image.open(path) as img:
            img.verify()

            return (img.format or "").lower() in (
                "jpeg", "jpg", "png"
            )

    except Exception:
        return False


def process_image():
    image_path = input("Enter image path: ").strip()

    try:
        with Image.open(image_path) as img:
            desc = (
                f"Image {os.path.basename(image_path)} "
                f"— {img.size} {img.mode}"
            )

        save_conversation(
            "user",
            f"[Uploaded image: {image_path}]",
            "image"
        )

        save_conversation(
            "raya",
            "Image saved successfully"
        )

        log_image_db(
            os.path.basename(image_path),
            [],
            desc
        )

        store_data(USER_ID, "image", desc)

        print(f"RAYA SAY: Loaded and saved {desc}")

    except Exception as exc:
        print(f"RAYA SAY: Error loading image: {exc}")

def analyze_image(image_path):
    if not os.path.exists(image_path):
        return "Image not found."

    if not is_valid_image(image_path):
        return "File is not a recognized JPEG/PNG image."

    try:
        with Image.open(image_path) as img:
            width, height = img.size
            mode = img.mode

            camera = "Unknown"

            try:
                exif = img._getexif() or {}

                exif_data = {
                    ExifTags.TAGS.get(key, key): value
                    for key, value in exif.items()
                }

                camera = (
                    exif_data.get("Model")
                    or exif_data.get("Make")
                    or "Unknown"
                )

            except Exception:
                pass

            small = img.convert("RGB").resize((32, 32))
            colors = small.getcolors(32 * 32) or []

            dominant = (
                max(colors, key=lambda item: item[0])[1]
                if colors else (0, 0, 0)
            )

            red, green, blue = dominant

            guess = "balanced"

            if green > red and green > blue:
                guess = "likely vegetation/outdoor"

            elif blue > red and blue > green:
                guess = "likely sky/water"

            elif red > green and red > blue:
                guess = "likely warm/indoor or objects"

            desc = (
                f"Image {os.path.basename(image_path)} — "
                f"{width}x{height}px, mode {mode}. "
                f"Camera: {camera}. "
                f"Dominant RGB: {red},{green},{blue} ({guess})."
            )

            log_image_db(
                os.path.basename(image_path),
                [],
                desc
            )

            store_data(
                USER_ID,
                "image",
                desc,
                tags=guess
            )

            return desc

    except Exception as exc:
        return f"Failed to analyze image: {exc}"

# =========================
# PDF HANDLING
# =========================
def extract_pdf_text(pdf_path):
    if not os.path.exists(pdf_path):
        return ""

    try:
        with open(pdf_path, "rb") as file_obj:
            reader = PyPDF2.PdfReader(file_obj)

            return "\n".join(
                page.extract_text() or ""
                for page in reader.pages
            )

    except Exception as exc:
        return f"[PDF read error] {exc}"


def summarize_text(text, max_sentences=5):
    if not text:
        return ""

    sentences = re.split(
        r"(?<=[.!?])\s+|\n",
        text
    )

    word_freq = {}

    for word in re.findall(
        r"\b[a-zA-Z]{4,}\b",
        text.lower()
    ):
        word_freq[word] = word_freq.get(word, 0) + 1

    scores = {}

    for sentence in sentences:
        score = sum(
            word_freq.get(word, 0)
            for word in re.findall(
                r"\b[a-zA-Z]{4,}\b",
                sentence.lower()
            )
        )

        if sentence.strip():
            scores[sentence] = score

    return " ".join(
        nlargest(max_sentences, scores, key=scores.get)
    )


def process_pdf(pdf_path):
    extracted = extract_pdf_text(pdf_path)

    if not extracted or extracted.startswith("[PDF read error]"):
        return extracted or "Couldn't extract text (file missing or unreadable)."

    summary = summarize_text(extracted, max_sentences=6)

    log_pdf_db(
        os.path.basename(pdf_path),
        extracted,
        summary
    )

    store_data(
        USER_ID,
        "pdf",
        f"PDF:{os.path.basename(pdf_path)} | len={len(extracted)}",
        tags="summary"
    )

    return (
        f"Summary of {os.path.basename(pdf_path)}:\n"
        f"{summary}"
    )

# =========================
# WEATHER & LOCATION
# =========================
def get_location_by_ip():
    try:
        response = requests.get("https://ipinfo.io/json", timeout=7)
        response.raise_for_status()

        city = response.json().get("city", "")

        if city:
            print(f"RAYA SAY: Detected your approximate location as {city}")
            return city

        print("RAYA SAY: Couldn't detect your location. Please enter a city.")
        return ""

    except requests.RequestException as exc:
        print(f"RAYA SAY: Location lookup failed: {exc}")
        return ""


def get_weather(city=""):
    api_key = os.getenv("OPENWEATHER_API_KEY", "").strip()

    if not api_key:
        print("RAYA SAY: Weather API key not set. Set OPENWEATHER_API_KEY first.")
        return

    try:
        response = requests.get(
            "https://api.openweathermap.org/data/2.5/weather",
            params={
                "appid": api_key,
                "q": city,
                "units": "metric"
            },
            timeout=12
        )

        response.raise_for_status()
        data = response.json()

        main = data["main"]
        description = data["weather"][0]["description"]

        output = (
            f"Weather in {city}: {main['temp']}°C, {description}. "
            f"Humidity: {main['humidity']}%."
        )

        print(f"\nRAYA SAY: {output}")
        save_conversation(f"weather {city}", output)

    except requests.HTTPError as exc:
        if exc.response is not None and exc.response.status_code == 404:
            print("RAYA SAY: City not found. Check the spelling.")

        elif exc.response is not None and exc.response.status_code == 401:
            print("RAYA SAY: Weather API key is invalid or not activated.")

        else:
            print(f"RAYA SAY: Weather service error: {exc}")

    except (requests.RequestException, KeyError, ValueError) as exc:
        print(f"RAYA SAY: Error fetching weather: {exc}")

# =========================
# NEWS SOURCES
# =========================
def get_bbc_headlines():
    try:
        response = requests.get(
            "https://www.bbc.com/news",
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=15
        )

        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")

        headlines = [
            tag.get_text(" ", strip=True)
            for tag in soup.find_all(["h2", "h3"])
            if tag.get_text(" ", strip=True)
        ]

        return list(dict.fromkeys(headlines))[:10]

    except Exception as exc:
        print(f"[NEWS] BBC fetch failed: {type(exc).__name__}: {exc}")
        return []


def get_cnn_headlines():
    """Fetch CNN headlines using its RSS feed."""

    urls = [
        "https://feeds.cnn.com/feed/kaikai/non-news.rss"
    ]

    errors = []

    for url in urls:
        try:
            response = requests.get(
                url,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
                    )
                },
                timeout=15
            )

            response.raise_for_status()

            feed = feedparser.parse(response.content)

            headlines = [
                " ".join(entry.title.split())
                for entry in feed.entries
                if getattr(entry, "title", "").strip()
            ]

            if headlines:
                print(
                    f"[NEWS] CNN RSS successful: "
                    f"{len(headlines)} headlines"
                )
                return headlines[:10]

            errors.append(f"{url}: feed returned no entries")

        except Exception as exc:
            errors.append(
                f"{url}: {type(exc).__name__}: {exc}"
            )

    print("[NEWS] CNN fetch failed:")

    for error in errors:
        print(" -", error)

    return []


def _fetch_rss_headlines(url, source_name):
    try:
        response = requests.get(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 RAYA-Companion/1.0"
            },
            timeout=15
        )

        response.raise_for_status()

        feed = feedparser.parse(response.content)

        headlines = [
            entry.title.strip()
            for entry in feed.entries
            if getattr(entry, "title", "").strip()
        ]

        if not headlines:
            print(
                f"[NEWS] {source_name}: RSS feed returned no entries."
            )

        return headlines[:10]

    except Exception as exc:
        print(
            f"[NEWS] {source_name} fetch failed: "
            f"{type(exc).__name__}: {exc}"
        )
        return []


def get_ndtv_headlines():
    return _fetch_rss_headlines(
        "https://feeds.feedburner.com/ndtvnews-top-stories",
        "NDTV"
    )


def get_aljazeera_headlines():
    return _fetch_rss_headlines(
        "https://www.aljazeera.com/xml/rss/all.xml",
        "Al Jazeera"
    )


# =========================
# TOPIC NEWS
# =========================

def get_topic_news(topic, max_items=10):
    topic = topic.strip()

    if not topic:
        return []

    # 1. Try Google News RSS first
    url = "https://news.google.com/rss/search"

    try:
        print("[NEWS] Trying Google News RSS...")

        response = requests.get(
            url,
            params={
                "q": topic,
                "hl": "en-IN",
                "gl": "IN",
                "ceid": "IN:en"
            },
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=15
        )

        response.raise_for_status()
        feed = feedparser.parse(response.content)

        headlines = [
            entry.title.strip()
            for entry in feed.entries
            if getattr(entry, "title", "").strip()
        ]

        headlines = list(dict.fromkeys(headlines))

        if headlines:
            print(
                f"[NEWS] Google News RSS successful: "
                f"{len(headlines)} headlines"
            )
            return headlines[:max_items]

        print("[NEWS] Google News RSS returned no headlines.")

    except Exception as exc:
        print(
            f"[NEWS] Google News RSS failed: "
            f"{type(exc).__name__}: {exc}"
        )

    # 2. Try existing topic-news sources as fallback
    try:
        if search_topic_news:
            print("[NEWS] Trying secondary news sources...")

            result = search_topic_news(
                topic,
                max_items=max_items
            )

            normalized = []

            for item in result or []:
                if isinstance(item, str):
                    normalized.append(" ".join(item.split()))

                elif isinstance(item, dict):
                    title = (
                        item.get("title")
                        or item.get("headline")
                    )

                    if title:
                        normalized.append(" ".join(str(title).split()))

                else:
                    title = getattr(item, "title", None)

                    if title:
                        normalized.append(" ".join(str(title).split()))
                        

            normalized = list(dict.fromkeys(
                item for item in normalized if item
            ))

            if normalized:
                print(
                    f"[NEWS] Secondary source returned "
                    f"{len(normalized)} results."
                )
                return normalized[:max_items]

    except Exception as exc:
        print(
            f"[NEWS] Secondary source failed: "
            f"{type(exc).__name__}: {exc}"
        )

    return []

# =========================
# BRANDING
# =========================
def branding_intro():
    if DEV_MODE:
        print("Raya Dev Mode: Skipping boot sequence.\n")
        return

    try:
        banner = pyfiglet.figlet_format("V.E.D.A", font="slant")
        print(Fore.CYAN + banner)
        print(
            Fore.YELLOW
            + "Civilization Protocols//Responsive Intelligence Tier 1.0"
        )
        print(Fore.CYAN + "=" * 60)
        time.sleep(0.6)

    except Exception as exc:
        print(f"RAYA: Welcome. (Banner unavailable: {exc})")


# =========================
# SMALL HELPERS
# =========================
def print_and_save(user_input, output, message_type="text"):
    print(output)
    save_conversation(user_input, output, message_type)


def _extract_answer_text(answer_obj):
    if hasattr(answer_obj, "text"):
        return str(answer_obj.text)

    if isinstance(answer_obj, dict):
        return str(
            answer_obj.get("text")
            or answer_obj.get("answer")
            or answer_obj
        )

    return str(answer_obj)


# =========================
# MAIN CLI
# =========================
def main():
    init_db()
    branding_intro()

    while True:
        try:
            user_input = input("You: ").strip()

        except (EOFError, KeyboardInterrupt):
            print("\nRAYA SAY: Shutting down. Have a great day!")
            break

        if not user_input:
            continue

        command = user_input.lower().strip()

        store_data(USER_ID, "text", user_input)

        # Exit
        if command in ("exit", "quit", "bye"):
            print("RAYA SAY: Shutting down. Have a great day!")
            break

        # Time
        if command == "time":
            answer = (
                f"The current time is "
                f"{datetime.now().strftime('%H:%M:%S')}"
            )

            print_and_save(
                user_input,
                f"RAYA SAY: {answer}"
            )
            continue

        # Date
        if command == "date":
            answer = f"Today's date is {date.today()}"

            print_and_save(
                user_input,
                f"RAYA SAY: {answer}"
            )
            continue

        # Weather
        if command == "weather":
            city = input(
                "RAYA SAY: Which city? "
                "(Leave blank to use approximate IP location): "
            ).strip()

            if not city:
                city = get_location_by_ip()

            if city:
                get_weather(city.strip())

            save_conversation(
                user_input,
                f"[weather:{city or 'auto'}]"
            )
            continue

        # Weather explanation
        if (
            command.startswith("what is weather")
            or command.startswith("how is weather")
            or command.startswith("explain weather")
        ):
            try:
                if respond_to_query:
                    answer = _extract_answer_text(
                        respond_to_query(user_input, DB_FILE)
                    )
                else:
                    answer = (
                        "Weather is the state of the atmosphere "
                        "at a given time and place."
                    )

                output = (
                    answer
                    if answer.startswith("RAYA")
                    else f"RAYA SAY: {answer}"
                )

            except Exception as exc:
                output = (
                    f"RAYA SAY: Could not explain weather: {exc}"
                )

            print_and_save(user_input, output)
            continue

        
        # Natural-language weather query
        if command in (
            "what is the weather today?",
            "what is the weather today",
        ):
            city = input(
                "RAYA SAY: Which city? "
            ).strip()

            if not city:
                city = get_location_by_ip()

            if city:
                get_weather(city.strip())

            save_conversation(
                user_input,
                f"[weather:{city or 'auto'}]"
            )
            continue

        # Jokes
        if "joke" in command:
            jokes = [
                "Why did the Python programmer go hungry? "
                "Because his food was in bytes!",

                "I told my code to clean the house. "
                "Now my laptop is gone."
            ]

            print_and_save(
                user_input,
                f"RAYA SAY: {random.choice(jokes)}"
            )
            continue

        # Google Search
        if command.startswith("search"):
            query = user_input[6:].strip()

            if not query:
                print("RAYA SAY: Please enter something to search.")
                continue

            print(f"RAYA SAY: Searching Google for {query}")

            try:
                pywhatkit.search(query)
                result = "opened in browser"

            except Exception as exc:
                result = f"browser could not be opened: {exc}"
                print(f"RAYA SAY: {result}")

            with sqlite3.connect(DB_FILE) as conn:
                conn.execute(
                    """INSERT INTO search_logs
                    (timestamp, search_query, search_results)
                    VALUES (?, ?, ?)""",
                    (
                        datetime.now().isoformat(),
                        query,
                        result
                    )
                )

            store_data(USER_ID, "search", query)

            save_conversation(
                user_input,
                f"Searched: {query}"
            )
            continue

        # YouTube Play
        if command.startswith("play"):
            song = user_input[4:].strip()

            if not song:
                print("RAYA SAY: Please enter a song name.")
                continue

            try:
                pywhatkit.playonyt(song)
                output = f"RAYA SAY: Opened YouTube for {song}."

            except Exception as exc:
                output = (
                    f"RAYA SAY: Could not play {song}: {exc}"
                )

            print_and_save(user_input, output)
            continue
                # =========================
        # INTERACTIVE NEWS MENU
        # =========================
        if command == "news":
            print("RAYA SAY: Fetching Top News Headlines.....")
            print("1. BBC\n2. CNN\n3. NDTV\n4. Al Jazeera")

            choice = input("Your choice (1/2/3/4): ").strip()

            source_functions = {
                "1": ("BBC", get_bbc_headlines),
                "2": ("CNN", get_cnn_headlines),
                "3": ("NDTV", get_ndtv_headlines),
                "4": ("Al Jazeera", get_aljazeera_headlines)
            }

            if choice not in source_functions:
                output = (
                    "RAYA SAY: Invalid news source choice. "
                    "Please enter 1, 2, 3, or 4."
                )

                print_and_save(user_input, output)
                continue

            source, fetch_function = source_functions[choice]

            print(f"RAYA SAY: Connecting to {source}...")

            headlines = fetch_function()

            if headlines:
                answer = (
                    f"Top {len(headlines)} news from {source}:\n"
                    + "\n".join(
                        f"{index}. {headline}\n"
                        for index, headline in enumerate(
                            headlines,
                            start=1
                        )
                    )
                )

                
                output = f"RAYA SAY: {answer}"

            else:
                output = (
                    f"RAYA SAY: Sorry, {source} headlines "
                    "could not be fetched. "
                    "Please check your internet connection and try again."
                )

            print_and_save(user_input, output)
            continue

        # =========================
        # TOPIC NEWS
        # =========================
        if "news" in command:
            topic = user_input

            patterns = [
                r"\blatest\s+news\s+on\b",
                r"\blatest\s+news\s+about\b",
                r"\blatest\s+news\s+of\b",
                r"\brecent\s+news\s+on\b",
                r"\brecent\s+news\b",
                r"\bnews\s+today\b",
                r"\bnews\s+on\b",
                r"\bnews\s+about\b",
                r"\bnews\s+of\b",
                r"\blatest\s+news\b",
                r"\bnews\b"
            ]

            for pattern in patterns:
                topic = re.sub(
                    pattern,
                    "",
                    topic,
                    flags=re.I
                )

            topic = topic.strip(" \t:?-")

            if not topic:
                topic = "latest"

            print(f"RAYA SAY: Fetching news on {topic}...")

            headlines = get_topic_news(
                topic,
                max_items=10
            )

            if headlines:
                clean_headlines = [
                    " ".join(str(headline).split())
                    for headline in headlines
                    if str(headline).strip()
                ]

                answer = (
                    "Here are some recent headlines:\n"
                    + "\n".join(
                        f"{index}. {headline}"
                        for index, headline in enumerate(
                            clean_headlines,
                            start=1
                        )
                    )
                )
                output = f"RAYA SAY: {answer}"

            else:
                output = (
                    f"RAYA SAY: Sorry, I couldn't find "
                    f"recent news about {topic}."
                )

            print_and_save(user_input, output)
            continue

        # =========================
        # IMAGE HANDLING
        # =========================
        if command == "upload image":
            process_image()
            continue

        if command.startswith("image "):
            path = (
                user_input[6:]
                .strip()
                .strip('"')
                .strip("'")
            )

            output = f"RAYA SAY: {analyze_image(path)}"

            print_and_save(user_input, output)
            continue

        # =========================
        # PDF HANDLING
        # =========================
        if command.startswith("pdf "):
            path = (
                user_input[4:]
                .strip()
                .strip('"')
                .strip("'")
            )

            output = (
                f"RAYA SAY:\n{process_pdf(path)}"
            )

            print_and_save(user_input, output)
            continue

        # =========================
        # EXPORT DATA
        # =========================
        if command in ("export", "export data", "export all"):
            try:
                tables = [
                    "conversations",
                    "raya_data",
                    "image_logs",
                    "pdf_logs",
                    "search_logs"
                ]

                with sqlite3.connect(DB_FILE) as conn:
                    for table in tables:
                        cursor = conn.execute(
                            f"SELECT * FROM {table}"
                        )

                        rows = cursor.fetchall()

                        columns = [
                            description[0]
                            for description in cursor.description
                        ]

                        csv_path = os.path.join(
                            BASE_DIR,
                            "exports",
                            f"{table}.csv"
                        )

                        json_path = os.path.join(
                            BASE_DIR,
                            "exports",
                            f"{table}.json"
                        )

                        # CSV export
                        with open(
                            csv_path,
                            "w",
                            newline="",
                            encoding="utf-8"
                        ) as file_obj:

                            writer = csv.writer(file_obj)

                            writer.writerow(columns)
                            writer.writerows(rows)

                        # JSON export
                        dict_rows = [
                            dict(zip(columns, row))
                            for row in rows
                        ]

                        with open(
                            json_path,
                            "w",
                            encoding="utf-8"
                        ) as file_obj:

                            json.dump(
                                dict_rows,
                                file_obj,
                                ensure_ascii=False,
                                indent=2
                            )

                output = (
                    "RAYA SAY: Exported all data "
                    "to the 'exports' folder."
                )

            except Exception as exc:
                output = f"RAYA SAY: Export failed: {exc}"

            print_and_save(user_input, output)
            continue

        # =========================
        # RAYA ORCHESTRATOR
        # =========================
        try:
            answer_obj = ask_raya(user_input)

            answer_text = _extract_answer_text(
                answer_obj
            )

            output = (
                answer_text
                if answer_text.lstrip().startswith("RAYA SAY:")
                else f"RAYA SAY: {answer_text}"
            )

        except Exception as exc:
            print(
                f"[ORCHESTRATOR] error: "
                f"{type(exc).__name__}: {exc}"
            )

            output = (
                "RAYA SAY: Sorry, I couldn't process "
                "that question right now."
            )

        print_and_save(user_input, output)


# =========================
# RUN RAYA
# =========================
if __name__ == "__main__":
    main()