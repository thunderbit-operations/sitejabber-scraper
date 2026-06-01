"""Command-line interface for the Sitejabber scraper."""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys

from .scraper import SitejabberScraper


def _to_csv(result: dict) -> str:
    """Flatten the result into a per-review CSV, repeating company columns."""
    reviews = result.get("reviews", [])
    company_cols = {
        "company_name": result.get("company_name"),
        "company_domain": result.get("company_domain"),
        "aggregate_rating": result.get("aggregate_rating"),
        "review_count": result.get("review_count"),
    }
    if not reviews:
        # Still emit the company-level row so output is never empty.
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=list(company_cols.keys()))
        writer.writeheader()
        writer.writerow(company_cols)
        return buf.getvalue()

    fieldnames = list(company_cols.keys()) + list(reviews[0].keys())
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for review in reviews:
        row = dict(company_cols)
        row.update(review)
        writer.writerow(row)
    return buf.getvalue()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="sitejabber",
        description="Scrape Sitejabber company reviews.",
    )
    parser.add_argument(
        "company_domain",
        help="Company domain to look up, e.g. amazon.com or walmart.com",
    )
    parser.add_argument(
        "-f",
        "--format",
        choices=["json", "csv"],
        default="json",
        help="output format: json or csv (default: json)",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="write output to a file instead of stdout",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=None,
        help="maximum number of reviews to return",
    )
    args = parser.parse_args(argv)

    scraper = SitejabberScraper()
    try:
        result = scraper.scrape(args.company_domain, count=args.count)
    except Exception as exc:  # noqa: BLE001
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if args.format == "csv":
        output = _to_csv(result)
    else:
        output = json.dumps(result, indent=2, ensure_ascii=False)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(output)
        n = len(result.get("reviews", []))
        print(f"Wrote {n} reviews to {args.output}", file=sys.stderr)
    else:
        print(output)

    return 0


if __name__ == "__main__":
    sys.exit(main())
