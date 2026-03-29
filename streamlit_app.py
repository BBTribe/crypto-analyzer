"""
Crypto Attention & Confidence Analyzer — Streamlit Web Dashboard

Run locally:   streamlit run streamlit_app.py
Deploy:        push to GitHub, connect repo at share.streamlit.io
"""

import io
import sys
import os
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib.colors import LinearSegmentedColormap
import pandas as pd
import streamlit as st

sys.path.insert(0, os.path.dirname(__file__))
from data_fetcher import fetch_all
from confidence_engine import compute_scores

# ─── Page config ──────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Crypto Analyzer",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
    .block-container { padding-top: 1.5rem; }
    .metric-box {
        background: #1e1e2e; border-radius: 10px;
        padding: 1rem 1.2rem; text-align: center;
    }
    .verdict-strong { color: #44cc44; font-weight: bold; }
    .verdict-solid  { color: #44cccc; font-weight: bold; }
    .verdict-mod    { color: #ffcc44; font-weight: bold; }
    .verdict-weak   { color: #ff8844; font-weight: bold; }
    .verdict-none   { color: #ff4444; font-weight: bold; }
    .flag-text      { color: #ffcc00; font-size: 0.85rem; }
    .headline       { color: #aaaacc; font-size: 0.85rem; }
    .take-box {
        background: #1a1a2a; border-left: 3px solid #aa44ff;
        padding: 1rem 1.2rem; border-radius: 0 8px 8px 0;
        margin-bottom: 0.8rem;
    }
</style>
""", unsafe_allow_html=True)

# ─── Data loading (cached 5 min) ──────────────────────────────────────────────

@st.cache_data(ttl=300, show_spinner=False)
def load_data():
    trending, markets, news_mentions, news_articles = fetch_all()
    scores = compute_scores(trending, markets, news_mentions)
    return scores, news_articles

# ─── Opinion helpers (mirrors news_brief.py logic) ───────────────────────────

def _coin_verdict(coin):
    conf   = coin["confidence_pct"]
    change = coin["price_change_24h"]
    news   = coin["news_count"]
    trend  = coin["trending_rank"]
    vol    = coin["volume_norm"]

    reasons, flags = [], []

    if news >= 10:
        reasons.append(f"Heavy news coverage ({news} articles) — high public awareness")
    elif news >= 5:
        reasons.append(f"Active news coverage ({news} articles)")
    elif news >= 1:
        reasons.append(f"{news} news mention{'s' if news > 1 else ''} in RSS feeds")
    else:
        reasons.append("No recent news coverage in monitored feeds")

    if trend and trend <= 3:
        reasons.append(f"Top-{trend} trending on CoinGecko — peak search/social attention")
    elif trend and trend <= 7:
        reasons.append(f"Trending #{trend} on CoinGecko")
    elif trend:
        reasons.append(f"Trending #{trend} — moderate attention")
    else:
        reasons.append("Not in CoinGecko trending list")

    if change >= 8:
        reasons.append(f"Strong upward price momentum (+{change:.1f}% in 24h)")
    elif change >= 3:
        reasons.append(f"Positive price action (+{change:.1f}% in 24h)")
    elif change <= -8:
        reasons.append(f"Significant sell-off ({change:.1f}% in 24h)")
        flags.append("Steep price drop — evaluate if news-driven or broader market")
    elif change <= -3:
        reasons.append(f"Price under pressure ({change:.1f}% in 24h)")
    else:
        reasons.append(f"Price relatively stable ({change:+.1f}% in 24h)")

    if vol >= 0.85:
        reasons.append("Exceptional volume spike — significantly above peer median")
    elif vol >= 0.65:
        reasons.append("Elevated trading volume relative to peers")
    elif vol >= 0.45:
        reasons.append("Moderate volume — in line with or above median")
    else:
        reasons.append("Below-average trading volume")

    if news >= 5 and change < -3:
        flags.append("News surge + price decline = possible negative catalyst or sell-the-news")
    if trend and trend <= 5 and news == 0:
        flags.append("Trending without news = likely speculation/momentum, not fundamentals")
    if vol >= 0.75 and not trend and news == 0:
        flags.append("Volume spike with no news or trending — investigate the catalyst")
    if change >= 5 and vol < 0.3:
        flags.append("Price up on low volume = weak conviction, may not sustain")

    if conf >= 65:
        verdict, css = "STRONG SIGNAL", "verdict-strong"
        action = "All three signals aligned. Highest attention setup in current data."
    elif conf >= 45:
        verdict, css = "SOLID SIGNAL", "verdict-solid"
        action = "Multiple signals converging. Worth close monitoring."
    elif conf >= 28:
        verdict, css = "MODERATE", "verdict-mod"
        action = "Some signal present but incomplete. Keep on watchlist."
    elif conf >= 15:
        verdict, css = "WEAK", "verdict-weak"
        action = "Low signal. No clear catalyst visible in current data."
    else:
        verdict, css = "NO SIGNAL", "verdict-none"
        action = "No meaningful news, trending, or volume signal detected."

    return verdict, css, reasons, flags, action


def _market_mood(scores):
    if not scores:
        return "UNKNOWN", "#888888", 0.0
    avg = sum(c["price_change_24h"] for c in scores) / len(scores)
    bull = sum(1 for c in scores if c["price_change_24h"] > 1)
    ratio = bull / max(len(scores), 1)
    if avg <= -4 or ratio < 0.25:
        return "BEARISH", "#ff4444", avg
    if avg >= 4 or ratio > 0.65:
        return "BULLISH", "#44cc44", avg
    if avg <= -1.5:
        return "CAUTIOUS", "#ff8844", avg
    return "NEUTRAL", "#ffcc44", avg


def _fmt_vol(v):
    if v >= 1e12: return f"${v/1e12:.1f}T"
    if v >= 1e9:  return f"${v/1e9:.1f}B"
    if v >= 1e6:  return f"${v/1e6:.1f}M"
    if v >= 1e3:  return f"${v/1e3:.1f}K"
    return f"${v:.0f}"

# ─── Chart builder ────────────────────────────────────────────────────────────

CMAP = LinearSegmentedColormap.from_list("conf", ["#ff4444", "#ffaa00", "#44cc44"])

def build_chart(scores, top_n=15):
    display = scores[:top_n]
    names       = [c["symbol"] for c in display]
    confs       = [c["confidence_pct"] for c in display]
    news_n      = [c["news_norm"] for c in display]
    trend_n     = [c["trending_norm"] for c in display]
    vol_n       = [c["volume_norm"] for c in display]

    plt.style.use("dark_background")
    fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    fig.patch.set_facecolor("#111111")

    # Left: confidence bars
    ax1 = axes[0]
    colors = [CMAP(c / 100) for c in confs]
    bars = ax1.barh(range(len(names)), confs, color=colors, edgecolor="none")
    ax1.set_yticks(range(len(names)))
    ax1.set_yticklabels(names, fontsize=9)
    ax1.invert_yaxis()
    ax1.set_xlabel("Confidence %", fontsize=10)
    ax1.set_title("Overall Confidence Score", fontsize=12, fontweight="bold")
    ax1.set_xlim(0, 108)
    ax1.set_facecolor("#111111")
    for i, (_, val) in enumerate(zip(bars, confs)):
        ax1.text(val + 1, i, f"{val}%", va="center", fontsize=8, color="white")

    # Right: stacked signal breakdown
    ax2 = axes[1]
    ax2.barh(range(len(names)), news_n,  label="News (35%)",     color="#4488ff", edgecolor="none")
    left1 = news_n
    ax2.barh(range(len(names)), trend_n, left=left1, label="Trending (35%)", color="#ff8844", edgecolor="none")
    left2 = [a + b for a, b in zip(news_n, trend_n)]
    ax2.barh(range(len(names)), vol_n,   left=left2, label="Volume (30%)",   color="#44cc88", edgecolor="none")
    ax2.set_yticks(range(len(names)))
    ax2.set_yticklabels(names, fontsize=9)
    ax2.invert_yaxis()
    ax2.set_xlabel("Normalized Signal Strength", fontsize=10)
    ax2.set_title("Signal Breakdown (News / Trending / Volume)", fontsize=12, fontweight="bold")
    ax2.legend(loc="lower right", fontsize=8)
    ax2.set_facecolor("#111111")

    plt.tight_layout()
    buf = io.BytesIO()
    plt.savefig(buf, format="png", dpi=150, bbox_inches="tight", facecolor="#111111")
    plt.close()
    buf.seek(0)
    return buf

# ─── Render ───────────────────────────────────────────────────────────────────

# Header
col_title, col_btn = st.columns([5, 1])
with col_title:
    st.title("📊 Crypto Attention & Confidence Analyzer")
    st.caption("Sources: CoinGecko API · CoinTelegraph RSS · NewsBTC RSS  |  Not financial advice.")
with col_btn:
    st.write("")
    st.write("")
    if st.button("🔄 Refresh", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

# Load data
with st.spinner("Fetching live data from CoinGecko and news feeds..."):
    try:
        scores, news_articles = load_data()
    except Exception as e:
        st.error(f"Failed to load data: {e}")
        st.stop()

now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
mood, mood_color, avg_change = _market_mood(scores)
bull_count = sum(1 for c in scores if c["price_change_24h"] > 1)
bear_count = sum(1 for c in scores if c["price_change_24h"] < -1)
top_coin   = scores[0] if scores else {}

# ─── Top metrics row ─────────────────────────────────────────────────────────
st.markdown(f"**Last updated:** {now}")
m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Market Mood", mood, delta=f"{avg_change:+.1f}% avg 24h",
          delta_color="normal" if avg_change >= 0 else "inverse")
m2.metric("Coins Analyzed", len(scores))
m3.metric("Trending", sum(1 for c in scores if c["trending_rank"]))
m4.metric("In the News", sum(1 for c in scores if c["news_count"] > 0))
m5.metric("Top Coin", f"{top_coin.get('symbol','')} {top_coin.get('confidence_pct',0)}%")

st.divider()

# ─── Confidence table ────────────────────────────────────────────────────────
st.subheader("Confidence Rankings")

rows = []
for i, c in enumerate(scores[:20]):
    trend_str = f"#{c['trending_rank']}" if c["trending_rank"] else "-"
    rows.append({
        "#":          i + 1,
        "Coin":       c["name"],
        "Symbol":     c["symbol"],
        "Confidence": c["confidence_pct"],
        "News":       c["news_count"],
        "Trending":   trend_str,
        "Volume 24h": _fmt_vol(c["total_volume"]),
        "Price":      f"${c['current_price']:,.4g}" if c["current_price"] else "-",
        "24h Chg %":  round(c["price_change_24h"], 2),
    })

df = pd.DataFrame(rows).set_index("#")

def _color_conf(val):
    if val >= 70: return "color: #44cc44; font-weight: bold"
    if val >= 40: return "color: #ffcc44; font-weight: bold"
    return "color: #ff6644"

def _color_change(val):
    return "color: #44cc44" if val >= 0 else "color: #ff4444"

styled = (
    df.style
    .applymap(_color_conf,    subset=["Confidence"])
    .applymap(_color_change,  subset=["24h Chg %"])
    .format({"Confidence": "{:.1f}%", "24h Chg %": "{:+.2f}%"})
)
st.dataframe(styled, use_container_width=True, height=500)

st.divider()

# ─── Charts ──────────────────────────────────────────────────────────────────
st.subheader("Signal Charts")
chart_buf = build_chart(scores, top_n=15)
st.image(chart_buf, use_column_width=True)

st.divider()

# ─── News brief + per-coin opinions ──────────────────────────────────────────
st.subheader("📰 News Brief & Coin Analysis")

top_n_brief = st.slider("Coins to analyze", min_value=3, max_value=20, value=10)

for rank, coin in enumerate(scores[:top_n_brief], start=1):
    verdict, css, reasons, flags, action = _coin_verdict(coin)
    change = coin["price_change_24h"]
    price  = coin["current_price"]
    change_arrow = "▲" if change >= 0 else "▼"
    change_color = "green" if change >= 0 else "red"

    label = (
        f"**#{rank}  {coin['name']} ({coin['symbol']})**  ·  "
        f":{change_color}[{change_arrow} {abs(change):.1f}%]  ·  "
        f"${price:,.4g}" if price else
        f"**#{rank}  {coin['name']} ({coin['symbol']})**  ·  "
        f":{change_color}[{change_arrow} {abs(change):.1f}%]"
    )

    with st.expander(f"#{rank}  {coin['name']} ({coin['symbol']})  |  {verdict}  |  {change:+.1f}%  ·  Conf: {coin['confidence_pct']}%"):
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Confidence", f"{coin['confidence_pct']}%")
        c2.metric("24h Change",  f"{change:+.1f}%")
        c3.metric("News Mentions", coin["news_count"])
        c4.metric("Trending Rank", f"#{coin['trending_rank']}" if coin["trending_rank"] else "—")

        st.markdown(f'<span class="{css}">■ {verdict}</span>  —  {action}', unsafe_allow_html=True)
        st.write("")

        st.markdown("**Signals:**")
        for r in reasons:
            st.markdown(f"- {r}")

        if flags:
            st.write("")
            for f in flags:
                st.markdown(f'<span class="flag-text">⚠ {f}</span>', unsafe_allow_html=True)

        coin_articles = news_articles.get(coin["id"], [])
        if coin_articles:
            st.write("")
            st.markdown("**Recent headlines:**")
            for art in coin_articles:
                if art["link"]:
                    st.markdown(f'<span class="headline">› <a href="{art["link"]}" target="_blank">{art["title"]}</a> ({art["source"]})</span>', unsafe_allow_html=True)
                else:
                    st.markdown(f'<span class="headline">› {art["title"]} ({art["source"]})</span>', unsafe_allow_html=True)

st.divider()

# ─── My Take ─────────────────────────────────────────────────────────────────
st.subheader("🧠 My Take  *(Not Financial Advice)*")
st.caption("Rule-based signal analysis only. Crypto is highly volatile. Never invest more than you can afford to lose.")

top_overall = [c for c in scores if c["confidence_pct"] >= 40][:3]
high_news   = sorted(scores, key=lambda c: c["news_count"], reverse=True)
high_trend  = [c for c in scores if c["trending_rank"] and c["trending_rank"] <= 3]

if top_overall:
    names_str = ", ".join(f"**{c['name']} ({c['symbol']})**" for c in top_overall)
    st.markdown(f"""
<div class="take-box">
<b>🟢 Highest Conviction</b> — {names_str}<br>
<span style="color:#aaa;font-size:0.9rem">
These coins have the strongest combined signal (news + trending + volume) in today's data.
All three signals converging is rare and meaningful.
</span>
</div>
""", unsafe_allow_html=True)

if high_news and high_news[0]["news_count"] >= 5:
    c = high_news[0]
    pos = c["price_change_24h"] >= 0
    commentary = (
        "Heavy coverage with stable/rising price = market absorbing news positively."
        if pos else
        "Heavy coverage but price is falling — news may be negative or sell-the-news. Caution warranted."
    )
    st.markdown(f"""
<div class="take-box">
<b>🔵 News-Driven Attention</b> — <b>{c['name']} ({c['symbol']})</b> &nbsp;·&nbsp; {c['news_count']} articles<br>
<span style="color:#aaa;font-size:0.9rem">{commentary}</span>
</div>
""", unsafe_allow_html=True)

if high_trend:
    c = high_trend[0]
    has_news = c["news_count"] > 0
    commentary = (
        "Trending with news support = attention is grounded in real events. More sustainable."
        if has_news else
        "Trending without news = pure momentum/speculation. Can run hard but no fundamental catalyst visible. Higher risk."
    )
    st.markdown(f"""
<div class="take-box">
<b>🟠 Trending Speculative Play</b> — <b>{c['name']} ({c['symbol']})</b> &nbsp;·&nbsp; #{c['trending_rank']} trending<br>
<span style="color:#aaa;font-size:0.9rem">{commentary}</span>
</div>
""", unsafe_allow_html=True)

# Market context
if mood == "BEARISH":
    ctx = ("Broad downtrend. High-confidence coins here are showing *relative strength* — "
           "getting attention even while the market sells off. If this is a fear spike, "
           "these are where recovery leadership tends to form. Sizing smaller and waiting "
           "for confirmation is reasonable in this environment.")
elif mood == "BULLISH":
    ctx = ("Broad market moving up. Riding high-confidence coins in a bull tape is lower "
           "risk than in a downtrend. Watch for over-extension — coins up 20%+ in 24h on "
           "news alone often retrace.")
else:
    ctx = ("Mixed/neutral market. Selective plays on coins with real signal separation are "
           "the cleaner setups — broad market isn't giving a directional edge right now.")

st.markdown(f"""
<div class="take-box">
<b>📊 Market Context ({mood})</b><br>
<span style="color:#aaa;font-size:0.9rem">{ctx}</span>
</div>
""", unsafe_allow_html=True)

st.write("")
st.caption("Data refreshes every 5 minutes automatically. Hit Refresh to force an update.")
