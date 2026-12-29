# The catalogues kept in CalmPilot Studio, and asking Calibre with a catalogue's login.
#
# CalmPilot keeps each catalogue's username and password, and its library module sends them to that
# catalogue's own server. Book Finder never sees them. The app guide doesn't mention that module, so
# an update to CalmPilot could change it.
import server

LONGEST = 40                     # seconds to wait for an answer


class Answer:
    """Like an answer from ctx.net.request."""

    def __init__(self, status=0, body="", err=None):
        self.ok, self.status, self.body, self.err = err is None, status, body, err


def _all():
    try:
        from lib.ext.calmpilot import library
        return [library.shown(c) for c in library.catalogues()]
    except Exception:
        return []                                 # none to offer: the address can still be typed


def origin(url):
    o = "/".join(url.split("/", 3)[:3]).lower()
    return o[:-4] if o.startswith("https://") and o.endswith(":443") else o


def addresses():
    """The servers of Studio's catalogues that Book Finder could use."""
    out = []
    for c in _all():
        a = c.get("url") or ""
        if "/opds" in a and not server.problem(server.tidy(a)) and server.tidy(a) not in out:
            out.append(server.tidy(a))
    return out


def catalogue(address):
    """The id of the catalogue whose login may go to this address. Never one for plain http://."""
    if address.startswith("https://"):
        for c in _all():
            if origin(c.get("url") or "") == origin(address):
                return c.get("id")
    return None


def _read(got):
    status = got.get("status") or 0
    body = got.get("text")
    if body is None and got.get("base64"):
        import binascii
        body = binascii.a2b_base64(got["base64"]).decode()
    return Answer(status, body or "")


tasks = []                       # kept, so that a waiting one isn't lost


def sender(id):
    """A way to send a request with that catalogue's login, for server.Net."""
    def send(ctx, url, done):
        try:
            import asyncio
            from lib.ext.calmpilot import library
            fetch = library.fetch
        except (ImportError, AttributeError):
            return ctx.after(1, lambda ctx: done(ctx, Answer(err="no_fetch")))

        async def go():
            try:
                answer = _read(await asyncio.wait_for(fetch(id, url), LONGEST))
            except asyncio.TimeoutError:
                answer = Answer(err="timeout")
            except (TypeError, AttributeError):
                answer = Answer(err="no_fetch")   # it is there, but works another way now
            except Exception as e:
                answer = Answer(401) if "401" in str(e) or "password" in str(e) else Answer(err=str(e) or "failed")
            del tasks[:]
            # Out of this task, so that a mistake in drawing isn't taken for a failed answer
            ctx.after(1, lambda ctx: done(ctx, answer))
        tasks.append(asyncio.create_task(go()))
    return send


def stop():
    for t in tasks:
        try:
            t.cancel()
        except Exception:
            pass                                  # it ends by itself
    del tasks[:]
