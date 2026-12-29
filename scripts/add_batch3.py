#!/usr/bin/env python3
"""Append the batch-3 cards (13 backlog images) to cards.json.

Identities were matched visually against each TCGGO card image. Prices come from the
public TCGGO card pages saved in data/tcggo/web-batch3.json (no API key available).
Idempotent: cards already present are left alone.
"""
import json, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
EVIDENCE = json.loads((ROOT / "data" / "tcggo" / "web-batch3.json").read_text(encoding="utf-8"))

MEP = "Mega Evolution Black Star Promos"
C30 = "30th Celebration"
# image sequence, TCGGO page, name, set, number, language, rarity
PICKS = [
    ("0001", "pokemon/mep-black-star-promos/espeon-ex-1", "Espeon ex", MEP, "108", "English", "Promo"),
    ("0002", "pokemon/mep-black-star-promos/ditto-23", "Ditto", MEP, "106", "English", "Promo"),
    ("0003", "pokemon/mep-black-star-promos/victini-34", "Victini", MEP, "102", "English", "Promo"),
    ("0004", "pokemon/30th-celebration/jirachi-ex", "Jirachi ex", C30, "155", "English", "Special Illustration Rare"),
    ("0005", "pokemon/mep-black-star-promos/umbreon-ex-1", "Umbreon ex", MEP, "110", "English", "Promo"),
    ("0006", "pokemon/30th-celebration/pikachu-ex-5", "Pikachu ex", C30, "150", "English", "Special Illustration Rare"),
    ("0007", "pokemon/30th-celebration/pikachu-ex-4", "Pikachu ex", C30, "149", "English", "Special Illustration Rare"),
    ("0008", "pokemon/30th-celebration/hisuian-zorua-3", "Hisuian Zorua", C30, "145", "English", "Illustration Rare"),
    ("0009", "pokemon/delta-reign/eevee-68", "Eevee", "Delta Reign", "114", "English", "Illustration Rare"),
    ("0010", "pokemon-jp/storm-emeralda/azurill-086", "Azurill", "Storm Emeralda", "086", "Japanese", "Art Rare"),
    ("0011", "pokemon/30th-celebration/sylveon-ex-1", "Sylveon ex", C30, "153", "English", "Special Illustration Rare"),
    ("0012", "pokemon/30th-celebration/meowth-29", "Meowth", C30, "144", "English", "Illustration Rare"),
    ("0013", "pokemon/30th-celebration/galarian-meowth-5", "Galarian Meowth", C30, "141", "English", "Illustration Rare"),
]


def eur(text):
    return float(text.replace("€", "").replace(".", "").replace(",", ".").strip())


path = ROOT / "data" / "cards.json"
cards = json.loads(path.read_text(encoding="utf-8"))
have = {c["id"] for c in cards}
added = 0
for seq, page, name, set_name, number, language, rarity in PICKS:
    cid = f"20261229-WA{seq}"
    if cid in have:
        continue
    ev = EVIDENCE["cards"][page]
    card = {
        "id": cid,
        "image": f"images/IMG-{cid}.jpg",
        "name": name,
        "language": language,
        "priority": "high",
        "set": set_name,
        "number": number,
        "rarity": rarity,
        "price": {
            "trend": eur(ev["avg7"]),
            "trendLabel": "Cardmarket 7-day average",
            "low": eur(ev["euLow"]),
            "currency": "EUR",
            "source": "cardmarket-tcggo",
            "url": f"https://www.tcggo.com/external/cm/{ev['item']}",
            "tcggoUrl": ev["url"],
            "cardmarketId": int(ev["cardmarketId"]),
            "asOf": EVIDENCE["fetched"],
        },
        "epick": {"matched": False},
        "notes": "Batch-3. Price read from the public TCGGO card page, not the API.",
    }
    if ev["tcgid"]:
        card["apiId"] = ev["tcgid"]
    cards.append(card)
    added += 1

path.write_text(json.dumps(cards, indent=1), encoding="utf-8")
total = sum(c["price"]["trend"] for c in cards if c["price"] and c["price"]["trend"])
print(f"added {added} | {len(cards)} cards | total trend EUR {total:.2f}")
