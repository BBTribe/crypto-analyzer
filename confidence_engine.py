"""Computes confidence scores for cryptocurrencies based on news, trending, and volume signals."""

import statistics

EPSILON = 1e-9

# Signal weights
WEIGHT_NEWS = 0.35
WEIGHT_TRENDING = 0.35
WEIGHT_VOLUME = 0.30


def _min_max_normalize(values):
    """Normalize a list of values to [0, 1] using min-max scaling."""
    if not values:
        return []
    lo = min(values)
    hi = max(values)
    spread = hi - lo + EPSILON
    return [(v - lo) / spread for v in values]


def compute_scores(trending, markets, news_mentions):
    """Merge data sources and compute confidence scores.

    Args:
        trending: list of trending coin dicts from data_fetcher
        markets: list of market coin dicts from data_fetcher
        news_mentions: dict of coin_id -> mention count

    Returns:
        list of coin dicts sorted by confidence (descending), each with:
            id, name, symbol, confidence_pct, news_count, trending_rank,
            total_volume, price_change_24h, current_price,
            news_norm, trending_norm, volume_norm
    """
    # Build trending lookup
    trending_map = {}
    for coin in trending:
        trending_map[coin["id"]] = coin["trending_rank"]

    # Merge into unified roster keyed by coin id
    roster = {}
    for coin in markets:
        roster[coin["id"]] = {
            "id": coin["id"],
            "name": coin["name"],
            "symbol": coin["symbol"],
            "total_volume": coin.get("total_volume", 0),
            "market_cap": coin.get("market_cap", 0),
            "price_change_24h": coin.get("price_change_percentage_24h", 0),
            "current_price": coin.get("current_price", 0),
        }

    # Add trending coins not already in markets
    for coin in trending:
        if coin["id"] not in roster:
            roster[coin["id"]] = {
                "id": coin["id"],
                "name": coin["name"],
                "symbol": coin["symbol"],
                "total_volume": 0,
                "market_cap": 0,
                "price_change_24h": 0,
                "current_price": 0,
            }

    if not roster:
        return []

    coins = list(roster.values())

    # Compute raw signals
    max_trending = len(trending) if trending else 1
    for coin in coins:
        coin_id = coin["id"]
        coin["news_count"] = news_mentions.get(coin_id, 0)
        if coin_id in trending_map:
            rank = trending_map[coin_id]
            coin["trending_rank"] = rank + 1  # 1-indexed for display
            coin["trending_raw"] = (max_trending - rank) / max_trending
        else:
            coin["trending_rank"] = None
            coin["trending_raw"] = 0.0

    # Volume Z-score
    volumes = [c["total_volume"] for c in coins if c["total_volume"] > 0]
    if len(volumes) >= 2:
        med = statistics.median(volumes)
        std = statistics.stdev(volumes) + EPSILON
        for coin in coins:
            coin["volume_raw"] = (coin["total_volume"] - med) / std if coin["total_volume"] > 0 else -1.0
    else:
        for coin in coins:
            coin["volume_raw"] = 0.0

    # Normalize signals to [0, 1]
    news_vals = [c["news_count"] for c in coins]
    trending_vals = [c["trending_raw"] for c in coins]
    volume_vals = [c["volume_raw"] for c in coins]

    news_normed = _min_max_normalize(news_vals)
    trending_normed = _min_max_normalize(trending_vals)
    volume_normed = _min_max_normalize(volume_vals)

    for i, coin in enumerate(coins):
        coin["news_norm"] = news_normed[i]
        coin["trending_norm"] = trending_normed[i]
        coin["volume_norm"] = volume_normed[i]

        confidence = (
            WEIGHT_NEWS * coin["news_norm"]
            + WEIGHT_TRENDING * coin["trending_norm"]
            + WEIGHT_VOLUME * coin["volume_norm"]
        )
        coin["confidence_pct"] = round(confidence * 100, 1)

    # Sort by confidence descending
    coins.sort(key=lambda c: c["confidence_pct"], reverse=True)
    return coins
