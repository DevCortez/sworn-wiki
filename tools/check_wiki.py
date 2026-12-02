"""Check the offline search index, Fae progression tables, and their links."""
import json
import re
from pathlib import Path
from html import unescape
from urllib.parse import unquote, urlsplit

docs = Path(__file__).resolve().parents[1] / 'docs'
pages = {p: p.read_text() for p in docs.rglob('*.html')}
anchors = {p: set(re.findall(r'\bid="([^"]+)"', text)) for p, text in pages.items()}

def check_url(source, url):
    path = urlsplit(unescape(url))
    assert not path.netloc and not path.scheme and not path.path.startswith('/'), (source, url)
    target = (source.parent / unquote(path.path)).resolve() if path.path else source
    assert target.is_relative_to(docs) and target.is_file(), (source, url)
    if path.fragment:
        assert unquote(path.fragment) in anchors[target], (source, url)

for page, text in pages.items():
    for url in re.findall(r'(?:href|src)="([^"]+)"', text):
        check_url(page, url)
records = json.loads((docs/'records.js').read_text().removeprefix('const records=').rstrip(';\n'))
for entry in records:
    check_url(docs/'index.html', entry[1])

# Every mob-info record in this build and both supplementary prefabs have distinct entries.
bestiary = pages[docs/'wiki/enemies.html']
entries = re.findall(r'href="(enemies/[^"]+\.html)"', bestiary)
assert len(entries) == len(set(entries)) == 142
indexed = {r[1] for r in records}
for path in entries:
    assert 'wiki/'+path in indexed
    source = pages[docs/'wiki'/path]
    assert 'id="behavior"' in source and 'id="stats"' in source and 'statsheet' in source
    assert 'id="sources"' in source
pouncer = pages[docs/'wiki/enemies/pouncer.html']
assert '0.75–1.25' in pouncer and 'Pounce' in pouncer
arthur = pages[docs/'wiki/enemies/arthur-pendragon-avarice-incarnate.html']
assert '<td>22000</td>' in arthur and 'RingSlamAbilityBehaviour.c.html#rva-' in arthur

unique = set()
for fae in ('badb', 'beira', 'cliona', 'gogmagog', 'lugh', 'mab', 'oberon', 'titania'):
    text = pages[docs/'wiki'/f'{fae}.html']
    assets = re.findall(r'<th scope="row">(?:<img[^>]+>)?<a href="stats/[^"]+#obj-(-?\d+)"', text)
    tables = re.findall(r'<details id="levels-(-?\d+)">(.*?)</details>', text, re.S)
    assert [key for key, _ in tables] == assets and len(set(assets)) == len(assets)
    for key, body in tables:
        unique.add(key)
        assert '<td>?</td>' not in body
        for head in re.findall(r'<thead>(.*?)</thead>', body, re.S):
            assert re.findall(r'<th scope="col">(\d+)</th>', head) == [str(i) for i in range(1, 11)]
        for row in re.findall(r'<tr><th scope="row">.*?</tr>', body):
            assert len(re.findall(r'<td>', row)) == 10 or ('colspan="9"' in row and 'No level upgrades' in row)
assert len(unique) == 296
burning = re.search(r'<details id="levels-7325355728706507722">(.*?)</details>', pages[docs/'wiki/titania.html']).group(1)
common = re.search(r'<th scope="row">Common</th>(.*?)</tr>', burning).group(1)
values = re.findall(r'<td>(.*?)</td>', common)
assert values[0] == '1.4' and values[7] == '2.8' and float(values[9]) > 2.8
print(f'Passed: {len(pages)} pages, {len(records)} search destinations, {len(unique)} distinct Fae blessings.')
