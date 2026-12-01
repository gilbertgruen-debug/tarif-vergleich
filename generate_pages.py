import json
import os
import re
import urllib.parse
import urllib.request
from datetime import date

# ==========================================
# KONFIGURATION
# ==========================================
DOMAIN = "https://techvergleich24.de"
AMAZON_TAG = "techverglei00-21"
INDEXNOW_KEY = "0bfe80c8a0c84699bfcf904f5d4936a2"
INPUT_JSON = "modelle.json"
OUTPUT_DIR = "modelle"          # Unterordner für saubere URLs: /modelle/upgrade-lenovo-legion-5-15.html
MAX_SEITEN = 150                # Startwert: 150 beliebte Modelle (später schrittweise auf 300/500 erhöhen)
SEND_INDEXNOW = True            # True = meldet alle neuen URLs am Ende automatisch an Bing

# Feste Haupt- und Ratgeberseiten für die sitemap.xml
STATISCHE_SEITEN = [
    {"loc": f"{DOMAIN}/", "priority": "1.0", "changefreq": "weekly"},
    {"loc": f"{DOMAIN}/berater.html", "priority": "0.9", "changefreq": "weekly"},
    {"loc": f"{DOMAIN}/gpu-berater.html", "priority": "0.9", "changefreq": "weekly"},
    {"loc": f"{DOMAIN}/ssd-berater.html", "priority": "0.9", "changefreq": "weekly"},
    {"loc": f"{DOMAIN}/ratgeber-optiplex-gaming.html", "priority": "0.8", "changefreq": "monthly"},
    {"loc": f"{DOMAIN}/ratgeber-laptop-aufruesten.html", "priority": "0.8", "changefreq": "monthly"},
    {"loc": f"{DOMAIN}/ratgeber-ddr4-ddr5.html", "priority": "0.8", "changefreq": "monthly"},
    {"loc": f"{DOMAIN}/ratgeber-ps5-ssd.html", "priority": "0.8", "changefreq": "monthly"},
]


def slugify(text: str) -> str:
    text = text.lower().strip()
    replacements = {"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"}
    for old, new in replacements.items():
        text = text.replace(old, new)
    text = re.sub(r"[^a-z0-9\-]+", "-", text)
    text = re.sub(r"-{2,}", "-", text).strip("-")
    return text


def escape_html(text: str) -> str:
    if not text:
        return ""
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def amazon_search_url(query: str) -> str:
    encoded = urllib.parse.quote_plus(query)
    return f"https://www.amazon.de/s?k={encoded}&tag={AMAZON_TAG}"


def is_notebook(kategorie: str) -> bool:
    if not kategorie:
        return True
    k = kategorie.lower()
    return any(word in k for word in ["notebook", "laptop", "ultrabook"])


def build_html(modell: dict, filename: str) -> str:
    hersteller = modell.get("hersteller", "").strip()
    titel = modell.get("titel", "").strip()
    full_name = f"{hersteller} {titel}".strip()
    kategorie = modell.get("kategorie", "Notebook").strip()
    std_ram = modell.get("standardRamGB", 8)
    max_ram = modell.get("maxRamGB", 16)
    slots_info = modell.get("slotsInfo", "Steckplätze prüfen")
    ram_typ = modell.get("ramTyp", "DDR4 / DDR5")
    hinweis_std = modell.get("hinweisStandard", "")
    hinweis_upg = modell.get("hinweisUpgrade", "")
    varianten = modell.get("varianten", [])

    notebook = is_notebook(kategorie)
    verloetet = max_ram <= std_ram and ("0 steckplätze" in slots_info.lower() or "verlötet" in ram_typ.lower())

    canonical_url = f"{DOMAIN}/{OUTPUT_DIR}/{filename}"

    # Kompakten SEO-Titel (< 65 Zeichen) bauen
    short_title = f"{full_name}: RAM & SSD aufrüsten | TechVergleich24"
    if len(short_title) > 65:
        short_title = f"{hersteller} {titel[:32].strip()}: RAM & SSD Upgrade"
    if len(short_title) > 65:
        short_title = f"{full_name[:42].strip()} RAM & SSD Upgrade"

    # Meta-Description (120–155 Zeichen)
    if verloetet:
        meta_desc = (
            f"{full_name} aufrüsten: Arbeitsspeicher ({ram_typ}) ist verlötet (max. {max_ram} GB). "
            f"Alle Infos zu Slots, M.2 NVMe SSD-Upgrade & Kompatibilität."
        )
    else:
        meta_desc = (
            f"{full_name} RAM & SSD aufrüsten: Bis zu {max_ram} GB {ram_typ} ({slots_info}) "
            f"sowie passende M.2 2280 NVMe SSDs im Kompatibilitäts-Check."
        )
    meta_desc = meta_desc[:158]

    # Amazon-Suchanfragen generieren
    formfaktor_ram = "SO-DIMM Laptop" if notebook else "DIMM Desktop"
    ram_gen = "DDR5" if "ddr5" in ram_typ.lower() else "DDR4"
    ziel_ram = 32 if max_ram >= 32 else max_ram
    ram_query = f"{ziel_ram}GB {ram_gen} {formfaktor_ram} RAM"
    ssd_query = "2TB M.2 2280 NVMe SSD ohne Kühlkörper" if notebook else "2TB M.2 2280 NVMe PCIe 4.0 SSD"

    ram_link = amazon_search_url(ram_query)
    ssd_link = amazon_search_url(ssd_query)

    # Varianten-HTML
    varianten_html = ""
    if varianten:
        items = "".join(
            f'<li class="flex justify-between py-1.5 border-b border-gray-100 last:border-b-0">'
            f'<span>{escape_html(v.get("label", "Ausstattung"))}</span>'
            f'<strong class="text-slate-900">{escape_html(v.get("standardRamGB", std_ram))} GB ab Werk</strong></li>'
            for v in varianten
        )
        varianten_html = f"""
        <div class="bg-slate-50 border border-slate-200 rounded-xl p-4 space-y-2">
          <h2 class="text-sm font-bold text-slate-900">Bekannte Werks-Konfigurationen ({escape_html(full_name)})</h2>
          <ul class="text-xs text-slate-700">{items}</ul>
        </div>
        """

    # RAM-Kasten (verlötet vs. aufrüstbar)
    if verloetet:
        ram_status_box = f"""
        <div class="bg-amber-50 border-2 border-amber-300 rounded-xl p-5 space-y-2">
          <span class="inline-block bg-amber-200 text-amber-950 text-xs font-bold uppercase px-2.5 py-0.5 rounded-full">⚠️ Wichtiger Hardware-Hinweis</span>
          <h2 class="text-base font-bold text-gray-900">Arbeitsspeicher beim {escape_html(full_name)} nicht erweiterbar</h2>
          <p class="text-xs text-gray-700 leading-relaxed">{escape_html(hinweis_std)} {escape_html(hinweis_upg)}</p>
          <p class="text-xs text-gray-700"><strong>Tipp:</strong> Eine Speichererweiterung über eine schnelle <strong>M.2 2280 NVMe SSD</strong> oder externe USB-C SSD ist dennoch problemlos möglich.</p>
        </div>
        """
    else:
        ram_status_box = f"""
        <div class="bg-emerald-50 border-2 border-emerald-500 rounded-xl p-5 space-y-3">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <span class="bg-emerald-600 text-white text-xs font-bold uppercase px-2.5 py-0.5 rounded-full">✅ RAM-Upgrade möglich (bis {max_ram} GB)</span>
            <span class="text-xs font-bold text-emerald-900">{escape_html(ram_typ)}</span>
          </div>
          <p class="text-xs text-gray-700 leading-relaxed"><strong>Werks-Ausstattung:</strong> {escape_html(hinweis_std)}<br><strong>Upgrade-Empfehlung:</strong> {escape_html(hinweis_upg)}</p>
          <a href="{ram_link}" target="_blank" rel="nofollow sponsored noopener noreferrer" class="block w-full text-center bg-amber-500 hover:bg-amber-600 text-white font-bold py-2.5 px-4 rounded-lg transition shadow-sm text-xs md:text-sm">
            Passenden {ziel_ram} GB {ram_gen} Arbeitsspeicher bei Amazon prüfen *
          </a>
        </div>
        """

    ssd_hinweis = (
        "Achte im Notebook unbedingt auf eine <strong>flache M.2 2280 NVMe SSD ohne vormontierten Kühlkörper</strong>, damit die Bodenplatte spannungsfrei schließt."
        if notebook
        else "Das System unterstützt schnelle <strong>M.2 2280 PCIe NVMe SSDs</strong> zur Speichererweiterung für Spiele und Programme."
    )

    faq_ram_answer = (
        f"Nein, beim {full_name} ist der Arbeitsspeicher ({ram_typ}) fest auf der Hauptplatine verlötet ({slots_info}). Maximal sind ab Werk {max_ram} GB möglich."
        if verloetet
        else f"Ja, das {full_name} lässt sich auf bis zu {max_ram} GB {ram_typ} aufrüsten ({slots_info})."
    )

    schema_json = json.dumps(
        {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "TechArticle",
                    "headline": f"{full_name}: RAM & SSD aufrüsten – Kompatibilität & Upgrade-Guide",
                    "description": meta_desc,
                    "inLanguage": "de",
                    "author": {"@type": "Organization", "name": "TechVergleich24"},
                    "publisher": {"@type": "Organization", "name": "TechVergleich24", "url": f"{DOMAIN}/"},
                    "mainEntityOfPage": {"@type": "WebPage", "@id": canonical_url},
                },
                {
                    "@type": "FAQPage",
                    "mainEntity": [
                        {
                            "@type": "Question",
                            "name": f"Wie viel RAM unterstützt das {full_name} maximal?",
                            "acceptedAnswer": {"@type": "Answer", "text": faq_ram_answer},
                        },
                        {
                            "@type": "Question",
                            "name": f"Welche SSD passt in das {full_name}?",
                            "acceptedAnswer": {
                                "@type": "Answer",
                                "text": f"Für das {full_name} eignen sich M.2 2280 PCIe NVMe SSDs (PCIe 3.0 und PCIe 4.0 sind abwärtskompatibel). Im Laptop sollten flache SSDs ohne dicken Kühlkörper gewählt werden.",
                            },
                        },
                    ],
                },
            ],
        },
        ensure_ascii=False,
        indent=2,
    )

    return f"""<!DOCTYPE html>
<html lang="de">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{escape_html(short_title)}</title>
  <meta name="description" content="{escape_html(meta_desc)}">
  <meta name="robots" content="index, follow">
  <link rel="canonical" href="{canonical_url}">

  <meta property="og:type" content="article">
  <meta property="og:locale" content="de_DE">
  <meta property="og:site_name" content="TechVergleich24">
  <meta property="og:title" content="{escape_html(short_title)}">
  <meta property="og:description" content="{escape_html(meta_desc)}">
  <meta property="og:url" content="{canonical_url}">

  <script type="application/ld+json">
{schema_json}
  </script>
  <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="bg-gray-100 text-gray-800 min-h-screen flex flex-col">

  <header class="bg-slate-900 text-white py-5 px-4 shadow">
    <div class="max-w-4xl mx-auto flex flex-wrap justify-between items-center gap-3">
      <a href="../" class="text-xl font-bold tracking-tight hover:text-emerald-400 transition">TechVergleich24</a>
      <nav aria-label="Hauptnavigation" class="flex items-center gap-2 text-sm">
        <a href="../berater.html" class="bg-emerald-700 hover:bg-emerald-600 px-3 py-1.5 rounded font-semibold transition">⚡ RAM-Berater</a>
        <a href="../ssd-berater.html" class="bg-slate-800 hover:bg-slate-700 px-3 py-1.5 rounded transition">💾 SSD-Berater</a>
        <a href="../gpu-berater.html" class="bg-slate-800 hover:bg-slate-700 px-3 py-1.5 rounded transition">🎮 GPU-Berater</a>
        <a href="../" class="bg-slate-800 hover:bg-slate-700 px-3 py-1.5 rounded transition">← Übersicht</a>
      </nav>
    </div>
  </header>

  <main class="max-w-3xl mx-auto px-4 py-8 flex-grow w-full space-y-6">

    <nav aria-label="Breadcrumb" class="text-xs text-gray-500 flex flex-wrap gap-1.5">
      <a href="../" class="hover:text-emerald-700">Startseite</a>
      <span>/</span>
      <a href="../berater.html" class="hover:text-emerald-700">Hardware-Berater</a>
      <span>/</span>
      <span class="text-gray-800 font-semibold">{escape_html(full_name)}</span>
    </nav>

    <article class="bg-white p-6 md:p-8 rounded-xl shadow-md border space-y-6">
      <div class="space-y-2">
        <span class="inline-block bg-slate-100 text-slate-800 text-xs font-bold uppercase px-3 py-1 rounded-full">{escape_html(hersteller)} · {escape_html(kategorie)}</span>
        <h1 class="text-2xl md:text-3xl font-extrabold text-gray-900">{escape_html(full_name)}: RAM &amp; SSD aufrüsten</h1>
        <p class="text-sm text-gray-600">Alle technischen Daten zu Arbeitsspeicher-Steckplätzen, maximaler Kapazität und passender M.2 NVMe SSD-Erweiterung im Überblick.</p>
      </div>

      <!-- Technische Eckdaten -->
      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
        <div class="bg-slate-50 p-4 rounded-lg border border-slate-200">
          <span class="text-xs text-gray-500 uppercase font-bold">Arbeitsspeicher-Typ</span>
          <div class="text-base font-extrabold text-slate-900 mt-0.5">{escape_html(ram_typ)}</div>
        </div>
        <div class="bg-slate-50 p-4 rounded-lg border border-slate-200">
          <span class="text-xs text-gray-500 uppercase font-bold">Maximaler RAM</span>
          <div class="text-base font-extrabold text-emerald-700 mt-0.5">Bis zu {max_ram} GB</div>
        </div>
        <div class="bg-slate-50 p-4 rounded-lg border border-slate-200 sm:col-span-2">
          <span class="text-xs text-gray-500 uppercase font-bold">Steckplätze &amp; Ausbau-Info</span>
          <div class="text-sm font-bold text-slate-900 mt-0.5">{escape_html(slots_info)}</div>
        </div>
      </div>

      {ram_status_box}

      {varianten_html}

      <!-- SSD-Erweiterung -->
      <div class="bg-white border-2 border-slate-200 rounded-xl p-5 space-y-3">
        <div class="flex flex-wrap items-center justify-between gap-2">
          <span class="bg-blue-100 text-blue-900 text-xs font-bold uppercase px-2.5 py-0.5 rounded-full">💾 Speicherplatz erweitern</span>
          <span class="text-xs font-bold text-slate-700">M.2 2280 NVMe (PCIe 4.0 / 3.0)</span>
        </div>
        <h2 class="text-base font-bold text-gray-900">Passende M.2 NVMe SSD für das {escape_html(full_name)}</h2>
        <p class="text-xs text-gray-700 leading-relaxed">{ssd_hinweis}</p>
        <a href="{ssd_link}" target="_blank" rel="nofollow sponsored noopener noreferrer" class="block w-full text-center bg-slate-900 hover:bg-slate-800 text-white font-bold py-2.5 px-4 rounded-lg transition shadow-sm text-xs md:text-sm">
          Passende M.2 2280 NVMe SSDs bei Amazon prüfen *
        </a>
      </div>

      <!-- Interaktiver Rechner-Hinweis -->
      <div class="bg-slate-50 border border-slate-200 rounded-xl p-4 flex flex-col sm:flex-row items-center justify-between gap-3">
        <p class="text-xs text-slate-700">Du willst deine exakte Start-Kapazität (8 GB, 16 GB oder 32 GB) interaktiv durchrechnen?</p>
        <a href="../berater.html" class="shrink-0 bg-emerald-700 hover:bg-emerald-600 text-white font-bold text-xs px-4 py-2.5 rounded-lg transition">
          Zum interaktiven RAM-Rechner →
        </a>
      </div>
    </article>

    <!-- FAQ -->
    <section class="bg-white p-6 md:p-8 rounded-xl shadow-sm border space-y-4">
      <h2 class="text-lg font-bold text-gray-900">Häufige Fragen zum {escape_html(full_name)}</h2>
      <div class="space-y-3 text-xs text-gray-600 leading-relaxed">
        <div class="border-b border-gray-100 pb-3">
          <h3 class="font-bold text-sm text-gray-900 mb-1">Wie viel RAM unterstützt das {escape_html(full_name)} maximal?</h3>
          <p>{escape_html(faq_ram_answer)}</p>
        </div>
        <div>
          <h3 class="font-bold text-sm text-gray-900 mb-1">Welche SSD passt in das {escape_html(full_name)}?</h3>
          <p>Für das {escape_html(full_name)} eignen sich M.2 2280 PCIe NVMe SSDs (PCIe 3.0 und PCIe 4.0 sind abwärtskompatibel). Im Laptop sollten flache SSDs ohne dicken Kühlkörper gewählt werden.</p>
        </div>
      </div>
    </section>

  </main>

  <footer class="bg-gray-900 text-gray-400 py-6 px-4 text-xs text-center border-t border-gray-800 space-y-2">
    <p>* Als Amazon-Partner verdiene ich an qualifizierten Verkäufen. Für dich entstehen keine Mehrkosten.</p>
    <div class="flex flex-wrap justify-center gap-4">
      <a href="../" class="hover:text-white">Startseite</a>
      <span>·</span>
      <a href="../berater.html" class="hover:text-white">RAM-Berater</a>
      <span>·</span>
      <a href="../ssd-berater.html" class="hover:text-white">SSD-Berater</a>
      <span>·</span>
      <a href="../gpu-berater.html" class="hover:text-white">GPU-Berater</a>
      <span>·</span>
      <a href="../impressum.html" class="hover:text-white">Impressum &amp; Datenschutz</a>
    </div>
  </footer>

</body>
</html>
"""


def write_sitemap(all_urls: list):
    today = date.today().isoformat()
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for entry in all_urls:
        lines.append("  <url>")
        lines.append(f'    <loc>{entry["loc"]}</loc>')
        lines.append(f"    <lastmod>{today}</lastmod>")
        lines.append(f'    <changefreq>{entry["changefreq"]}</changefreq>')
        lines.append(f'    <priority>{entry["priority"]}</priority>')
        lines.append("  </url>")
    lines.append("</urlset>")

    with open("sitemap.xml", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"sitemap.xml mit {len(all_urls)} URLs aktualisiert.")


def submit_indexnow(urls: list):
    if not urls:
        return
    payload = json.dumps(
        {
            "host": "techvergleich24.de",
            "key": INDEXNOW_KEY,
            "keyLocation": f"{DOMAIN}/{INDEXNOW_KEY}.txt",
            "urlList": urls,
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        "https://api.indexnow.org/indexnow",
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            print(f"IndexNow erfolgreich gesendet (HTTP {resp.status}) für {len(urls)} URLs.")
    except Exception as e:
        print(f"IndexNow Hinweis (kann nach dem GitHub-Upload erneut ausgeführt werden): {e}")


def main():
    if not os.path.exists(INPUT_JSON):
        print(f"Fehler: {INPUT_JSON} nicht im aktuellen Ordner gefunden.")
        return

    with open(INPUT_JSON, "r", encoding="utf-8") as f:
        modelle = json.load(f)

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    sitemap_entries = list(STATISCHE_SEITEN)
    generated_urls = []
    seen_filenames = set()

    auswahl = modelle[:MAX_SEITEN]
    for m in auswahl:
        raw_id = m.get("id") or f"{m.get('hersteller', '')}-{m.get('titel', '')}"
        slug = slugify(raw_id)
        if not slug:
            continue
        filename = f"upgrade-{slug}.html"
        if filename in seen_filenames:
            continue
        seen_filenames.add(filename)

        filepath = os.path.join(OUTPUT_DIR, filename)
        html_content = build_html(m, filename)
        with open(filepath, "w", encoding="utf-8") as out:
            out.write(html_content)

        full_url = f"{DOMAIN}/{OUTPUT_DIR}/{filename}"
        generated_urls.append(full_url)
        sitemap_entries.append(
            {"loc": full_url, "priority": "0.7", "changefreq": "monthly"}
        )

    write_sitemap(sitemap_entries)
    print(f"Fertig! {len(generated_urls)} Modell-Seiten im Ordner '{OUTPUT_DIR}/' erstellt.")

    # Optional: IndexNow erst senden, nachdem die Dateien auf GitHub hochgeladen wurden
    if SEND_INDEXNOW and generated_urls:
        print("Tipp: Lade zuerst den Ordner 'modelle/' und 'sitemap.xml' auf GitHub hoch, bevor du IndexNow sendest.")


if __name__ == "__main__":
    main()