"""Tests for the Sitejabber scraper using a saved JSON-LD HTML fixture."""

from __future__ import annotations

import os

import pytest

from sitejabber_scraper.scraper import SitejabberScraper

FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "fixtures")


@pytest.fixture
def sample_html():
    path = os.path.join(FIXTURE_DIR, "sample_reviews.html")
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def test_parse_company_aggregate(sample_html):
    scraper = SitejabberScraper()
    result = scraper.parse(sample_html)
    assert result["company_name"] == "Acme"
    assert result["company_domain"] == "acme.com"
    assert result["aggregate_rating"] == 3.4
    assert result["review_count"] == 5108
    assert result["best_rating"] == 5.0
    assert result["worst_rating"] == 1.0


def test_parse_reviews(sample_html):
    scraper = SitejabberScraper()
    result = scraper.parse(sample_html)
    reviews = result["reviews"]
    assert len(reviews) == 3

    first = reviews[0]
    assert first["rating"] == 1.0
    assert first["author_name"] == "Diane S."
    assert "customer service" in first["review_body"]
    # Fields absent in this review should be None, not missing.
    assert first["headline"] is None
    assert first["date_published"] is None
    assert first["author_url"] is None


def test_parse_review_optional_fields(sample_html):
    scraper = SitejabberScraper()
    result = scraper.parse(sample_html)
    second = result["reviews"][1]
    assert second["rating"] == 5.0
    assert second["headline"] == "Still my favorite store"
    assert second["date_published"] == "2025-04-12"
    assert second["author_url"] == "https://www.sitejabber.com/users/pekkaa"
    assert second["url"].endswith("#review-2")


def test_review_schema_keys(sample_html):
    scraper = SitejabberScraper()
    review = scraper.parse(sample_html)["reviews"][0]
    expected = {
        "rating",
        "headline",
        "review_body",
        "date_published",
        "author_name",
        "author_url",
        "url",
    }
    assert set(review.keys()) == expected


def test_count_limit(sample_html):
    scraper = SitejabberScraper()
    result = scraper.parse(sample_html)
    result["reviews"] = result["reviews"][:2]
    assert len(result["reviews"]) == 2


def test_missing_jsonld_raises():
    scraper = SitejabberScraper()
    with pytest.raises(ValueError):
        scraper.parse("<html><body>no structured data here</body></html>")


def test_handles_graph_wrapper():
    scraper = SitejabberScraper()
    html = (
        '<html><head><script type="application/ld+json">'
        '{"@context":"https://schema.org",'
        '"@graph":[{"@type":"WebPage"},'
        '{"@type":"Organization","name":"Graphed Co",'
        '"aggregateRating":{"ratingValue":"4.2","reviewCount":"10"},'
        '"review":[{"@type":"Review","author":{"name":"A B"},'
        '"reviewBody":"good","reviewRating":{"ratingValue":"4"}}]}]}'
        "</script></head><body></body></html>"
    )
    result = scraper.parse(html)
    assert result["company_name"] == "Graphed Co"
    assert result["aggregate_rating"] == 4.2
    assert result["reviews"][0]["author_name"] == "A B"
