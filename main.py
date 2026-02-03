import sys
from datetime import datetime, timedelta
import asyncio
import platform
from typing import Any, Dict, List, Optional
import json

import aiohttp


class HttpError(Exception):
    pass


async def request(session: aiohttp.ClientSession, url: str):
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as r:
            if r.status == 200:
                return await r.json(content_type=None)
            text = await r.text()
            raise HttpError(f"Error status: {r.status} for {url}. Body: {text[:200]}")
    except aiohttp.ClientError as e:
        raise HttpError(f"Network error for {url}: {e}") from e
    except asyncio.TimeoutError as e:
        raise HttpError(f"Timeout for {url}") from e


def extract_usd_eur(payload: Dict[str, Any]):

    result: Dict[str, Dict[str, float]] = {}
    rates = payload.get("exchangeRate", [])

    for rec in rates:
        ccy = rec.get("currency")
        if ccy not in ("USD", "EUR"):
            continue

        sale = rec.get("saleRate")
        purchase = rec.get("purchaseRate")


        if sale is None:
            sale = rec.get("saleRateNB")
        if purchase is None:
            purchase = rec.get("purchaseRateNB")

        if sale is None or purchase is None:
            continue

        result[ccy] = {"sale": float(sale), "purchase": float(purchase)}

    return result


async def fetch_for_day(session: aiohttp.ClientSession, index_day: int) -> Optional[Dict[str, Any]]:
    d = datetime.now() - timedelta(days=index_day)
    shift = d.strftime("%d.%m.%Y")
    url = f"https://api.privatbank.ua/p24api/exchange_rates?date={shift}"

    try:
        payload = await request(session, url)
        filtered = extract_usd_eur(payload)
        return {shift: filtered}
    except HttpError as err:
        print(f"[warn] {err}", file=sys.stderr)
        return None


async def main(days: int):
    async with aiohttp.ClientSession() as session:
        tasks = [fetch_for_day(session, i) for i in range(days)]
        results = await asyncio.gather(*tasks)
        return [r for r in results if r is not None]


def parse_days(argv: List[str]) -> int:
    if len(argv) < 2:
        raise SystemExit("Usage: py main.py <days 1..10>")

    try:
        days = int(argv[1])
    except ValueError:
        raise SystemExit("Error: days must be an integer in range 1..10")

    if not (1 <= days <= 10):
        raise SystemExit("Error: days must be in range 1..10")

    return days


if __name__ == "__main__":
    if platform.system() == "Windows":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    days = parse_days(sys.argv)
    data = asyncio.run(main(days))
    print(json.dumps(data, indent=2, ensure_ascii=False))
