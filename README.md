# STRYV docs

Handleidingen en changelogs van de WordPress-plugins van STRYV, gepubliceerd via GitHub Pages op https://stryv-nl.github.io/docs/.

| Plugin | Handleiding | Changelog |
| --- | --- | --- |
| Next-Gen Images | [next-gen-images/](https://stryv-nl.github.io/docs/next-gen-images/) | [changelog](https://stryv-nl.github.io/docs/next-gen-images/changelog/) |
| RankPilot Pro | [rankpilot-pro/](https://stryv-nl.github.io/docs/rankpilot-pro/) | [changelog](https://stryv-nl.github.io/docs/rankpilot-pro/changelog/) |

## Handleidingen op stryv.nl

De handleidingen en changelogs staan ook op stryv.nl, onder de pluginpagina (bijvoorbeeld `/rankpilot-pro/handleiding/` en `/rankpilot-pro/changelog/`). Die pagina's worden **automatisch** bijgewerkt: bij elke push naar `main` die een handleiding, changelog of schermafdruk wijzigt, schrijft de GitHub Action *Handleidingen naar stryv.nl* ze via de WordPress-API naar de site.

Een plugin-update met wijzigingen verwerk je dus zo: pas `<plugin>/index.html` aan (en zet nieuwe schermafdrukken in `<plugin>/img/`), werk de changelog bij met `scripts/changelog.py`, commit en push. De site volgt binnen een minuut.

- De pagina's op de site worden bij elke run volledig vervangen. Pas een handleiding dus aan in deze repo, nooit in de WordPress-editor.
- Alleen deze onderdelen worden omgezet: koppen, alinea's, lijsten, `figure.shot`, `.callout` (`warn`, `tip`), `.table-wrap`, `.cards`, `.tls`, `details` en `pre`. Iets anders geeft een foutmelding in de Action, zodat er niets verkeerds op de site komt.
- Links naar privé-pluginrepo's (`github.com/stryv-nl/wp-…`) worden bij het omzetten verwijderd; de plugins zijn alleen voor klanten.
- Handmatig starten: tabblad Actions › *Handleidingen naar stryv.nl* › Run workflow (optioneel met een plugin). Lokaal proberen kan met `python3 scripts/wp-sync.py --dry-run --out /tmp/uitvoer` (vereist `pip install beautifulsoup4 requests`).

### Eenmalig instellen

Geeft de Action 'Inloggen mislukt' terwijl gebruikersnaam en wachtwoord kloppen, dan geeft de host de `Authorization`-header niet door. Zet dan bovenaan het `.htaccess`-bestand van stryv.nl, vóór `# BEGIN WordPress`:
`RewriteEngine On` en `RewriteRule .* - [E=HTTP_AUTHORIZATION:%{HTTP:Authorization}]`.


1. Maak op stryv.nl een gebruiker met de rol Redacteur of Beheerder voor de sync (Gebruikers › Nieuwe gebruiker) en maak onder *Gebruikers › Profiel › Applicatiewachtwoorden* een wachtwoord aan.
2. Zet in deze repo onder *Settings › Secrets and variables › Actions* drie secrets: `WP_URL` (`https://www.stryv.nl`), `WP_USER` (de gebruikersnaam) en `WP_APP_PASSWORD` (het applicatiewachtwoord).
3. De pluginpagina (`rankpilot-pro`, `next-gen-images`) moet op de site bestaan; de thema-versie maakt die zelf aan. De subpagina's `handleiding` en `changelog` maakt de Action zelf aan of vervangt ze.

## Changelog bijwerken

De changelog wordt gemaakt uit `CHANGELOG.md` in de pluginrepo:

```
python3 scripts/changelog.py                # Next-Gen Images
python3 scripts/changelog.py rankpilot-pro  # RankPilot Pro
```

Commit daarna `<plugin>/changelog/index.html`.

## Stijl

De handleiding van RankPilot Pro gebruikt `assets/stryv-ds.css`, in het STRYV Plugin Design System (Calimate-koppen, inktzwarte kop, violet accent, limoenknoppen). Schermafdrukken staan in `<plugin>/img/` als WebP.

## Nieuwe plugin toevoegen

Maak een map `<plugin>/` met `index.html` (handleiding) en eventueel `changelog/index.html`, voeg een kaart toe op `index.html` en zet de plugin in `scripts/wp-sync.json` (titel en de slug van de pluginpagina op stryv.nl), zodat de handleiding ook op de site verschijnt. Voeg de plugin ook toe aan `scripts/changelog.py`.
