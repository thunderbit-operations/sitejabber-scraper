"""Core scraper for Sitejabber company reviews."""

from __future__ import annotations

import json
from typing import Any

import requests
from bs4 import BeautifulSoup

from .headers import get_headers

BASE_URL = "https://www.sitejabber.com/reviews/{domain}"

DEFAULT_TIMEOUT = 20

# JSON-LD @type values Sitejabber uses for the company object.
_ORG_TYPES = {"Organization", "LocalBusiness"}


def _as_list(value: Any) -> list:
    """Normalize a JSON-LD value that may be a single object or a list."""
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _type_matches(node: Any, wanted: set[str]) -> bool:
    t = node.get("@type") if isinstance(node, dict) else None
    if isinstance(t, list):
        return any(x in wanted for x in t)
    return t in wanted


class SitejabberScraper:
    """Scraper for Sitejabber company reviews via embedded JSON-LD.

    Sitejabber renders a ``<script type="application/ld+json">`` block on each
    company page containing the company's aggregate rating plus an array of the
    most recent reviews shown on the first page. This scraper parses that block,
    which is faster and more stable than scraping the visible HTML.
    """

    def __init__(
        self,
        timeout: int = DEFAULT_TIMEOUT,
        session: requests.Session | None = None,
    ):
        self.timeout = timeout
        self.session = session or requests.Session()
        self.session.headers.update(get_headers())

    def scrape(self, company_domain: str, count: int | None = None) -> dict:
        """Scrape reviews for a company by its domain (e.g. ``amazon.com``).

        Returns a dict with the company name, aggregate rating, review count,
        and a ``reviews`` list. ``count`` optionally caps the number of reviews
        returned.
        """
        html = self._fetch(company_domain)
        result = self.parse(html)
        if count is not None:
            result["reviews"] = result["reviews"][:count]
        return result

    def _fetch(self, company_domain: str) -> str:
        url = BASE_URL.format(domain=company_domain.strip().lower())
        # allow_redirects is required: Sitejabber 301s some pages to its
        # smartcustomer.com mirror, which serves the same JSON-LD payload.
        resp = self.session.get(
            url, timeout=self.timeout, allow_redirects=True
        )
        resp.raise_for_status()
        return resp.text

    def parse(self, html: str) -> dict:
        """Parse a Sitejabber company page HTML string into structured data."""
        soup = BeautifulSoup(html, "html.parser")
        org = None
        for tag in soup.find_all("script", attrs={"type": "application/ld+json"}):
            raw = tag.string or tag.get_text() or ""
            raw = raw.strip()
            if not raw:
                continue
            try:
                data = json.loads(raw)
            except (ValueError, TypeError):
                continue
            for node in self._iter_nodes(data):
                if _type_matches(node, _ORG_TYPES):
                    org = node
                    break
            if org is not None:
                break

        if org is None:
            raise ValueError(
                "Could not find Organization/LocalBusiness JSON-LD on page "
                "(layout may have changed or company not found)."
            )

        agg = org.get("aggregateRating") or {}
        aggregate_rating = _to_float(agg.get("ratingValue"))
        review_count = _to_int(agg.get("reviewCount") or agg.get("ratingCount"))

        reviews = [self._parse_review(r) for r in _as_list(org.get("review"))]

        return {
            "company_name": org.get("name"),
            "company_domain": _extract_domain(org),
            "aggregate_rating": aggregate_rating,
            "review_count": review_count,
            "best_rating": _to_float(agg.get("bestRating")),
            "worst_rating": _to_float(agg.get("worstRating")),
            "reviews": reviews,
        }

    @staticmethod
    def _iter_nodes(data: Any):
        """Yield candidate JSON-LD nodes from a graph, list, or single object."""
        for item in _as_list(data):
            if not isinstance(item, dict):
                continue
            if "@graph" in item:
                for sub in _as_list(item["@graph"]):
                    if isinstance(sub, dict):
                        yield sub
            else:
                yield item

    @staticmethod
    def _parse_review(review: dict) -> dict:
        if not isinstance(review, dict):
            return {}
        author = review.get("author") or {}
        if not isinstance(author, dict):
            author = {"name": author}
        rating = review.get("reviewRating") or {}
        if not isinstance(rating, dict):
            rating = {}
        return {
            "rating": _to_float(rating.get("ratingValue")),
            "headline": review.get("headline") or review.get("name"),
            "review_body": review.get("reviewBody"),
            "date_published": review.get("datePublished"),
            "author_name": author.get("name"),
            "author_url": author.get("url"),
            "url": review.get("url"),
        }


def _extract_domain(org: dict) -> str | None:
    same = org.get("sameAs")
    if isinstance(same, list):
        return same[0] if same else None
    return same


def _to_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None
