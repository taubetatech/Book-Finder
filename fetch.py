# Downloading a book to the card, with CalmPilot's own downloader (lib.ext.calmpilot.library).
#
# The app guide doesn't mention that downloader, so an update to CalmPilot could change it. The
# guide's own ctx.net.request can't do this: on an X4 Pro it answered io_error to a book's bytes.
# The file is checked before it takes its place among the books.
import os

FOLDER = "/sd/Books"
NO_DOWNLOADER = ("CalmPilot's downloader isn't there any more, probably after an update, so Book Finder "
                 "can't download. Searching still works. Send books from CalmPilot Studio until it is fixed.")
NO_LOGIN = ("To download with a password, add this Calibre address with its login in CalmPilot Studio too: "
            "Content, Library, +.")

attempts = 0


def file_name(title, author):
    name = title + (" - " + author if author else "")
    out = []
    for c in name:
        out.append(" " if c in '\\/:*?"<>|' or ord(c) < 32 or ord(c) == 127 else c)
    name = " ".join("".join(out).split()).lstrip(". ")
    raw = name.encode()[:150]                     # the card's names have a limit
    while raw:
        try:
            name = raw.decode()
            break
        except UnicodeError:
            raw = raw[:-1]                        # cut in the middle of a letter
    return (name.rstrip(". ") or "Book") + ".epub"


def have(name):
    try:
        os.stat(FOLDER + "/" + name)
        return True
    except OSError:
        return False


def _remove(path):
    try:
        os.remove(path)
    except OSError:
        pass


def _int(b, at, n):
    v = 0
    for k in range(n - 1, -1, -1):
        v = v * 256 + b[at + k]
    return v


def whole(path):
    """Whether the file is a complete EPUB (a zip whose directory is where its end says)."""
    try:
        size = os.stat(path)[6]
        with open(path, "rb") as f:
            if f.read(4) != b"PK\x03\x04":
                return False
            back = min(size, 4096)
            f.seek(size - back)
            tail = f.read(back)
            k = tail.rfind(b"PK\x05\x06")
            if k < 0 or len(tail) - k < 22:
                return False
            length, start = _int(tail, k + 12, 4), _int(tail, k + 16, 4)
            if start + length != size - back + k:
                return False
            f.seek(start)
            return f.read(4) == b"PK\x01\x02"
    except OSError:
        return False


def _origin(url):
    return "/".join(url.split("/", 3)[:3]).lower()


def _catalogue(library, url):
    """The id of Studio's catalogue at the same server: the downloader sends that one's login."""
    for c in library.catalogues():
        c = library.shown(c)
        if _origin(c.get("url") or "") == _origin(url):
            return c.get("id")
    return None


class Download:
    """One book on its way. progress(ctx, bytes) as it goes, done(ctx, error or None) at the end."""

    def __init__(self, url, login, name, progress, done):
        global attempts
        attempts += 1
        self.url, self.login, self.name = url, login, name
        self.progress, self.done = progress, done
        self.path = "%s/.bookfinder-%d.part" % (FOLDER, attempts)
        self.live = True
        self.task = None

    def start(self, ctx):
        try:
            import asyncio
            from lib.ext.calmpilot import library
            download = library.download
        except (ImportError, AttributeError):
            return self._end(ctx, NO_DOWNLOADER)
        id = None
        if self.login:
            try:
                id = _catalogue(library, self.url)
            except Exception:
                pass                              # told as a missing login
            if id is None:
                return self._end(ctx, NO_LOGIN)
        try:
            os.mkdir(FOLDER)
        except OSError:
            pass                                  # it is there already
        _remove(self.path)

        async def fetch():
            try:
                await download(id, self.url, self.path)
                error = None if whole(self.path) else "The book arrived damaged. Try again."
            except (TypeError, AttributeError):
                error = NO_DOWNLOADER             # it is there, but works another way now
            except Exception as e:
                error = "The download failed (%s). Try again." % e
            finally:
                if not self.live:
                    _remove(self.path)
            if self.live:
                if error:
                    self._end(ctx, error)
                else:
                    self._keep(ctx)

        try:
            self.task = asyncio.create_task(fetch())
        except Exception as e:
            return self._end(ctx, "The download couldn't start (%s)." % e)
        ctx.after(1500, self._look)

    def _look(self, ctx):
        if self.live:
            try:
                self.progress(ctx, os.stat(self.path)[6])
            except OSError:
                pass
            ctx.after(1500, self._look)

    def cancel(self):
        self.live = False
        if self.task:
            try:
                self.task.cancel()
            except Exception:
                pass                              # it clears up when it ends by itself
        _remove(self.path)

    def _keep(self, ctx):
        final = FOLDER + "/" + self.name
        try:
            _remove(final)
            os.rename(self.path, final)
        except OSError as e:
            return self._end(ctx, "The card couldn't be written (%s)." % e)
        self._end(ctx, None)

    def _end(self, ctx, error):
        if not self.live:
            return
        self.live = False
        if error:
            _remove(self.path)
        self.done(ctx, error)
