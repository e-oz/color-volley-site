#!/usr/bin/env python3
"""Copies the game's art, names and numbers into the site.

Usage: python3 -I tools/export_game.py <path to the color-volley game checkout>

Writes img/ (cut parts, level pictures drawn with the game's tiles, the app icon) and src/data/game.json (the level
count, the colours and their names, the Volley Pass steps). Rerun it for every release, then build.py.
Needs ImageMagick (`magick`) and Pillow (the game's picture renderer uses it).
"""
import json
import re
import subprocess
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent
# The game's string-catalogue codes the site is written in; "en" is the site root.
LANGUAGES = ["en", "ca", "de", "es", "fr", "it", "ja", "ko", "pt-BR", "pt-PT", "zh-Hant"]
COLOURS = ["pink", "cyan", "yellow", "violet", "orange", "lime", "blue", "red", "white", "teal"]  # the palette order
# Site name: path under the game's art/cuts.
PARTS = {
    "booster-extra-slot": "panels/booster-extra-slot.png",
    "booster-grab": "panels/booster-grab.png",
    "booster-merge": "panels/booster-merge.png",
    "coin": "panels/icon-coin.png",
    "heart": "panels/icon-heart.png",
    "heart-unlimited": "panels/icon-heart-unlimited.png",
    "heart-cracked": "panels/icon-heart-cracked.png",
    "slot": "panels/icon-slot.png",
    "flame": "streak-flame.png",
    "stop-hard": "home/stop-hard.png",
    "stop-current": "home/stop-current.png",
    "stop-finished": "home/stop-finished.png",
    "gear": "gear.png",
    "pause": "pause.png",
    "friends": "invites/icon-friends.png",
    "pass-free": "panels/pass-card-free.png",
    "pass-premium": "panels/pass-card-premium.png",
    "coins-1": "panels/coins-1.png",
    "coins-2": "panels/coins-2.png",
    "coins-3": "panels/coins-3.png",
    "coins-4": "panels/coins-4.png",
    "coins-5": "panels/coins-5.png",
    "coins-6": "panels/coins-6.png",
    "coins-rescue": "panels/coins-rescue.png",
    "coins-heap": "panels/coins-heap.png",
    "music": "home/icon-music.png",
    "sound": "home/icon-sound.png",
    "symbols": "home/icon-symbols.png",
    "wordmark": "home/home-title.png",
    "tile-empty": "tile-empty.png",
    "horizon": "horizon.png",
}
# Levels whose pictures illustrate how levels grow.
SAMPLE_LEVELS = [1, 2, 19, 100, 500, 1000]


def run(*command: str) -> None:
    subprocess.run(command, check=True)


def webp(source: Path, target: Path, width: int, quality: int = 82) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    run("magick", str(source), "-resize", f"{width}x>", "-strip", "-quality", str(quality), str(target))


def translations(catalogue: dict, english: str) -> dict:
    entry = catalogue["strings"][english].get("localizations", {})
    return {lang: english if lang == "en" else entry[lang]["stringUnit"]["value"] for lang in LANGUAGES}


def pass_steps(source: str) -> list:
    """Reads VolleyPass.steps: each step's points and the free and premium rewards."""
    hour = 3600

    def reward(text: str) -> dict:
        if m := re.fullmatch(r"\.coins\(([\d_]+)\)", text):
            return {"kind": "coins", "amount": int(m.group(1).replace("_", ""))}
        if m := re.fullmatch(r"\.booster\(\.(\w+), (\d+)\)", text):
            return {"kind": m.group(1), "amount": int(m.group(2))}
        if m := re.fullmatch(r"\.unlimitedLives\((.+)\)", text):
            seconds = eval(m.group(1), {"hour": hour})  # "hour", "hour / 2" or "2 * hour"
            return {"kind": "lives", "minutes": int(seconds // 60)}
        raise ValueError(f"unknown pass reward {text!r}")

    steps = re.findall(r"PassStep\(points: (\d+), free: (.+?), premium: (.+?)\),", source)
    if not steps:
        raise ValueError("no pass steps found")
    return [{"points": int(p), "free": reward(f), "premium": reward(r)} for p, f, r in steps]


def main(game: Path) -> None:
    cuts = game / "art" / "cuts"
    img = SITE / "img"
    for colour in COLOURS:
        webp(cuts / f"parked-{colour}.png", img / "shooters" / f"{colour}.webp", 160)
        webp(cuts / f"belt-{colour}.png", img / "riders" / f"{colour}.webp", 160)
        webp(cuts / f"tile-{colour}.png", img / "blocks" / f"{colour}.webp", 60)
        webp(cuts / "symbols" / f"symbol-{colour}.png", img / "symbols" / f"{colour}.webp", 96)
    for name, path in PARTS.items():
        webp(cuts / path, img / f"{name}.webp", 900 if name in ("wordmark", "horizon") else 200)

    # The approved level-screen concept below its title and counters: picture, belt, bench and lanes, no words.
    screen = game / "art" / "concepts" / "approved" / "007-night-signal-synthwave" / "concept.png"
    run("magick", str(screen), "-crop", "852x1480+0+240", "+repage", "-resize", "640x", "-strip", "-quality", "80",
        str(img / "board.webp"))

    icon = game / "Resources" / "AppIcon.icon" / "Assets"
    flat = SITE / "img" / "app-icon.png"
    run("magick", str(icon / "Background.png"), str(icon / "Sun.png"), "-composite", "-resize", "512x512", str(flat))
    run("magick", str(flat), "-resize", "180x180", str(SITE / "apple-touch-icon.png"))
    run("magick", str(flat), "-resize", "64x64", str(SITE / "favicon.png"))
    webp(flat, img / "app-icon.webp", 256)
    flat.unlink()

    catalogue_source = (game / "Sources" / "ColorVolleyCore" / "ShippedCatalogue.swift").read_text()
    entries = dict((int(level), name) for level, name in
                   re.findall(r'CatalogueEntry\(level: (\d+), picture: "([^"]+)"', catalogue_source))
    renderer = game / "tools" / "pictures" / "render_picture.py"
    samples = []
    for level in SAMPLE_LEVELS:
        picture = game / "Sources" / "ColorVolleyCore" / "Pictures" / f"{entries[level]}.json"
        drawn = SITE / "img" / "levels" / f"{level}.png"
        drawn.parent.mkdir(parents=True, exist_ok=True)
        run(sys.executable, str(renderer), str(picture), str(drawn))
        webp(drawn, drawn.with_suffix(".webp"), 360, 86)
        drawn.unlink()
        rows = json.loads(picture.read_text())["rows"]
        samples.append({"level": level, "width": len(rows[0]), "height": len(rows)})

    strings = json.loads((game / "App" / "Localizable.xcstrings").read_text())
    data = {
        "levels": max(entries),
        "colours": [{"id": c, "name": translations(strings, c.capitalize())} for c in COLOURS],
        "samples": samples,
        "pass": pass_steps((game / "Sources" / "ColorVolleyAppLogic" / "Economy" / "VolleyPass.swift").read_text()),
        "words": {key: translations(strings, english) for key, english in {
            "extraSlot": "Extra Slot", "grab": "Grab", "merge": "Merge", "coins": "Coins",
            "free": "Free", "premium": "Premium"}.items()},
    }
    target = SITE / "src" / "data" / "game.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    print(f"{data['levels']} levels, {len(COLOURS)} colours, {len(data['pass'])} pass steps, "
          f"{len(PARTS)} parts, {len(samples)} level pictures")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
