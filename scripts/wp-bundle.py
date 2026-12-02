#!/usr/bin/env python3
"""Maakt het pakket dat stryv.nl ophaalt: handleidingen en changelogs als WordPress-blokmarkup.

Uitvoer in wp/ (wordt via GitHub Pages gepubliceerd op https://stryv-nl.github.io/docs/wp/):
  wp/manifest.json                    overzicht met titels, bestanden en een hash per pagina
  wp/<plugin>/handleiding.html        blokmarkup van <plugin>/index.html
  wp/<plugin>/changelog.html          blokmarkup van <plugin>/changelog/index.html
  wp/img/<plugin>-<naam>-<hash>.<ext> schermafdrukken (hash in de naam: gewijzigd = nieuw bestand)

In de blokmarkup staan afbeeldingen als stryv-img://<bestandsnaam>; het thema op stryv.nl
zet ze om naar bestanden in de mediabibliotheek.

Gebruik:  python3 scripts/wp-bundle.py
"""
import hashlib
import json
import pathlib
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import wp_blocks  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / 'wp'


def main():
    conf = json.loads((ROOT / 'scripts' / 'wp-sync.json').read_text(encoding='utf-8'))['plugins']
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / 'img').mkdir(parents=True)

    manifest = {'version': 1, 'plugins': {}}
    for name, cfg in conf.items():
        plugin_dir = ROOT / name
        used = []

        def resolve(src, alt, plugin_dir=plugin_dir, name=name, used=used):
            path = (plugin_dir / src).resolve()
            if not str(path).startswith(str(ROOT)) or not path.is_file():
                raise FileNotFoundError(f'afbeelding niet gevonden: {src}')
            data = path.read_bytes()
            fname = f'{name}-{path.stem}-{hashlib.sha1(data).hexdigest()[:8]}{path.suffix}'
            (OUT / 'img' / fname).write_bytes(data)
            if fname not in used:
                used.append(fname)
            return {'url': f'stryv-img://{fname}', 'id': 0}

        pages = {}
        jobs = [('handleiding', plugin_dir / 'index.html',
                 lambda t: wp_blocks.convert_manual(t, cfg['title'], cfg['parent'], resolve))]
        cl = plugin_dir / 'changelog' / 'index.html'
        if cl.is_file():
            jobs.append(('changelog', cl, lambda t: wp_blocks.convert_changelog(t, cfg['title'], cfg['parent'])))
        for slug, src, convert in jobs:
            title, content = convert(src.read_text(encoding='utf-8'))
            (OUT / name).mkdir(exist_ok=True)
            (OUT / name / f'{slug}.html').write_text(content, encoding='utf-8')
            pages[slug] = {'title': title, 'file': f'{name}/{slug}.html',
                           'hash': hashlib.sha1(content.encode('utf-8')).hexdigest()}
            print(f'{name}/{slug}: {len(content)} tekens')
        manifest['plugins'][name] = {'title': cfg['title'], 'parent': cfg['parent'],
                                     'pages': pages, 'images': used}

    (OUT / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'Klaar: {sum(len(p["pages"]) for p in manifest["plugins"].values())} pagina(\'s), '
          f'{len(list((OUT / "img").iterdir()))} afbeelding(en) in {OUT.relative_to(ROOT)}/')


if __name__ == '__main__':
    main()
