"""
Generates a news brief and data-driven investment opinions for the crypto market.

NOT FINANCIAL ADVICE. All opinions are rule-based signal analysis only.
"""

from datetime import datetime
from rich.console import Console
from rich.panel import Panel
from rich.rule import Rule
from rich.text import Text
from rich import box
from rich.table import Table

console = Console(legacy_windows=False)


# ─── Opinion logic ────────────────────────────────────────────────────────────

def _market_mood(scores):
    """Return (mood_label, mood_color, avg_change) from all scored coins."""
    if not scores:
        return "UNKNOWN", "white", 0.0
    avg_change = sum(c["price_change_24h"] for c in scores) / len(scores)
    bearish_count = sum(1 for c in scores if c["price_change_24h"] < -1)
    bullish_count = sum(1 for c in scores if c["price_change_24h"] > 1)
    ratio = bullish_count / max(len(scores), 1)

    if avg_change <= -4 or ratio < 0.25:
        return "BEARISH", "red", avg_change
    if avg_change >= 4 or ratio > 0.65:
        return "BULLISH", "green", avg_change
    if avg_change <= -1.5:
        return "CAUTIOUS", "dark_orange", avg_change
    return "NEUTRAL", "yellow", avg_change


def _coin_verdict(coin):
    """
    Returns (verdict_label, verdict_color, reasoning_lines, action_line).
    Pure signal analysis — no financial advice.
    """
    conf = coin["confidence_pct"]
    change = coin["price_change_24h"]
    news = coin["news_count"]
    trending = coin["trending_rank"]  # None or int 1-15
    vol_norm = coin["volume_norm"]
    news_norm = coin["news_norm"]
    trending_norm = coin["trending_norm"]

    reasons = []
    flags = []

    # --- News signal ---
    if news >= 10:
        reasons.append(f"Heavy news coverage ({news} articles) — high public awareness")
    elif news >= 5:
        reasons.append(f"Active news coverage ({news} articles)")
    elif news >= 1:
        reasons.append(f"{news} news mention{'s' if news > 1 else ''} in RSS feeds")
    else:
        reasons.append("No recent news coverage in monitored feeds")

    # --- Trending signal ---
    if trending and trending <= 3:
        reasons.append(f"Top-{trending} trending on CoinGecko — peak search/social attention")
    elif trending and trending <= 7:
        reasons.append(f"Trending #{trending} on CoinGecko")
    elif trending:
        reasons.append(f"Trending #{trending} — moderate attention")
    else:
        reasons.append("Not in CoinGecko trending list")

    # --- Price signal ---
    if change >= 8:
        reasons.append(f"Strong upward price momentum (+{change:.1f}% in 24h)")
    elif change >= 3:
        reasons.append(f"Positive price action (+{change:.1f}% in 24h)")
    elif change <= -8:
        reasons.append(f"Significant sell-off ({change:.1f}% in 24h)")
        flags.append("steep price drop — evaluate if news-driven or broader market")
    elif change <= -3:
        reasons.append(f"Price under pressure ({change:.1f}% in 24h)")
    else:
        reasons.append(f"Price relatively stable ({change:+.1f}% in 24h)")

    # --- Volume signal ---
    if vol_norm >= 0.85:
        reasons.append("Exceptional volume spike — significantly above peer median")
    elif vol_norm >= 0.65:
        reasons.append("Elevated trading volume relative to peers")
    elif vol_norm >= 0.45:
        reasons.append("Moderate volume — in line with or above median")
    else:
        reasons.append("Below-average trading volume")

    # --- Special pattern flags ---
    if news >= 5 and change < -3:
        flags.append("news surge + price decline = possible negative catalyst or sell-the-news")
    if trending and trending <= 5 and news == 0:
        flags.append("trending without news = likely speculation/momentum, not fundamentals")
    if vol_norm >= 0.75 and not trending and news == 0:
        flags.append("volume spike with no news or trending — investigate the catalyst")
    if change >= 5 and vol_norm < 0.3:
        flags.append("price up on low volume = weak conviction, may not sustain")

    # --- Verdict ---
    if conf >= 65:
        verdict, color = "STRONG SIGNAL", "green"
        action = "All three signals aligned. Highest attention setup in current data."
    elif conf >= 45:
        verdict, color = "SOLID SIGNAL", "cyan"
        action = "Multiple signals converging. Worth close monitoring."
    elif conf >= 28:
        verdict, color = "MODERATE", "yellow"
        action = "Some signal present but incomplete. Keep on watchlist."
    elif conf >= 15:
        verdict, color = "WEAK", "dark_orange"
        action = "Low signal. No strong catalyst visible in current data."
    else:
        verdict, color = "NO SIGNAL", "red"
        action = "No meaningful news, trending, or volume signal detected."

    return verdict, color, reasons, flags, action


# ─── Market overview ──────────────────────────────────────────────────────────

def _render_market_overview(scores):
    mood, mood_color, avg_change = _market_mood(scores)
    bullish = sum(1 for c in scores if c["price_change_24h"] > 1)
    bearish = sum(1 for c in scores if c["price_change_24h"] < -1)
    neutral = len(scores) - bullish - bearish
    total = len(scores)

    avg_conf = sum(c["confidence_pct"] for c in scores) / max(total, 1)
    top = scores[0] if scores else None
    trending_coins = [c for c in scores if c["trending_rank"]]
    news_coins = [c for c in scores if c["news_count"] > 0]

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    console.print()
    console.print(Rule(f"[bold]CRYPTO MARKET BRIEF  ·  {now}[/bold]", style="cyan"))
    console.print()

    mood_text = Text()
    mood_text.append("  Market Mood:  ", style="bold white")
    mood_text.append(f" {mood} ", style=f"bold {mood_color} on black")
    mood_text.append(
        f"   Avg 24h change: {avg_change:+.1f}%  |  "
        f"{bullish}/{total} coins up  ·  {bearish}/{total} coins down  ·  {neutral}/{total} flat",
        style="dim"
    )
    console.print(mood_text)
    console.print()

    summary_lines = [
        f"Analyzing [bold]{total}[/bold] coins  ·  "
        f"[bold]{len(trending_coins)}[/bold] trending  ·  "
        f"[bold]{len(news_coins)}[/bold] in the news  ·  "
        f"Avg confidence: [bold]{avg_conf:.0f}%[/bold]"
    ]
    if top:
        summary_lines.append(
            f"Top signal coin: [bold cyan]{top['name']} ({top['symbol']})[/bold cyan] "
            f"at [bold]{top['confidence_pct']}%[/bold] confidence"
        )
    for line in summary_lines:
        console.print(f"  {line}")

    # Market opinion
    console.print()
    console.print("  [bold underline]Market Overview (not financial advice)[/bold underline]")
    console.print()

    if mood == "BEARISH":
        opinion = (
            "The majority of coins are showing price weakness and sentiment is negative across "
            "the board. In conditions like these, high-confidence coins that are still trending "
            "and generating news despite the downturn are worth watching — they may be showing "
            "relative strength. Volume spikes in a bear trend can signal capitulation bottoms, "
            "but also continuation. No clear risk-on setup in the current data."
        )
    elif mood == "BULLISH":
        opinion = (
            "Broad positive price action with multiple coins trending and active in news. "
            "Momentum is with the market right now. Coins with all three signals (news + "
            "trending + volume) aligned are the highest-conviction setups. Be aware that "
            "widespread euphoria can precede short-term pullbacks."
        )
    elif mood == "CAUTIOUS":
        opinion = (
            "Mixed signals — the market is leaning negative but not in freefall. "
            "Selective attention is forming around specific coins even as the broader "
            "market struggles. This kind of divergence (some coins trending up while "
            "others bleed) can signal early rotation into stronger assets."
        )
    else:
        opinion = (
            "The market is in a consolidation phase — no strong directional bias in the "
            "current data. Attention is concentrated on a few specific coins rather than "
            "broad market moves. Trending and news-heavy coins in this environment "
            "stand out more since the noise floor is lower."
        )

    # Wrap opinion text
    for line in _wrap(opinion, 90):
        console.print(f"  [italic dim]{line}[/italic dim]")


# ─── Per-coin briefs ──────────────────────────────────────────────────────────

def _render_coin_brief(coin, articles, rank):
    verdict, color, reasons, flags, action = _coin_verdict(coin)

    symbol = coin["symbol"]
    name = coin["name"]
    conf = coin["confidence_pct"]
    change = coin["price_change_24h"]
    price = coin["current_price"]
    change_color = "green" if change >= 0 else "red"

    console.print()
    console.print(Rule(
        f"[bold]#{rank}  {name}  ({symbol})[/bold]  "
        f"[{change_color}]{change:+.1f}%[/{change_color}]  "
        f"·  ${price:,.4g}  "
        f"·  Confidence: [{color}]{conf}%[/{color}]",
        style="dim"
    ))

    # Verdict badge
    console.print(f"\n  [{color}][bold] {verdict} [/bold][/{color}]  {action}\n")

    # Signal bullets
    for r in reasons:
        console.print(f"  [dim]•[/dim] {r}")

    # Warning flags
    if flags:
        console.print()
        for f in flags:
            console.print(f"  [yellow]!![/yellow] [yellow]{f}[/yellow]")

    # Headlines
    coin_articles = articles.get(coin["id"], [])
    if coin_articles:
        console.print()
        console.print("  [bold dim]Recent headlines:[/bold dim]")
        for art in coin_articles:
            source = f"[dim]({art['source']})[/dim]"
            console.print(f"  [dim]›[/dim] {art['title']}  {source}")


# ─── Investment opinion ───────────────────────────────────────────────────────

def _render_investment_opinion(scores):
    console.print()
    console.print(Rule("[bold]MY TAKE  ·  (NOT FINANCIAL ADVICE)[/bold]", style="magenta"))
    console.print()
    console.print(
        "  [italic dim]The following is a rule-based signal analysis, not a financial recommendation.\n"
        "  Crypto is highly volatile. Never invest more than you can afford to lose.[/italic dim]"
    )
    console.print()

    # Pick top candidates by different signal profiles
    top_overall = [c for c in scores if c["confidence_pct"] >= 40][:3]
    high_news = sorted(scores, key=lambda c: c["news_count"], reverse=True)[:2]
    high_trend = [c for c in scores if c["trending_rank"] and c["trending_rank"] <= 3]
    vol_anomaly = sorted(scores, key=lambda c: c["volume_norm"], reverse=True)[:2]

    mood, mood_color, avg_change = _market_mood(scores)

    console.print(f"  [bold]If I were allocating based purely on current signals:[/bold]")
    console.print()

    if top_overall:
        names = ", ".join(f"[bold cyan]{c['name']} ({c['symbol']})[/bold cyan]" for c in top_overall)
        console.print(f"  [bold green]Highest conviction[/bold green] — {names}")
        console.print(
            "  [dim]These coins have the strongest combined signal across news, trending, and volume "
            "in today's data. All three signals converging is rare and meaningful.[/dim]"
        )
        console.print()

    if high_news and high_news[0]["news_count"] >= 5:
        c = high_news[0]
        console.print(
            f"  [bold blue]News-driven attention[/bold blue] — "
            f"[bold cyan]{c['name']} ({c['symbol']})[/bold cyan]  "
            f"[dim]{c['news_count']} articles[/dim]"
        )
        if c["price_change_24h"] >= 0:
            console.print(
                "  [dim]Heavy coverage with stable/rising price = market is absorbing news positively.[/dim]"
            )
        else:
            console.print(
                "  [dim]Heavy coverage but price is falling — news may be negative or sell-the-news. "
                "Caution warranted.[/dim]"
            )
        console.print()

    if high_trend:
        c = high_trend[0]
        console.print(
            f"  [bold orange3]Trending speculative play[/bold orange3] — "
            f"[bold cyan]{c['name']} ({c['symbol']})[/bold cyan]  "
            f"[dim]#{c['trending_rank']} trending[/dim]"
        )
        if c["news_count"] == 0:
            console.print(
                "  [dim]Trending without news backing = pure momentum/speculation. "
                "Can run hard but has no fundamental catalyst visible in current data. "
                "Higher risk, higher potential reward.[/dim]"
            )
        else:
            console.print(
                "  [dim]Trending with news support = attention is grounded in real events. "
                "More sustainable than pure speculation-driven trending.[/dim]"
            )
        console.print()

    # Market-context advice
    if mood == "BEARISH":
        console.print(
            "  [bold red]Market context:[/bold red] [dim]We're in a broad downtrend. "
            "High-confidence coins here are showing [italic]relative[/italic] strength — "
            "they're getting attention even while the market sells off. "
            "If this is a short-term fear spike, these are where recovery leadership tends to form. "
            "Sizing smaller and waiting for confirmation is reasonable in this environment.[/dim]"
        )
    elif mood == "BULLISH":
        console.print(
            "  [bold green]Market context:[/bold green] [dim]Broad market is moving up. "
            "Riding high-confidence coins in a bull tape is lower risk than in a downtrend. "
            "Watch for over-extension — coins up 20%+ in 24h on news alone often retrace.[/dim]"
        )
    else:
        console.print(
            "  [bold yellow]Market context:[/bold yellow] [dim]Mixed/neutral market. "
            "Selective plays on coins with real signal separation are the cleaner setups — "
            "broad market isn't giving a directional edge right now.[/dim]"
        )

    console.print()
    console.print(Rule(style="dim"))


# ─── Entry point ─────────────────────────────────────────────────────────────

def render_brief(scores, news_articles, top_n=10):
    """Render the full market brief + per-coin analysis + investment opinion."""
    _render_market_overview(scores)
    console.print()
    console.print(Rule("[bold]TOP COIN BREAKDOWN[/bold]", style="cyan"))

    for rank, coin in enumerate(scores[:top_n], start=1):
        _render_coin_brief(coin, news_articles, rank)

    _render_investment_opinion(scores)


# ─── Utility ─────────────────────────────────────────────────────────────────

def _wrap(text, width=90):
    """Simple word-wrap for plain strings."""
    words = text.split()
    lines = []
    current = []
    length = 0
    for word in words:
        if length + len(word) + 1 > width and current:
            lines.append(" ".join(current))
            current = [word]
            length = len(word)
        else:
            current.append(word)
            length += len(word) + 1
    if current:
        lines.append(" ".join(current))
    return lines
