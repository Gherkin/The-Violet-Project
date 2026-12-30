#!/usr/bin/env python3
"""Report links and files in dist/ that lead nowhere. WIKI_BASE is the subfolder of the site, if any."""
import os, sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

DIST = Path(__file__).resolve().parents[1] / 'dist'
BASE = '/' + os.environ.get('WIKI_BASE', '').strip('/')
BASE = BASE.rstrip('/') + '/'


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found = set()

    def handle_starttag(self, tag, attrs):
        # rel=canonical and similar hold full addresses, which are skipped below.
        self.found |= {v for k, v in attrs if k in ('href', 'src') and v}


def broken(page, link):
    url = urlsplit(urljoin('http://wiki' + BASE + page.relative_to(DIST).as_posix(), link))
    if url.scheme != 'http' or url.netloc != 'wiki':
        return False
    path = unquote(url.path)
    if not path.startswith(BASE):
        return True
    target = DIST / path[len(BASE):]
    return not (target / 'index.html' if path.endswith('/') else target).is_file()


def main():
    pages = sorted(DIST.rglob('*.html'))
    if not pages:
        sys.exit('dist/ is empty, run "npm run build" first')
    bad = []
    for page in pages:
        links = Links()
        links.feed(page.read_text('utf-8'))
        bad += [f'{page.relative_to(DIST)}: {l}' for l in sorted(links.found) if broken(page, l)]
    if bad:
        sys.exit('broken links:\n' + '\n'.join(bad))
    print(f'{len(pages)} pages, no broken links')


if __name__ == '__main__':
    main()
