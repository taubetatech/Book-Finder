# Talking to Calibre's Content server: addresses, searches and what its answers hold.
# Calibre does the searching and sorting. Only the books on one page are ever asked for.
#
# A login is never kept here. It belongs to the catalogue in CalmPilot Studio, and studio.py asks
# CalmPilot to send it, only ever over https://.

PER = 6                          # books on a page
TAGS_PATH = "/ajax/category/74616773?num=120&sort=popularity&sort_order=desc"    # "tags", in hex

SORTS = [
    ("Highest rated", "rating,title", "desc,asc"),
    ("Newest first", "pubdate", "desc"),
    ("Oldest first", "pubdate", "asc"),
    ("Title, A to Z", "title", "asc"),
    ("Author, A to Z", "authors,title", "asc,asc"),
    ("Recently added", "timestamp", "desc"),
]

SAFE = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_.~"


def quote(text):
    out = []
    for b in text.encode():
        out.append(chr(b) if b in SAFE else "%%%02X" % b)
    return "".join(out)


def tidy(address):
    """The server's address from what was typed: with http://, without /opds or a last slash."""
    a = (address or "").strip()
    if not a:
        return ""
    if "://" not in a:
        a = "http://" + a
    scheme, rest = a.split("://", 1)
    a = scheme.lower() + "://" + rest
    for mark in ("?", "#"):
        a = a.split(mark, 1)[0]
    for end in ("/opds", "/mobile", "/ajax"):
        k = a.find(end)
        if k > 0 and (len(a) == k + len(end) or a[k + len(end)] == "/"):
            a = a[:k]
    return a.rstrip("/")


def host(address):
    rest = address.split("://", 1)[-1].split("/", 1)[0].split("@")[-1]
    return rest.split(":", 1)[0].lower()


def at_home(address):
    h = host(address)
    if h == "localhost" or h.endswith(".local") or "." not in h:
        return True
    p = h.split(".")
    if len(p) != 4:
        return False
    try:
        a, b = int(p[0]), int(p[1])
        int(p[2]), int(p[3])
    except ValueError:
        return False
    return a in (10, 127) or (a == 192 and b == 168) or (a == 172 and 16 <= b <= 31)


def problem(address):
    """Why this address won't be used, or None."""
    if not (address.startswith("http://") or address.startswith("https://")) or not host(address):
        return "The address should look like http://192.168.1.20:8080"
    if address.startswith("http://") and not at_home(address):
        return "Away from your home network, the address must begin https://, so nobody can read what is sent."
    return None


def _words(text):
    for c in "\"\\()":
        text = text.replace(c, " ")
    return [w for w in (w.lstrip("=~^") for w in text.split()) if w]


def query(kind, text, genre=None, undated=True):
    """A Calibre search. kind is "title", "author", "any" or "tag"."""
    parts = []
    if kind == "tag":
        parts.append('tags:"=%s"' % text.replace('"', ""))
    else:
        for w in _words(text):
            if kind == "title":
                parts.append('title:"%s"' % w)
            elif kind == "author":
                parts.append('authors:"%s"' % w)
            else:
                parts.append('(title:"%s" or authors:"%s")' % (w, w))
    if genre:
        parts.append('tags:"=%s"' % genre.replace('"', ""))
    if not undated:
        parts.append("pubdate:true")
    return " and ".join(parts)


def search_path(kind, text, genre, sort, offset):
    label, field, order = SORTS[sort]
    q = query(kind, text, genre, undated=label != "Oldest first")
    return "/ajax/search?num=%d&offset=%d&sort=%s&sort_order=%s&query=%s" % (
        PER, offset, quote(field), quote(order), quote(q))


def books_path(ids):
    return "/ajax/books?category_urls=false&ids=" + quote(",".join(str(i) for i in ids))


def tags_from(answer):
    return [[i["name"], i.get("count") or 0] for i in (answer or {}).get("items") or [] if i.get("name")]


def plain(html, most=900):
    """The words of a description, without its HTML."""
    out, inside, n = [], False, 0
    for c in (html or "")[:most * 3]:
        if c == "<":
            inside = True
            out.append(" ")
        elif c == ">":
            inside = False
        elif not inside:
            out.append(c)
            n += 1
            if n >= most:
                break
    text = "".join(out)
    for a, b in (("&nbsp;", " "), ("&quot;", '"'), ("&#39;", "'"), ("&rsquo;", "\u2019"), ("&lt;", "<"),
                 ("&gt;", ">"), ("&amp;", "&")):
        text = text.replace(a, b)
    return " ".join(text.split())


def book(id, d):
    """What the app keeps of one book in Calibre's answer."""
    d = d or {}
    year = str(d.get("pubdate") or "")[:4]
    try:
        year = year if int(year) >= 1000 else ""         # Calibre writes year 101 for "not known"
    except ValueError:
        year = ""
    links = dict(d.get("other_formats") or {})
    links.update(d.get("main_format") or {})
    size = ((d.get("format_metadata") or {}).get("epub") or {}).get("size") or 0
    series = d.get("series") or ""
    if series and d.get("series_index") is not None:
        n = d["series_index"]
        series = "%s %s" % (series, int(n) if n == int(n) else n)
    return {"id": id, "title": d.get("title") or "Book %s" % id,
            "author": " & ".join(d.get("authors") or []), "year": year,
            "rating": d.get("rating") or 0, "series": series,
            "tags": ", ".join(d.get("tags") or []), "about": plain(d.get("comments")),
            "epub": links.get("epub"), "size": size}


def books_from(ids, answer):
    return [book(i, (answer or {}).get(str(i))) for i in ids if (answer or {}).get(str(i))]


class Net:
    """One request at a time, which is all the reader allows. A newer ask replaces one that waits."""

    def __init__(self):
        self.busy = False
        self.waiting = None
        self.run = 0

    def drop(self):
        """Forget every answer still to come."""
        self.run += 1
        self.waiting = None

    def ask(self, ctx, req, done):
        self.waiting = (req, done, self.run)
        self._next(ctx)

    def _next(self, ctx):
        if self.busy or not self.waiting:
            return
        req, done, run = self.waiting
        self.waiting = None
        self.busy = True

        def answered(ctx, resp):
            self.busy = False
            try:
                if run == self.run:
                    done(ctx, resp)
            finally:
                self._next(ctx)
        send = req.get("send")
        if send:
            send(ctx, req["url"], answered)
        else:
            ctx.net.request(req, answered)


def failed(resp, away=False):
    """What to tell the owner about an answer that isn't one, or None."""
    if not resp.ok:
        if resp.err == "no_network":
            return "The reader isn't on Wi-Fi."
        if resp.err == "no_fetch":
            return ("CalmPilot's own way to ask a catalogue isn't there any more, probably after an update, so "
                    "Book Finder can't use your login. It needs fixing.")
        if away:
            return ("Calibre didn't answer (%s). Is the reader online, and are Calibre and Tailscale running "
                    "on your computer?" % resp.err)
        return "Calibre didn't answer (%s). Is its Content server running, and is the reader on the same Wi-Fi?" % resp.err
    if resp.status == 401:
        if away:
            return ("Calibre didn't take the username and password. In CalmPilot Studio, edit the catalogue with this "
                    "address and give its login. Calibre must be set to basic authentication.")
        return ("Calibre asks for a password now. Book Finder only sends one over https://, so choose your https:// "
                "address: Search, Calibre address.")
    if resp.status != 200:
        return "Calibre answered %s." % resp.status
    return None
