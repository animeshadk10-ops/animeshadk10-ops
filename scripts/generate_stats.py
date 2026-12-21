"""Generate a self-contained obsidian SVG stats card from GitHub API data."""

from __future__ import annotations

import argparse
import html
import json
import os
import urllib.request
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

OWNER = "animeshadk10-ops"

LANG_COLORS: dict[str, str] = {
    "Python": "#3572A5",
    "TypeScript": "#3178C6",
    "JavaScript": "#F1E05A",
    "HTML": "#E34C26",
    "CSS": "#A855F7",
    "Java": "#B07219",
    "Shell": "#89E051",
}


def fetch_repos(token: str | None) -> list[dict]:
    url = f"https://api.github.com/users/{OWNER}/repos?per_page=100&type=owner&sort=pushed"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "animeshadk10-ops-profile-stats",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def normalize_repo(raw: dict) -> dict:
    lang = raw.get("language")
    if not lang and isinstance(raw.get("primaryLanguage"), dict):
        lang = raw["primaryLanguage"].get("name")
    return {
        "name": raw.get("name", ""),
        "is_fork": bool(raw.get("fork") or raw.get("isFork")),
        "is_private": bool(raw.get("private") or raw.get("isPrivate")),
        "stars": int(raw.get("stargazers_count", raw.get("stargazerCount", 0)) or 0),
        "forks": int(raw.get("forks_count", raw.get("forkCount", 0)) or 0),
        "language": lang,
        "pushed_at": raw.get("pushed_at", raw.get("pushedAt", "")),
    }


def render_svg(repos: list[dict], output_path: Path) -> None:
    normalized = [normalize_repo(r) for r in repos]
    public_own = [r for r in normalized if not r["is_private"] and not r["is_fork"] and r["name"] != OWNER]
    total_stars = sum(r["stars"] for r in public_own)
    total_forks = sum(r["forks"] for r in public_own)

    lang_counts = Counter(r["language"] for r in public_own if r["language"])
    total_lang_repos = max(1, sum(lang_counts.values()))
    top_langs = lang_counts.most_common(5)

    recent = sorted(public_own, key=lambda r: r["pushed_at"], reverse=True)[:3]
    updated_date = datetime.now(UTC).strftime("%Y-%m-%d")

    # Build stacked language bar segments (width = 500px)
    bar_x = 56
    bar_y = 148
    bar_w = 500
    cursor_x = float(bar_x)
    segments: list[str] = []
    legend_items: list[str] = []

    for idx, (lang, count) in enumerate(top_langs):
        pct = (count / total_lang_repos) * 100.0
        seg_w = (count / total_lang_repos) * bar_w
        if idx == len(top_langs) - 1:
            seg_w = (bar_x + bar_w) - cursor_x
        color = LANG_COLORS.get(lang, "#64748B")
        segments.append(
            f'<rect x="{cursor_x:.1f}" y="{bar_y}" width="{max(seg_w, 2.0):.1f}" '
            f'height="12" fill="{color}"/>'
        )
        cursor_x += seg_w

        lx = bar_x + (idx % 3) * 172
        ly = 186 + (idx // 3) * 24
        legend_items.append(
            f'<circle cx="{lx + 5}" cy="{ly - 4}" r="4.5" fill="{color}"/>'
            f'<text x="{lx + 16}" y="{ly}" fill="#CBD5E1" font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', sans-serif" font-size="12.5">'
            f'{html.escape(lang)} <tspan fill="#64748B">{pct:.0f}%</tspan></text>'
        )

    recent_rows: list[str] = []
    for idx, r in enumerate(recent):
        ry = 114 + idx * 42
        lang = r["language"] or "Docs"
        color = LANG_COLORS.get(lang, "#22D3EE")
        recent_rows.append(
            f'<rect x="640" y="{ry - 20}" width="504" height="32" rx="8" fill="#0F172A" stroke="#1E293B"/>'
            f'<circle cx="658" cy="{ry - 4}" r="4" fill="{color}"/>'
            f'<text x="672" y="{ry}" fill="#E2E8F0" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="12.5" font-weight="600">{html.escape(r["name"])}</text>'
            f'<text x="1128" y="{ry}" text-anchor="end" fill="#94A3B8" font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', sans-serif" font-size="12">{html.escape(lang)}</text>'
        )

    svg = f"""<svg width="1200" height="250" viewBox="0 0 1200 250" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="cardBg" x1="0" y1="0" x2="1200" y2="250" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#070B14"/>
      <stop offset="100%" stop-color="#0D1424"/>
    </linearGradient>
    <clipPath id="barClip">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="12" rx="6"/>
    </clipPath>
  </defs>

  <rect width="1200" height="250" rx="16" fill="url(#cardBg)"/>
  <rect x="0.5" y="0.5" width="1199" height="249" rx="15.5" stroke="#1E293B"/>

  <!-- Left Panel: Metrics + Languages -->
  <text x="56" y="42" fill="#94A3B8" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="12" font-weight="600" letter-spacing="1.2">GITHUB OVERVIEW · {OWNER.upper()}</text>

  <!-- Stat Pills -->
  <rect x="56" y="60" width="154" height="58" rx="10" fill="#0F172A" stroke="#1E293B"/>
  <text x="72" y="86" fill="#22D3EE" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif" font-size="22" font-weight="800">{len(public_own)}</text>
  <text x="72" y="106" fill="#94A3B8" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif" font-size="12">Original Public Repos</text>

  <rect x="224" y="60" width="154" height="58" rx="10" fill="#0F172A" stroke="#1E293B"/>
  <text x="240" y="86" fill="#818CF8" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif" font-size="22" font-weight="800">{total_stars}</text>
  <text x="240" y="106" fill="#94A3B8" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif" font-size="12">Total Stars</text>

  <rect x="392" y="60" width="164" height="58" rx="10" fill="#0F172A" stroke="#1E293B"/>
  <text x="408" y="86" fill="#34D399" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif" font-size="22" font-weight="800">{total_forks}</text>
  <text x="408" y="106" fill="#94A3B8" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif" font-size="12">Total Forks</text>

  <!-- Language Bar -->
  <text x="56" y="138" fill="#64748B" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif" font-size="12" font-weight="600">Primary Languages Across Public Builds</text>
  <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="12" rx="6" fill="#1E293B"/>
  <g clip-path="url(#barClip)">
    {"".join(segments)}
  </g>
  {"".join(legend_items)}

  <!-- Divider -->
  <line x1="600" y1="32" x2="600" y2="218" stroke="#1E293B"/>

  <!-- Right Panel: Recently Active -->
  <text x="640" y="42" fill="#94A3B8" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="12" font-weight="600" letter-spacing="1.2">RECENTLY ACTIVE REPOSITORIES</text>
  <text x="640" y="72" fill="#64748B" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif" font-size="12.5">Latest shipped code &amp; active engineering</text>
  {"".join(recent_rows)}

  <text x="1144" y="232" text-anchor="end" fill="#475569" font-family="ui-monospace, monospace" font-size="11">auto-synced {updated_date}</text>
</svg>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(svg, encoding="utf-8", newline="\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=None, help="Optional JSON file of repos")
    parser.add_argument("--output", type=Path, default=Path("assets/stats.svg"))
    args = parser.parse_args()

    if args.input and args.input.exists():
        repos = json.loads(args.input.read_text(encoding="utf-8-sig"))
    else:
        repos = fetch_repos(os.environ.get("GITHUB_TOKEN"))
    render_svg(repos, args.output)


if __name__ == "__main__":
    main()
