"""Renders crypto confidence data as terminal tables and matplotlib charts."""

from datetime import datetime

import matplotlib
matplotlib.use("Agg")  # Non-interactive backend
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib.colors import LinearSegmentedColormap
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text

console = Console()

# Color gradient for confidence bars
CONFIDENCE_CMAP = LinearSegmentedColormap.from_list(
    "confidence", ["#ff4444", "#ffaa00", "#44cc44"]
)


def _fmt_volume(vol):
    """Format volume as human-readable string."""
    if vol >= 1e12:
        return f"${vol / 1e12:.1f}T"
    if vol >= 1e9:
        return f"${vol / 1e9:.1f}B"
    if vol >= 1e6:
        return f"${vol / 1e6:.1f}M"
    if vol >= 1e3:
        return f"${vol / 1e3:.1f}K"
    return f"${vol:.0f}"


def _confidence_color(pct):
    """Return rich color name based on confidence percentage."""
    if pct >= 70:
        return "green"
    if pct >= 40:
        return "yellow"
    return "red"


def render_terminal(scores, top_n=20):
    """Print a rich table of the top coins to the terminal."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    header = Text(f"Crypto Attention & Confidence Dashboard\n{now}", style="bold cyan")
    console.print(Panel(header, border_style="cyan"))

    table = Table(
        title=f"Top {min(top_n, len(scores))} Coins by Confidence",
        show_lines=False,
        header_style="bold white",
        border_style="dim",
    )
    table.add_column("#", style="dim", width=3, justify="right")
    table.add_column("Coin", style="bold", min_width=12)
    table.add_column("Symbol", width=7)
    table.add_column("Confidence", justify="right", width=12)
    table.add_column("News", justify="right", width=6)
    table.add_column("Trending", justify="center", width=9)
    table.add_column("24h Volume", justify="right", min_width=11)
    table.add_column("24h Change", justify="right", width=11)

    for i, coin in enumerate(scores[:top_n]):
        conf_pct = coin["confidence_pct"]
        color = _confidence_color(conf_pct)
        trending_str = f"#{coin['trending_rank']}" if coin["trending_rank"] else "-"
        change = coin["price_change_24h"]
        change_color = "green" if change >= 0 else "red"

        table.add_row(
            str(i + 1),
            coin["name"],
            coin["symbol"],
            f"[{color}]{conf_pct}%[/{color}]",
            str(coin["news_count"]),
            trending_str,
            _fmt_volume(coin["total_volume"]),
            f"[{change_color}]{change:+.1f}%[/{change_color}]",
        )

    console.print(table)
    console.print()


def render_charts(scores, output_path="crypto_dashboard.png", top_n=15):
    """Generate a 2x2 matplotlib dashboard and save to file."""
    display = scores[:top_n]
    if not display:
        console.print("[red]No data to chart.[/red]")
        return None

    names = [f"{c['symbol']}" for c in display]
    confidences = [c["confidence_pct"] for c in display]
    news_norms = [c["news_norm"] for c in display]
    trending_norms = [c["trending_norm"] for c in display]
    volume_norms = [c["volume_norm"] for c in display]
    volumes = [c["total_volume"] for c in display]
    news_counts = [max(c["news_count"], 1) for c in display]

    plt.style.use("dark_background")
    fig, axes = plt.subplots(2, 2, figsize=(16, 10))
    fig.suptitle(
        "Crypto Attention & Confidence Dashboard",
        fontsize=16,
        fontweight="bold",
        color="white",
        y=0.98,
    )
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    fig.text(0.5, 0.945, now, ha="center", fontsize=10, color="gray")

    # --- Top-left: Confidence bar chart ---
    ax1 = axes[0, 0]
    colors = [CONFIDENCE_CMAP(c / 100) for c in confidences]
    bars = ax1.barh(range(len(names)), confidences, color=colors, edgecolor="none")
    ax1.set_yticks(range(len(names)))
    ax1.set_yticklabels(names, fontsize=9)
    ax1.invert_yaxis()
    ax1.set_xlabel("Confidence %", fontsize=10)
    ax1.set_title("Overall Confidence Score", fontsize=12, fontweight="bold")
    ax1.set_xlim(0, 105)
    for i, (bar, val) in enumerate(zip(bars, confidences)):
        ax1.text(val + 1, i, f"{val}%", va="center", fontsize=8, color="white")

    # --- Top-right: Stacked signal breakdown ---
    ax2 = axes[0, 1]
    y_pos = range(len(names))
    ax2.barh(y_pos, news_norms, label="News (35%)", color="#4488ff", edgecolor="none")
    ax2.barh(
        y_pos,
        trending_norms,
        left=news_norms,
        label="Trending (35%)",
        color="#ff8844",
        edgecolor="none",
    )
    left_2 = [n + t for n, t in zip(news_norms, trending_norms)]
    ax2.barh(
        y_pos,
        volume_norms,
        left=left_2,
        label="Volume (30%)",
        color="#44cc88",
        edgecolor="none",
    )
    ax2.set_yticks(range(len(names)))
    ax2.set_yticklabels(names, fontsize=9)
    ax2.invert_yaxis()
    ax2.set_xlabel("Normalized Signal Strength", fontsize=10)
    ax2.set_title("Signal Breakdown", fontsize=12, fontweight="bold")
    ax2.legend(loc="lower right", fontsize=8)

    # --- Bottom-left: Scatter (Volume vs Confidence) ---
    ax3 = axes[1, 0]
    all_vols = [c["total_volume"] for c in scores if c["total_volume"] > 0]
    all_confs = [c["confidence_pct"] for c in scores if c["total_volume"] > 0]
    all_news = [max(c["news_count"], 1) * 30 for c in scores if c["total_volume"] > 0]
    if all_vols:
        scatter = ax3.scatter(
            all_vols, all_confs, s=all_news, alpha=0.6, c=all_confs,
            cmap=CONFIDENCE_CMAP, edgecolors="white", linewidths=0.5,
        )
        ax3.set_xscale("log")
        ax3.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: _fmt_volume(x)))
        # Label top coins
        for coin in scores[:5]:
            if coin["total_volume"] > 0:
                ax3.annotate(
                    coin["symbol"], (coin["total_volume"], coin["confidence_pct"]),
                    fontsize=8, color="white", ha="left",
                    xytext=(5, 5), textcoords="offset points",
                )
    ax3.set_xlabel("24h Volume (log)", fontsize=10)
    ax3.set_ylabel("Confidence %", fontsize=10)
    ax3.set_title("Volume vs. Confidence", fontsize=12, fontweight="bold")

    # --- Bottom-right: Summary table ---
    ax4 = axes[1, 1]
    ax4.axis("off")
    table_data = []
    for i, c in enumerate(scores[:10]):
        trending_str = f"#{c['trending_rank']}" if c["trending_rank"] else "-"
        table_data.append([
            f"{i + 1}",
            c["symbol"],
            f"{c['confidence_pct']}%",
            str(c["news_count"]),
            trending_str,
            _fmt_volume(c["total_volume"]),
        ])

    if table_data:
        tbl = ax4.table(
            cellText=table_data,
            colLabels=["#", "Coin", "Conf%", "News", "Trend", "Volume"],
            loc="center",
            cellLoc="center",
        )
        tbl.auto_set_font_size(False)
        tbl.set_fontsize(9)
        tbl.scale(1, 1.4)
        for key, cell in tbl.get_celld().items():
            cell.set_edgecolor("#555555")
            if key[0] == 0:
                cell.set_facecolor("#333333")
                cell.set_text_props(color="white", fontweight="bold")
            else:
                cell.set_facecolor("#1a1a1a")
                cell.set_text_props(color="white")
        ax4.set_title("Top 10 Summary", fontsize=12, fontweight="bold", pad=20)

    plt.tight_layout(rect=[0, 0, 1, 0.93])
    plt.savefig(output_path, dpi=150, bbox_inches="tight", facecolor="#111111")
    plt.close()

    return output_path
