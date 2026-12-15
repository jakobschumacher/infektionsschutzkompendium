#!/usr/bin/env python3
"""Render static HTML from the JSON produced by extract_data.py.

Replaces the former Vite/React build. Reads public/data/*.json (unchanged
format) and writes a fully static HTML tree to _site/, using the Jinja2
templates in templates/.
"""

import json
import re
import shutil
import sys
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

BASE_URL = "/infektionsschutzkompendium"
SITE_URL = "https://jakobschumacher.github.io/infektionsschutzkompendium"

DATA_DIR = Path("public/data")
TEMPLATES_DIR = Path("templates")
PUBLIC_DIR = Path("public")
ASSETS_DIR = Path("assets")
OUTPUT_DIR = Path("_site")

VAR_PATTERN = re.compile(r"\{\{(\w+)\}\}")

CATEGORY_TITLES = {
    "erregerdaten": "Über den Erreger",
    "vorkommen": "Vorkommen",
    "zeiten": "Zeiten",
    "uebertragungswege": "Übertragungswege",
    "klinik": "Krankheitszeichen",
    "meldepflicht": "Meldepflicht",
    "andere": "Weitere Fakten",
}

VERGLEICH_SEARCH_IDS = {
    "vergleich_inkubationszeiten": "inkubationszeit",
    "vergleich_reservoir": "reservoir",
    "vergleich_uebertragungswege": "uebertragungswege",
}


def load_json(path):
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


# ---------------------------------------------------------------------------
# Disease page rendering (ports src/pages/Disease.jsx)
# ---------------------------------------------------------------------------


def resolve_variable(text, variablen):
    if not text or not variablen:
        return text

    def repl(match):
        return variablen.get(match.group(1), match.group(0))

    return VAR_PATTERN.sub(repl, text)


def infer_category(item):
    explicit_category = (item.get("kategorie") or "").strip()
    if explicit_category:
        return explicit_category

    marker = f"{item.get('id') or ''} {item.get('varname') or ''}".lower()
    if "ifsg" in marker or "meldepflicht" in marker:
        return "meldepflicht"

    return "andere"


def group_by_category(items):
    groups = {}
    for item in items or []:
        cat = infer_category(item)
        is_important = "hygkowichtig" in cat
        cat = re.sub(r"\s*hygkowichtig\s*", "", cat)
        cat = cat.replace(",", "").strip() or "andere"

        groups.setdefault(cat, []).append({**item, "isImportant": is_important})
    return groups


def get_category_title(cat):
    return CATEGORY_TITLES.get(cat, cat)


def map_section_item(item, field_name, variablen):
    if not item:
        return None

    if item.get("varname") and variablen:
        var_data = variablen.get(item["varname"])
        if var_data and var_data.get("text"):
            return {
                "title": resolve_variable(var_data.get("text"), variablen),
                "note": resolve_variable(var_data.get("beschreibung"), variablen),
            }

    if item.get(field_name):
        return {
            "title": resolve_variable(item[field_name], variablen),
            "note": resolve_variable(item.get("beschreibung"), variablen),
        }

    return None


def render_fakten_item(item, variablen):
    is_important = item.get("isImportant", False)

    if item.get("text"):
        return {
            "kind": "plain",
            "content": resolve_variable(item["text"], variablen),
            "note": None,
            "is_important": is_important,
        }

    if item.get("varname") and variablen:
        var_data = variablen.get(item["varname"])
        if var_data:
            return {
                "kind": "var",
                "content": resolve_variable(var_data.get("text"), variablen),
                "note": resolve_variable(var_data.get("beschreibung"), variablen)
                if var_data.get("beschreibung")
                else None,
                "is_important": is_important,
            }

    return None


def render_erreger_fakten(grouped, variablen):
    sections = []

    erregerdaten_items = grouped.get("erregerdaten")
    if erregerdaten_items:
        rendered = [
            render_fakten_item(item, variablen) for item in erregerdaten_items
        ]
        rendered = [item for item in rendered if item]
        if rendered:
            sections.append(
                {"title": "Fakten über den Erreger", "items": rendered}
            )

    for category, items in grouped.items():
        if category == "erregerdaten":
            continue
        rendered = [render_fakten_item(item, variablen) for item in items]
        rendered = [item for item in rendered if item]
        if rendered:
            sections.append({"title": get_category_title(category), "items": rendered})

    return sections


def build_disease_page(disease, variablen):
    grouped = group_by_category(disease.get("inhalte"))

    massnahmen_items = [
        result
        for item in (disease.get("aktionsbausteine") or [])
        if (result := map_section_item(item, "aktion", variablen))
    ]

    stichpunkte_items = [
        result
        for item in (disease.get("interview") or [])
        if (result := map_section_item(item, "question", variablen))
    ]

    link_items = [
        quelle
        for quelle in (disease.get("quellen") or [])
        if quelle.get("name") and quelle.get("webseite")
    ]

    fakten_sections = render_erreger_fakten(grouped, variablen)
    has_fakten = len(fakten_sections) > 0

    section_config = [
        section
        for section in [
            {"key": "massnahmen", "label": "Übliche Maßnahmen", "available": bool(massnahmen_items)},
            {"key": "stichpunkte", "label": "Interview-Stichpunkte", "available": bool(stichpunkte_items)},
            {"key": "fakten", "label": "Fakten", "available": has_fakten},
            {"key": "links", "label": "Links", "available": bool(link_items)},
        ]
        if section["available"]
    ]

    default_key = section_config[0]["key"] if section_config else None

    basisdaten = disease.get("basisdaten") or {}

    return {
        "disease": {
            "title": disease.get("title"),
            "bild": basisdaten.get("bild"),
            "kurzbeschreibung": basisdaten.get("kurzbeschreibung"),
        },
        "section_config": section_config,
        "default_key": default_key,
        "massnahmen_items": massnahmen_items,
        "stichpunkte_items": stichpunkte_items,
        "fakten_sections": fakten_sections,
        "link_items": link_items,
    }


# ---------------------------------------------------------------------------
# Querschnitt page rendering (ports src/pages/Querschnitt.jsx)
# ---------------------------------------------------------------------------


def build_querschnitt_page(topic, all_diseases):
    slug = topic["slug"]
    context = {"topic": topic}

    if slug == "hygko_wichtig":
        hygko_diseases = []
        for disease in all_diseases:
            facts = [
                item
                for item in (disease.get("inhalte") or [])
                if item.get("kategorie")
                and "hygkowichtig" in item["kategorie"]
                and item.get("text")
            ]
            if not facts:
                continue
            hygko_diseases.append(
                {
                    "title": disease.get("title"),
                    "facts": [
                        {"text": fact.get("text"), "quellename": fact.get("quellename")}
                        for fact in facts
                    ],
                }
            )
        context.update({"mode": "hygko_wichtig", "hygko_diseases": hygko_diseases})

    elif slug.startswith("vergleich_"):
        search_id = VERGLEICH_SEARCH_IDS.get(slug, "")
        rows = []
        for disease in all_diseases:
            items = [
                item
                for item in (disease.get("inhalte") or [])
                if item.get("id") and search_id in item["id"]
            ]
            if not items:
                continue
            rows.append(
                {
                    "title": disease.get("title"),
                    "content": ", ".join(item.get("text") or "" for item in items),
                }
            )
        context.update(
            {
                "mode": "vergleich",
                "comparison_header": topic["title"].replace("Vergleich der ", "", 1),
                "comparison_rows": rows,
            }
        )

    elif topic.get("sections"):
        context.update({"mode": "sections", "sections": topic["sections"]})

    else:
        context.update({"mode": "empty"})

    return context


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------


def write_page(env, template_name, output_path, context):
    template = env.get_template(template_name)
    html = template.render(**context)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html, encoding="utf-8")


def build_sitemap(diseases, topics):
    urls = [("/", "monthly", "1.0"), ("/about/", "yearly", "0.5")]
    urls += [(f"/katalog/{d['slug']}/", "monthly", "0.8") for d in diseases]
    urls += [(f"/querschnitt/{t['slug']}/", "monthly", "0.7") for t in topics]

    entries = "\n".join(
        f"  <url>\n"
        f"    <loc>{SITE_URL}{path}</loc>\n"
        f"    <changefreq>{changefreq}</changefreq>\n"
        f"    <priority>{priority}</priority>\n"
        f"  </url>"
        for path, changefreq, priority in urls
    )

    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{entries}\n"
        "</urlset>\n"
    )


def main():
    if OUTPUT_DIR.exists():
        shutil.rmtree(OUTPUT_DIR)
    OUTPUT_DIR.mkdir(parents=True)

    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=True,
    )
    env.globals["BASE_URL"] = BASE_URL
    env.globals["SITE_URL"] = SITE_URL

    index_data = load_json(DATA_DIR / "index.json")
    variablen = load_json(DATA_DIR / "variablen.json")
    diseases_meta = index_data["diseases"]
    topics_meta = index_data["topics"]

    all_diseases = [
        load_json(DATA_DIR / "krankheiten" / f"{d['slug']}.json") for d in diseases_meta
    ]

    # Home
    write_page(
        env,
        "home.html",
        OUTPUT_DIR / "index.html",
        {"canonical_path": "/", "diseases": diseases_meta, "topics": topics_meta},
    )

    # Static text pages
    for name in ("about", "impressum", "datenschutz"):
        write_page(
            env,
            f"{name}.html",
            OUTPUT_DIR / name / "index.html",
            {"canonical_path": f"/{name}/"},
        )

    # Disease pages
    for disease in all_diseases:
        page_context = build_disease_page(disease, variablen)
        page_context["canonical_path"] = f"/katalog/{disease['slug']}/"
        write_page(
            env,
            "disease.html",
            OUTPUT_DIR / "katalog" / disease["slug"] / "index.html",
            page_context,
        )

    # Querschnitt pages
    for topic_meta in topics_meta:
        topic = load_json(DATA_DIR / "querschnitt" / f"{topic_meta['slug']}.json")
        page_context = build_querschnitt_page(topic, all_diseases)
        page_context["canonical_path"] = f"/querschnitt/{topic['slug']}/"
        write_page(
            env,
            "querschnitt.html",
            OUTPUT_DIR / "querschnitt" / topic["slug"] / "index.html",
            page_context,
        )

    # Static assets
    assets_out = OUTPUT_DIR / "assets"
    assets_out.mkdir(parents=True, exist_ok=True)
    shutil.copy(ASSETS_DIR / "style.css", assets_out / "style.css")
    shutil.copy(ASSETS_DIR / "tabs.js", assets_out / "tabs.js")

    for name in ("favicon.ico", "logo.png", "robots.txt"):
        shutil.copy(PUBLIC_DIR / name, OUTPUT_DIR / name)

    (OUTPUT_DIR / "sitemap.xml").write_text(
        build_sitemap(diseases_meta, topics_meta), encoding="utf-8"
    )

    print(f"Generated static site in {OUTPUT_DIR}/")


if __name__ == "__main__":
    main()
