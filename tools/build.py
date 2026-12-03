#!/usr/bin/env python3
"""Builds the static site from src/ into the repository root.

Usage: python3 -I tools/build.py

English pages go to the root (index.html is the App Store support URL, privacy.html the privacy policy URL,
invite.html the iCloud sharing fallback for friend invites); every other language goes to its own folder. Each page
is src/pages/<code>/<page>.html, a body fragment; the words around it (navigation, titles, footer, reward wording)
are src/i18n/<code>.json, and the game's numbers and names are src/data/game.json (written by export_game.py).
Fragments may hold these placeholders, which every language keeps as they are:

  [[img NAME]]            a picture from img/NAME.webp as an inline icon
  [[tile NAME | CAPTION]] a picture with a caption under it
  [[colours]]             the ten colours: shooter, colour symbol and the game's name for the colour
  [[board]]               the level screen with numbered markers 1-5 (the page explains each number)
  [[levels]]              the number of levels in the game
  [[samples]]             level pictures from the first level to the last, with their sizes
  [[pass]]                the Volley Pass steps with both tracks' rewards
"""
import html
import json
import re
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent
SRC = SITE / "src"
PAGES = ["index", "play", "boosters", "levels", "pass", "shop", "help", "privacy"]
EXTRA = ["invite"]  # built in every language, outside the page row
ICONS = {"index": "app-icon", "play": "shooters/pink", "boosters": "booster-grab", "levels": "stop-hard",
         "pass": "flame", "shop": "coin", "help": "gear", "privacy": None}
LOCK = ('<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><rect x="4.5" y="10" width="15" height="11" rx="2.5" '
        'fill="none" stroke="#2de2f5" stroke-width="2"/><path d="M8 10V7.5a4 4 0 0 1 8 0V10" fill="none" '
        'stroke="#2de2f5" stroke-width="2"/></svg>')
APP_STORE = "https://apps.apple.com/app/id6837312494"
SITE_URL = "https://e-oz.github.io/color-volley-site/"
# Where the board picture's markers sit, in percent of its width and height.
MARKERS = [(50, 24), (6, 52), (25, 57), (50, 67), (50, 84)]


def picture(name: str, prefix: str, css: str, size: int) -> str:
    return f'<img class="{css}" src="{prefix}img/{name}.webp" alt="" width="{size}" height="{size}">'


def nav_icon(page: str, prefix: str) -> str:
    if ICONS[page] is None:
        return LOCK
    return f'<img class="icon" src="{prefix}img/{ICONS[page]}.webp" alt="" width="26" height="26">'


def number(value: int, words: dict) -> str:
    return f"{value:,}".replace(",", words["thousands"])


def reward(item: dict, words: dict, game: dict, code: str, prefix: str) -> str:
    kind = item["kind"]
    if kind == "coins":
        return picture("coin", prefix, "inline", 28) + words["coins_n"].format(n=number(item["amount"], words))
    if kind == "lives":
        return (picture("heart-unlimited", prefix, "inline", 28)
                + words["lives_minutes"].format(m=item["minutes"]))
    booster = {"extraSlot": "extra-slot", "grab": "grab", "merge": "merge"}[kind]
    return (picture(f"booster-{booster}", prefix, "inline", 28)
            + words["booster_n"].format(n=item["amount"], name=game["words"][kind][code]))


def pass_table(game: dict, code: str, words: dict, prefix: str) -> str:
    rows = "".join(f'<tr><td class="num">{step["points"]}</td><td>{reward(step["free"], words, game, code, prefix)}'
                   f'</td><td>{reward(step["premium"], words, game, code, prefix)}</td></tr>'
                   for step in game["pass"])
    return (f'<table class="pass"><thead><tr><th>{words["points"]}</th><th>{game["words"]["free"][code]}</th>'
            f'<th>{game["words"]["premium"][code]}</th></tr></thead><tbody>{rows}</tbody></table>')


def colours(game: dict, code: str, prefix: str) -> str:
    cards = "".join(
        f'<li><img src="{prefix}img/shooters/{c["id"]}.webp" alt="" width="80" height="46" loading="lazy">'
        f'<img class="symbol" src="{prefix}img/symbols/{c["id"]}.webp" alt="" width="40" height="40" loading="lazy">'
        f'<span>{html.escape(c["name"][code])}</span></li>' for c in game["colours"])
    return f'<ul class="colours">{cards}</ul>'


def board(prefix: str) -> str:
    marks = "".join(f'<span class="marker" style="left:{x}%;top:{y}%">{i + 1}</span>'
                    for i, (x, y) in enumerate(MARKERS))
    return (f'<figure class="screen"><img src="{prefix}img/board.webp" alt="" width="640" height="1112">'
            f'{marks}</figure>')


def samples(game: dict, words: dict, prefix: str) -> str:
    cards = "".join(
        f'<li><img src="{prefix}img/levels/{s["level"]}.webp" alt="" loading="lazy">'
        f'<span>{words["level_n"].format(n=number(s["level"], words))}</span>'
        f'<span class="muted">{s["width"]} × {s["height"]}</span></li>' for s in game["samples"])
    return f'<ul class="samples">{cards}</ul>'


def expand(fragment: str, code: str, words: dict, game: dict, prefix: str) -> str:
    def replace(match: re.Match) -> str:
        name, _, argument = match.group(1).strip().partition(" ")
        argument = argument.strip()
        if name == "img":
            return picture(argument, prefix, "inline", 28)
        if name == "tile":
            image, _, caption = argument.partition("|")
            return (f'<figure class="tile"><img src="{prefix}img/{image.strip()}.webp" alt="" loading="lazy">'
                    f'<figcaption>{caption.strip()}</figcaption></figure>')
        if name == "colours":
            return colours(game, code, prefix)
        if name == "board":
            return board(prefix)
        if name == "levels":
            return number(game["levels"], words)
        if name == "samples":
            return samples(game, words, prefix)
        if name == "pass":
            return pass_table(game, code, words, prefix)
        raise ValueError(f"unknown placeholder {match.group(0)!r} in {code}")

    return re.sub(r"\[\[(.+?)\]\]", replace, fragment).replace('src="img/', f'src="{prefix}img/')


def contents(body: str, words: dict) -> str:
    """The page's own table of contents, from its h2 headings, each of which must have an id."""
    entries = []
    for attributes, title in re.findall(r"<h2([^>]*)>(.*?)</h2>", body):
        found = re.search(r'id="([^"]+)"', attributes)
        if not found:
            raise ValueError(f"h2 without id: {title}")
        entries.append((found.group(1), re.sub(r"<[^>]+>", "", title)))
    if len(entries) < 3:
        return ""
    links = "".join(f'<li><a href="#{key}">{title}</a></li>' for key, title in entries)
    return f'<nav class="toc" aria-label="{words["on_this_page"]}"><p>{words["on_this_page"]}</p><ol>{links}</ol></nav>'


def lead_and_contents(body: str, toc: str) -> str:
    """Puts the page's table of contents after its lead paragraph."""
    if body.startswith('<p class="lead">'):
        end = body.index("</p>") + len("</p>")
        return body[:end] + "\n" + toc + body[end:]
    return toc + body


def page_path(code: str, page: str, languages: dict) -> str:
    folder = "" if code == "en" else languages[code]["folder"] + "/"
    return folder + ("index.html" if page == "index" else f"{page}.html")


def link(code: str, page: str, languages: dict, prefix: str) -> str:
    path = page_path(code, page, languages)
    return prefix + (path[: -len("index.html")] or "./" if path.endswith("index.html") else path)


def render(code: str, page: str, languages: dict, game: dict) -> str:
    words = languages[code]
    prefix = "" if code == "en" else "../"
    fragment = (SRC / "pages" / code / f"{page}.html").read_text()
    body = expand(fragment, code, words, game, prefix)
    meta = words["pages"][page]
    title = meta["title"] if page == "index" else f'{meta["title"]} · {words["site_name"]}'

    nav = "".join(
        f'<li><a href="{link(code, name, languages, prefix)}"'
        f'{" aria-current=\"page\"" if name == page else ""}>'
        f'{nav_icon(name, prefix)}'
        f'<span>{words["pages"][name]["nav"]}</span></a></li>' for name in PAGES)
    switcher = "".join(
        f'<li><a href="{link(other, page, languages, prefix)}" hreflang="{languages[other]["html_lang"]}" '
        f'lang="{languages[other]["html_lang"]}"{" aria-current=\"true\"" if other == code else ""}>'
        f'{languages[other]["name"]}</a></li>' for other in languages)
    alternates = "".join(
        f'<link rel="alternate" hreflang="{languages[other]["html_lang"]}" '
        f'href="{SITE_URL}{page_path(other, page, languages).removesuffix("index.html")}">' for other in languages)
    alternates += (f'<link rel="alternate" hreflang="x-default" '
                   f'href="{SITE_URL}{page_path("en", page, languages).removesuffix("index.html")}">')

    steps = []
    if page in PAGES:
        position = PAGES.index(page)
        if position > 0:
            before = PAGES[position - 1]
            steps.append(f'<a class="prev" href="{link(code, before, languages, prefix)}">'
                         f'<span>{words["previous"]}</span>{words["pages"][before]["nav"]}</a>')
        if position < len(PAGES) - 1:
            after = PAGES[position + 1]
            steps.append(f'<a class="next" href="{link(code, after, languages, prefix)}">'
                         f'<span>{words["next"]}</span>{words["pages"][after]["nav"]}</a>')
    steps_nav = f'<nav class="steps" aria-label="{words["menu"]}">{"".join(steps)}</nav>' if steps else ""

    suggestion = ""
    if code == "en":
        # The invite link's query (the share's ID) is kept, so the suggested page is the same invite.
        offers = {languages[other]["html_lang"]: [link(other, page, languages, ""), languages[other]["read_here"]]
                  for other in languages if other != "en"}
        suggestion = ('<p id="suggest" class="suggest" hidden></p><script>(function(){var o='
                      + json.dumps(offers, ensure_ascii=False)
                      + ';var l=(navigator.languages||[navigator.language||""]);for(var i=0;i<l.length;i++){'
                        'var t=l[i];if(/^en\\b/i.test(t))return;var k=Object.keys(o).find(function(c){'
                        'return t.toLowerCase()===c.toLowerCase()})||Object.keys(o).find(function(c){'
                        'return t.split("-")[0].toLowerCase()===c.split("-")[0].toLowerCase()});if(k){'
                        'var p=document.getElementById("suggest"),a=document.createElement("a");'
                        'a.href=o[k][0]+location.search;a.lang=k;a.textContent=o[k][1];p.appendChild(a);'
                        'p.hidden=false;return}}})();</script>')

    return f"""<!doctype html>
<html lang="{words["html_lang"]}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{title}</title>
<meta name="description" content="{html.escape(meta["description"])}">
<meta name="color-scheme" content="dark">
<meta name="theme-color" content="#120a2a">
<link rel="canonical" href="{SITE_URL}{page_path(code, page, languages).removesuffix("index.html")}">
{alternates}
<link rel="icon" href="{prefix}favicon.png">
<link rel="apple-touch-icon" href="{prefix}apple-touch-icon.png">
<link rel="stylesheet" href="{prefix}style.css">
</head>
<body>
<a class="skip" href="#main">{words["skip"]}</a>
<header class="top">
<a class="brand" href="{link(code, "index", languages, prefix)}"><img src="{prefix}img/wordmark.webp" alt="Color Volley" width="168" height="30"></a>
<details class="lang"><summary aria-label="{words["language"]}"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M3 12h18M12 3c2.6 2.5 3.8 5.5 3.8 9s-1.2 6.5-3.8 9c-2.6-2.5-3.8-5.5-3.8-9S9.4 5.5 12 3z" fill="none" stroke="currentColor" stroke-width="1.8"/></svg><span>{words["name"]}</span></summary><ul>{switcher}</ul></details>
</header>
<div class="layout">
<nav class="pages" aria-label="{words["menu"]}"><ul>{nav}</ul></nav>
<main id="main">
{suggestion}
<h1>{meta["title"]}</h1>
{lead_and_contents(body, contents(body, words))}
{steps_nav}
</main>
</div>
<footer>
<p><a class="store" href="{APP_STORE}">{words["download"]}</a></p>
<p>{words["footer"]}</p>
<p><a href="{link(code, "help", languages, prefix)}#contact">{words["contact"]}</a> · <a href="{link(code, "privacy", languages, prefix)}">{words["pages"]["privacy"]["nav"]}</a></p>
<p>© 2026 Evgeniy Tuboltsev</p>
</footer>
<script>(function(){{var c=document.querySelector('.pages [aria-current="page"]');if(c&&window.matchMedia("(max-width: 899px)").matches){{var n=c.closest("ul");n.scrollLeft=c.offsetLeft-(n.clientWidth-c.clientWidth)/2}}}})();</script>
</body>
</html>
"""


def main() -> None:
    order = json.loads((SRC / "languages.json").read_text())
    languages = {}
    for code in order:
        path = SRC / "i18n" / f"{code}.json"
        if path.exists() and all((SRC / "pages" / code / f"{page}.html").exists() for page in PAGES + EXTRA):
            languages[code] = json.loads(path.read_text())
    game = json.loads((SRC / "data" / "game.json").read_text())
    written = 0
    for code in languages:
        for page in PAGES + EXTRA:
            target = SITE / page_path(code, page, languages)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(render(code, page, languages, game))
            written += 1
    missing = [code for code in order if code not in languages]
    print(f"{written} pages in {len(languages)} languages: {', '.join(languages)}"
          + (f"; not built (incomplete): {', '.join(missing)}" if missing else ""))


if __name__ == "__main__":
    main()
