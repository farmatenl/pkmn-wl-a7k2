#!/usr/bin/env python3
"""Refresh Cardmarket prices in data/cards.json from the TCGGO API (RapidAPI).

Run:  uv run scripts/refresh_prices.py
Key:  ~/.rapidapi_key (never printed or committed). BASIC plan: 100 requests a day,
      then billed per request. A run uses about 4 (cards are fetched 20 per request).

Cards are looked up by the TCGGO id in their price url, else by `apiId` (TCGGO tcgid).
Left alone: PriceCharting cards (by design) and non-English cards (TCGGO's Japanese catalog
needs an Ultra plan). Nothing is written unless every other card is found. Raw responses
are saved to data/tcggo/refresh-<date>.json as evidence.
"""
import datetime, json, os, pathlib, re, sys, time, urllib.error, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
HOST = "cardmarket-api-tcg.p.rapidapi.com"
TODAY = datetime.date.today().isoformat()
BATCH = 20


def get(key, params):
    url = f"https://{HOST}/pokemon/cards?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"x-rapidapi-key": key, "x-rapidapi-host": HOST})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            remaining = r.headers.get("x-ratelimit-requests-remaining")
            found = json.loads(r.read())["data"]
    except urllib.error.HTTPError as e:
        raise SystemExit(f"TCGGO answered {e.code}: {e.read().decode(errors='replace')[:200]}")
    time.sleep(2.5)  # the plan allows 30 requests a minute
    return found, remaining


def lookup(key, param, wanted, field):
    """Fetch cards whose `field` is in `wanted`."""
    records, remaining = {}, None
    for i in range(0, len(wanted), BATCH):
        found, remaining = get(key, {param: ",".join(wanted[i:i + BATCH])})
        records.update({str(c[field]): c for c in found})
    return records, remaining


def money(value):
    return round(value, 2) if isinstance(value, (int, float)) else None


def price_block(record):
    cm = record["prices"]["cardmarket"]
    languages = {k.removeprefix("lowest_near_mint_"): money(v) for k, v in cm.items()
                 if k.startswith("lowest_near_mint_") and not k.endswith("EU_only")
                 and money(v) is not None}
    return {
        "trend": money(cm.get("7d_average")),
        "trendLabel": "Cardmarket 7-day average",
        "lowNm": money(cm.get("lowest_near_mint_EU_only") or cm.get("lowest_near_mint")),
        "lowNmLabel": "lowest offer, Near Mint (EU)",
        "countries": languages,  # lows per card language, despite the key name
        "available": cm.get("available_items"),
        "currency": "EUR",
        "source": "cardmarket-tcggo",
        "url": record["links"]["cardmarket"],
        "tcggoUrl": record.get("tcggo_url"),
        "cardmarketId": record.get("cardmarket_id"),
        "asOf": TODAY,
    }


def main():
    key = pathlib.Path(os.path.expanduser("~/.rapidapi_key")).read_text().strip()
    path = ROOT / "data" / "cards.json"
    cards = json.loads(path.read_text(encoding="utf-8"))

    by_id, by_tcgid, skipped = {}, {}, []
    for card in cards:
        price = card.get("price") or {}
        if price.get("source") == "pricecharting" or card["language"] != "English":
            skipped.append(card)
            continue
        item = re.search(r"tcggo\.com/external/cm/(\d+)", price.get("url") or "")
        if item:
            by_id[item.group(1)] = card
        elif card.get("apiId"):
            by_tcgid[card["apiId"]] = card
        else:
            raise SystemExit(f"{card['id']} {card['name']}: no TCGGO id or apiId to look it up")

    ids, remaining = lookup(key, "ids", list(by_id), "id")
    tcgids, remaining2 = lookup(key, "tcgids", list(by_tcgid), "tcgid")
    remaining = remaining2 or remaining

    targets = {**{k: (c, ids.get(k)) for k, c in by_id.items()},
               **{k: (c, tcgids.get(k)) for k, c in by_tcgid.items()}}
    missing = [f"{c['name']} {c['number']}" for c, r in targets.values() if not r]
    if missing:
        raise SystemExit(f"not found at TCGGO, nothing written: {', '.join(missing)}")

    total = lambda: sum(c["price"]["trend"] for c in cards if c["price"].get("trend"))
    before = total()
    for card, record in targets.values():
        price = price_block(record)
        if price["trend"] is None:
            print(f"  {card['name']} {card['number']}: no 7-day average, kept the old price")
            continue
        old = card["price"].get("trend")
        card["price"] = price
        if record.get("tcgid"):
            card["apiId"] = record["tcgid"]
        print(f"  {card['name']:<30} {old!s:>8} -> {price['trend']}")

    evidence = ROOT / "data" / "tcggo" / f"refresh-{TODAY}.json"
    evidence.write_text(json.dumps({"data": list(ids.values()) + list(tcgids.values())}, indent=1),
                        encoding="utf-8")
    path.write_text(json.dumps(cards, indent=1), encoding="utf-8")
    print(f"{len(targets)} refreshed, left as is: {', '.join(c['name'] for c in skipped)}")
    print(f"total EUR {before:.2f} -> {total():.2f} | requests left today: {remaining}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
