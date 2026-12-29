# Book Finder

Search your own Calibre library from an Xteink X4 Pro running CalmPilot, and download books straight to the reader.

This describes version 0.2.0.

## What it does

- Searches by title, author, or either.
- Sorts by rating, newest, oldest, title, author or recently added, and filters by genre.
- Has tabs for your genres and for a few other tags.
- Shows each book's year, rating, series, tags, size and description.
- Downloads the EPUB to the `Books` folder on the reader's card, and checks that the file arrived whole.

Calibre does the searching, and the reader only fetches six books at a time, so a library of thousands of books is fine.

## What you need

- An Xteink X4 Pro with CalmPilot. Book Finder was tried on CalmPilot 1.7.3.
- Calibre on a computer, with its Content server running (**Connect/share**, then **Start Content server**).
- Books in EPUB format. Books without an EPUB are listed but can't be downloaded.

## Install

1. Unzip `bookfinder.zip` on your computer.
2. In CalmPilot Studio, make a folder called `bookfinder` inside `/sd/apps`.
3. Put all six files in it: `manifest.json`, `main.py`, `server.py`, `studio.py`, `fetch.py` and `tags.py`. Drop in the files themselves, because dropping the whole folder may not work.
4. Open Book Finder on the reader and give it your Calibre address, such as `http://192.168.1.20:8080`. Use your own computer's address. You can type it on the reader, or choose it if your server is already a catalogue in Studio.

To change the address later, open the **Search** tab and tap **Calibre address**. To update, replace the files in the same folder. Your address is kept.

If Studio times out when you add a large library as a catalogue, use a narrow address that finds only a few books, such as `http://192.168.1.20:8080/opds/search/title:dune`. Book Finder still searches the whole library.

## Choose your own genres and tags

**Genres** shows the best-known genre names among your most used Calibre tags, up to 18.

**Tags** starts with ten tags that its author picked: Star Trek, Dungeons & Dragons, Time Travel, Family Life, Coming of Age, Biography & Memoir, Artificial Intelligence, Space Colonies, New York City and Vampires. Only those in your library appear. If you have none of them, you see your most used tags that aren't genres.

To change either tab:

- **In Studio:** open Book Finder's settings and fill in **Genre tabs** or **Tag tabs**. Your list replaces the whole starting list. These settings may not appear for an app you copied over by hand. That hasn't been checked.
- **In the file:** edit the `FIRST_TAGS` list near the top of `tags.py` before you copy it over.

Write each tag as it is in Calibre.

## Use it away from home

**This part hasn't been tried on a real reader yet.** It needs an `https://` address for your Calibre server. Tailscale Funnel can provide one.

**Set a login before you make the server public.** Without one, anybody who finds the address can browse and download your whole library. Public addresses do get found, so don't count on yours staying secret.

1. In Calibre, open **Preferences**, then **Sharing over the net**.
2. Under **User accounts**, add a user with a long password you use nowhere else. Untick the option to make changes, which is on for new users, and the option to change the password via the web.
3. Under **Advanced**, set the type of authentication to `basic`. Leave "Allow un-authenticated local connections to make changes" off, and list no trusted IP addresses.
4. Under **Main**, tick "Require username and password". Apply, then restart the server.
5. Open `http://127.0.0.1:8080` in a private browser window on that computer. Go on only if it asks for the login.
6. Turn on your `https://` address. With Tailscale, the command is `tailscale funnel --bg 8080`, and `tailscale funnel reset` turns it off. See [Tailscale's Funnel page](https://tailscale.com/docs/features/tailscale-funnel).
7. In Studio, add or edit the catalogue for your server with the `https://` address and the login.
8. In Book Finder, tap **Calibre address** and choose the `https://` one. Use it at home too.

Book Finder never stores your password. CalmPilot keeps it with the catalogue on the reader, and Book Finder only uses it over `https://`. Once your server asks for a login, the plain `http://` address stops working in Book Finder.

The computer must be awake, with Calibre running.

## What has been tested

| | Status |
| --- | --- |
| Search and download over home Wi-Fi | Worked on a real X4 Pro, with the earlier home versions (0.1.0 and 0.1.1) |
| Version 0.2.0 | Passes its automated tests on a computer, not yet confirmed on a reader |
| `https://` address with a login | Not yet tried on a reader |
| Download speed away from home | Not measured |
| Other readers and CalmPilot versions | Not tried |

## Known limits

- **A CalmPilot update could break downloads.** CalmPilot's app guide doesn't document the downloader Book Finder uses, or the way it sends a catalogue's login. The documented way failed on book files. If the downloader goes away, Book Finder says so, and searching at home should still work.
- One download at a time. Pressing Back on the book's page stops it.
- EPUB only.

## If something goes wrong

- **"Calibre didn't answer":** check that the Content server is running, the computer is awake, and the reader is on Wi-Fi.
- **"Calibre asks for a password now":** switch to your `https://` address.
- **"Calibre didn't take the username and password":** check the login in Studio's catalogue, and that Calibre is set to `basic`.
- **"The book arrived damaged":** download it again.

## Privacy

Your address, recent searches and tag list stay on the reader. Book Finder talks only to the Calibre server you choose.
