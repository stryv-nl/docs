"""Zet de handleiding- en changelog-HTML uit deze repo om naar WordPress-blokmarkup
in de opmaak van het STRYV-thema (stryv.nl). Wordt gebruikt door wp-sync.py.

Onbekende elementen geven een fout, zodat een nieuw type blok in een handleiding
niet ongemerkt verkeerd op stryv.nl komt.
"""
import html
import json
import re
import sys

from bs4 import BeautifulSoup, NavigableString, Tag

PRIVATE_GITHUB = re.compile(r'^https://github\.com/stryv-nl/wp-')


def warn(msg):
    print(f'waarschuwing: {msg}', file=sys.stderr)


def fix_text(s):
    """Rechte apostrof tussen letters wordt een typografische (zzp’ers)."""
    return re.sub(r"(?<=[A-Za-zÀ-ÿ0-9])'(?=[A-Za-zÀ-ÿ])", '’', s)


def norm(s):
    return re.sub(r'\s+', ' ', s).strip()


class Converter:
    def __init__(self, parent_slug, resolve_image, rewrite_href=None):
        self.parent_slug = parent_slug
        self.resolve_image = resolve_image  # (relatief pad, alt) -> {'url', 'id'}
        self.rewrite_href = rewrite_href

    # ---- inline -----------------------------------------------------------
    def inline(self, el):
        out = []
        for c in el.children:
            if isinstance(c, NavigableString):
                out.append(fix_text(html.escape(str(c), quote=False)))
                continue
            if not isinstance(c, Tag):
                continue
            cls = c.get('class') or []
            if c.name == 'span' and 'tl' in cls:
                k = [x for x in cls if x in ('g', 'o', 'r', 'n')][0]
                out.append(f'<span class="stryv-tl stryv-tl--{k}">{html.escape(c.get_text().strip(), quote=False)}</span>')
            elif c.name == 'br':
                out.append('<br>')
            elif c.name == 'code':
                out.append('<code>' + html.escape(c.get_text(), quote=False) + '</code>')
            elif c.name == 'a':
                href = c.get('href', '')
                if PRIVATE_GITHUB.match(href):
                    warn(f'link naar privé GitHub-repo weggehaald: "{c.get_text().strip()}" ({href})')
                    out.append(self.inline(c))
                else:
                    if self.rewrite_href:
                        href = self.rewrite_href(href)
                    out.append(f'<a href="{html.escape(href)}">{self.inline(c)}</a>')
            else:
                out.append(f'<{c.name}>{self.inline(c)}</{c.name}>')
        return ''.join(out)

    # ---- blokken ----------------------------------------------------------
    @staticmethod
    def para(s, cls=None):
        if cls:
            return f'<!-- wp:paragraph {{"className":"{cls}"}} -->\n<p class="{cls}">{s}</p>\n<!-- /wp:paragraph -->'
        return f'<!-- wp:paragraph -->\n<p>{s}</p>\n<!-- /wp:paragraph -->'

    def heading(self, el, extra_cls=None, level=None):
        lvl = level or int(el.name[1])
        attrs = {}
        if lvl != 2:
            attrs['level'] = lvl
        cls = 'wp-block-heading'
        if extra_cls:
            attrs['className'] = extra_cls
            cls += ' ' + extra_cls
        a = (' ' + json.dumps(attrs, separators=(',', ':'))) if attrs else ''
        return f'<!-- wp:heading{a} -->\n<h{lvl} class="{cls}">{norm(self.inline(el))}</h{lvl}>\n<!-- /wp:heading -->'

    def listblock(self, el):
        ordered = el.name == 'ol'
        items = []
        for li in el.find_all('li', recursive=False):
            if li.find(['ul', 'ol']):
                raise ValueError('geneste lijsten worden niet ondersteund: ' + norm(li.get_text())[:60])
            items.append(f'<!-- wp:list-item -->\n<li>{norm(self.inline(li))}</li>\n<!-- /wp:list-item -->')
        a = ' {"ordered":true}' if ordered else ''
        return f'<!-- wp:list{a} -->\n<{el.name} class="wp-block-list">' + '\n'.join(items) + f'</{el.name}>\n<!-- /wp:list -->'

    @staticmethod
    def group(cls, inner, tag=None, anchor=None):
        attrs = {}
        if tag:
            attrs['tagName'] = tag
        if anchor:
            attrs['anchor'] = anchor
        attrs['className'] = cls
        t = tag or 'div'
        idattr = f' id="{anchor}"' if anchor else ''
        return (f'<!-- wp:group {json.dumps(attrs, separators=(",", ":"))} -->\n'
                f'<{t}{idattr} class="wp-block-group {cls}">' + '\n\n'.join(inner) + f'</{t}>\n<!-- /wp:group -->')

    def image(self, fig):
        img = fig.find('img')
        classes = fig.get('class') or []
        cls = 'stryv-shot'
        if 'small' in classes:
            cls += ' stryv-shot--small'
        if 'tiny' in classes:
            cls += ' stryv-shot--tiny'
        alt = fix_text(img.get('alt', ''))
        res = self.resolve_image(img['src'], alt)
        cap = fig.find('figcaption')
        capcode = f'<figcaption class="wp-element-caption">{norm(self.inline(cap))}</figcaption>' if cap else ''
        attrs = {'sizeSlug': 'full', 'linkDestination': 'none', 'lightbox': {'enabled': True}, 'className': cls}
        imgcls = ''
        if res.get('id'):
            attrs = {'id': res['id'], **attrs}
            imgcls = f' class="wp-image-{res["id"]}"'
        return (f'<!-- wp:image {json.dumps(attrs, separators=(",", ":"))} -->\n'
                f'<figure class="wp-block-image size-full {cls}"><img src="{html.escape(res["url"])}" alt="{html.escape(alt)}"{imgcls}/>{capcode}</figure>\n<!-- /wp:image -->')

    def table(self, wrap):
        t = wrap.find('table')
        rows = []
        for part in t.children:
            if isinstance(part, Tag) and part.name in ('thead', 'tbody'):
                trs = []
                for tr in part.find_all('tr', recursive=False):
                    cells = ''.join(f'<{c.name}>{norm(self.inline(c))}</{c.name}>' for c in tr.find_all(['th', 'td'], recursive=False))
                    trs.append(f'<tr>{cells}</tr>')
                rows.append(f'<{part.name}>' + ''.join(trs) + f'</{part.name}>')
        return ('<!-- wp:table {"className":"stryv-doc-table"} -->\n'
                '<figure class="wp-block-table stryv-doc-table"><table>' + ''.join(rows) + '</table></figure>\n<!-- /wp:table -->')

    def callout(self, div):
        classes = div.get('class') or []
        cls = 'stryv-callout'
        if 'warn' in classes:
            cls += ' stryv-callout--warn'
        elif 'tip' in classes:
            cls += ' stryv-callout--tip'
        inner, first = [], True
        for p in div.find_all('p', recursive=False):
            if first:
                st = p.find('strong')
                lead = [c for c in p.contents if not (isinstance(c, NavigableString) and not c.strip())]
                if st and lead and lead[0] is st:
                    title = norm(self.inline(st))
                    inner.append(f'<!-- wp:heading {{"level":3,"className":"stryv-callout__title"}} -->\n'
                                 f'<h3 class="wp-block-heading stryv-callout__title">{title}</h3>\n<!-- /wp:heading -->')
                    st.extract()
                first = False
            txt = norm(self.inline(p))
            if txt:
                inner.append(self.para(txt))
        return self.group(cls, inner)

    def cards(self, div):
        inner = []
        for c in div.find_all('div', class_='card', recursive=False):
            h = norm(self.inline(c.find('strong')))
            sp = norm(self.inline(c.find('span')))
            inner.append(self.group('stryv-card', [
                f'<!-- wp:heading {{"level":3}} -->\n<h3 class="wp-block-heading">{h}</h3>\n<!-- /wp:heading -->',
                self.para(sp)]))
        return self.group('stryv-grid stryv-grid--2', inner)

    def tls(self, div):
        inner = []
        for s in div.find_all('span', class_='tl'):
            k = [x for x in s['class'] if x in ('g', 'o', 'r', 'n')][0]
            inner.append(self.para(html.escape(s.get_text().strip(), quote=False), f'stryv-tl stryv-tl--{k}'))
        return self.group('stryv-chips', inner)

    def details(self, d):
        summ = norm(self.inline(d.find('summary')))
        inner = [self.block(c) for c in d.children if isinstance(c, Tag) and c.name != 'summary']
        return (f'<!-- wp:details -->\n<details class="wp-block-details"><summary>{summ}</summary>'
                + '\n\n'.join(inner) + '</details>\n<!-- /wp:details -->')

    def block(self, el):
        n, cls = el.name, el.get('class') or []
        if n in ('h2', 'h3', 'h4'):
            return self.heading(el)
        if n == 'p':
            return self.para(norm(self.inline(el)))
        if n in ('ul', 'ol'):
            return self.listblock(el)
        if n == 'figure' and 'shot' in cls:
            return self.image(el)
        if n == 'div' and 'cards' in cls:
            return self.cards(el)
        if n == 'div' and 'callout' in cls:
            return self.callout(el)
        if n == 'div' and 'table-wrap' in cls:
            return self.table(el)
        if n == 'div' and 'tls' in cls:
            return self.tls(el)
        if n == 'details':
            return self.details(el)
        if n == 'pre':
            return ('<!-- wp:code -->\n<pre class="wp-block-code"><code>'
                    + html.escape(el.get_text(), quote=False).rstrip('\n') + '</code></pre>\n<!-- /wp:code -->')
        raise ValueError(f'onbekend element in de handleiding: <{n} class="{" ".join(cls)}"> {str(el)[:100]}')


# ---- pagina's ----------------------------------------------------------------

def hero(chip, title, lead):
    return f'''<!-- wp:group {{"tagName":"section","className":"stryv-wrap stryv-section-first"}} -->
<section class="wp-block-group stryv-wrap stryv-section-first"><!-- wp:group {{"className":"stryv-hero stryv-hero--small"}} -->
<div class="wp-block-group stryv-hero stryv-hero--small"><!-- wp:paragraph {{"className":"stryv-chip stryv-chip--lime"}} -->
<p class="stryv-chip stryv-chip--lime">{chip}</p>
<!-- /wp:paragraph -->

<!-- wp:heading {{"level":1,"className":"stryv-hero__title"}} -->
<h1 class="wp-block-heading stryv-hero__title">{html.escape(title, quote=False)}</h1>
<!-- /wp:heading -->

<!-- wp:paragraph {{"className":"stryv-lead"}} -->
<p class="stryv-lead">{lead}</p>
<!-- /wp:paragraph --></div>
<!-- /wp:group --></section>
<!-- /wp:group -->
'''


CTA = '''<!-- wp:group {"tagName":"section","anchor":"contact","className":"stryv-wrap stryv-section"} -->
<section id="contact" class="wp-block-group stryv-wrap stryv-section"><!-- wp:group {"className":"stryv-cta"} -->
<div class="wp-block-group stryv-cta"><!-- wp:group {"className":"stryv-cta__text"} -->
<div class="wp-block-group stryv-cta__text"><!-- wp:heading -->
<h2 class="wp-block-heading">Kom je er niet uit?</h2>
<!-- /wp:heading -->

<!-- wp:paragraph {"className":"stryv-lead"} -->
<p class="stryv-lead">Als klant van STRYV kun je altijd even bellen of mailen. We denken graag mee.</p>
<!-- /wp:paragraph --></div>
<!-- /wp:group -->

<!-- wp:buttons {"className":"stryv-cta__buttons"} -->
<div class="wp-block-buttons stryv-cta__buttons"><!-- wp:button -->
<div class="wp-block-button"><a class="wp-block-button__link wp-element-button" href="mailto:happier@stryv.nl">Mail STRYV</a></div>
<!-- /wp:button -->

<!-- wp:button {"className":"is-style-outline-light"} -->
<div class="wp-block-button is-style-outline-light"><a class="wp-block-button__link wp-element-button" href="tel:+31495234444">Bel 0495 234 444</a></div>
<!-- /wp:button --></div>
<!-- /wp:buttons --></div>
<!-- /wp:group --></section>
<!-- /wp:group -->
'''


def convert_manual(html_text, plugin_title, parent_slug, resolve_image):
    """Handleiding-HTML -> blokmarkup. Geeft (paginatitel, inhoud)."""
    soup = BeautifulSoup(html_text, 'html.parser')
    main = soup.find('main')
    if main is None:
        raise ValueError('geen <main> in de handleiding')

    def rewrite_href(h):
        if re.match(r'^(\.\./)?changelog/?$', h):
            return f'/{parent_slug}/changelog/'
        return h

    cv = Converter(parent_slug, resolve_image, rewrite_href)
    sections = []
    for s in main.find_all('section', recursive=False):
        kids = [cv.block(c) for c in s.children if isinstance(c, Tag)]
        sections.append(cv.group('stryv-doc__sec', kids, tag='section', anchor=s['id']))

    toc_links = []
    for a in soup.select('nav.toc li a'):
        href = a.get('href', '')
        if re.match(r'^(\.\./)?changelog/?$', href):
            href = f'/{parent_slug}/changelog/'
        elif not href.startswith('#'):
            continue
        toc_links.append((href, fix_text(a.get_text().strip())))
    toc_items = '\n'.join(f'<!-- wp:list-item -->\n<li><a href="{h}">{t}</a></li>\n<!-- /wp:list-item -->' for h, t in toc_links)

    lead_el = main.find('header').find('p', class_='lead')
    lead = norm(cv.inline(lead_el)) if lead_el else ''
    doc = f'''
<!-- wp:group {{"tagName":"section","className":"stryv-wrap stryv-section"}} -->
<section class="wp-block-group stryv-wrap stryv-section"><!-- wp:group {{"className":"stryv-doc"}} -->
<div class="wp-block-group stryv-doc"><!-- wp:group {{"tagName":"nav","className":"stryv-doc__toc"}} -->
<nav class="wp-block-group stryv-doc__toc"><!-- wp:paragraph {{"className":"stryv-doc__toc-title"}} -->
<p class="stryv-doc__toc-title">Op deze pagina</p>
<!-- /wp:paragraph -->

<!-- wp:list {{"className":"stryv-plainlist stryv-plainlist--links"}} -->
<ul class="wp-block-list stryv-plainlist stryv-plainlist--links">{toc_items}</ul>
<!-- /wp:list --></nav>
<!-- /wp:group -->

<!-- wp:group {{"className":"stryv-doc__body"}} -->
<div class="wp-block-group stryv-doc__body">{chr(10).join(["", ""]).join(sections)}</div>
<!-- /wp:group --></div>
<!-- /wp:group --></section>
<!-- /wp:group -->
'''
    content = hero('Handleiding', plugin_title, lead) + doc + '\n' + CTA
    return f'Handleiding {plugin_title}', content


def convert_changelog(html_text, plugin_title, parent_slug):
    """Changelog-HTML -> blokmarkup. Geeft (paginatitel, inhoud)."""
    soup = BeautifulSoup(html_text, 'html.parser')
    cv = Converter(parent_slug, lambda *_: {'url': ''})
    secs = []
    for s in soup.find_all('section', id=re.compile(r'^v\d')):
        vid = s['id']
        h2 = s.find('h2')
        newest = h2.find('span', class_='tag') is not None
        if newest:
            h2.find('span', class_='tag').extract()
        title = norm(cv.inline(h2))
        date = s.find('p', class_='date')
        date_txt = norm(date.get_text().split('·')[0]) if date else ''
        kids = []
        if newest:
            kids.append(cv.para('Nieuwste', 'stryv-chip stryv-chip--lime'))
        kids.append(f'<!-- wp:heading -->\n<h2 class="wp-block-heading">{title}</h2>\n<!-- /wp:heading -->')
        if date_txt:
            kids.append(cv.para(date_txt, 'stryv-muted'))
        ul = s.find('ul')
        if ul:
            kids.append(cv.listblock(ul))
        secs.append(cv.group('stryv-doc__sec', kids, tag='section', anchor=vid))
    if not secs:
        raise ValueError('geen versies gevonden in de changelog')
    body = f'''
<!-- wp:group {{"tagName":"section","className":"stryv-wrap stryv-section"}} -->
<section class="wp-block-group stryv-wrap stryv-section"><!-- wp:group {{"className":"stryv-doc__body"}} -->
<div class="wp-block-group stryv-doc__body">{chr(10).join(["", ""]).join(secs)}</div>
<!-- /wp:group --></section>
<!-- /wp:group -->
'''
    lead = f'Alle versies van {html.escape(plugin_title, quote=False)}, met wat er per versie is veranderd.'
    content = hero('Changelog', plugin_title, lead) + body + '\n' + CTA
    return f'Changelog {plugin_title}', content
