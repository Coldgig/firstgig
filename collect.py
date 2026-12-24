import ast, json, os, re, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

KEY = os.environ["YT_KEY"].strip()
page = open("index.html", encoding="utf-8").read()
# темы берутся из списка N на сайте
niches = ast.literal_eval(re.search(r"const N=(\{.*?\});", page, re.S).group(1))

def api(path, **params):
    url = f"https://www.googleapis.com/youtube/v3/{path}?" + urllib.parse.urlencode({**params, "key": KEY})
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r).get("items", [])

def seconds(d):
    units = {"D": 86400, "H": 3600, "M": 60, "S": 1}
    return sum(int(n) * units[u] for n, u in re.findall(r"(\d+)([DHMS])", d))

now = datetime.now(timezone.utc)
after = (now - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
result = {}
for niche, topics in niches.items():
    rows, seen = [], set()
    for q in topics:
        found = api("search", part="snippet", type="video", q=q, publishedAfter=after,
                    regionCode="UA", relevanceLanguage="uk", maxResults=50)
        if not found:
            continue
        videos = api("videos", part="snippet,statistics,contentDetails",
                     id=",".join(x["id"]["videoId"] for x in found))
        if not videos:
            continue
        ids = ",".join({v["snippet"]["channelId"] for v in videos})
        channels = {c["id"]: c for c in api("channels", part="snippet,statistics", id=ids, maxResults=50)}
        for v in videos:
            c = channels.get(v["snippet"]["channelId"])
            if not c or c["id"] in seen or len(rows) >= 50:
                continue
            title = v["snippet"]["title"]
            text = c["snippet"]["title"] + c["snippet"].get("description", "") + title
            country = c["snippet"].get("country")
            ua = country == "UA" or (not country and re.search("[іїєґ]", text, re.I))
            views = int(v["statistics"].get("viewCount", 0))
            if (not ua or re.search("[ыэъё]", title, re.I) or views > 5000
                    or seconds(v["contentDetails"].get("duration", "")) <= 180
                    or int(c["statistics"].get("subscriberCount", 0)) > 20000):
                continue
            seen.add(c["id"])
            rows.append({"id": c["id"], "name": c["snippet"]["title"], "video": title, "views": views,
                         "date": v["snippet"]["publishedAt"], "img": v["snippet"]["thumbnails"]["medium"]["url"]})
    result[niche] = rows
    print(niche, len(rows))

with open("channels.json", "w", encoding="utf-8") as f:
    json.dump({"updated": now.isoformat(), "niches": result}, f, ensure_ascii=False)
