import requests

url = "https://en.wikipedia.org/w/api.php"
params = {
    "action": "query",
    "format": "json",
    "prop": "extracts",
    "exintro": True,
    "explaintext": True,
    "titles": "Artificial intelligence"
}
headers = {"User-Agent": "RAYA/1.0"}

r = requests.get(url, params=params, headers=headers, timeout=15)
r.raise_for_status()

data = r.json()
pages = data["query"]["pages"]

for page in pages.values():
    print(page.get("extract", "No summary found"))