"""Compare pair coverage between our signals and exchanges (Hyperliquid, Bybit)."""

import sqlite3
import json
import urllib.request
import ssl


def get_signal_pairs(db_path: str = "data/output/parsed.db") -> set[str]:
    """Extract all unique pairs from parsed signals DB."""
    conn = sqlite3.connect(db_path)
    rows = conn.execute("SELECT DISTINCT pair FROM signals").fetchall()
    conn.close()
    # Normalize: uppercase, strip whitespace
    return {row[0].strip().upper() for row in rows if row[0]}


def fetch_hyperliquid_pairs() -> set[str]:
    """Fetch all perp pairs from Hyperliquid API."""
    url = "https://api.hyperliquid.xyz/info"
    payload = json.dumps({"type": "meta"}).encode()
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, context=ctx) as resp:
        data = json.loads(resp.read())
    # data["universe"] is a list of {"name": "BTC", "szDecimals": ...}
    return {item["name"].upper() + "USDT" for item in data["universe"]}


def fetch_bybit_pairs() -> set[str]:
    """Fetch all USDT perpetual pairs from Bybit API."""
    url = "https://api.bybit.com/v5/market/instruments-info?category=linear&limit=1000"
    req = urllib.request.Request(url)
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, context=ctx) as resp:
        data = json.loads(resp.read())
    pairs = set()
    for item in data["result"]["list"]:
        symbol = item["symbol"].upper()
        if symbol.endswith("USDT"):
            pairs.add(symbol)
    # Bybit paginates — check if there's more
    cursor = data["result"].get("nextPageCursor", "")
    while cursor:
        page_url = f"{url}&cursor={cursor}"
        req = urllib.request.Request(page_url)
        with urllib.request.urlopen(req, context=ctx) as resp:
            data = json.loads(resp.read())
        for item in data["result"]["list"]:
            symbol = item["symbol"].upper()
            if symbol.endswith("USDT"):
                pairs.add(symbol)
        cursor = data["result"].get("nextPageCursor", "")
    return pairs


def weighted_coverage(signal_pairs: set[str], exchange_pairs: set[str], db_path: str = "data/output/parsed.db") -> float:
    """Coverage weighted by number of signals per pair."""
    conn = sqlite3.connect(db_path)
    rows = conn.execute("SELECT pair, COUNT(*) as cnt FROM signals GROUP BY pair").fetchall()
    conn.close()
    total = sum(cnt for _, cnt in rows)
    covered = sum(cnt for pair, cnt in rows if pair.strip().upper() in exchange_pairs)
    return covered / total * 100 if total else 0


def print_report(name: str, exchange_pairs: set[str], signal_pairs: set[str]):
    covered = signal_pairs & exchange_pairs
    missing = signal_pairs - exchange_pairs
    pct = len(covered) / len(signal_pairs) * 100

    print(f"\n{'='*60}")
    print(f"  {name}")
    print(f"{'='*60}")
    print(f"  Paires exchange (USDT perps) : {len(exchange_pairs)}")
    print(f"  Paires canal (signaux)       : {len(signal_pairs)}")
    print(f"  Couverture paires            : {len(covered)}/{len(signal_pairs)} ({pct:.1f}%)")

    wpct = weighted_coverage(signal_pairs, exchange_pairs)
    print(f"  Couverture pondérée (signaux): {wpct:.1f}%")

    # Top missing pairs by signal count
    conn = sqlite3.connect("data/output/parsed.db")
    rows = conn.execute("SELECT pair, COUNT(*) as cnt FROM signals GROUP BY pair ORDER BY cnt DESC").fetchall()
    conn.close()
    missing_with_count = [(p, c) for p, c in rows if p.strip().upper() in missing]

    if missing_with_count:
        print(f"\n  Top 20 paires manquantes (par nb signaux) :")
        for pair, cnt in missing_with_count[:20]:
            print(f"    {pair:25s} {cnt:5d} signaux")
        print(f"  ... {len(missing_with_count)} paires manquantes au total")


def main():
    print("Chargement des paires du canal...")
    signal_pairs = get_signal_pairs()
    # Filter out non-standard pairs (Chinese characters, etc.)
    valid_pairs = {p for p in signal_pairs if p.replace("USDT", "").isalnum()}
    invalid = signal_pairs - valid_pairs
    if invalid:
        print(f"  {len(invalid)} paires non-standard ignorées: {', '.join(sorted(invalid)[:5])}...")
    signal_pairs = valid_pairs
    print(f"  {len(signal_pairs)} paires uniques")

    print("\nRécupération des paires Hyperliquid...")
    hl_pairs = fetch_hyperliquid_pairs()
    print(f"  {len(hl_pairs)} paires USDT perps")

    print("\nRécupération des paires Bybit...")
    bybit_pairs = fetch_bybit_pairs()
    print(f"  {len(bybit_pairs)} paires USDT perps")

    print_report("HYPERLIQUID", hl_pairs, signal_pairs)
    print_report("BYBIT", bybit_pairs, signal_pairs)

    # Comparative summary
    hl_covered = len(signal_pairs & hl_pairs)
    bb_covered = len(signal_pairs & bybit_pairs)
    both = signal_pairs & hl_pairs & bybit_pairs
    only_bybit = (signal_pairs & bybit_pairs) - hl_pairs

    print(f"\n{'='*60}")
    print(f"  COMPARAISON")
    print(f"{'='*60}")
    print(f"  Hyperliquid : {hl_covered}/{len(signal_pairs)} paires ({hl_covered/len(signal_pairs)*100:.1f}%)")
    print(f"  Bybit       : {bb_covered}/{len(signal_pairs)} paires ({bb_covered/len(signal_pairs)*100:.1f}%)")
    print(f"  Les deux    : {len(both)} paires")
    print(f"  Bybit only  : {len(only_bybit)} paires de plus que Hyperliquid")


if __name__ == "__main__":
    main()
