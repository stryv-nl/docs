# STRYV docs

Handleidingen en changelogs van de WordPress-plugins van STRYV, gepubliceerd via GitHub Pages op https://stryv-nl.github.io/docs/.

| Plugin | Handleiding | Changelog |
| --- | --- | --- |
| Consenti | [consenti/](https://stryv-nl.github.io/docs/consenti/) | [changelog](https://stryv-nl.github.io/docs/consenti/changelog/) |
| Next-Gen Images | [next-gen-images/](https://stryv-nl.github.io/docs/next-gen-images/) | [changelog](https://stryv-nl.github.io/docs/next-gen-images/changelog/) |
| Stayplan | [stayplan/](https://stryv-nl.github.io/docs/stayplan/) | [changelog](https://stryv-nl.github.io/docs/stayplan/changelog/) |
| RankPilot Pro | [rankpilot-pro/](https://stryv-nl.github.io/docs/rankpilot-pro/) | [changelog](https://stryv-nl.github.io/docs/rankpilot-pro/changelog/) |

## Handleidingen op stryv.nl

De handleidingen en changelogs staan ook op stryv.nl, onder de pluginpagina (bijvoorbeeld `/rankpilot-pro/handleiding/` en `/rankpilot-pro/changelog/`). Dat gaat vanzelf:

1. Bij elke push naar `main` die een handleiding, changelog of schermafdruk wijzigt, zet de GitHub Action *Handleidingen-pakket voor stryv.nl* alles om naar WordPress-blokken in de map `wp/` en legt die vast in de repo. GitHub Pages publiceert ze op `https://stryv-nl.github.io/docs/wp/`.
2. Het thema op stryv.nl (vanaf 1.9.0) haalt dat pakket dagelijks op en maakt of werkt de pagina's bij. Direct bijwerken kan onder **Extra › Handleidingen › Nu bijwerken**. Er zijn geen secrets of wachtwoorden nodig.

Een plugin-update verwerk je dus zo: pas `<plugin>/index.html` aan (nieuwe schermafdrukken in `<plugin>/img/`), werk de changelog bij met `scripts/changelog.py`, commit en push. Binnen een dag staat het op de site, of direct na een klik op de knop.

- Pas de pagina's op de site niet aan in de editor: de volgende wijziging hier overschrijft dat. De map `wp/` wordt gegenereerd; wijzig die niet met de hand.
- Alleen deze onderdelen worden omgezet: koppen, alinea's, lijsten, `figure.shot`, `.callout` (`warn`, `tip`), `.table-wrap`, `.cards`, `.tls`, `details` en `pre`. Iets anders geeft een foutmelding in de Action, zodat er niets verkeerds op de site komt.
- Links naar privé-pluginrepo's (`github.com/stryv-nl/wp-…`) worden bij het omzetten verwijderd; de plugins zijn alleen voor klanten.
- Lokaal proberen: `pip install beautifulsoup4` en dan `python3 scripts/wp-bundle.py`.
- Een nieuwe plugin zet je in `scripts/wp-sync.json` (titel en slug van de pluginpagina op stryv.nl). Die pluginpagina moet op de site bestaan; `handleiding` en `changelog` maakt het thema zelf aan.
- Werkt het pakket niet bij na een push? Controleer of de Action geslaagd is en of de commit "Handleidingen-pakket bijgewerkt" op `main` staat. Lukt dat niet, draai dan lokaal `python3 scripts/wp-bundle.py` en commit `wp/`.

### Rechtstreeks naar de site schrijven (alleen als reserve)

`scripts/wp-sync.py` schrijft de pagina's via de WordPress-REST-API met een applicatiewachtwoord (`WP_URL`, `WP_USER`, `WP_APP_PASSWORD`). Het is niet meer in een workflow opgenomen omdat de host te veel verzoeken in korte tijd weigerde (429). Handig als je ooit één pagina direct wilt zetten: `python3 scripts/wp-sync.py rankpilot-pro`.

## Changelog bijwerken

De changelog wordt gemaakt uit `CHANGELOG.md` in de pluginrepo:

```
python3 scripts/changelog.py                # Next-Gen Images
python3 scripts/changelog.py rankpilot-pro  # RankPilot Pro
python3 scripts/changelog.py stayplan ../wp-stayplan/CHANGELOG.md  # Stayplan (repo is privé: geef het pad mee)
```

Commit daarna `<plugin>/changelog/index.html`.

## Stijl

De handleiding van RankPilot Pro gebruikt `assets/stryv-ds.css`, in het STRYV Plugin Design System (Calimate-koppen, inktzwarte kop, violet accent, limoenknoppen). Schermafdrukken staan in `<plugin>/img/` als WebP.

## Nieuwe plugin toevoegen

Maak een map `<plugin>/` met `index.html` (handleiding) en eventueel `changelog/index.html`, voeg een kaart toe op `index.html` en zet de plugin in `scripts/wp-sync.json` (titel en de slug van de pluginpagina op stryv.nl), zodat de handleiding ook op de site verschijnt. Voeg de plugin ook toe aan `scripts/changelog.py`.
