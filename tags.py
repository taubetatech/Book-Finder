# Which of Calibre's tags are genres. Calibre keeps genres and other tags in one list, so this is a
# list of common genre names. Forms (short stories) and readers' ages count as genres here too.
# The app's settings can replace what is shown.

MOST_GENRES = 18
MOST_TAGS = 10

# Shown under Tags, in this order, unless the settings name others. In a library with none of them,
# the most used tags that aren't genres are shown.
FIRST_TAGS = ["Star Trek", "Dungeons & Dragons", "Time Travel", "Family Life", "Coming of Age",
              "Biography & Memoir", "Artificial Intelligence", "Space Colonies", "New York City", "Vampires"]

GENRES = set("""
fiction|nonfiction|non-fiction|general|science fiction|sci-fi|fantasy|space opera|humor|humour|comedy
literary fiction|mystery|short stories|biography|autobiography|memoir|biography & memoir
biography & autobiography|thriller|thrillers|post-apocalyptic|young adult|history|historical|historical fiction
romance|military science fiction|horror|classics|children's|children|action & adventure|adventure
middle grade|politics & government|politics|political science|dystopian|epic fantasy|crime|anthologies
women's fiction|american history|social science|urban fantasy|satire|hard science fiction
alternate history|contemporary romance|translated fiction|sword & sorcery|police procedural
political fiction|psychology|psychological fiction|novellas|science|military history|mythology
business|business & economics|economics|contemporary fiction|essays|fairy tales & folklore|litrpg
juvenile mystery|juvenile fiction|war fiction|cyberpunk|steampunk|film & television|philosophy|sports
medieval history|historical fantasy|ancient history|romantic suspense|paranormal|suspense|self-help
urban studies|technology & engineering|technology|hard-boiled & noir|current events|dark fantasy
paranormal romance|reference|literary criticism|music|historical mystery|nature & animals|nature
true crime|family saga|medicine|health|journalism & media|psychological thriller|travel|religion
drama & plays|drama|cooking|computers & programming|computers|magical realism|european history|gothic
art|food & drink|poetry|comics & graphic novels|comics|graphic novels|manga|western|westerns|erotica
espionage|education|mathematics|law|cozy mystery|legal thriller|medical thriller|techno-thriller
science fantasy|grimdark|new adult|picture books|spirituality|gardening|crafts & hobbies|photography
""".replace("\n", "|").strip("|").split("|"))


def split(items):
    """The genres and the other tags, most used first, from [name, count] pairs."""
    items = sorted(items, key=lambda i: -i[1])
    genres = [i for i in items if i[0].strip().lower() in GENRES]
    others = [i for i in items if i[0].strip().lower() not in GENRES]
    return genres[:MOST_GENRES], others[:MOST_TAGS]


def chosen(names, items):
    """The tags named in the settings, with their counts where Calibre gave them."""
    counts = {}
    for name, n in items:
        counts[name.lower()] = (name, n)
    out = []
    for name in names:
        name = name.strip().lstrip("#")
        if name:
            known = counts.get(name.lower())
            out.append([known[0], known[1]] if known else [name, 0])
    return out
