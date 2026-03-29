"""Fetches cryptocurrency data from CoinGecko and news from RSS feeds."""

import time
import requests
import feedparser

COINGECKO_BASE = "https://api.coingecko.com/api/v3"
RSS_FEEDS = [
    "https://cointelegraph.com/rss",
    "https://www.newsbtc.com/feed/",
]
HEADERS = {"User-Agent": "CryptoAnalyzer/1.0"}
REQUEST_TIMEOUT = 15
COINGECKO_DELAY = 2  # seconds between CoinGecko calls


def _get_json(url, params=None, retries=2):
    """GET request with retry on 429 rate limit."""
    for attempt in range(retries + 1):
        try:
            resp = requests.get(url, params=params, headers=HEADERS, timeout=REQUEST_TIMEOUT)
            if resp.status_code == 429:
                wait = int(resp.headers.get("Retry-After", 60))
                if attempt < retries:
                    time.sleep(wait)
                    continue
                return None
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            if attempt < retries:
                time.sleep(5)
                continue
            print(f"  [warning] API request failed: {e}")
            return None
    return None


def fetch_trending():
    """Fetch trending coins from CoinGecko.

    Returns list of dicts with keys: id, name, symbol, market_cap_rank, trending_rank
    """
    data = _get_json(f"{COINGECKO_BASE}/search/trending")
    if not data:
        return []

    coins = []
    for rank, item in enumerate(data.get("coins", [])):
        coin = item.get("item", {})
        coins.append({
            "id": coin.get("id", ""),
            "name": coin.get("name", ""),
            "symbol": coin.get("symbol", "").upper(),
            "market_cap_rank": coin.get("market_cap_rank", 0),
            "trending_rank": rank,
        })
    return coins


def fetch_markets(per_page=50):
    """Fetch top coins by 24h volume from CoinGecko.

    Returns list of dicts with keys: id, name, symbol, total_volume, market_cap,
    price_change_percentage_24h, current_price
    """
    time.sleep(COINGECKO_DELAY)
    data = _get_json(
        f"{COINGECKO_BASE}/coins/markets",
        params={
            "vs_currency": "usd",
            "order": "volume_desc",
            "per_page": per_page,
            "page": 1,
            "sparkline": "false",
        },
    )
    if not data:
        return []

    coins = []
    for item in data:
        coins.append({
            "id": item.get("id", ""),
            "name": item.get("name", ""),
            "symbol": item.get("symbol", "").upper(),
            "total_volume": item.get("total_volume", 0) or 0,
            "market_cap": item.get("market_cap", 0) or 0,
            "price_change_percentage_24h": item.get("price_change_percentage_24h", 0) or 0,
            "current_price": item.get("current_price", 0) or 0,
        })
    return coins


def fetch_news_mentions(known_coins):
    """Fetch RSS feeds and count mentions of known coins.

    Args:
        known_coins: list of dicts with 'name' and 'symbol' keys

    Returns:
        tuple: (mentions, articles) where
            mentions: dict mapping coin id -> mention count
            articles: dict mapping coin id -> list of {"title", "link", "source"} dicts
    """
    # Build lookup: lowercase name/symbol -> coin id
    # Skip short symbols (< 3 chars) to avoid false positives
    lookup = {}
    for coin in known_coins:
        coin_id = coin["id"]
        name = coin["name"].lower()
        symbol = coin["symbol"].lower()
        lookup[name] = coin_id
        if len(symbol) >= 3:
            lookup[symbol] = coin_id

    mentions = {}
    articles = {}

    for feed_url in RSS_FEEDS:
        source_name = feed_url.split("/")[2].replace("www.", "").split(".")[0].capitalize()
        try:
            feed = feedparser.parse(feed_url)
            for entry in feed.get("entries", []):
                raw_title = entry.get("title", "")
                title = raw_title.lower()
                summary = entry.get("summary", "").lower()
                link = entry.get("link", "")
                text = f"{title} {summary}"

                matched_ids = set()
                for term, coin_id in lookup.items():
                    if term in text and coin_id not in matched_ids:
                        matched_ids.add(coin_id)

                for coin_id in matched_ids:
                    mentions[coin_id] = mentions.get(coin_id, 0) + 1
                    if coin_id not in articles:
                        articles[coin_id] = []
                    # Store up to 3 headlines per coin
                    if len(articles[coin_id]) < 3:
                        articles[coin_id].append({
                            "title": raw_title,
                            "link": link,
                            "source": source_name,
                        })
        except Exception as e:
            print(f"  [warning] RSS feed failed ({feed_url}): {e}")

    return mentions, articles


def fetch_all():
    """Fetch all data sources.

    Returns:
        (trending, markets, news_mentions, news_articles)
    """
    print("  Fetching trending coins...")
    trending = fetch_trending()
    print(f"  Found {len(trending)} trending coins")

    print("  Fetching market data...")
    markets = fetch_markets()
    print(f"  Found {len(markets)} coins by volume")

    # Build known coins list from both sources
    seen_ids = set()
    known_coins = []
    for coin in trending + markets:
        if coin["id"] not in seen_ids:
            seen_ids.add(coin["id"])
            known_coins.append(coin)

    print("  Fetching news from RSS feeds...")
    news_mentions, news_articles = fetch_news_mentions(known_coins)
    mentioned_count = sum(1 for v in news_mentions.values() if v > 0)
    print(f"  Found {mentioned_count} coins mentioned in news")

    return trending, markets, news_mentions, news_articles
