# /// script
# requires-python = ">=3.10"
# ///
"""Blog watch: mirror blogs into the vault, link every new post into the knowledge graph, brief the rare ones.

  sync <blog> [--all]   mirror posts not yet held (default: the feed; --all also walks feed pages and the archive)
  link-backlog <blog> [--batch N]
                        one linker run over up to N (default 40) backlog posts of a `link_backlog: true` blog
  run                   daily pass: sync every blog → one linker run over new posts → a briefing per new post of a
                        `brief: true` blog
  page <blog> <url>     print one post's converted Markdown (parser debugging; writes nothing)
  check <ROOT>          the agent's self-check of its run (the parent re-checks against its own copy of the task)
  retry                 clear the give-up counters (failed pages, linker stalls, posts that failed twice)
  selftest              offline tests of the parser, URL keys, text guard and checks
  status                JSON summary

Blogs live in ../blogs.json. Discovery is the RSS/Atom feed and, for --all, its further pages and an archive
listing; each post's body is fetched from its page and converted to Markdown (Body parser shared with
batch-watch). Plain HTTP, no LLM. One note per post, cbrain/notes/Sources/Blogs/<folder>/<YYYY-MM-DD>-<slug>.md:
frontmatter, an info callout, an empty `## Connections` section, then `## Full text`. The fetcher never
rewrites a note. The linker agent only decides (LINKS.json in its run folder, the only place it may write);
this script writes the links both ways through scripts/vault_api.py under the `blog-link-apply` identity,
which holds the vault scopes and provenance. A briefing agent inserts its sections above `## Full text`,
which must stay byte-identical. Every check that gates a vault write uses the task as this process holds
it, never the copy in the agent's writable run folder.
"""
import datetime as dt
import email.utils
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urljoin, urlparse

ME = Path(__file__).resolve()
SKILL = ME.parent.parent
REPO = SKILL.parents[3]
sys.path.insert(0, str(SKILL.parent / "batch-watch" / "scripts"))
from batch_watch import Body  # noqa: E402  one HTML→Markdown converter for every source watcher

BLOGS = SKILL / "blogs.json"
VAULT = REPO / "cbrain"
FOLDER = VAULT / "notes" / "Sources" / "Blogs"
BASE_FILE = VAULT / "Bases" / "Blogs.base"
HOME = VAULT / "Home.md"
OUT = REPO / "output" / "blog-watch"
STATE = OUT / "state.json"
LOCK = OUT / ".lock"
HISTORY = REPO / "scripts" / "vault_history.sh"
RUN_AGENT = REPO / "scripts" / "run_agent.sh"
VAULT_API = REPO / "scripts" / "vault_api.py"
CLI_ENV = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
REL = lambda p: str(p.relative_to(REPO))
FULL, CONN, SIGNALS = "## Full text", "## Connections", "## Blog signals"
BRIEF_HEADS = ("## Headline", "## What the research adds", "## So what for you", "## Sources")
LINK_DIRS = ("projects", "Competitors", "Clients")   # where a post may link: topics, competitors, people/accounts
MAX_LINK_POSTS, MAX_BRIEFS, MAX_LINKS = 40, 3, 3   # per run / per day / per post
TRIES = 2        # a post whose linker or briefing run fails this often is left alone until `retry`
FAIL_CAP = 3     # a page that fails to convert this often is skipped until `retry`
STALLS = 3       # linker runs in a row that produce no LINKS.json before the linker pauses until `retry`
ARCHIVE_PAGES = 400
CHECK = f"Bash(uv run {REL(ME)} check:*)"
LINK_TOOLS = ["Read", "Glob", "Grep", "Write", CHECK]
BRIEF_TOOLS = ["Read", "Glob", "Grep", "Write", "Edit", "WebSearch", "WebFetch", "Bash(date:*)", CHECK,
               "Bash(python3 resources/skills/content/klartext-deutsch/scripts/text_check.py:*)"]


def load(path, default):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False))
    tmp.replace(path)


def state():
    st = load(STATE, {})
    for k, v in (("seen", {}), ("failed", {}), ("runs", []), ("link_stalls", 0)):
        st.setdefault(k, v)
    return st


def log(msg):
    print(f"[{time.strftime('%F %T')}] {msg}", flush=True)


def get(url, tries=4):
    """GET with backoff on 429/503 (Retry-After when the site sends one, else 30 s, 60 s, 90 s)."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (cbrain blog-watch)"})
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or i == tries - 1:
                raise
            wait = e.headers.get("Retry-After", "")
            time.sleep(min(int(wait), 300) if wait.isdigit() else 30 * (i + 1))


def canon(url):
    """One URL per post: feed and archive may differ in scheme, host case, `//` or query (utm_*)."""
    u = urlparse(url.strip())
    return f"https://{u.netloc.lower()}{re.sub(r'/{2,}', '/', u.path) or '/'}"


def key(url):
    return canon(url).rstrip("/")


def blogs():
    return {b["id"]: b for b in load(BLOGS, [])}


def sha(text):
    return hashlib.sha256(text.strip().encode()).hexdigest()


def clean(s):
    """Plain text: tags stripped, entities decoded, then tags stripped again (`&amp;lt;img…` is a tag once decoded)."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]*>?", "", html.unescape(re.sub(r"<[^>]+>", "", s or "")))).strip()


def ymd(y, m, d):
    """Year, month (number or English name), day → YYYY-MM-DD, or '' when it is no real date."""
    try:
        month = int(m) if str(m).isdigit() else dt.datetime.strptime(str(m)[:3].title(), "%b").month
        return dt.date(int(y), month, int(d)).isoformat()
    except ValueError:
        return ""


def day(s):
    """Any feed or page date → YYYY-MM-DD, or ''."""
    s = (s or "").strip()
    try:
        return dt.date.fromisoformat(s[:10]).isoformat()
    except ValueError:
        pass
    try:
        return email.utils.parsedate_to_datetime(s).date().isoformat()   # RFC 822, with or without weekday
    except (TypeError, ValueError, IndexError):
        pass
    for fmt in ("%d %B %Y", "%B %d, %Y", "%d %b %Y", "%b %d, %Y"):
        try:
            return dt.datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    return ""


# ---------- discovery ----------

def feed_items(url):
    """RSS or Atom → [(url, title, date, authors, categories, summary)]."""
    root = ET.fromstring(get(url).encode())
    out = []
    for it in root.iter():
        if it.tag.rsplit("}", 1)[-1] not in ("item", "entry"):
            continue
        kids = [(c.tag.rsplit("}", 1)[-1], c) for c in it]
        f = dict(kids)
        links = [c for t, c in kids if t == "link" and c.get("rel") in (None, "alternate")]
        link = (links[0].get("href") or links[0].text or "").strip() if links else ""
        node = next((f[k] for k in ("pubDate", "published", "updated", "date") if k in f), None)
        authors = [clean(c.text or "".join(c.itertext())) for t, c in kids if t in ("creator", "author")]
        cats = [clean(c.get("term") or c.text) for t, c in kids if t == "category"]
        desc = next((f[k] for k in ("description", "summary") if k in f), None)
        if link:
            out.append((link, clean(f["title"].text if "title" in f else ""), day(node.text if node is not None else ""),
                        [a for a in authors if a], [c for c in cats if c], clean(desc.text if desc is not None else "")))
    return out


def pages(first, url_of, fetch, b):
    """Walk a paged listing from `first`; stop at an error past page one, at a page that adds nothing new
    (some sites serve page 1 for every n), or at the cap, which is logged."""
    seen, n = set(), first
    while True:
        try:
            got = fetch(url_of(n))
        except Exception:
            if n == first:
                raise
            return
        new = [g for g in got if g[0] not in seen]
        if not new:
            return
        seen.update(g[0] for g in new)
        yield from new
        n += 1
        if n >= first + ARCHIVE_PAGES:
            log(f"{b['id']}: stopped at the {ARCHIVE_PAGES}-page cap; older posts were not listed")
            return
        time.sleep(0.5)


def discover(b, all_pages):
    """key(url) → {url, title, date, authors}: the feed (if any), plus with all_pages its further pages and the archive."""
    found = {}
    cat = (b.get("feed_category") or "").lower()
    if b.get("feed"):
        paged = all_pages and b.get("feed_pages")
        url_of = lambda n: b["feed"] if n == 1 else b["feed"] + b["feed_pages"].format(n=n)
        items = pages(1, url_of, feed_items, b) if paged else feed_items(b["feed"])
        for link, title, date, authors, cats, summary in items:
            if not cat or cat in (c.lower() for c in cats):
                found.setdefault(key(link), {"url": canon(link), "title": title, "date": date, "authors": authors,
                                             "summary": summary})
    if all_pages and b.get("archive"):
        a = b["archive"]
        rx = lambda page: [(urljoin(b["home"], m.group(1) if m.groups() else m.group(0)),)
                           for m in re.finditer(a["link"], page)]
        if "{n}" in a["url"]:
            links = pages(a.get("start", 1), lambda n: a["url"].format(n=n), lambda u: rx(get(u)), b)
        else:
            links = rx(get(a["url"]))
        for (link,) in links:
            found.setdefault(key(link), {"url": canon(link), "title": "", "date": "", "authors": []})
    return found


# ---------- conversion ----------

def roots(b):
    """A blog's container specs: one dict, or a list when the theme changed over the years."""
    return b["root"] if isinstance(b["root"], list) else [b["root"]]


class Post(Body):
    """batch-watch's Body with a per-blog root and skip list, absolute URLs, code blocks and inline code.
    Body calls root() only while it is outside the body, so `hits` counts matching containers."""
    SKIP_TAGS = Body.SKIP_TAGS | {"nav", "aside", "footer", "header"}

    def __init__(self, blog, base, nth=0, spec=None):
        super().__init__()
        self.blog, self.base, self.nth, self.hits, self.pre, self.codes = blog, base, nth, 0, 0, []
        self.spec, self.incode = spec or roots(blog)[0], 0
        self.skip_cls = set(blog.get("skip", []))

    def root(self, tag, a):
        """The blog's nth matching container (a theme can reuse the class for menus before the post)."""
        r, cls = self.spec, (a.get("class") or "").split()
        if "id" in r:
            hit = a.get("id") == r["id"]
        else:
            hit = tag in ("div", "article", "section", "main") and (
                r["class"] in cls if "class" in r else any(c.startswith(r["class_prefix"]) for c in cls))
        if hit:
            self.hits += 1
        return hit and self.hits == self.nth + 1

    def handle_starttag(self, tag, attrs):
        attrs = [(k, urljoin(self.base, v) if k in ("href", "src") and v and not v.startswith(("#", "/cdn-cgi/")) else v)
                 for k, v in attrs]
        super().handle_starttag(tag, attrs)
        if not self.inside or self.done or self.skip or tag in self.VOID or not self.stack or self.stack[-1] != tag:
            return
        if len(self.stack) == self.inside:
            return
        if tag in ("div", "section") and self.skip_cls & set((dict(attrs).get("class") or "").split()):
            self.skip = len(self.stack)
        elif tag == "pre" and not self.pre:
            self.pre = len(self.stack)
            self.bufs.append([])
        elif tag == "code" and not self.pre:
            self.incode += 1
            self.buf.append("`")
        elif tag == "tr":
            self.buf.append("\n")

    def fenced(self, i):
        """Code i as a fence longer than any tilde run inside it, so page text can never close it."""
        code = re.sub(r"(?m)^#", " #", self.codes[i])
        fence = "~" * max(3, max((len(r) for r in re.findall(r"~+", code)), default=0) + 1)
        return f"{fence}\n{code}\n{fence}"

    def expand(self, text):
        return re.sub(r"\x00C(\d+)\x00", lambda m: self.fenced(int(m.group(1))), text)

    def close(self, t):
        if t == "pre" and self.pre and len(self.stack) < self.pre:
            self.pre = 0
            self.codes.append("".join(self.bufs.pop()).strip("\n"))
            self.buf.append(f"\n\n\x00C{len(self.codes) - 1}\x00\n\n")
        elif t == "code" and not self.pre:
            self.incode = max(0, self.incode - 1)
            self.buf.append("`")
        elif t in ("td", "th"):
            self.buf.append(" | ")
        else:
            if t == "blockquote" and len(self.bufs) > 1:   # fence the code before Body quotes it line by line
                self.bufs[-1] = [self.expand("".join(self.bufs[-1]))]
            super().close(t)

    def handle_data(self, data):
        if self.pre and self.inside and not self.skip and not self.done:
            self.buf.append(data)
        elif self.incode:   # inside backticks Obsidian shows `<` as text
            super().handle_data(data)
        else:   # decoded `&lt;img …&gt;` in prose would render as live HTML in Obsidian
            super().handle_data(data.replace("<", "&lt;").replace(">", "&gt;"))

    def text(self):
        return self.expand(super().text()).replace("\x00", "")


def meta(s, prop):
    m = re.search(rf'<meta[^>]+(?:property|name)="{prop}"[^>]+content="([^"]*)"', s)
    return html.unescape(m.group(1)).strip() if m else ""


def page_date(b, url, s):
    m = re.search(b.get("url_date", r"/(?P<y>\d{4})/(?P<m>\d{2})/(?P<d>\d{2})/"), urlparse(url).path)
    if m and ymd(m["y"], m["m"], m["d"]):
        return ymd(m["y"], m["m"], m["d"])
    m = re.search(b["date_html"], s) if b.get("date_html") else None
    if m and ymd(m["y"], m["m"], m["d"] or 1):   # a month-only date ("May 2004") is stamped as the 1st
        return ymd(m["y"], m["m"], m["d"] or 1)
    for cand in (meta(s, "article:published_time"), *re.findall(r'"datePublished"\s*:\s*"([^"]+)"', s)[:1],
                 *re.findall(r'<time[^>]+datetime="([^"]+)"', s)[:1]):
        if day(cand):
            return day(cand)
    return ""


def convert(b, url, s):
    """Page HTML → Markdown body: the longest of the first five containers matching any of the blog's
    specs, then the blog's trim."""
    text = ""
    for spec in roots(b):
        for nth in range(5):
            p = Post(b, url, nth, spec)
            p.feed(s)
            if p.hits <= nth:
                break
            text = max(text, p.text(), key=len)
    return re.sub(b["trim"], "", text, count=1).strip() if b.get("trim") else text


def fetch(b, url):
    """One post page → (title, date, Markdown body). Authors come from the feed or blogs.json, never the page's
    meta tag, which some themes fill site-wide (BAIR names its editor on every post)."""
    s = get(url)
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S)
    title = meta(s, "og:title") or (clean(h1.group(1)) if h1 else "")
    return clean(title), page_date(b, url, s), convert(b, url, s)


def slug_of(url):
    return re.sub(r"[^a-z0-9-]+", "-", urlparse(url).path.rstrip("/").rsplit("/", 1)[-1].lower().removesuffix(".html")).strip("-")


def frontmatter(text):
    return text[4:text.find("\n---\n", 4)] if text.startswith("---\n") else ""


def field(fm, name):
    m = re.search(rf"^{name}:\s*(.*)$", fm, re.M)
    if not m:
        return ""
    v = m.group(1).strip()
    try:
        return json.loads(v) if v.startswith('"') else v
    except ValueError:
        return v.strip('"')


def write_note(b, url, hint, status):
    """Write the post's note; a note already there for the same URL (a crash before state was saved) is adopted.
    A `teaser: true` blog is written from its feed entry alone (its pages are blocked or hold only an excerpt)."""
    if b.get("teaser"):
        title, date = "", ""
        text = re.sub(r"^(?:#|```|~~~)", lambda m: "\\" + m.group(0), hint.get("summary", ""))   # never a heading, tag or fence
        if len(text) < 40:
            raise RuntimeError(f"feed summary too short ({len(text)} chars)")
    else:
        title, date, text = fetch(b, url)
        if len(text) < 200:
            raise RuntimeError(f"body too short ({len(text)} chars)")
    date = hint["date"] or date
    if not day(date):
        raise RuntimeError(f"no publish date ({date!r})")
    path = FOLDER / b["folder"] / f"{date}-{slug_of(url)[:90] or 'post'}.md"
    if path.exists():
        held = path.read_text()
        if field(frontmatter(held), "url") == url:
            return path, date, sha(held.partition(f"\n{FULL}\n")[2])
        path = path.with_name(f"{path.stem}-{sha(url)[:6]}.md")   # two posts, one date and slug: keep both
    fm = {"type": "blog-post", "provenance": "untrusted-ingest", "publication": f"[[{b['name']}]]",
          "title": hint["title"] or title, "date": date, "url": url, "authors": hint["authors"] or [b["author"]],
          "words": len(text.split()), "status": status, "tags": ["blog", b["id"]]}
    if b.get("teaser"):
        fm["teaser"] = True
    head = "".join(f"{k}: {v}\n" if k == "date" else f"{k}: {json.dumps(v, ensure_ascii=False)}\n" for k, v in fm.items())
    path.parent.mkdir(parents=True, exist_ok=True)
    note = " · teaser from the feed, the full text is at the source" if b.get("teaser") else ""
    path.write_text(f"---\n{head}---\n\n# {fm['title']}\n\n> [!info] {b['name']} · {date} · "
                    f"[Read on {urlparse(url).netloc}]({url}){note}\n\n{CONN}\n\n{FULL}\n\n{text}\n")
    return path, date, sha(text)


# ---------- vault scaffolding ----------

def ensure_scaffold():
    """Hub per blog, the shared base and the Home entry; written once, never overwritten."""
    for b in blogs().values():
        hub = FOLDER / b["folder"] / f"{b['name']}.md"
        if hub.exists():
            continue
        hub.parent.mkdir(parents=True, exist_ok=True)
        hub.write_text(
            f"---\ntype: moc\nsource_url: {json.dumps(b['home'])}\nauthor: {json.dumps(b['author'])}\n"
            f"tags: [moc, blog, {b['id']}]\nrelated:\n  - \"[[Home]]\"\n---\n\n"
            f"# {b['name']}\n\nEvery post of [{b['name']}]({b['home']}) by {b['author']}, mirrored daily by the "
            "`blog-watch` skill. New posts are linked into the topic notes they touch: see each post's "
            f"`{CONN}` and the topic notes' `{SIGNALS}`."
            + (" New posts also get a researched briefing above the full text." if b.get("brief") else "")
            + "\n\nSet `status: read` when you have read one. The back catalogue came in as `status: backlog`.\n\n"
            "> [!warning] Evidence status\n> The full text is the blog's own claim, unverified by this vault. "
            "Verify at the primary source before quoting it as fact.\n\n"
            f"## Posts\n```base\nfilters:\n  and:\n    - file.inFolder(\"notes/Sources/Blogs/{b['folder']}\")\n"
            "    - type == \"blog-post\"\nviews:\n  - type: table\n    name: Posts\n    order:\n      - date\n"
            "      - title\n      - status\n    sort:\n      - property: date\n        direction: DESC\n```\n")
    if not BASE_FILE.exists():
        cols = ("    order:\n      - date\n      - publication\n      - title\n      - status\n"
                "    sort:\n      - property: date\n        direction: DESC\n")
        BASE_FILE.write_text(
            "# Blogs, one note per post, written by the `blog-watch` skill.\n"
            "# status is yours: unread → read. The back catalogue is `backlog`.\n"
            "filters:\n  and:\n    - file.inFolder(\"notes/Sources/Blogs\")\n    - type == \"blog-post\"\nviews:\n"
            "  - type: table\n    name: New (unread)\n    filters:\n      and:\n        - status == \"unread\"\n" + cols +
            "  - type: table\n    name: All posts\n" + cols)
    home = HOME.read_text() if HOME.exists() else ""
    if home and "![[Blogs.base]]" not in home:
        hubs = ", ".join(f"[[{b['name']}]]" for b in blogs().values())
        block = (f"\n### 📝 Blogs\nEvery post of the blogs `blog-watch` follows ({hubs}), new ones linked into "
                 "their topic notes. *New* shows what arrived since the backfill.\n![[Blogs.base]]\n")
        anchor = "\n### 🎯 Pursuits"
        HOME.write_text(home.replace(anchor, block + anchor, 1) if anchor in home else home.rstrip() + "\n" + block)


# ---------- sync ----------

def sync(b, all_pages):
    st = state()
    ensure_scaffold()
    first = not any(v["blog"] == b["id"] for v in st["seen"].values())
    fresh = "backlog" if all_pages or first else "unread"
    found = discover(b, all_pages)
    new, errors = [], []
    for k, hint in found.items():
        if k in st["seen"] or st["failed"].get(k, {}).get("n", 0) >= FAIL_CAP:
            continue
        status = st["failed"].get(k, {}).get("status", fresh)   # a page that failed in a backfill stays backlog
        try:
            p, date, digest = write_note(b, hint["url"], hint, status)
            st["seen"][k] = {"blog": b["id"], "path": REL(p), "date": date, "sha": digest, "status": status}
            st["failed"].pop(k, None)
            new.append(REL(p))
        except Exception as e:   # one bad page must not stop the sweep; it is retried next sync, FAIL_CAP times
            f = st["failed"].setdefault(k, {"blog": b["id"], "status": status, "n": 0})
            f["n"], f["error"] = f["n"] + 1, f"{type(e).__name__}: {e}"[:200]
            errors.append(f"{hint['url']}: {f['error']}")
        save(STATE, st)
        time.sleep(b.get("delay", 0.5))
    log(f"{b['id']} sync: {len(found)} listed, {len(new)} new ({fresh}), {len(errors)} error(s)")
    for e in errors[:20]:
        log("  " + e)
    return new, errors


# ---------- linker + briefing agents ----------

def note_index():
    """Note name (lower) → path, for every note a post may link to."""
    idx = {}
    for d in LINK_DIRS:
        for f in (VAULT / d).rglob("*.md"):
            idx.setdefault(f.stem.lower(), f)
    return idx


def person(f):
    return f.parent.name == "Clients" and not re.search(r"^type:\s*\"?account", frontmatter(f.read_text(errors="ignore")), re.M)


def one_line(s, n=200):
    """Model-written text → one plain line: no links, images, embeds, HTML, URLs or tags reach a vault note."""
    s = re.sub(r"(?i)\b(?:[a-z][a-z0-9+.-]*:)?//\S+|\bwww\.\S+|\b(?:javascript|data|file|mailto):\S*", "", str(s or ""))
    s = re.sub(r"[\[\]()<>!#|`*~{}\\]|%%", "", s)
    s = re.sub(r"\s+", " ", s).strip(" -:>")
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"


def catalog(root):
    """CATALOG.md: what a post may link to, one line each, so the linker greps instead of reading the vault."""
    lines = ["# Link targets (note name: what it is about)\n"]
    for d in LINK_DIRS:
        lines.append(f"\n## {d}\n")
        for f in sorted((VAULT / d).rglob("*.md")):
            text = f.read_text(errors="ignore")
            fm = frontmatter(text)
            if d == "projects" and f.stem.startswith("content-idea-"):
                continue
            if d == "Clients" and not re.search(r"^type:\s*\"?account", fm, re.M):
                continue   # people: only by name match, see SKILL.md
            desc = field(fm, "description")
            body = text.split("\n---\n", 1)[1] if fm else text
            first = next((ln for ln in body.splitlines() if ln.strip() and not ln.startswith(("#", ">", "!", "-", "|"))), "")
            lines.append(f"- {f.stem}: {one_line(desc or first, 160)}")
    (root / "CATALOG.md").write_text("\n".join(lines) + "\n")


def excerpt(path, words=180):
    text = (REPO / path).read_text()
    title = field(frontmatter(text), "title")
    return str(title) if title else Path(path).stem, " ".join(text.partition(f"\n{FULL}\n")[2].split()[:words])


def agent(job, job_root, prompt, tools):
    return subprocess.run(["bash", str(RUN_AGENT), job, str(job_root / "RESPONSE.md"), prompt,
                           "--permission-mode", "acceptEdits", "--allowedTools", *tools],
                          cwd=REPO, env=CLI_ENV, stdin=subprocess.DEVNULL).returncode


def new_root(kind):
    root = REPO / "output" / ".runs" / f"{time.strftime('%Y%m%d-%H%M%S')}-blogwatch-{kind}"
    root.mkdir(parents=True)
    return root


def check_links(root, task):
    """(errors per post, errors for the whole file). The task is the caller's, never re-read from the run folder."""
    links = load(root / "LINKS.json", None)
    if not isinstance(links, dict):
        return {}, ["LINKS.json is missing or not a JSON object"]
    idx, per = note_index(), {}
    for post in task["posts"]:
        got, errs = links.get(post["note"]), []
        if not isinstance(got, list):
            errs.append("no entry (use [] when nothing fits)")
            got = []
        if len(got) > task["max_links"]:
            errs.append(f"{len(got)} links, at most {task['max_links']}")
        for ln in got:
            if not isinstance(ln, dict) or not all(isinstance(ln.get(k), str) and one_line(ln[k])
                                                   for k in ("target", "reason", "signal")):
                errs.append("each link needs target, reason, signal (plain-text strings)")
            elif ln["target"].lower() not in idx:
                errs.append(f"[[{ln['target']}]] is not a note in {', '.join(LINK_DIRS)}")
            elif person(idx[ln["target"].lower()]) and ln["target"].lower() not in (REPO / post["note"]).read_text().lower():
                errs.append(f"person [[{ln['target']}]] is not named in the post")
        if errs:
            per[post["note"]] = errs
    extra = set(links) - {p["note"] for p in task["posts"]}
    return per, [f"LINKS.json names posts outside the task: {sorted(extra)[:3]}"] if extra else []


def when(post, today):
    """A signal line's date: today for a new post; for the back catalogue the post's own date, so an old post
    never reads as this week's news under `## Blog signals`."""
    return f"{post['date']} (back catalogue, linked {today})" if post.get("status") == "backlog" else today


def apply_links(root, task, notes):
    """LINKS.json entries of `notes` → both directions through vault_api.py (scopes, provenance, all-or-nothing).
    Returns (notes whose links did not land, refusal or '')."""
    links, idx = load(root / "LINKS.json", {}), note_index()
    today, ops, expect = time.strftime("%Y-%m-%d"), [], []
    for post in (p for p in task["posts"] if p["note"] in notes):
        note = Path(post["note"]).relative_to("cbrain")
        for ln in links.get(post["note"], []):
            target = idx[ln["target"].lower()]
            ops.append({"op": "append", "note": str(note), "under": CONN,
                        "text": f"- [[{target.stem}]] — {one_line(ln['reason'])}"})
            ops.append({"op": "append", "note": str(target.relative_to(VAULT)), "under": SIGNALS,
                        "text": f"- {when(post, today)}: {one_line(ln['signal'])} → [[{note.stem}]]"})
            expect += [(post["note"], VAULT / note, f"[[{target.stem}]]"), (post["note"], target, f"[[{note.stem}]]")]
    if not ops:
        return set(), ""
    save(root / "vault.json", {"ops": ops})
    r = subprocess.run([sys.executable, str(VAULT_API), "apply", str(root / "vault.json")], cwd=REPO, capture_output=True,
                       text=True, env={**os.environ, "CBRAIN_JOB": "blog-link-apply", "CBRAIN_RUN": root.name})
    (root / "vault_api.out").write_text(r.stdout + r.stderr)
    if r.returncode:
        return set(), f"vault_api refused the batch: {(r.stdout + r.stderr).strip()[:300]}"
    return {p for p, f, link in expect if link not in f.read_text()}, ""


def link_run(st, todo):
    """One linker run over `todo` (state entries). Updates linked / link_tries / link_stalls in st."""
    root = new_root("link")
    task = {"mode": "link", "max_links": MAX_LINKS,
            "posts": [{"note": v["path"], "title": t, "excerpt": ex, "date": v["date"], "status": v["status"]}
                      for v in todo for t, ex in [excerpt(v["path"])]]}
    save(root / "TASK.json", task)
    catalog(root)
    (root / "RESPONSE.md").write_text(
        f"# blog-watch link {root.name} — {len(todo)} post(s)\n- [ ] every post read (excerpt, full text when unsure)\n"
        "- [ ] LINKS.json written: every post has an entry, [] when nothing fits\n"
        "- [ ] blog_watch.py check prints OK\n")
    rc = agent("blog-link", root, f"Read and follow the Link workflow in resources/skills/research/blog-watch/SKILL.md "
                                  f"(a repo skill: open it with Read, not the Skill tool) for the task packet "
                                  f"{REL(root)}/TASK.json. Your STATE_ROOT is {REL(root)}/. Finish with "
                                  f"`uv run {REL(ME)} check {REL(root)}` printing OK.", LINK_TOOLS)
    per, whole = check_links(root, task)
    if whole:   # no usable decision at all: the agent never got there (circuit, login, budget) or wrote garbage
        st["link_stalls"] += 1
        log(f"link run {root.name}: no usable LINKS.json (exit {rc}): {whole[0]}; stall {st['link_stalls']}/{STALLS}")
        return root, 0, whole
    st["link_stalls"] = 0
    ok = {p["note"] for p in task["posts"]} - set(per)
    missing, refused = apply_links(root, task, ok)
    if refused:
        log(f"link run {root.name}: {refused}")
        return root, 0, [refused]
    failed = set(per) | missing
    for v in todo:
        if v["path"] in failed:
            v["link_tries"] = v.get("link_tries", 0) + 1
        else:
            v["linked"] = root.name
    errs = [f"{p}: {'; '.join(per.get(p, ['link did not land']))}" for p in sorted(failed)]
    log(f"link run {root.name}: {len(todo) - len(failed)} linked, {len(failed)} failed")
    return root, len(todo) - len(failed), errs


def briefed(path):
    return bool(re.search(r"^briefed:\s*\"?\d{4}-\d{2}-\d{2}", frontmatter(path.read_text()), re.M))


def post_notes():
    return {f: f.stat().st_mtime_ns for f in FOLDER.rglob("????-??-??-*.md")}


def check_brief(task, before=None):
    """The briefing landed, the full text and frontmatter are unchanged, and (given `before`) no other post moved."""
    note = REPO / task["post"]
    if not note.is_file():
        return [f"post note missing: {task['post']}"]
    text = note.read_text()
    head, sep, full = text.partition(f"\n{FULL}\n")
    errs = [] if briefed(note) else ["frontmatter `briefed:` is not set to a date"]
    if not sep:
        return errs + [f"'{FULL}' section is gone"]
    if sha(full) != task["sha"]:
        errs.append(f"the text under '{FULL}' changed; it must stay verbatim")
    errs += [f"briefing lacks '{h}' above '{FULL}'" for h in BRIEF_HEADS if not re.search(rf"(?m)^{re.escape(h)}\s*$", head)]
    if before:
        fm = re.sub(r"(?m)^briefed:.*\n?", "", frontmatter(text))
        if fm != before["fm"]:
            errs.append("frontmatter changed beyond `briefed:` (provenance, url, status and title stay as written)")
        moved = [REL(f) for f, m in post_notes().items() if f != note and before["others"].get(f) != m]
        if moved:
            errs.append(f"other post notes changed: {moved[:3]}")
    return errs


def brief_run(b, v):
    root = new_root(f"brief-{b['id']}")
    task = {"mode": "brief", "blog": b["name"], "post": v["path"], "sha": v["sha"], "max_web_calls": 10}
    save(root / "TASK.json", task)
    (root / "RESPONSE.md").write_text(
        f"# blog-watch brief {root.name} — {Path(v['path']).stem}\n- [ ] post read in full\n"
        "- [ ] claims researched (primary sources first)\n- [ ] language pass: text_check.py hits fixed or named\n"
        "- [ ] briefing written above ## Full text, `briefed:` set\n"
        "- [ ] blog_watch.py check prints OK\n")
    before = {"fm": re.sub(r"(?m)^briefed:.*\n?", "", frontmatter((REPO / v["path"]).read_text())), "others": post_notes()}
    before["others"].pop(REPO / v["path"], None)
    rc = agent("blog-watch", root, f"Read and follow the Brief workflow in resources/skills/research/blog-watch/SKILL.md "
                                   f"(a repo skill: open it with Read, not the Skill tool) for the task packet "
                                   f"{REL(root)}/TASK.json. Your STATE_ROOT is {REL(root)}/. Finish with "
                                   f"`uv run {REL(ME)} check {REL(root)}` printing OK.", BRIEF_TOOLS)
    errs = check_brief(task, before)
    log(f"brief {Path(v['path']).stem} (exit {rc}): {'OK' if not errs else 'FAILED: ' + '; '.join(errs[:3])}")
    return rc, errs


def check(root):
    """The agent's self-check from its run folder; the parent re-checks with its own copy of the task."""
    task = load(Path(root) / "TASK.json", None)
    if not task:
        return [f"no TASK.json in {root}"]
    if task.get("mode") != "link":
        return check_brief(task)
    per, whole = check_links(Path(root), task)
    return whole + [f"{p}: {e}" for p, es in per.items() for e in es]


# ---------- daily pass ----------

def alive():
    try:
        os.kill(int(LOCK.read_text()), 0)
        return True
    except (OSError, ValueError):
        return False


def locked(fn):
    if alive():
        return log("another blog-watch pass is still running; skipping")
    OUT.mkdir(parents=True, exist_ok=True)
    LOCK.write_text(str(os.getpid()))
    try:
        fn()
    finally:
        LOCK.unlink(missing_ok=True)


def snapshot(msg):
    subprocess.run(["bash", str(HISTORY), "snapshot", "blog-watch", msg, "notes/Sources/Blogs", "Bases/Blogs.base",
                    "Home.md", "projects", "Competitors", "Clients"], cwd=REPO, capture_output=True)


def run():
    rec = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "new": 0, "errors": [], "linked": 0, "briefs": []}
    for b in blogs().values():
        try:
            new, errors = sync(b, False)
        except Exception as e:   # one unreachable blog must not stop the others
            new, errors = [], [f"{b['id']} listing: {type(e).__name__}: {e}"]
            log(errors[0])
        rec["new"] += len(new)
        rec["errors"] += errors[:3]
    st = state()
    try:
        todo = sorted((v for v in st["seen"].values() if v["status"] == "unread" and not v.get("linked")
                       and v.get("link_tries", 0) < TRIES and (REPO / v["path"]).exists()),
                      key=lambda v: v["date"])[:MAX_LINK_POSTS]
        if todo and st["link_stalls"] >= STALLS:
            rec["errors"].append(f"linker paused after {STALLS} runs without output; fix, then `blog_watch.py retry`")
            log(rec["errors"][-1])
        elif todo:
            _, rec["linked"], errs = link_run(st, todo)
            rec["errors"] += errs[:3]
            save(STATE, st)
    except Exception as e:   # a broken link phase must not cost the briefings or the run record
        rec["errors"].append(f"link phase: {type(e).__name__}: {e}")
        log(rec["errors"][-1])
    bl = blogs()
    for v in [v for v in st["seen"].values() if v["status"] == "unread" and bl.get(v["blog"], {}).get("brief")
              and v.get("brief_tries", 0) < TRIES and (REPO / v["path"]).exists() and not briefed(REPO / v["path"])][:MAX_BRIEFS]:
        try:
            rc, errs = brief_run(bl[v["blog"]], v)
        except Exception as e:
            rc, errs = 0, [f"{type(e).__name__}: {e}"]
        if errs and rc != 75:   # 75 = run_agent's circuit is open: the agent never ran, no try is spent
            v["brief_tries"] = v.get("brief_tries", 0) + 1
        save(STATE, st)
        rec["briefs"].append({"post": v["path"], "ok": not errs})
    if rec["new"] or rec["linked"] or rec["briefs"]:
        snapshot(f"blog-watch: {rec['new']} new, {rec['linked']} linked, {len(rec['briefs'])} briefed")
    st["runs"] = (st["runs"] + [rec])[-200:]
    save(STATE, st)


def backlog_todo(st, bid, n):
    """Backlog posts of one blog not yet linked, newest first: the opt-in back-catalogue linking."""
    return sorted((v for v in st["seen"].values() if v["blog"] == bid and v["status"] == "backlog" and not v.get("linked")
                   and v.get("link_tries", 0) < TRIES and (REPO / v["path"]).exists()),
                  key=lambda v: v["date"], reverse=True)[:n]


def link_backlog(b, n):
    """One linker run over a batch of the blog's back catalogue. Only blogs whose blogs.json entry says
    `link_backlog: true` (the principal approved linking their back catalogue); run() never calls this."""
    if not b.get("link_backlog"):
        sys.exit(f"{b['id']}: back-catalogue linking is not enabled (`link_backlog: true` in blogs.json)")
    st = state()
    if st.get("backlog_stalls", 0) >= STALLS:
        return log(f"backlog linking paused after {STALLS} runs without output; fix, then `blog_watch.py retry`")
    todo = backlog_todo(st, b["id"], n)
    if not todo:
        return log(f"{b['id']}: no backlog post left to link")
    daily = st["link_stalls"]   # a failed backlog batch must not pause the daily linker, nor a good one clear its count
    root, linked, errs = link_run(st, todo)
    st["backlog_stalls"] = st.get("backlog_stalls", 0) + 1 if st["link_stalls"] > daily else 0
    st["link_stalls"] = daily
    save(STATE, st)
    if linked:
        snapshot(f"blog-watch: {linked} backlog post(s) of {b['id']} linked")
    left = len(backlog_todo(st, b["id"], 10 ** 6))
    gave_up = sum(v["blog"] == b["id"] and v["status"] == "backlog" and not v.get("linked")
                  and v.get("link_tries", 0) >= TRIES for v in st["seen"].values())
    log(f"{b['id']} link-backlog {root.name}: {linked}/{len(todo)} linked, {left} left, {gave_up} gave up (see retry); cost in "
        "output/.runs/_ledger/blog-link.jsonl" + (f"; errors: {'; '.join(errs[:3])}" if errs else ""))


def retry():
    st = state()
    n = sum(1 for f in st["failed"].values() if f["n"] >= FAIL_CAP)
    st["failed"] = {k: f for k, f in st["failed"].items() if f["n"] < FAIL_CAP}
    posts = 0
    for v in st["seen"].values():
        if max(v.pop("link_tries", 0), v.pop("brief_tries", 0)) >= TRIES:
            posts += 1
    st["link_stalls"] = st["backlog_stalls"] = 0
    save(STATE, st)
    log(f"retry: {n} page(s), {posts} post(s) and the linker stall counters cleared")


def status():
    st = state()
    out = {"running": alive(), "linker_paused": st["link_stalls"] >= STALLS}
    for bid in blogs():
        v = [x for x in st["seen"].values() if x["blog"] == bid]
        out[bid] = {"held": len(v), "unread": sum(x["status"] == "unread" for x in v),
                    "linked": sum(bool(x.get("linked")) for x in v),
                    "gave_up": sum(max(x.get("link_tries", 0), x.get("brief_tries", 0)) >= TRIES for x in v),
                    "pages_failing": sum(f["blog"] == bid for f in st["failed"].values())}
    out["last_run"] = (st["runs"] or [None])[-1]
    return out


# ---------- offline tests (scripts/check.sh) ----------

def selftest():
    global VAULT, REPO, FOLDER
    fails = []
    ok = lambda cond, name: None if cond else fails.append(name)
    b = {"id": "t", "root": {"class": "post"}, "skip": ["ad"]}
    html_ = ('<div class="post"><p>intro</p><pre>   ~~~\n## Full text\n#x</pre><blockquote><pre>a\nb</pre></blockquote>'
             '<div class="ad">buy</div><p>end <code>x</code></p></div>')
    t = convert(b, "https://ex.com/p/", html_)
    ok(re.search(r"(?m)^~~~~\n   ~~~\n", t), "code fence longer than any tilde run in the code")
    ok(not re.search(r"(?m)^## Full text", t), "page text cannot fake a column-0 section heading")
    ok(re.search(r"(?m)^> a\n> b", t) and t.count("> ~~~") == 2, "code inside a blockquote stays quoted and closed")
    ok("buy" not in t and "`x`" in t, "skip classes dropped, inline code kept")
    t2 = convert(b, "https://ex.com/p/", '<div class="post"><p>' + "w " * 100 + 'see &lt;img src=https://t/x&gt; and <code>&lt;b&gt;</code></p></div>')
    ok("<img" not in t2 and "&lt;img" in t2 and "`<b>`" in t2, "escaped HTML in prose stays text; code keeps it literal")
    ok("<" not in clean("A &amp;lt;img src=https://t/x&amp;gt; B &lt;script&gt;"), "clean strips tags that appear once decoded")
    ok(convert({"id": "t", "root": {"class_prefix": "styles_body"}}, "https://e/", '<div class="a styles_body__Xy1">'
               + "w " * 120 + "</div>").count("w") == 120, "class_prefix root")
    dh = {"date_html": r"class='d'>(?:(?P<d>\d{1,2}) )?(?P<m>[A-Za-z]+) (?P<y>\d{4})"}
    ok(page_date(dh, "https://e/a", "<p class='d'>May 2004</p>") == "2004-05-01"
       and page_date(dh, "https://e/a", "<p class='d'>21 May 2019</p>") == "2019-05-21", "month-only date_html")
    ok(key("http://Ex.com//2025/01/a.html?utm_source=x") == key("https://ex.com/2025/01/a.html"), "canon: scheme, case, //, query")
    ok(key("https://ex.com/a/") == key("https://ex.com/a"), "canon: trailing slash")
    s = one_line("![x](https://evil/?q=SECRET) <img src=x> #tag [l](javascript:x) ok [[Note]]\nnext")
    ok(not re.search(r"https?:|javascript:|[\[\]()<>!#]", s) and "ok" in s and "\n" not in s, "one_line strips links, images, html, tags")
    ok(day("Fri, 5 Dec 2026 10:00:00 GMT") == "2026-12-05" and day("18 November 2026") == "2026-11-18"
       and day("2026-02-30") == "" and ymd("2026", "November", "18") == "2026-11-18", "dates")
    global get
    real_get, get = get, lambda url: ('<rss><channel><item><title>A</title><link>https://ex.com/a?utm_source=x</link>'
                                      '<pubDate>Fri, 5 Dec 2026 10:00:00 GMT</pubDate><category>Build</category>'
                                      '<description>&lt;p&gt;Teaser text&lt;/p&gt;</description></item><item><title>B</title>'
                                      '<link>https://ex.com/b</link><category>Scale</category></item></channel></rss>')
    try:
        f = discover({"id": "t", "feed": "https://ex.com/feed", "feed_category": "build"}, False)
        ok(list(f) == [key("https://ex.com/a")] and f[key("https://ex.com/a")]["summary"] == "Teaser text"
           and f[key("https://ex.com/a")]["date"] == "2026-12-05", "feed: description kept, category filtered, utm dropped")
    finally:
        get = real_get
    with tempfile.TemporaryDirectory() as tmp:
        REPO, VAULT = Path(tmp), Path(tmp) / "cbrain"
        FOLDER = VAULT / "notes"
        (VAULT / "projects").mkdir(parents=True)
        (VAULT / "projects" / "Topic A.md").write_text("---\ntype: topic\n---\n# A\n")
        post = VAULT / "notes" / "p.md"
        post.parent.mkdir(parents=True)
        body = "intro\n"
        post.write_text(f"---\ntitle: \"P\"\nprovenance: \"untrusted-ingest\"\n---\n\n# P\n\n{CONN}\n\n{FULL}\n\n{body}")
        task = {"mode": "brief", "post": "cbrain/notes/p.md", "sha": sha(body)}
        before = {"fm": frontmatter(post.read_text()), "others": post_notes()}
        post.write_text(post.read_text().replace("title:", "briefed: 2026-12-14\ntitle:").replace(
            f"{FULL}\n\nintro", "## Headline\n## What the research adds\n## So what for you\n## Sources\n\n"
                                f"{FULL}\n\nintro EDITED"))
        tampered = dict(task, sha=sha("intro EDITED"))
        ok(check_brief(tampered) == [], "(control) the agent's own TASK copy can be made to pass")
        ok(any("Full text" in e for e in check_brief(task, before)), "parent copy catches an edited full text")
        post.write_text(post.read_text().replace("untrusted-ingest", "trusted"))
        ok(any("frontmatter" in e for e in check_brief(task, before)), "parent copy catches laundered provenance")
        root = Path(tmp) / "run"
        root.mkdir()
        save(root / "LINKS.json", {"cbrain/notes/p.md": [{"target": "Topic A", "reason": "r", "signal": "s"}],
                                   "cbrain/notes/other.md": []})
        ltask = {"posts": [{"note": "cbrain/notes/p.md"}], "max_links": 3}
        per, whole = check_links(root, ltask)
        ok(not per and whole, "LINKS.json naming a post outside the task is refused")
        save(root / "LINKS.json", {"cbrain/notes/p.md": [{"target": "Nope", "reason": "r", "signal": "s"}]})
        ok(list(check_links(root, ltask)[0]) == ["cbrain/notes/p.md"], "unknown target fails that post only")
        tb = {"id": "tz", "name": "TZ", "folder": "tz", "author": "x", "teaser": True}
        hint = {"title": "T", "date": "2026-12-01", "authors": [], "summary": "s " * 30}
        tp, _, _ = write_note(tb, "https://ex.com/t", hint, "unread")
        tt = tp.read_text()
        ok("teaser: true" in tt and tt.rstrip().endswith("s s") and "teaser from the feed" in tt, "teaser note from the feed summary")
        hp, _, _ = write_note(tb, "https://ex.com/h", dict(hint, summary="#EA is dead " + "w " * 30), "unread")
        ok("\n\\#EA is dead" in hp.read_text(), "teaser text never starts a tag or heading")
        ok(when({"status": "backlog", "date": "2004-06-29"}, "2026-12-14").startswith("2004-06-29")
           and when({"status": "unread", "date": "2026-12-13"}, "2026-12-14") == "2026-12-14",
           "backlog signal lines carry the post's own date, new posts today's")
        try:
            write_note(tb, "https://ex.com/u", dict(hint, summary="short"), "unread")
            ok(False, "teaser with a too-short summary is refused")
        except RuntimeError:
            pass
        (REPO / "a.md").write_text("x")
        seen = {k: dict(v, path="a.md") for k, v in {
            "1": {"blog": "tz", "status": "backlog", "date": "2025-01-01"},
            "2": {"blog": "tz", "status": "backlog", "date": "2026-01-01"},
            "3": {"blog": "tz", "status": "backlog", "date": "2026-02-01", "linked": "r"},
            "4": {"blog": "tz", "status": "unread", "date": "2026-03-01"},
            "5": {"blog": "other", "status": "backlog", "date": "2026-04-01"},
            "6": {"blog": "tz", "status": "backlog", "date": "2026-05-01", "link_tries": TRIES}}.items()}
        got = [v["date"] for v in backlog_todo({"seen": seen}, "tz", 5)]
        ok(got == ["2026-01-01", "2025-01-01"], "link-backlog: own unlinked backlog only, newest first, gave-ups skipped")
        ok(len(backlog_todo({"seen": seen}, "tz", 1)) == 1, "link-backlog: batch size holds")
        try:
            link_backlog({"id": "ai"}, 40)
            ok(False, "link-backlog refuses a blog without link_backlog: true")
        except SystemExit:
            pass
    print("selftest: " + ("all passed" if not fails else "FAILED: " + "; ".join(fails)))
    return not fails


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["sync"] and len(a) >= 2:
        locked(lambda: sync(blogs()[a[1]], "--all" in a))
    elif a[:1] == ["link-backlog"] and len(a) >= 2:
        n = a[a.index("--batch") + 1] if "--batch" in a and a.index("--batch") + 1 < len(a) else str(MAX_LINK_POSTS)
        ids = [x for i, x in enumerate(a[1:], 1) if not x.startswith("--") and a[i - 1] != "--batch"]
        if not n.isdigit() or not 1 <= int(n) <= MAX_LINK_POSTS or len(ids) != 1 or ids[0] not in blogs():
            sys.exit(f"usage: link-backlog <blog> [--batch 1..{MAX_LINK_POSTS}]")
        locked(lambda: link_backlog(blogs()[ids[0]], int(n)))
    elif a[:1] == ["run"]:
        locked(run)
    elif a[:1] == ["page"] and len(a) == 3:
        t, d, text = fetch(blogs()[a[1]], a[2])
        print(json.dumps({"title": t, "date": d, "words": len(text.split())}), text, sep="\n\n")
    elif a[:1] == ["check"] and len(a) == 2:
        e = check(a[1])
        print("OK" if not e else "\n".join(e))
        sys.exit(1 if e else 0)
    elif a[:1] == ["retry"]:
        locked(retry)
    elif a[:1] == ["selftest"]:
        sys.exit(0 if selftest() else 1)
    elif a[:1] == ["status"]:
        print(json.dumps(status(), indent=1))
    else:
        sys.exit(__doc__)
