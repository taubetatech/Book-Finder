# Book Finder (home network version)

Search your own Calibre library from an Xteink X4 Pro running CalmPilot, and download books straight to the reader over your home Wi-Fi.

This describes version 0.1.1.

## Only for a home network you trust

This version is meant for a reader and a computer on the same home network. **Don't open your Calibre server to the internet for it.** That means no port forwarding on your router and no public address. A Calibre server without a login lets anybody who reaches it browse and download your whole library. Even at home, anyone on your Wi-Fi can do that.

## What it does

- Searches by title, author, or either.
- Sorts by rating, newest, oldest, title, author or recently added, and filters by genre.
- Has tabs for your genres and for a few other tags.
- Shows each book's year, rating, series, tags, size and description.
- Downloads the EPUB to the `Books` folder on the reader's card, and checks that the file arrived whole.

Calibre does the searching, and the reader only fetches six books at a time, so a library of thousands of books is fine.

## What you need

- An Xteink X4 Pro with CalmPilot. Book Finder was tried on CalmPilot 1.7.3.
- Calibre on a computer on the same network. The computer must be awake while you use the app.
- Books in EPUB format. Books without an EPUB are listed but can't be downloaded.

## Install

1. In Calibre, click **Connect/share**, then **Start Content server**.
2. Find your computer's address on your home network. It looks like `192.168.1.20`. Calibre normally uses port 8080, so the full address would be `http://192.168.1.20:8080`.
3. Unzip `bookfinder-0.1.1.zip` on your computer.
4. In CalmPilot Studio, make a folder called `bookfinder` inside `/sd/apps`.
5. Put all five files in it: `manifest.json`, `main.py`, `server.py`, `fetch.py` and `tags.py`. Drop in the files themselves, because dropping the whole folder may not work.
6. Open Book Finder on the reader, tap **Type it here** and enter the address from step 2.

You only enter the address once, and check it before you save: once it's set, the app has no button to change it. You'd have to use **Calibre address** in the app's settings in Studio (see below). So it helps to reserve a fixed address for your computer in your router.

## Settings

Book Finder has these settings in CalmPilot Studio. They may not appear for an app you copied over by hand. That hasn't been checked.

| Setting | What it's for |
| --- | --- |
| Calibre address | Your server, such as `http://192.168.1.20:8080` |
| Username and Password | Leave these empty. They haven't been tried on a reader, and over plain `http://` a password can be read by others on the network. |
| Genre tabs | Up to 18 tags to show under **Genres** |
| Tag tabs | Up to 10 tags to show under **Tags** |

Close the app and open it again after changing a setting.

## Choose your own genres and tags

**Genres** shows the common genre names among your most used Calibre tags, up to 18.

**Tags** starts with ten tags that the author picked: Star Trek, Dungeons & Dragons, Time Travel, Family Life, Coming of Age, Biography & Memoir, Artificial Intelligence, Space Colonies, New York City and Vampires. Only those in your library appear. If you have none of them, you see your most used tags that aren't genres.

To change them, fill in **Genre tabs** or **Tag tabs** in the settings. Your list replaces the whole starting list. If the settings don't appear, edit the `FIRST_TAGS` list near the top of `tags.py` before you copy it over. Write each tag as it is in Calibre.

## What has been tested

| | Status |
| --- | --- |
| Version 0.1.1 over home Wi-Fi | Works on a real X4 Pro |
| Other readers and CalmPilot versions | Not tried |

## Known limits

- **A CalmPilot update could break downloads.** CalmPilot's app guide doesn't document the downloader Book Finder uses. The documented way failed on book files. If the downloader goes away, Book Finder says so, and searching should still work.
- One download at a time. Pressing Back on the book's page stops it.
- EPUB only.

## If something goes wrong

- **"Calibre didn't answer":** check that the Content server is running, the computer is awake, and the reader is on the same Wi-Fi. Then check whether the computer's address has changed.
- **"Calibre asked for a username and password":** this version is meant for a server without a login. Turn off "Require username and password" in Calibre only if the server can't be reached from the internet.
- **"The book arrived damaged":** download it again.

## Privacy

Your address, recent searches and tag list stay on the reader. Book Finder talks only to the Calibre server you choose.
