"""Refresh the static search index and entry points from the published wiki HTML.

Requires Python 3 and lxml. The deployed site works without either.
"""
from collections import defaultdict
from html import escape
import json
import os
from pathlib import Path
import re

from lxml import html

DOCS = Path(__file__).resolve().parents[1] / 'docs'
FAE = 'badb beira cliona gogmagog lugh mab oberon titania'.split()
REGISTRY = 'wiki/stats/base_blessing_asset_assets_all.html#obj--5042358289435817481'
LINK = 'wiki/blessing-search.html'
FULL_SEARCH = 'search.html'


def text(node):
    return ' '.join(node.text_content().split())


def write(path, value):
    if not path.exists() or path.read_text() != value:
        path.write_text(value)


def raw_field(fields, *keys):
    for key in keys:
        value = fields.get(key)
        if value is None:
            continue
        content = re.sub(r'\s*\d+$', '', text(value)) if key.lower().startswith(('localized', 'm_localized')) else text(value)
        content = re.sub(r'\{action\.\w+\}', '', content)
        if content.strip(' —'):
            return ' '.join(content.split())
    return ''


def body(template, title, content):
    page = re.sub(r'<title>.*?</title>', f'<title>{title} · SWORN</title>', template, count=1)
    return re.sub(r'<article>.*?</article>', lambda _: '<article>'+content+'</article>', page, count=1, flags=re.S)


def main():
    index = []
    objects = {}
    submitted = []
    registry = set()
    owners = defaultdict(list)

    for fae in FAE:
        page = DOCS / 'wiki' / (fae+'.html')
        tree = html.parse(str(page))
        for anchor in tree.xpath('//article//table[contains(@class,"catalog")]//tr/th[@scope="row"]/a[contains(@href,"#obj-")][1]'):
            url = 'wiki/'+anchor.get('href')
            if fae not in owners[url]:
                owners[url].append(fae)

    for path in sorted((DOCS/'wiki/stats').glob('*.html')):
        url = path.relative_to(DOCS).as_posix()
        tree = html.parse(str(path))
        for obj in tree.xpath('//article//a[starts-with(@id,"obj-")]'):
            ident = obj.get('id')
            heading = obj.xpath('ancestor::p/following-sibling::h2[1]')[0]
            fields = {text(row[0]): row[1] for row in heading.xpath('following-sibling::table[1]/tbody/tr') if len(row) == 2}
            name = raw_field(fields, 'localizedName', 'm_localizedName', 'm_name') or text(heading)
            effect = raw_field(fields, 'localizedDescription', 'm_localizedDescription', 'description')
            source = heading.xpath('following-sibling::p[1]')[0]
            alias = text(source).partition(' · ')[2]
            original = url+'#'+ident
            icon = raw_field(fields, 'icon')
            icon_match = re.fullmatch(r'CAB-(\w+)/(-?\d+)',icon)
            sprite = f'icons/{icon_match[1]}_{icon_match[2]}.webp' if icon_match else ''
            if sprite and not (DOCS/sprite).exists():
                sprite = ''
            terms = []
            for field, cell in fields.items():
                # Store terms once per object. Large registry/reference lists have their own destinations.
                if field in ('references', 'entries', 'm_keywords', 'icon', 'localizedName', 'localizedDescription'):
                    continue
                terms.append(re.sub(r'([a-z])([A-Z])', r'\1 \2', field))
                detail = text(cell)
                if len(detail) <= 300 and 'CAB-' not in detail:
                    terms.append(detail)
            keywords = ' '.join(dict.fromkeys(' '.join(terms).split()))
            objects[original] = (name, effect, alias, sprite, keywords)
            if original == REGISTRY:
                registry = {'wiki/stats/'+a.get('href') for a in fields['entries'].xpath('.//a')}
    assert len(registry) == 713 and registry <= objects.keys(), 'Blessing registry changed; reconcile the installed build'
    for key,(name,effect,alias,sprite,keywords) in objects.items():
        family = owners[key]
        if key in registry:
            # Direct the reader to the level table when a Fae pool lists this record.
            ident = key.partition('#obj-')[2]
            target = f'wiki/{family[0]}.html#levels-{ident}' if family else key
            origin = ', '.join(f.title() for f in family) or (alias.rpartition('(')[2].removesuffix(')') if '(' in alias else 'Blessing')
            submitted.append((name,effect,origin,key,sprite,target))
            index.append([name,target,'Blessing',effect,' '.join([*family,alias,ident,keywords])])
        else:
            index.append([name,key,'Game record',effect,' '.join([alias,key.partition('#obj-')[2],keywords])])

    rows=[]
    for name,effect,origin,key,sprite,target in sorted(submitted,key=lambda b:(b[0].casefold(),b[3])):
        to = os.path.relpath(target,'wiki')
        record = os.path.relpath(key,'wiki')
        image = f'<img class="item-icon" src="../{sprite}" width="32" height="32" alt="" loading="lazy">' if sprite else ''
        rows.append(f'<tr><th scope="row"><a class="item" href="{escape(to)}">{image}<span>{escape(name)}</span></a></th><td>{escape(effect or "Effect text unavailable")}</td><td>{escape(origin)}</td><td><a href="{escape(record)}">Record</a></td></tr>')
    blank = (DOCS/'wiki/Blessings.html').read_text().replace(' aria-current="page"','')
    content = ('<h1>Blessing finder</h1><p>Search the 713 blessings in the game registry by name or effect.</p>'
               '<div class="finder-tools"><label for="blessing-filter">Name or effect</label> '
               '<input id="blessing-filter" type="search" placeholder="Try Ignite, bonus damage, or Ember Cat" autocomplete="off"> '
               '<span id="blessing-count" role="status">713 blessings</span></div>'
               '<div class="table-wrap"><table class="catalog" id="blessing-table"><thead><tr>'
               '<th scope="col">Blessing</th><th scope="col">Effect</th><th scope="col">Fae / type</th><th scope="col">Evidence</th>'
               '</tr></thead><tbody>'+''.join(rows)+'</tbody></table></div><p id="blessing-empty" hidden>No blessings match this search.</p>')
    write(DOCS/LINK,body(blank,'Blessing finder',content))
    base = (DOCS/'index.html').read_text()
    content = ('<h1>Search the wiki</h1><form id="full-search"><label for="query">Keywords</label> '
               '<input type="search" name="q" id="query" placeholder="Search names, effects, and code symbols"> '
               '<button type="submit">Search</button></form><p id="match-count" role="status"></p>'
               '<ol id="match-list"></ol><button id="more-matches" hidden>Show more results</button>')
    write(DOCS/FULL_SEARCH,body(base,'Search the wiki',content))
    for path in sorted(DOCS.rglob('*.html')):
        url = path.relative_to(DOCS).as_posix()
        page = path.read_text()
        root = os.path.relpath(DOCS,path.parent)
        prefix = '' if root == '.' else root+'/'
        if path.name.endswith('.c.html'):
            # Source pages predate the shared site navigation.
            bar = ('<div class="bar"><input type="search" id="search" aria-label="Search the wiki" placeholder="Search the wiki" autocomplete="off">'
                   '<div id="results" hidden></div></div>')
            if 'id="search"' not in page:
                page = page.replace('<article ',f'<body data-root="{prefix}"><article ',1)
                page = re.sub(r'(<article[^>]*>)',lambda m:m[1]+bar,page,count=1)
                page = page.replace('</article></html>',f'</article><script src="{prefix}search.js"></script></body></html>')
            def method(match):
                rva = match['rva']
                method_name = match['name']
                anchor = 'rva-'+rva
                index.append([method_name,url+'#'+anchor,'Native method',path.name[:-7]+' · RVA '+rva,''])
                return f'<span id="{anchor}">/* {method_name} | RVA {rva} */</span>'
            page = re.sub(r'(?:<span id="rva-[^"]+">)?/\* (?P<name>\S+) \| RVA (?P<rva>0x[a-f\d]+) \*/(?:</span>)?', method,page)
            index.append([path.name[:-7],url,'Native type','',''])
        else:
            if '>Blessing finder</a>' not in page.split('</nav>',1)[0]:
                page = page.replace('<small>LIBRARY</small>',f'<small>LIBRARY</small><a href="{prefix}{LINK}">Blessing finder</a>',1)
            page = re.sub(r'<script src="[^"]*records.js"></script>', '',page)
            page = page.replace('placeholder="Search records and pages…"','placeholder="Search the wiki  /"')
            tree = html.fromstring(page)
            heading = tree.xpath('//article//h1[1]')
            title = text(heading[0]) if heading else path.stem
            kind = 'Localization' if '/tables/' in url else 'Guide'
            intro = tree.xpath('//article/h1/following-sibling::p[1]')
            snippet = text(intro[0]) if intro and not intro[0].xpath('.//a') else ''
            aliases = ''
            if url.startswith('wiki/enemies/'):
                kind = 'Bestiary'
                alias_nodes = tree.xpath('//article/p[starts-with(., "Asset names")] | //article/h3')
                aliases = ' '.join(text(node) for node in alias_nodes)
            index.append([title,url,kind,snippet[:300],aliases])
            if '/stats/' not in url:
                for h in tree.xpath('//article//*[self::h2 or self::h3][@id]'):
                    intro = h.getnext()
                    snippet = text(intro) if intro is not None and intro.tag=='p' else ''
                    index.append([text(h),url+'#'+h.get('id'),'Section',snippet[:240],title])
            if '/tables/' in url:
                def localize(match):
                    key,localized,ident = match.groups()
                    index.append([key,url+'#entry-'+ident,'Localization',text(html.fragment_fromstring('<div>'+localized+'</div>')),title])
                    return match[0].replace('<tr>','<tr id="entry-'+ident+'">',1)
                # Regeneration accepts previously assigned anchors.
                page = re.sub(r'<tr id="entry-\d+">','<tr>',page)
                page = re.sub(r'<tr>\s*<td><code>([^<]+)</code></td>\s*<td>(.*?)</td>\s*<td>(\d+)</td>\s*</tr>',localize,page,flags=re.S)
        write(path,page)
    anchors = {}
    for _, url, *_ in index:
        target, _, fragment = url.partition('#')
        if target not in anchors:
            page = (DOCS/target).read_text()
            assert 'id="search"' in page, target
            anchors[target] = set(re.findall(r'\bid="([^"]+)"', page))
        assert not fragment or fragment in anchors[target], url
    assert len({row[1] for row in index}) == len(index), 'Duplicate search destinations'
    write(DOCS/'records.js','const records='+json.dumps(index,ensure_ascii=False,separators=(',',':'))+';\n')
    print(f'Indexed {len(index):,} entries, including {len(registry)} registered blessings.')

if __name__ == '__main__':
    main()
