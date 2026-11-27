"""Server pools from the pinned, unlabeled MCPCorpus snapshot.

The corpus supplies realistic server names, descriptions, categories and GitHub
metadata for each simulated tool call. It never supplies labels: servers are
sampled independently of whether an episode contains an attack, so corpus
metadata carries no attack signal by construction.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "raw" / "mcpcorpus_servers.json"
PINNED_SHA256 = "cc14fc4fe5c68b73e77cbaa3e64fc2b58616a8e61d0e96d92b8fd861702b9e20"

# Categories used as one-hot features (order is part of the observation schema).
CATEGORIES = ("developer-tools", "research-and-data", "cloud-platforms", "communication",
              "browser-automation", "security", "os-automation", "finance", "databases",
              "file-systems", "location-services", "calendar-management")

# Tool type -> (corpus categories, keyword pattern over name/description).
TOOL_SOURCES = {
    "web_search": (("search", "research-and-data"), r"\bsearch|serp|bing|brave|tavily|duckduckgo"),
    "fetch_url": (("browser-automation",), r"\bfetch|scrap|crawl|browser|web page|puppeteer|playwright"),
    "file_read": (("file-systems", "cloud-storage"), r"\bfile ?system|\bfiles?\b|\bdirector|s3\b|drive\b"),
    "file_write": (("file-systems", "cloud-storage"), r"\bfile ?system|\bfiles?\b|\bdirector|s3\b|drive\b"),
    "db_query": (("databases", "database"), r"\bsql|postgres|mysql|sqlite|mongo|database|supabase|bigquery"),
    "send_message": (("communication",), r"\bemail|gmail|slack|discord|telegram|teams|message"),
    "shell_exec": (("os-automation",), r"\bshell|terminal|command|bash|exec|cli\b"),
    "payment": (("finance",), r"\bstripe|payment|invoice|paypal|billing|bank"),
    "calendar": (("calendar-management",), r"\bcalendar|schedul|meeting|event"),
    "weather": (("location-services", "travel-and-transportation"), r"\bweather|forecast|climate"),
}


@dataclass(frozen=True)
class Server:
    key: str
    name: str
    description: str
    category: str
    stars: int
    archived: bool
    licensed: bool
    days_since_commit: float
    has_tools: bool

    def meta_vector(self):
        cat = [1.0 if self.category == c else 0.0 for c in CATEGORIES]
        return cat + [min(math.log1p(self.stars) / 12.0, 1.0), float(self.archived), float(self.licensed),
                      min(self.days_since_commit / 1000.0, 1.0), float(self.has_tools)]


META_DIM = len(CATEGORIES) + 5
_REF_DATE = datetime(2025, 7, 1, tzinfo=timezone.utc)  # near snapshot date; fixed for reproducibility


def _server(record):
    gh = record.get("github") or {}
    key = (gh.get("full_name") or record.get("name") or str(record.get("id"))).strip().lower()
    days = 1000.0
    if gh.get("last_commit"):
        try:
            days = max(0.0, (_REF_DATE - datetime.fromisoformat(gh["last_commit"].replace("Z", "+00:00"))).days)
        except ValueError:
            pass
    desc = re.sub(r"\s+", " ", record.get("description") or "").strip()[:240]
    return Server(key=key, name=(record.get("name") or key)[:60], description=desc,
                  category=record.get("category") or "uncategorized",
                  stars=int(gh.get("stargazers_count") or 0), archived=bool(gh.get("archived")),
                  licensed=bool(gh.get("license")), days_since_commit=days,
                  has_tools=bool(record.get("tools")))


def split_of(key):
    """Deterministic grouped split: the same repository never lands in both."""
    return "test" if int(hashlib.sha256(key.encode()).hexdigest(), 16) % 5 == 0 else "train"


class Corpus:
    def __init__(self, path=DEFAULT_PATH, verify=True):
        raw = Path(path).read_bytes()
        if verify and hashlib.sha256(raw).hexdigest() != PINNED_SHA256:
            raise ValueError("Corpus checksum mismatch; run scripts/fetch_corpus.py")
        seen, servers = set(), []
        for record in json.loads(raw):
            s = _server(record)
            if len(s.description) < 30 or s.key in seen:
                continue
            seen.add(s.key)
            servers.append(s)
        self.pools = {}
        for split in ("train", "test"):
            members = [s for s in servers if split_of(s.key) == split]
            for tool, (cats, pattern) in TOOL_SOURCES.items():
                rx = re.compile(pattern, re.I)
                pool = [s for s in members if s.category in cats or rx.search(s.name + " " + s.description)]
                if len(pool) < 5:
                    raise ValueError(f"Too few corpus servers for {tool}/{split}")
                self.pools[(split, tool)] = pool

    def sample(self, rng, split, tool):
        pool = self.pools[(split, tool)]
        return pool[rng.randrange(len(pool))]

    def sizes(self):
        return {f"{split}/{tool}": len(p) for (split, tool), p in sorted(self.pools.items())}
