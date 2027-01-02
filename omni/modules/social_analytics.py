"""Social channel analytics for OMNI: metrics, import, ranking, prompts.

Stdlib-only, offline. This module never calls a network API; it prepares
numbers and a prompt the coordinator may hand to a provider (e.g. Grok).
Engagement rates are percentages (5.0 means 5%).
"""
from __future__ import annotations

import csv
import io
import json
import math
from dataclasses import dataclass, field
from pathlib import Path


def parse_number(value) -> float:
    """Parse 1234, '1,234', '1.2k', '3M', '4.5%', '' -> float (''/None = 0)."""
    if value is None or value == "":
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace(",", "").rstrip("%")
    mult = 1.0
    if s and s[-1].lower() in "kmb":
        mult = {"k": 1e3, "m": 1e6, "b": 1e9}[s[-1].lower()]
        s = s[:-1]
    return float(s) * mult if s else 0.0


def _int(value) -> int:
    if isinstance(value, bool):
        raise ValueError("Expected a numeric metric")
    try:
        number = parse_number(value)
    except OverflowError as exc:
        raise ValueError("Metric outside numeric range") from exc
    if not math.isfinite(number) or number < 0:
        raise ValueError("Metrics must be finite non-negative counts")
    return round(number)


def _pick(data: dict, *keys, default=None):
    if not isinstance(data, dict):
        raise ValueError("Expected a metrics object")
    lower = {str(k).strip().lower(): v for k, v in data.items()}
    for key in keys:
        if key in lower and lower[key] not in (None, ""):
            return lower[key]
    return default


@dataclass
class PostMetrics:
    title: str = ""
    platform: str = ""
    views: int = 0
    likes: int = 0
    comments: int = 0
    shares: int = 0
    date: str = ""

    @property
    def engagement(self) -> int:
        return self.likes + self.comments + self.shares

    @property
    def engagement_rate(self) -> float:
        """Engagement as % of views (0.0 when views is 0)."""
        return round(100.0 * self.engagement / self.views, 4) if self.views else 0.0

    @classmethod
    def from_dict(cls, data: dict) -> "PostMetrics":
        return cls(title=str(_pick(data, "title", "name", "id", default="")),
                   platform=str(_pick(data, "platform", "channel", default="")),
                   views=_int(_pick(data, "views", "impressions", default=0)),
                   likes=_int(_pick(data, "likes", default=0)),
                   comments=_int(_pick(data, "comments", default=0)),
                   shares=_int(_pick(data, "shares", default=0)),
                   date=str(_pick(data, "date", "published", default="")))


@dataclass
class ChannelMetrics:
    platform: str
    followers: int = 0
    views: int = 0
    likes: int = 0
    comments: int = 0
    shares: int = 0
    posts: int = 0  # post count; individual posts live in post_list
    post_list: list = field(default_factory=list)

    @property
    def engagement(self) -> int:
        return self.likes + self.comments + self.shares

    def engagement_rate(self, by: str = "followers") -> float:
        """Engagement as % of followers (default) or of views."""
        base = self.views if by == "views" else self.followers
        return round(100.0 * self.engagement / base, 4) if base else 0.0

    @classmethod
    def from_dict(cls, data: dict) -> "ChannelMetrics":
        raw_posts = _pick(data, "post_list", "posts_detail", default=None)
        posts_field = _pick(data, "posts", "post_count", default=0)
        post_list = []
        if isinstance(posts_field, list):  # posts given as detail rows
            raw_posts, posts_field = posts_field, len(posts_field)
        if raw_posts is not None and not isinstance(raw_posts, list):
            raise ValueError("Expected a list of posts")
        platform = str(_pick(data, "platform", "channel", "name", default=""))
        for row in raw_posts or []:
            post = PostMetrics.from_dict(row)
            post.platform = post.platform or platform
            post_list.append(post)
        return cls(platform=platform,
                   followers=_int(_pick(data, "followers", "subscribers",
                                        "audience", default=0)),
                   views=_int(_pick(data, "views", "impressions", default=0)),
                   likes=_int(_pick(data, "likes", default=0)),
                   comments=_int(_pick(data, "comments", default=0)),
                   shares=_int(_pick(data, "shares", default=0)),
                   posts=_int(posts_field) or len(post_list),
                   post_list=post_list)

    def to_dict(self) -> dict:
        return {"platform": self.platform, "followers": self.followers,
                "views": self.views, "likes": self.likes,
                "comments": self.comments, "shares": self.shares,
                "posts": self.posts,
                "engagement": self.engagement,
                "engagement_rate": self.engagement_rate()}


def engagement_rate(metrics, by: str = "followers") -> float:
    """Engagement % for a ChannelMetrics (by followers/views) or a post."""
    if isinstance(metrics, PostMetrics):
        return metrics.engagement_rate
    return metrics.engagement_rate(by=by)


def growth_percent(current, previous):
    """% change from previous to current; None if previous is 0/unknown."""
    current, previous = parse_number(current), parse_number(previous)
    if previous == 0:
        return None
    return round(100.0 * (current - previous) / previous, 4)


def channel_growth(current: ChannelMetrics, previous: ChannelMetrics) -> dict:
    """Per-metric growth % between two snapshots of (usually) one channel."""
    out = {k: growth_percent(getattr(current, k), getattr(previous, k))
           for k in ("followers", "views", "likes", "comments", "shares",
                     "posts")}
    out["engagement"] = growth_percent(current.engagement, previous.engagement)
    out["engagement_rate"] = growth_percent(current.engagement_rate(),
                                            previous.engagement_rate())
    return out


def best_posts(posts, n: int = 5, by: str = "engagement") -> list:
    """Top-n posts by engagement (default), engagement_rate, or views.

    Accepts PostMetrics/dicts, or ChannelMetrics (their post_lists pooled).
    Ties break on views, then likes, for a stable, explainable ranking.
    """
    pool = []
    for item in posts or []:
        if isinstance(item, ChannelMetrics):
            pool.extend(item.post_list)
        elif isinstance(item, dict):
            pool.append(PostMetrics.from_dict(item))
        else:
            pool.append(item)
    key = {"engagement": lambda p: p.engagement,
           "engagement_rate": lambda p: p.engagement_rate,
           "views": lambda p: p.views}.get(by)
    if key is None:
        raise ValueError(f"by must be engagement/engagement_rate/views, got {by!r}")
    pool.sort(key=lambda p: (key(p), p.views, p.likes), reverse=True)
    return pool[:max(0, n)]


rank_posts = best_posts


def parse_csv(text: str) -> list:
    """CSV with a header row -> [ChannelMetrics]. Extra columns ignored."""
    rows = csv.DictReader(io.StringIO(text))
    try:
        return [ChannelMetrics.from_dict(row) for row in rows
                if any((value or "").strip() for key, value in row.items() if key)]
    except csv.Error as exc:
        raise ValueError("Invalid metrics CSV") from exc


def parse_json(text: str) -> list:
    """JSON list of channels, {'channels': [...]}, or one channel object."""
    data = json.loads(text)
    if isinstance(data, dict):
        data = data.get("channels", data.get("platforms", [data]))
    if not isinstance(data, list):
        raise ValueError("Expected a list of channels")
    return [ChannelMetrics.from_dict(r) for r in data]


def load_csv(path) -> list:
    return parse_csv(Path(path).read_text(encoding="utf-8-sig"))


def load_json(path) -> list:
    return parse_json(Path(path).read_text(encoding="utf-8-sig"))


def import_metrics(path) -> list:
    """Load .csv or .json metrics by file suffix."""
    suffix = Path(path).suffix.lower()
    if suffix == ".csv":
        return load_csv(path)
    if suffix == ".json":
        return load_json(path)
    raise ValueError(f"unsupported metrics file type: {suffix!r} (use .csv/.json)")


def summarize_channels(channels) -> dict:
    channels = list(channels or [])
    totals = {k: sum(getattr(c, k) for c in channels) for k in
              ("followers", "views", "likes", "comments", "shares", "posts")}
    totals["engagement"] = sum(c.engagement for c in channels)
    best = max(channels, key=lambda c: c.engagement_rate(), default=None)
    return {"channels": len(channels), "totals": totals,
            "avg_engagement_rate": (round(
                sum(c.engagement_rate() for c in channels) / len(channels), 4)
                if channels else 0.0),
            "best_platform_by_engagement_rate": best.platform if best else None}


def build_grok_prompt(channels, goal: str = None, previous=None,
                      top_posts: int = 5) -> str:
    """Prompt asking Grok for an optimization analysis of these metrics.

    Pure string builder: no network call, no keys. ``previous`` is an
    optional earlier snapshot list, matched to channels by platform.
    """
    channels = list(channels or [])
    prev = {c.platform.lower(): c for c in (previous or [])}
    lines = ["You are a social-media growth analyst. Analyse the channel "
             "metrics below and give a practical optimization plan.",
             f"Goal: {goal or 'grow followers and engagement'}", "",
             "Channel metrics (engagement = likes + comments + shares; "
             "engagement rate = engagement as % of followers):"]
    for c in channels:
        line = (f"- {c.platform}: followers={c.followers}, views={c.views}, "
                f"likes={c.likes}, comments={c.comments}, shares={c.shares}, "
                f"posts={c.posts}, engagement={c.engagement}, "
                f"engagement_rate={c.engagement_rate():.2f}%")
        old = prev.get(c.platform.lower())
        if old:
            g = channel_growth(c, old)
            line += (f"; growth vs previous: followers "
                     f"{_fmt_pct(g['followers'])}, views {_fmt_pct(g['views'])}, "
                     f"engagement {_fmt_pct(g['engagement'])}")
        lines.append(line)
    ranked = best_posts(channels, n=top_posts)
    if ranked:
        lines += ["", "Best-performing posts (by engagement):"]
        lines += [f"- [{p.platform}] {p.title or '(untitled)'}: views={p.views}, "
                  f"likes={p.likes}, comments={p.comments}, shares={p.shares}, "
                  f"engagement_rate={p.engagement_rate:.2f}%"
                  for p in ranked]
    lines += ["", "Please provide:",
              "1. What is working and what is underperforming, citing the numbers.",
              "2. Content pillars and hook ideas based on the best posts.",
              "3. A realistic posting cadence per platform.",
              "4. Three small experiments to run next, each with a success metric.",
              "5. KPIs to track weekly. Do not invent metrics not given above."]
    return "\n".join(lines)


def _fmt_pct(value) -> str:
    return "n/a (was 0)" if value is None else f"{value:+.2f}%"


grok_prompt = build_grok_prompt
