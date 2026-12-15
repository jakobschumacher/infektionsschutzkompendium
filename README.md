# Infektionsschutzkompendium

Webanwendung fuer Gesundheitsaemter mit Leitfadeninhalten zu meldepflichtigen Erkrankungen.

Live: https://jakobschumacher.github.io/infektionsschutzkompendium

## Projektstruktur

- `templates/`: Jinja2-Templates fuer die statischen HTML-Seiten
- `assets/`: Checked-in CSS/JS, das unveraendert nach `_site/assets/` kopiert wird
- `_katalog/`: Quellinhalte pro Krankheit (Markdown + YAML Frontmatter)
- `_querschnitt/`: Quellinhalte fuer Querschnittsthemen
- `_data/variablen.yml`: Wiederverwendbare Textbausteine
- `public/data/`: Generierte JSON-Dateien (Zwischenschritt zwischen Inhalten und HTML)
- `extract_data.py`: Generator von Markdown/YAML nach JSON
- `validate_data.py`: Datenvalidierung (Slug, varname-Referenzen, renderbare Inhalte)
- `generate_html.py`: Generator von JSON nach statischem HTML (`_site/`)
- `check_links.py`: Prueft, dass alle internen Links im generierten HTML aufloesen
- `_site/`: Generiertes statisches Ergebnis (Build-Artefakt, nicht committen)

## Quelle der Wahrheit

Die Inhalte werden in `_katalog`, `_querschnitt` und `_data/variablen.yml` gepflegt.
`public/data/*` ist ein Build-Artefakt und wird aus diesen Quellen erzeugt.

## Lokale Entwicklung

```bash
uv venv && uv pip install -r requirements.txt --python .venv/bin/python
.venv/bin/python extract_data.py
.venv/bin/python validate_data.py
.venv/bin/python generate_html.py
.venv/bin/python -m http.server 8000 --directory _site
```

(Oder klassisch ohne `uv`: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`.)

## Datenpipeline

```bash
.venv/bin/python extract_data.py
.venv/bin/python validate_data.py
```

1. `extract_data.py` (JSON neu erzeugen)
2. `validate_data.py` (Konsistenz pruefen)

Die Validierung bricht bei harten Fehlern (z. B. unbekannte `varname`) mit Exit-Code `1` ab.

## Build

```bash
.venv/bin/python generate_html.py
.venv/bin/python check_links.py
```

Erzeugt das statische HTML in `_site/` aus `public/data/*` (setzt voraus, dass `extract_data.py`
und `validate_data.py` bereits gelaufen sind) und prueft anschliessend, dass alle internen Links
auf vorhandene Dateien zeigen.

## Beitrag leisten

1. Inhalte in `_katalog`, `_querschnitt` oder `_data/variablen.yml` anpassen
2. `extract_data.py` und `validate_data.py` ausfuehren
3. `generate_html.py` und `check_links.py` ausfuehren
4. Aenderungen committen und Pull Request erstellen

## Sicherheit und Wartung

- Dependabot prueft monatlich auf Abhaengigkeits-Updates fuer `pip` (Jinja2/PyYAML) und
  `github-actions` und oeffnet dafuer Pull Requests (`.github/dependabot.yml`).
- Jeder Pull Request und jeder Push auf `main` durchlaeuft einen Build-Check
  (`.github/workflows/build-check.yml`); nur bei gruenem Check mergen.
- Push auf `main` loest zusaetzlich den Deploy-Workflow aus
  (`.github/workflows/deploy.yml`), der die Seite automatisch auf GitHub Pages veroeffentlicht.
