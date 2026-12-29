# Book Finder: search your own Calibre library and download books to the reader.
#
# server.py talks to Calibre, studio.py uses the login kept in CalmPilot Studio, fetch.py downloads,
# tags.py tells genres from other tags.
# The server's address comes from the app's settings and is never kept in the code.

from lib.ext.calmpilot import parts as ui
import fetch
import server
import studio
import tags

W, H = 480, 748
PAD = ui.PAD
FOOT = H - ui.BUTTON_H - 12          # the buttons under a list
TAB_H = 52
CHIP_H = 52
ROW = 88                             # a book
DAY = 86400
TABS = ["Search", "Genres", "Tags"]
KINDS = [("title", "Title"), ("author", "Author"), ("any", "Title or author")]
RECENT = 5

settings = {}
login = None                         # the Studio catalogue whose login is sent, or None
offered = []                         # addresses found in Studio's catalogues
net = server.Net()
view = "home"                        # "home", "results", "book", "sort", "genre", "setup" or "failed"
tab = 0
known = []                           # [tag, count], from Calibre or as last kept
ask = None                           # the search shown: {"kind", "text", "genre", "offset"}
sort = 0
total = 0
books = []
picked = None                        # the book that is open
loading = ""                         # what is being waited for
message = ""
job = None                           # a fetch.Download
job_book = None                      # and its book
job_said = ""
shown_tenth = -1
hits = []                            # (x, y, w, h, action) from the last frame


# What is kept

def read_json(ctx, name, default):
    raw = ctx.storage.read(name)
    value = ctx.json.decode(raw) if raw else None
    return value if isinstance(value, type(default)) else default


def load_settings(ctx):
    global settings, login
    settings = read_json(ctx, "settings.json", {})
    settings["address"] = server.tidy(settings.get("address"))
    login = studio.catalogue(settings["address"])


def tabs_for():
    """The genres and the tags to show. A tag chosen for Tags isn't among the genres as well."""
    if settings.get("tags"):
        others = tags.chosen(settings["tags"], known)[:tags.MOST_TAGS]
    else:
        others = [t for t in tags.chosen(tags.FIRST_TAGS, known) if t[1]]
    if settings.get("genres"):
        genres = tags.chosen(settings["genres"], known)[:tags.MOST_GENRES]
    else:
        named = [t[0].lower() for t in others]
        genres = tags.split([k for k in known if k[0].lower() not in named])[0]
    if not others:
        named = [g[0].lower() for g in genres]
        others = tags.split([k for k in known if k[0].lower() not in named])[1]
    return genres, others


def label():
    if not ask:
        return ""
    if ask["kind"] == "tag":
        return ask["text"]
    return {"title": "Title: ", "author": "Author: ", "any": ""}[ask["kind"]] + ask["text"]


# Asking Calibre

def get(ctx, path, done):
    req = {"url": settings["address"] + path, "timeout_ms": 30000}
    if login is not None:
        req["send"] = studio.sender(login)
    net.ask(ctx, req, done)


def failed(resp):
    return server.failed(resp, settings["address"].startswith("https://"))


def fail(ctx, text):
    global view, message, loading
    loading, message, view = "", text, "failed"
    ctx.invalidate()


def load_tags(ctx, force=False):
    kept = read_json(ctx, "tags.json", {})
    if kept.get("from") == settings["address"]:
        known[:] = kept.get("tags") or []
    else:
        known[:] = []
    now = ctx.clock.now()
    if known and not force and now.valid and 0 <= now.epoch_sec - (kept.get("at") or 0) < DAY:
        return

    def done(ctx, resp):
        global loading, message
        loading = ""
        why = failed(resp)
        found = server.tags_from(ctx.json.decode(resp.body)) if not why else []
        if found:
            known[:] = found
            now = ctx.clock.now()
            ctx.storage.write("tags.json", ctx.json.encode(
                {"at": int(now.epoch_sec) if now.valid else 0, "from": settings["address"], "tags": found}))
        elif not known:
            message = why or "Calibre gave no tags."
        ctx.invalidate()

    global loading
    if not known:
        loading = "Asking Calibre for your tags\u2026"
    get(ctx, server.TAGS_PATH, done)


def search(ctx, kind, text, genre=None, offset=0):
    global ask, view, loading, books, total
    ask = {"kind": kind, "text": text, "genre": genre, "offset": offset}
    view, loading, books = "results", "Asking Calibre\u2026", []
    if offset == 0:
        total = 0
    net.drop()
    ctx.invalidate()

    def got_ids(ctx, resp):
        global total, loading
        why = failed(resp)
        answer = None if why else ctx.json.decode(resp.body)
        if not isinstance(answer, dict):
            return fail(ctx, why or "Calibre's answer couldn't be read.")
        total = answer.get("total_num") or 0
        ids = answer.get("book_ids") or []
        if not ids:
            loading = ""
            return ctx.invalidate()
        get(ctx, server.books_path(ids), lambda ctx, resp: got_books(ctx, resp, ids))

    def got_books(ctx, resp, ids):
        global books, loading
        answer = ctx.json.decode(resp.body) if not failed(resp) and resp.body else None
        if isinstance(answer, dict):
            books, loading = server.books_from(ids, answer), ""
            return ctx.invalidate()
        if len(ids) == 1:
            return fail(ctx, failed(resp) or "Calibre's answer couldn't be read.")
        one_by_one(ctx, list(ids), {})            # long descriptions can make a page too large

    def one_by_one(ctx, left, found):
        global books, loading
        if not left:
            books, loading = server.books_from(ids_of(found), found), ""
            return ctx.invalidate()
        id = left.pop(0)

        def got(ctx, resp):
            answer = ctx.json.decode(resp.body) if not failed(resp) and resp.body else None
            d = answer.get(str(id)) if isinstance(answer, dict) else None
            found[str(id)] = d or {"title": "Book %s (couldn't be read)" % id}
            order.append(id)
            one_by_one(ctx, left, found)
        get(ctx, server.books_path([id]), got)

    order = []

    def ids_of(found):
        return order

    get(ctx, server.search_path(kind, text, genre, sort, offset), got_ids)


def remember(ctx, kind, text):
    recent = [r for r in ctx.state.get("recent", []) if r != [kind, text]]
    ctx.state["recent"] = ([[kind, text]] + recent)[:RECENT]


def type_search(ctx, kind, name):
    def typed(ctx, text):
        text = (text or "").strip()
        if text and server.query(kind, text):
            remember(ctx, kind, text)
            search(ctx, kind, text)
        ctx.invalidate()
    ctx.input.text({"title": name, "text": ""}, typed)


def use_address(ctx, text):
    global view, ask, books, message
    kept = read_json(ctx, "settings.json", {})
    kept["address"] = server.tidy(text)
    for old in ("username", "password"):          # an earlier version kept a login of its own
        kept.pop(old, None)
    ctx.storage.write("settings.json", ctx.json.encode(kept))
    net.drop()
    view, ask, books, message = "home", None, [], ""
    begin(ctx)


def type_address(ctx):
    def typed(ctx, text):
        if text and text.strip():
            use_address(ctx, text)
        ctx.invalidate()
    ctx.input.text({"title": "Calibre address", "text": settings.get("address") or "http://"}, typed)


# Downloading

def download(ctx, b):
    global job, job_book, job_said, shown_tenth
    name = fetch.file_name(b["title"], b["author"])
    job_said, shown_tenth, job_book = "Downloading\u2026", 0, b["id"]

    def progress(ctx, n):
        global job_said, shown_tenth
        tenth = min(9, n * 10 // b["size"]) if b["size"] else n // 500000
        if tenth != shown_tenth:                  # redraw now and then, not for every piece
            shown_tenth = tenth
            job_said = ("%d%% downloaded" % (tenth * 10)) if b["size"] else "%d KB downloaded" % (n // 1024)
            ctx.invalidate()

    def done(ctx, error):
        global job, job_said
        job = None
        job_said = error or "Done. It's in your books."
        ctx.invalidate()

    job = fetch.Download(settings["address"] + b["epub"], login, name, progress, done)
    job.start(ctx)
    ctx.invalidate()


# Drawing

def fit(font, text, w):
    if font.measure(text) <= w:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if font.measure(text[:mid] + "\u2026") <= w:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo].rstrip() + "\u2026"


def chip(ctx, g, x, y, w, text, act, heavy=False):
    g.rect(x, y, w, CHIP_H, radius=8, line_width=3 if heavy else 1)
    font = ctx.fonts.medium if ctx.fonts.medium.measure(text) <= w - 16 else ctx.fonts.small
    g.text(x + w // 2, y + CHIP_H // 2, fit(font, text, w - 16), font=font, align="center", valign="middle")
    hits.append((x, y, w, CHIP_H, act))


def foot(g, labels, acts, on=None):
    n = len(labels)
    bw = (W - 2 * PAD - (n - 1) * 8) // n
    for k in range(n):
        x = PAD + k * (bw + 8)
        live = on is None or on[k]
        ui.button(g, x, FOOT, bw, ui.BUTTON_H, labels[k], enabled=live)
        if live:
            hits.append((x, FOOT, bw, ui.BUTTON_H, acts[k]))


def grid(ctx, g, y, items, act, current=None):
    """Names in two columns."""
    cw = (W - 2 * PAD - 8) // 2
    for k in range(len(items)):
        name = items[k]
        chip(ctx, g, PAD + (k % 2) * (cw + 8), y + (k // 2) * (CHIP_H + 8), cw, name, (act, name), name == current)


def lines(ctx, g, y, items, step):
    """Rows of (text, text at the right, action)."""
    for text, right, act in items:
        room = W - 2 * PAD - (90 if right else 0)
        g.text(PAD, y + step // 2, fit(ctx.fonts.medium, text, room), font=ctx.fonts.medium, valign="middle")
        if right:
            g.text(W - PAD, y + step // 2, right, font=ctx.fonts.small, align="right", valign="middle")
        ui.rule(g, PAD, y + step - 1, W - 2 * PAD)
        hits.append((0, y, W, step, act))
        y += step
    return y


def draw_setup(ctx, g):
    why = server.problem(settings["address"]) if settings["address"] else None
    ui.info(g, "Calibre address")
    g.text_box(PAD, ui.INFO_H + 16, W - 2 * PAD, 230, (why + "\n\n" if why else "") +
               ("Now: %s\n\n" % settings["address"] if settings["address"] and not why else "") +
               ("Choose your Calibre server. These are the catalogues in CalmPilot Studio." if offered else
                "Add your Calibre server as a catalogue in CalmPilot Studio, then open this app again. "
                "Or type its address here."), font=ctx.fonts.medium)
    y = ui.INFO_H + 256
    for a in offered[:6]:
        chip(ctx, g, PAD, y, W - 2 * PAD, a, ("use", a), a == settings["address"])
        y += CHIP_H + 8
    foot(g, ["Type it here"], [("address",)])


def draw_home(ctx, g):
    genres, others = tabs_for()
    ui.info(g, "Your Calibre library")
    cw = (W - 2 * PAD - 16) // 3
    for k in range(3):
        chip(ctx, g, PAD + k * (cw + 8), ui.INFO_H + 8, cw, TABS[k], ("tab", k), k == tab)
    y = ui.INFO_H + 8 + CHIP_H + 20
    if tab == 0:
        g.text(PAD, y, "Search by", font=ctx.fonts.medium, bold=True)
        y += 36
        for kind, name in KINDS:
            chip(ctx, g, PAD, y, W - 2 * PAD, name, ("type", kind, name))
            y += CHIP_H + 8
        foot(g, ["Calibre address"], [("setup",)])
        recent = ctx.state.get("recent", [])[:RECENT]
        if recent:
            y += 16
            g.text(PAD, y, "Searched before", font=ctx.fonts.medium, bold=True)
            names = {"title": "Title", "author": "Author", "any": "Either"}
            lines(ctx, g, y + 34, [(r[1], names[r[0]], ("again", r[0], r[1])) for r in recent], 50)
        return
    if not known and not (settings.get("genres") if tab == 1 else settings.get("tags")):
        g.text_box(PAD, y, W - 2 * PAD, 300, loading or message or "No tags yet.", font=ctx.fonts.medium)
        if not loading:
            foot(g, ["Try again"], [("tags",)])
    elif tab == 1:
        grid(ctx, g, y, [i[0] for i in genres], "open")
    else:
        lines(ctx, g, y, [("#" + i[0], str(i[1]) if i[1] else "", ("open", i[0])) for i in others], 56)


def draw_results(ctx, g):
    at = ask["offset"]
    ui.info(g, fit(ctx.fonts.medium, label(), 270),
            "%d\u2013%d of %d" % (at + 1, at + len(books), total) if books else "")
    cw = (W - 2 * PAD - 8) // 2
    chip(ctx, g, PAD, ui.INFO_H + 6, cw, server.SORTS[sort][0], ("sorting",))
    chip(ctx, g, PAD + cw + 8, ui.INFO_H + 6, cw, ask["genre"] or "Any genre", ("genres",), bool(ask["genre"]))
    y = ui.INFO_H + CHIP_H + 16
    if not books:
        text = loading or "No books found."
        g.text(W // 2, H // 2, text, font=ctx.fonts.medium, align="center")
    small, medium = ctx.fonts.small, ctx.fonts.medium
    for k in range(len(books)):
        b = books[k]
        side = [b["year"], ("%g/5" % b["rating"]) if b["rating"] else ""]
        g.text(PAD, y + 12, fit(medium, b["title"], W - 2 * PAD - 110), font=medium, bold=True)
        g.text(PAD, y + 48, fit(small, b["author"] or "No author", W - 2 * PAD - 80), font=small)
        g.text(W - PAD, y + 14, side[0], font=small, align="right")
        g.text(W - PAD, y + 48, side[1] if b["epub"] else "No EPUB", font=small, align="right")
        ui.rule(g, PAD, y + ROW - 1, W - 2 * PAD)
        hits.append((0, y, W, ROW, ("book", k)))
        y += ROW
    if total > server.PER:
        foot(g, ["Previous", "Next"], [("page", -1), ("page", 1)],
             [at > 0 and not loading, at + server.PER < total and not loading])


def draw_book(ctx, g):
    b = picked
    ui.info(g, "Book", b["year"])
    y = ui.INFO_H + 16
    g.text_box(PAD, y, W - 2 * PAD, 76, b["title"], font=ctx.fonts.large, overflow="ellipsis")
    y += 84
    facts = [b["author"], b["series"], ("Rated %g of 5" % b["rating"]) if b["rating"] else "",
             ("%.1f MB" % (b["size"] / 1000000)) if b["size"] else ""]
    for text in facts:
        if text:
            g.text(PAD, y, fit(ctx.fonts.medium, text, W - 2 * PAD), font=ctx.fonts.medium)
            y += 30
    if b["tags"]:
        g.text_box(PAD, y + 4, W - 2 * PAD, 44, b["tags"], font=ctx.fonts.small, overflow="ellipsis")
        y += 54
    mine = job_book == b["id"]
    room = FOOT - 96 - y - 12
    if b["about"] and room > 40:
        g.text_box(PAD, y + 8, W - 2 * PAD, room, b["about"], font=ctx.fonts.small, overflow="ellipsis")
    there = fetch.have(fetch.file_name(b["title"], b["author"]))
    said = job_said if mine else ("Another book is downloading." if job else ("It's on the reader." if there else ""))
    if said:
        g.text_box(PAD, FOOT - 96, W - 2 * PAD, 88, said, font=ctx.fonts.small, overflow="ellipsis")
    if job and mine:
        foot(g, ["Stop"], [("stop",)])
    elif b["epub"]:
        foot(g, ["Download again" if there else "Download"], [("download",)], [not job])
    else:
        foot(g, ["No EPUB to download"], [("none",)], [False])


def on_draw(ctx, g):
    hits.clear()
    g.clear()
    if view == "failed":
        ui.info(g, "That didn't work")
        g.text_box(PAD, ui.INFO_H + 30, W - 2 * PAD, 400, message, font=ctx.fonts.medium)
        foot(g, ["Back", "Try again"], [("home",), ("retry",)])
    elif not settings.get("address") or server.problem(settings["address"]) or view == "setup":
        draw_setup(ctx, g)
    elif view == "sort":
        ui.info(g, "Sort by")
        lines(ctx, g, ui.INFO_H + 8,
              [(server.SORTS[k][0], "Now" if k == sort else "", ("sort", k)) for k in range(len(server.SORTS))], 64)
    elif view == "genre":
        ui.info(g, "Show only")
        chip(ctx, g, PAD, ui.INFO_H + 8, W - 2 * PAD, "Any genre", ("genre", None), not ask["genre"])
        grid(ctx, g, ui.INFO_H + CHIP_H + 16, [i[0] for i in tabs_for()[0]], "genre", ask["genre"])
    elif view == "book":
        draw_book(ctx, g)
    elif view == "results":
        draw_results(ctx, g)
    else:
        draw_home(ctx, g)


# Tapping

def act(ctx, a):
    global view, tab, sort, picked, message
    kind = a[0]
    if kind == "tab":
        tab = ctx.state["tab"] = a[1]
    elif kind == "type":
        type_search(ctx, a[1], a[2])
    elif kind == "again":
        remember(ctx, a[1], a[2])
        search(ctx, a[1], a[2])
    elif kind == "open":
        search(ctx, "tag", a[1])
    elif kind == "address":
        type_address(ctx)
    elif kind == "setup":
        offered[:] = studio.addresses()
        view = "setup"
    elif kind == "use":
        use_address(ctx, a[1])
    elif kind == "tags":
        message = ""
        load_tags(ctx, True)
    elif kind == "sorting":
        view = "sort"
    elif kind == "genres":
        view = "genre"
    elif kind == "sort":
        sort = ctx.state["sort"] = a[1]
        search(ctx, ask["kind"], ask["text"], ask["genre"])
    elif kind == "genre":
        search(ctx, ask["kind"], ask["text"], a[1])
    elif kind == "page":
        search(ctx, ask["kind"], ask["text"], ask["genre"], max(0, ask["offset"] + a[1] * server.PER))
    elif kind == "book":
        view, picked = "book", books[a[1]]
    elif kind == "download":
        download(ctx, picked)
    elif kind == "stop":
        stop()
    elif kind == "home":
        view = "home"
    elif kind == "retry":
        view = "home"
        if ask:
            search(ctx, ask["kind"], ask["text"], ask["genre"], ask["offset"])
    ctx.invalidate()


def stop():
    global job, job_said
    if job:
        job.cancel()
        job, job_said = None, "Stopped."


def back(ctx):
    """One screen back. False on the first one, which closes the app."""
    global view, loading
    if job and view == "book":
        stop()                                    # searching needs the connection
    elif view in ("sort", "genre", "book"):
        view = "results"
    elif view in ("results", "failed", "setup"):
        net.drop()
        view, loading = "home", ""
    else:
        return False
    ctx.invalidate()
    return True


def on_input(ctx, ev):
    if ev.type == "key":
        return back(ctx) if ev.key == "back" and ev.phase == "up" else False
    if ev.type != "pointer":
        return False
    if ev.phase != "up":
        return True
    if view == "results" and ev.gesture in ("swipe_left", "swipe_up", "swipe_right", "swipe_down"):
        on = ev.gesture in ("swipe_left", "swipe_up")
        if not loading and ask and (ask["offset"] + server.PER < total if on else ask["offset"] > 0):
            act(ctx, ("page", 1 if on else -1))
        return True
    for x, y, w, h, a in hits:
        if x <= ev.x < x + w and y <= ev.y < y + h:
            act(ctx, a)
            break
    return True


def begin(ctx):
    load_settings(ctx)
    if settings["address"] and not server.problem(settings["address"]):
        load_tags(ctx)
    else:
        offered[:] = studio.addresses()


def on_load(ctx):
    global tab, sort, net
    net = server.Net()                            # nothing is under way yet
    tab = ctx.state.get("tab", 0)
    sort = ctx.state.get("sort", 0)
    begin(ctx)


def on_leave(ctx):
    stop()
    net.drop()
    studio.stop()
