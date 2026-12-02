#!/usr/bin/env python3
"""Zet de handleidingen en changelogs uit deze repo op stryv.nl.

Per plugin in scripts/wp-sync.json worden twee pagina's bijgehouden onder de
bestaande pluginpagina op de site:
  <parent>/handleiding   uit <plugin>/index.html
  <parent>/changelog     uit <plugin>/changelog/index.html
Afbeeldingen uit <plugin>/img/ gaan naar de mediabibliotheek (met een hash in de
bestandsnaam, zodat een gewijzigde afbeelding een nieuw bestand wordt).

Gebruik:
  python3 scripts/wp-sync.py [plugin ...] [--dry-run] [--out MAP]

Omgevingsvariabelen (niet bij --dry-run):
  WP_URL            bijvoorbeeld https://www.stryv.nl
  WP_USER           gebruiker met rechten om pagina's en media te beheren
  WP_APP_PASSWORD   applicatiewachtwoord van die gebruiker

De pagina's op de site worden volledig vervangen door wat hier staat: pas een
handleiding dus aan in deze repo, niet in de WordPress-editor.
"""
import time
import argparse
import base64
import hashlib
import json
import mimetypes
import os
import pathlib
import re
import sys

try:
    import requests
except ImportError:  # alleen nodig voor het rechtstreeks schrijven naar de site
    requests = None

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wp_blocks  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent


PAUSE = float(os.environ.get('WP_PAUSE', '1.5'))


class WP:
    def __init__(self, base, user, password):
        self.base = base.rstrip('/') + '/wp-json/wp/v2'
        token = base64.b64encode(f'{user}:{password}'.encode()).decode()
        self.s = requests.Session()
        self.s.headers['Authorization'] = f'Basic {token}'
        self.s.headers['User-Agent'] = 'stryv-docs-sync'

    def _check(self, r):
        if not r.ok:
            raise RuntimeError(f'{r.request.method} {r.url} gaf {r.status_code}: {r.text[:300]}')
        return r.json()

    def _send(self, method, url, **kw):
        # De host begrenst het aantal verzoeken: rustig aan doen en bij 429 wachten en opnieuw proberen.
        for attempt in range(8):
            time.sleep(PAUSE)
            r = self.s.request(method, url, **kw)
            if r.status_code != 429:
                return r
            try:
                wait = int(r.headers.get('Retry-After', ''))
            except ValueError:
                wait = 0
            wait = min(max(wait, 10 * (attempt + 1)), 90)
            print(f'  Te veel verzoeken (429), wacht {wait} s en probeer opnieuw ({attempt + 1}/8)', flush=True)
            time.sleep(wait)
        return r

    def get(self, path, **params):
        return self._check(self._send('GET', self.base + path, params=params, timeout=60))

    def post(self, path, **kw):
        return self._check(self._send('POST', self.base + path, timeout=120, **kw))

    def preflight(self):
        r = self._send('GET', self.base + '/users/me', params={'context': 'edit'}, timeout=60)
        if r.status_code == 200:
            u = r.json()
            caps = u.get('capabilities', {})
            print(f"Ingelogd als {u.get('slug')} (rollen: {', '.join(u.get('roles', []))})")
            if not caps.get('unfiltered_html') or not caps.get('edit_pages'):
                sys.exit('Deze gebruiker mag geen pagina\'s met blokken bewerken (nodig: rol Redacteur of Beheerder).')
            return
        hint = ('De site herkent de inloggegevens niet. Controleer WP_USER (gebruikersnaam, niet e-mailadres of weergavenaam) '
                'en WP_APP_PASSWORD (het applicatiewachtwoord, met of zonder spaties). Blijft het fout, dan geeft de host de '
                'Authorization-header niet door aan WordPress (zie README) of zijn applicatiewachtwoorden uitgeschakeld.')
        sys.exit(f'Inloggen mislukt ({r.status_code}): {r.text[:200]}\n{hint}')

    def find_page(self, slug, parent):
        res = self.get('/pages', slug=slug, parent=parent, status='any', context='edit', per_page=5)
        return res[0] if res else None

    def load_media(self):
        """Leest de bestaande mediabibliotheek in één keer in, zodat niet per afbeelding gezocht hoeft te worden."""
        self.media = {}
        page = 1
        while True:
            r = self._send('GET', self.base + '/media', params={
                'per_page': 100, 'page': page, 'orderby': 'date', 'order': 'desc',
                '_fields': 'id,slug,source_url'}, timeout=60)
            if r.status_code == 400:  # voorbij de laatste pagina
                break
            items = self._check(r)
            for m in items:
                self.media[m['slug']] = m
            if len(items) < 100 or page >= 20:
                break
            page += 1
        print(f'{len(self.media)} bestaande mediabestand(en) ingelezen')

    def upload(self, name, data, alt):
        slug = pathlib.Path(name).stem.lower()
        found = self.media.get(slug)
        if found:
            return {'id': found['id'], 'url': found['source_url'], 'new': False}
        mime = mimetypes.guess_type(name)[0] or 'application/octet-stream'
        m = self.post('/media', data=data, params={'alt_text': alt, 'title': slug}, headers={
            'Content-Disposition': f'attachment; filename="{name}"', 'Content-Type': mime})
        self.media[slug] = {'id': m['id'], 'slug': slug, 'source_url': m['source_url']}
        return {'id': m['id'], 'url': m['source_url'], 'new': True}


def make_resolver(plugin_dir, plugin, wp, cache, report):
    def resolve(src, alt):
        path = (plugin_dir / src).resolve()
        if not str(path).startswith(str(ROOT)) or not path.is_file():
            raise FileNotFoundError(f'afbeelding niet gevonden: {src}')
        data = path.read_bytes()
        digest = hashlib.sha1(data).hexdigest()[:8]
        name = f'{plugin}-{path.stem}-{digest}{path.suffix}'
        if name not in cache:
            if wp is None:
                cache[name] = {'id': 0, 'url': f'https://voorbeeld.invalid/{name}', 'new': False}
            else:
                cache[name] = wp.upload(name, data, alt)
            if cache[name]['new']:
                report['images'].add(name)
        return cache[name]
    return resolve


def sync_page(wp, parent_id, slug, title, content, report, label):
    page = wp.find_page(slug, parent_id)
    if page is None:
        wp.post('/pages', json={'title': title, 'slug': slug, 'parent': parent_id, 'status': 'publish',
                                'template': 'page-home', 'content': content})
        print(f'  {label}: aangemaakt')
        report['changed'] += 1
        return
    raw = page.get('content', {}).get('raw', '')
    if raw.strip() == content.strip() and page.get('title', {}).get('raw') == title:
        print(f'  {label}: ongewijzigd')
        return
    wp.post(f'/pages/{page["id"]}', json={'title': title, 'content': content})
    print(f'  {label}: bijgewerkt')
    report['changed'] += 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('plugins', nargs='*', help='alleen deze plugins (standaard: alle in wp-sync.json)')
    ap.add_argument('--dry-run', action='store_true', help='alleen omzetten, niets naar de site sturen')
    ap.add_argument('--out', help='schrijf de omgezette inhoud als bestanden naar deze map')
    args = ap.parse_args()

    conf = json.loads((ROOT / 'scripts' / 'wp-sync.json').read_text(encoding='utf-8'))['plugins']
    names = args.plugins or list(conf)
    unknown = [n for n in names if n not in conf]
    if unknown:
        sys.exit(f'onbekende plugin(s): {", ".join(unknown)}. Voeg ze toe aan scripts/wp-sync.json.')

    wp = None
    if not args.dry_run:
        env = {k: os.environ.get(k, '') for k in ('WP_URL', 'WP_USER', 'WP_APP_PASSWORD')}
        missing = [k for k, v in env.items() if not v]
        if missing:
            sys.exit(f'ontbrekende instelling(en): {", ".join(missing)}. Zet ze als GitHub-secret (zie README).')
        wp = WP(env['WP_URL'].strip(), env['WP_USER'].strip(), env['WP_APP_PASSWORD'].strip())
        wp.preflight()
        wp.load_media()

    report = {'changed': 0, 'images': set()}
    cache = {}
    failed = False
    for name in names:
        cfg = conf[name]
        plugin_dir = ROOT / name
        print(f'{cfg["title"]}:')
        try:
            parent_id = 0
            if wp:
                parent = wp.find_page(cfg['parent'], 0)
                if parent is None:
                    raise RuntimeError(f'de pagina "{cfg["parent"]}" bestaat niet op de site; maak die eerst aan')
                parent_id = parent['id']
            resolver = make_resolver(plugin_dir, name, wp, cache, report)
            jobs = [('handleiding', plugin_dir / 'index.html',
                     lambda t: wp_blocks.convert_manual(t, cfg['title'], cfg['parent'], resolver))]
            cl = plugin_dir / 'changelog' / 'index.html'
            if cl.is_file():
                jobs.append(('changelog', cl, lambda t: wp_blocks.convert_changelog(t, cfg['title'], cfg['parent'])))
            for slug, src, convert in jobs:
                title, content = convert(src.read_text(encoding='utf-8'))
                if args.out:
                    out = pathlib.Path(args.out) / name
                    out.mkdir(parents=True, exist_ok=True)
                    (out / f'{slug}.html').write_text(content, encoding='utf-8')
                if wp:
                    sync_page(wp, parent_id, slug, title, content, report, slug)
                else:
                    print(f'  {slug}: omgezet ({len(content)} tekens)')
        except Exception as e:  # noqa: BLE001
            failed = True
            print(f'::error::{cfg["title"]}: {e}', file=sys.stderr)
    print(f'Klaar: {report["changed"]} pagina(\'s) geschreven, {len(report["images"])} nieuwe afbeelding(en).')
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
