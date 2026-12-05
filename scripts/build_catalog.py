"""Generate the Game Center cards without touching game files (Python stdlib only).

Optional extras per game:
- scripts/catalog.json: display title and a short description, keyed by the
  game's path (e.g. "Echolot.html"). Without an entry the game's <title> is used.
- vorschau/<game name>.webp|.png|.jpg: a preview image (16:10 works best).
  Without one the card shows the game's initials.
"""
from pathlib import Path
from html import escape, unescape
from urllib.parse import quote
import argparse
import json
import re
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
START, END = '<!-- GAMES:START -->', '<!-- GAMES:END -->'
SKIP = {'node_modules', 'scripts', '_site', 'vorschau', 'Videos'}
PREVIEW_TYPES = ('.webp', '.png', '.jpg', '.jpeg')


def nfc(text):
    return unicodedata.normalize('NFC', text)


def load_catalog(root):
    path = root / 'scripts' / 'catalog.json'
    if not path.exists():
        return {}
    return {nfc(key): value for key, value in json.loads(path.read_text(encoding='utf-8')).items()}


def page_title(path):
    try:
        match = re.search(r'<title>(.*?)</title>', path.read_text(encoding='utf-8', errors='ignore'), re.S | re.I)
    except OSError:
        return None
    return nfc(' '.join(unescape(match.group(1)).split())) if match and match.group(1).strip() else None


def find_preview(root, relative):
    previews = root / 'vorschau'
    if not previews.is_dir():
        return None
    stem = nfc(Path(relative).with_suffix('').as_posix())
    for candidate in sorted(previews.rglob('*')):
        rel = candidate.relative_to(previews)
        if candidate.suffix.lower() in PREVIEW_TYPES and nfc(rel.with_suffix('').as_posix()) == stem:
            return 'vorschau/' + nfc(rel.as_posix())
    return None


def render(root):
    catalog = load_catalog(root)
    games = sorted((p for p in root.rglob('*') if p.is_file()
        and p.suffix.lower() in {'.html', '.htm'}
        and p != root / 'index.html'
        and not any(part.startswith('.') or part in SKIP
                    for part in p.relative_to(root).parts)),
        key=lambda p: nfc(p.relative_to(root).as_posix()).casefold())
    cards = []
    for i, path in enumerate(games):
        relative = path.relative_to(root).as_posix()
        entry = catalog.get(nfc(relative), {})
        title = entry.get('title') or page_title(path) or nfc(path.stem).replace('_', ' ')
        text = entry.get('text', '')
        preview = find_preview(root, nfc(relative))
        if preview:
            screen = (f'<span class="screen"><img src="{quote(preview, safe="/")}" alt="" '
                      f'width="960" height="600" loading="lazy" decoding="async"></span>')
        else:
            screen = (f'<span class="screen blank" style="--hue:{(i * 47 + 165) % 360}">'
                      f'<span>{escape(title[:2].upper())}</span></span>')
        cards.append(
            f'<a class="game" href="{quote(relative, safe="/")}">'
            f'<span class="bezel" aria-hidden="true">{screen}<span class="led"></span></span>'
            f'<h3>{escape(title)}</h3>' + (f'<p>{escape(text)}</p>' if text else '') + '</a>')
    return '\n'.join(cards)


def build(root=ROOT, check=False):
    index = root / 'index.html'
    source = index.read_text(encoding='utf-8')
    if source.count(START) != 1 or source.count(END) != 1:
        raise ValueError('index.html needs exactly one pair of catalog markers')
    before, rest = source.split(START)
    _, after = rest.split(END)
    updated = before + START + '\n' + render(root) + '\n' + END + after
    if check:
        if source != updated:
            raise SystemExit('Catalog is out of date. Run python3 scripts/build_catalog.py')
    else:
        index.write_text(updated, encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    build(check=parser.parse_args().check)
