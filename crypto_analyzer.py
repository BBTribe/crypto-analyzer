#!/usr/bin/env python3
"""
Crypto Attention & Confidence Analyzer

Identifies which cryptocurrencies currently have the most news coverage,
social attention, and trading volume using free APIs (no keys required).

Usage:
    python crypto_analyzer.py
"""

import sys
import os

# Force UTF-8 output on Windows (avoids cp1252 encoding errors for box-drawing chars)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from rich.console import Console

console = Console()


def main():
    console.print("\n[bold cyan]Crypto Attention & Confidence Analyzer[/bold cyan]")
    console.print("[dim]Fetching live data from CoinGecko + RSS feeds...[/dim]\n")

    # Fetch data
    from data_fetcher import fetch_all

    trending, markets, news_mentions, news_articles = fetch_all()

    if not markets and not trending:
        console.print("[bold red]Error: Could not fetch any data. Check your internet connection.[/bold red]")
        sys.exit(1)

    console.print()

    # Compute confidence scores
    from confidence_engine import compute_scores

    scores = compute_scores(trending, markets, news_mentions)

    if not scores:
        console.print("[bold red]Error: No coins to analyze.[/bold red]")
        sys.exit(1)

    # Render confidence table
    from visualizer import render_terminal, render_charts

    render_terminal(scores, top_n=20)

    # Generate chart
    output_dir = os.path.dirname(os.path.abspath(__file__))
    chart_path = os.path.join(output_dir, "crypto_dashboard.png")
    result = render_charts(scores, output_path=chart_path, top_n=15)

    if result:
        console.print(f"[green]Dashboard chart saved to:[/green] {result}")

    # Render news brief + opinions
    from news_brief import render_brief

    render_brief(scores, news_articles, top_n=10)

    console.print("[dim]Data sources: CoinGecko API, CoinTelegraph RSS, NewsBTC RSS[/dim]\n")


if __name__ == "__main__":
    main()
