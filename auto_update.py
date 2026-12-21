import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
AMAZON_TAG = "techverglei00-21"
MODEL_ID = "gemini-4-hydrogen"


def call_gemini(prompt: str, retries: int = 3, delay: int = 15, timeout: int = 120) -> str:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL_ID}:generateContent"
    payload = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.3,
                "responseMimeType": "application/json",
            },
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": GEMINI_API_KEY,
        },
        method="POST",
    )

    last_error = None
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data["candidates"][0]["content"]["parts"][0]["text"]
        except urllib.error.HTTPError as e:
            last_error = e
            if e.code in (429, 500, 503) and attempt < retries:
                print(
                    f"API-Fehler HTTP {e.code} bei Versuch {attempt}/{retries}. "
                    f"Warte {delay} Sekunden vor dem nächsten Versuch..."
                )
                time.sleep(delay)
                delay *= 2  # Pause verdoppeln: 15s -> 30s
            else:
                raise
        except (TimeoutError, urllib.error.URLError) as e:
            last_error = e
            if attempt < retries:
                print(
                    f"Netzwerk-/Timeout-Fehler ({e}) bei Versuch {attempt}/{retries}. "
                    f"Warte {delay} Sekunden vor dem nächsten Versuch..."
                )
                time.sleep(delay)
                delay *= 2
            else:
                raise

    if last_error:
        raise last_error


def slugify(text: str) -> str:
    text = text.lower().strip()
    for old, new in {"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"}.items():
        text = text.replace(old, new)
    text = re.sub(r"[^a-z0-9\-]+", "-", text)
    return re.sub(r"-{2,}", "-", text).strip("-")


def update_smartphones():
    with open("smartphones.json", "r", encoding="utf-8") as f:
        phones = json.load(f)

    existing = [f"{p.get('hersteller')} {p.get('modell')}" for p in phones]
    prompt = f"""
Du bist Hardware-Redakteur für TechVergleich24.de (Stand: Dezember 2026).
Bereits vorhandene Smartphones in der Datenbank:
{json.dumps(existing, ensure_ascii=False)}

Nenne GENAU 2 beliebte, auf dem deutschen Markt erhältliche Smartphones (z.B. von OnePlus, Motorola, Nothing, Honor, Sony, Samsung oder Google), die NOCH NICHT in der obigen Liste stehen.
Antworte als JSON-Array mit exakt diesen Feldern pro Objekt:
- "hersteller": string (z.B. "OnePlus")
- "modell": string (inkl. Speicher, z.B. "OnePlus 13 (256 GB)")
- "os": "Android" oder "iOS"
- "kategorie": "Flaggschiff", "Oberklasse" oder "Mittelklasse"
- "fokus": Array aus 1-3 Werten von ["kamera", "akku", "kompakt", "display", "leistung"]
- "preisCa": integer (realistischer Straßenpreis in Euro)
- "display": string (kurze Eckdaten)
- "kamera": string (kurze Eckdaten)
- "akku": string (mAh und Ladeleistung)
- "chip": string (Prozessor)
- "badge": string (kurzes Highlight mit passendem Emoji)
- "fazit": string (1-2 Sätze Kaufberatung)
- "vorteile": Array mit 3 kurzen Stichpunkten
- "nachteile": Array mit 2 kurzen Stichpunkten
"""
    raw = call_gemini(prompt)
    new_items = json.loads(raw)
    if not isinstance(new_items, list):
        return 0

    existing_ids = {p.get("id") for p in phones}
    added = 0
    for item in new_items[:2]:
        hersteller = str(item.get("hersteller", "")).strip()
        modell = str(item.get("modell", "")).strip()
        if not hersteller or not modell:
            continue
        item_id = slugify(f"{hersteller}-{modell.split('(')[0]}")
        if item_id in existing_ids:
            continue
        query = urllib.parse.quote_plus(f"{hersteller} {modell}")
        item["id"] = item_id
        item["amazonUrl"] = f"https://www.amazon.de/s?k={query}&tag={AMAZON_TAG}"
        phones.append(item)
        existing_ids.add(item_id)
        added += 1

    if added:
        with open("smartphones.json", "w", encoding="utf-8") as f:
            json.dump(phones, f, ensure_ascii=False, indent=2)
    print(f"Smartphones hinzugefügt: {added}")
    return added


def update_notebooks():
    with open("modelle.json", "r", encoding="utf-8") as f:
        modelle = json.load(f)

    existing_sample = [f"{m.get('hersteller')} {m.get('titel')}" for m in modelle[:40]]
    existing_ids = {m.get("id") for m in modelle}

    prompt = f"""
Du bist Hardware-Spezialist für TechVergleich24.de.
Hier ein Auszug zuletzt ergänzter Notebooks/PCs:
{json.dumps(existing_sample, ensure_ascii=False)}

Nenne GENAU 2 beliebte Notebooks oder Mini-PCs (z.B. Lenovo ThinkPad/IdeaPad, Dell XPS/Latitude, HP ProBook/EliteBook, ASUS Zenbook/VivoBook, Acer Swift/Aspire, MSI Modern/Katana), die noch nicht in der Liste stehen.
Antworte als JSON-Array mit exakt diesen Feldern pro Objekt:
- "hersteller": string (z.B. "Lenovo")
- "titel": string (Modellname, z.B. "ThinkPad T14 Gen 5")
- "kategorie": "Notebook" oder "Mini-PC"
- "standardRamGB": integer (z.B. 16)
- "maxRamGB": integer (z.B. 64)
- "slotsInfo": string (z.B. "2x DDR5 SO-DIMM Steckplätze")
- "ramTyp": string (z.B. "DDR5-5600 SO-DIMM")
- "hinweisStandard": string (1 Satz zur Werksausstattung)
- "hinweisUpgrade": string (1 Satz zur besten Aufrüst-Option)
"""
    raw = call_gemini(prompt)
    new_items = json.loads(raw)
    if not isinstance(new_items, list):
        return 0

    added = 0
    for item in new_items[:2]:
        hersteller = str(item.get("hersteller", "")).strip()
        titel = str(item.get("titel", "")).strip()
        if not hersteller or not titel:
            continue
        item_id = slugify(f"{hersteller}-{titel}")
        if item_id in existing_ids:
            continue
        item["id"] = item_id
        modelle.insert(0, item)
        existing_ids.add(item_id)
        added += 1

    if added:
        with open("modelle.json", "w", encoding="utf-8") as f:
            json.dump(modelle, f, ensure_ascii=False, indent=2)
    print(f"Notebooks/PCs hinzugefügt: {added}")
    return added


if __name__ == "__main__":
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY fehlt in den GitHub Secrets!")
    update_smartphones()
    update_notebooks()
