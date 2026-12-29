# AGENTS.md — Pokémon Wishlist

Static, dependency-free single-page wishlist of Pokémon TCG cards. Public GitHub Pages site,
shared by URL. **Privacy convention: no personal names anywhere in this repo or on the page**
(the URL slug is intentionally non-obvious; keep it that way). That includes git metadata:
in every clone set `git config user.name farmatenl` and
`git config user.email 131440214+farmatenl@users.noreply.github.com` before committing.
Incoming photos (`backlog/`, gitignored) can carry a name in the filename: give them a neutral
id before they go into `images/`.

- Live: https://farmatenl.github.io/pkmn-wl-a7k2/
- Repo: `farmatenl/pkmn-wl-a7k2` (branch `main`, GitHub Pages `build_type=legacy`, deploy from `/`)
- Stack: vanilla HTML/CSS/JS. No build step, no npm, no frameworks. Keep it that way.

## Layout

```
index.html            page shell (header, toolbar, grid, modal)
style.css             mobile-first; CSS custom props at top define the theme
app.js                all logic: render, filters/sort, modal, live stock
fonts/                self-hosted Outfit variable font (latin, OFL, see fonts/README.md)
images/               card scans (filenames are the stable card ids, e.g. 20260629-WA0019)
data/cards.json       THE data file the page renders (generated — see pipeline)
data/cards.raw.json   vision-identification notes (input to write_cards.py)
data/epick-stock.json e-pick catalog snapshot at build time (fallback for live check)
data/tcggo/           raw TCGGO API responses per episode (evidence trail)
scripts/              python data pipeline (stdlib only)
```

## Data pipeline (how cards.json is made)

1. `scripts/write_cards.py` — regenerates `data/cards.json` from `cards.raw.json` +
   verified API picks (PICKS table = visually disambiguated matchings). Rerunning it
   **overwrites** later price updates, so prefer the targeted scripts below.
2. `scripts/update_prices_tcggo.py` — applies TCGGO (live Cardmarket) prices onto
   cards.json using `data/tcggo/*.json` evidence files. Keeps PriceCharting for the
   Chinese card and pokemontcg.io for XY promos (not in TCGGO).
3. `scripts/fetch_epick_stock.py` + `finalize_matches.py` — store snapshot + the 6
   human-verified e-pick matches. Verified matches live in `finalize_matches.py`.

Price fields on a card (`price.source` decides the modal layout):
- `cardmarket-tcggo`: `trend` = CM **7-day average** (headline), `lowNm` = lowest NM offer,
  `countries` = lowest NM per card **language** {DE,FR,ES,IT} (the key name is historical),
  `available` = offer count, `url` = deep CM link.
- `pricecharting` / `e-pick retail`: single `trend` + explanatory `notes`.

## Hard-won facts (do not re-learn these)

- **pokemontcg.io Cardmarket prices are stale** (months behind). Validated 2026-08-27:
  CM site showed €57.03 7d-avg for Psyduck 151 #175; TCGGO matched exactly; pokemontcg
  said €23.66. Use pokemontcg.io only for card *data* (images, IDs) and for cards TCGGO lacks.
- **TCGGO cardmarket prices are already EUR floats.** Their docs sample shows integers that
  look like cents for *graded* prices only. Never divide by 100 for the cardmarket block.
- TCGGO's `lowest_near_mint_DE/FR/ES/IT` are lows per **card language**, not per seller
  country (they differ from their own `_EU_only` variants and undercut the overall low).
- TCGGO has no seller-country price for NL. True NL price = e-pick.
- TCGGO via RapidAPI: BASIC plan, 30 req/min. Sleep ≥2 s between calls. Key lives in
  `~/.rapidapi_key` (chmod 600) — **never commit, never paste it in chat or logs**.
- e-pick moved to e-pick.xyz (seen 2026-12-29). The Shopify endpoints are gone (`.js` answers
  "Gone", `products.json` is an HTML page), so the live check in `app.js` always falls back to
  the build-time snapshot. Old product links redirect; search on the new site has a bot check.
- GitHub Pages CDN caches ~10 min (`max-age=600`). After deploying, verify with cache-busting
  (`curl "...?nocache=$(date +%s)"`) and test in a **fresh browser tab** — reused tabs serve
  stale JS and will gaslight your verification.
- e-pick descriptions are parseable: `single card from {Set} ({number}). Language: {lang}.`
  Store stocks Japanese prints too ("White Flare JP") — matches must filter `language: English`
  (wishlist convention: EN primary, JP/CN secondary).
- pokemontcg.io set ids: **Cosmic Eclipse = sm12** (sm11 = Unified Minds). Batch-2's
  confusion around the Lopunny GX cards came from grabbing sm11-225/226 records
  (Unified Minds Sableye cards). Verified 2026-08-28: sm12-225/226 7d averages match
  the owner's prices exactly.
- `data/tcggo_matches2.json` is batch-2 TCGGO evidence keyed by image, but it predates the
  owner's identity fixes: its WA0046/47 records are Mega Sableye & Tyranitar-GX (wrong card),
  and its `_fallback` records are pokemontcg.io data with several wrong tcgid→name pairings.
  Apply only via `scripts/apply_batch2_evidence.py` (guards: name+number+trend must match
  cards.json). Never trust a matches2 record by itself.

## Best practices

- **Never invent a price.** Every number traces to an API response, a manual page visit
  (recorded in `notes`), or a verified store listing. Unpriced beats fabricated.
- **Every store match is human-verified** (same set, same printing, right language).
  No-match → no badge; absence is honest.
- Card identity changes go through visual disambiguation (see `scripts/disambiguate.py`
  pattern: user photo | candidate images side-by-side) — never match on name alone.
- `node --check app.js` before every commit. Commit after every logical change; push = deploy.
- Modal history rule: **exactly one code path may call `history.back()`** (currently
  `closeModal`, guarded by `closingFromHistory`). The dialog `close` event fires on every
  close path; if you add one, respect the guard or you'll double-pop users out of the page.
- Verify user-facing changes end-to-end (open modal, toggle filter, sort) — the toolbar,
  filter, and sort were all browser-verified before handoff, keep that bar.

## Known open items

- Batch-3 (`20261229-*`) is priced from public TCGGO card pages, not the API: 7-day average and
  Cardmarket low only (`data/tcggo/web-batch3.json`, `scripts/add_batch3.py`). The key in
  `~/.rapidapi_key` answered 403 "not subscribed" on 2026-12-29.
- TCGGO's DE/FR/ES/IT lows are per card language, not seller country (they can undercut the
  overall low); the modal still labels them "Lowest NM by country".
- **Resolved 2026-08-28:** the 5 identity-flagged cards (WA0035/41/55/58/65) were
  photo-re-verified by the owner (names were right, set/numbers wrong — see
  `scripts/resolve_identity_round2.py`) and re-priced from fresh TCGGO evidence
  (`fetch_tcggo_round3.py` + `apply_round3.py`). 41/47 cards now full-tier.
- Manaphy XY113 (`20260827-WA0021`) is the only card left on the stale pokemontcg.io
  source (labeled as such in the modal) — recheck when TCGGO covers XY Black Star Promos.
- Cards on non-CM sources by design: Cubone WA0022 + Sylveon WA0051 (PriceCharting),
  Psyduck WA0013 (e-pick retail), Lillipup WA0042 + Milcery WA0043 (manual CM visits,
  2026-08-27 — consider re-checking on TCGGO next refresh).
- NL-specific price exists only for the e-pick matched cards (10 as of batch-2); candidate
  fix: add 1–2 more NL webshops with clean JSON endpoints (same pattern as e-pick).
- Weekly price refresh (rerun TCGGO fetch + `update_prices_tcggo.py` + push) is cron-ready;
  free tier covers it (~30 calls/run at 30 req/min with sleeps).
