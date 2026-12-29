#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["playwright==1.66.1"]
# ///
"""Refresh the e-pick (NL) stock snapshot in data/cards.json.

Run:    uv run scripts/update_epick_stock.py        (about 3 minutes)
Setup:  uvx --from playwright==1.66.1 playwright install chromium

The page cannot check stock itself: e-pick.xyz sends no CORS headers and sits behind a bot
check. A headless browser asks the store's search for each card, then reads the product page.
A listing matches on the Cardmarket product id (the store's SKU and image name). Where the
store or the card has no id, set + number + name must match. Only ungraded copies in the
card's language count as stock. Nothing is written if the store answers unexpectedly.
"""
import datetime, json, pathlib, re, sys, unicodedata, urllib.parse

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
BASE = "https://e-pick.xyz"
TODAY = datetime.date.today().isoformat()

# wishlist set name -> e-pick expansion slug (sets the store does not carry are left out)
SETS = {
    "151": "mew-151-en",
    "30th Celebration": "30c-30th-celebration-en",
    "Ascended Heroes": "asc-ascended-heroes-en",
    "Astral Radiance": "asr-astral-radiance-en",
    "Black Bolt": "blk-black-bolt-en",
    "Brilliant Stars Trainer Gallery": "brs-brilliant-stars-en",
    "Chaos Rising": "cri-chaos-rising-en",
    "Cosmic Eclipse": "cec-cosmic-eclipse-en",
    "Crown Zenith": "crz-crown-zenith-en",
    "Crown Zenith Galarian Gallery": "crz-crown-zenith-en",
    "Delta Reign": "dlr-delta-reign-en",
    "Destined Rivals": "dri-destined-rivals-en",
    "Generations": "gen-generations-en",
    "Journey Together": "jtg-journey-together-en",
    "Mega Evolution": "meg-mega-evolution-en",
    "Mega Evolution Black Star Promos": "mep-black-star-promos-en",
    "Paldea Evolved": "pal-paldea-evolved-en",
    "Scarlet & Violet": "svi-scarlet-violet-en",
    "Scarlet & Violet Black Star Promos": "sv-black-star-promos-en",
    "Scarlet & Violet Promos": "sv-black-star-promos-en",
    "Shining Fates": "shf-shining-fates-en",
    "Shrouded Fable": "sfa-shrouded-fable-en",
    "Stellar Crown": "scr-stellar-crown-en",
    "Storm Emeralda": "m6-storm-emeralda-jp",
    "Surging Sparks": "ssp-surging-sparks-en",
    "Twilight Masquerade": "twm-twilight-masquerade-en",
    "Unbroken Bonds": "unb-unbroken-bonds-en",
    "White Flare": "wht-white-flare-en",
    "XY Black Star Promos": "xy-black-star-promos-en",
}


def plain(text):
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", plain(text).lower()).strip("-")


def flight(html):
    """Decode the Next.js flight payload into (row id -> JSON text, full text)."""
    chunks = re.findall(r'self\.__next_f\.push\(\[1,("(?:\\.|[^"\\])*")\]\)', html)
    text = "".join(json.loads(c) for c in chunks)
    return dict(re.findall(r"(?m)^([0-9a-f]+):(.*)$", text)), text


def resolve(value, rows):
    """Follow a flight back-reference such as '$2f:0:props:product:price'."""
    if not (isinstance(value, str) and re.match(r"\$[0-9a-f]+:", value)):
        return value
    row, *path = value[1:].split(":")
    node = json.loads(rows[row])
    for part in path:
        if isinstance(node, list):
            node = node[3] if part == "props" else node[int(part)]
        else:
            node = node[part]
    return resolve(node, rows)


def read_listing(html, language):
    """(Cardmarket ids on the page, cheapest ungraded copy in `language` as (price, condition) or None)."""
    rows, text = flight(html)
    ids = {int(i) for i in re.findall(r'(?:property="og:image" content="[^"]*/files/|"sku":"cm-)(\d+)', html)}
    start = text.find('"groups":[')
    if start < 0:
        raise RuntimeError("no stock groups in product page")
    groups, _ = json.JSONDecoder().raw_decode(text, start + len('"groups":'))
    copies = []
    for group in groups:
        if group["graded"]:
            continue
        for copy in group["copies"]:
            if copy["language"] == language:
                price = resolve(copy["price"], rows)
                copies.append((float(resolve(price["amount"], rows)), copy["condition"]))
    return ids, (min(copies) if copies else None)


def main():
    path = ROOT / "data" / "cards.json"
    cards = json.loads(path.read_text(encoding="utf-8"))
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()

        def fetch(url_path):
            status, body = page.evaluate(
                "async u => { const r = await fetch(u); return [r.status, await r.text()]; }", url_path)
            if status != 200:
                raise RuntimeError(f"{url_path} answered {status}")
            page.wait_for_timeout(1000)  # be polite to a small shop
            return body

        def search(card, slug):
            """Product paths in the card's set whose slug ends in the card number."""
            number = str(card["number"]).split("/")[0]
            letters, digits = re.fullmatch(r"([A-Za-z]*)(\d+)", number).groups()
            pattern = rf"/pokemon/{slug}/[a-z0-9-]*-{letters.lower()}0*{int(digits)}(-v\d+)?"
            padded = number if letters else digits.zfill(3)
            for query in (f"{plain(card['name'])} {slug.split('-')[0]} {padded}", f"{plain(card['name'])} {padded}"):
                tiles = json.loads(fetch("/api/search/suggest?q=" + urllib.parse.quote(query)))["tiles"]
                found = [t["href"] for t in tiles if re.fullmatch(pattern, t["href"])]
                if found:
                    return found
            return []

        page.goto(BASE + "/", wait_until="load")
        matched = in_stock = 0
        for card in cards:
            slug = SETS.get(card["set"])
            card_id = (card.get("price") or {}).get("cardmarketId")
            hit = None
            for url_path in search(card, slug) if slug else []:
                ids, offer = read_listing(fetch(url_path), card["language"])
                if card_id and ids:
                    same = card_id in ids
                else:
                    same = re.fullmatch(rf"{slugify(card['name'])}-[a-z]*\d+(-v\d+)?", url_path.rsplit("/", 1)[1])
                if same:
                    hit = (url_path, offer)
                    break

            card["epick"] = {"matched": False, "checked": TODAY}
            if not hit:
                continue
            url_path, offer = hit
            matched += 1
            in_stock += offer is not None
            card["epick"] = {"matched": True, "checked": TODAY, "products": [{
                "url": BASE + url_path,
                "title": card["name"],
                "price": offer[0] if offer else None,
                "available": offer is not None,
                "condition": offer[1] if offer else None,
            }]}
            price = card.get("price") or {}
            if price.get("source") == "e-pick retail":
                price["url"] = BASE + url_path
                if offer:
                    price["trend"], price["asOf"] = offer[0], TODAY
        browser.close()

    if not matched:
        raise RuntimeError("no card matched at all; store format changed?")
    path.write_text(json.dumps(cards, indent=1), encoding="utf-8")
    print(f"{len(cards)} cards | {matched} listed at e-pick | {in_stock} in stock")
    for card in cards:
        if card["epick"]["matched"]:
            item = card["epick"]["products"][0]
            state = f"EUR {item['price']:.2f} {item['condition']}" if item["available"] else "out of stock"
            print(f"  {card['name']} {card['number']}: {state}")
        else:
            print(f"  {card['name']} {card['number']}: no listing")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
