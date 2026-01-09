#!/usr/bin/env python3
"""Test filtering logic"""
from dotenv import load_dotenv
load_dotenv()

from data_manager import search_ebay_listings

# Test filtering logic
series_title = "Michael Turner's Fathom"
issue_number = "14"

listings = search_ebay_listings(f"{series_title} {issue_number} comic")

print(f"Testing filter for: {series_title} #{issue_number}")
print(f"Found {len(listings)} listings\n")

# Test search term extraction
search_terms = series_title.lower().split()
main_search_term = max([t for t in search_terms if t not in ['the', 'a', 'an', 'and', 'of', "'s", "turner's", "michael", "eastman", "laird's"]],
                       key=len, default=series_title.lower())

print(f"Main search term: '{main_search_term}'\n")

# Test filtering
filtered_count = 0
for listing in listings[:10]:
    title = listing.get('title', '').lower()
    price_info = listing.get('price', {})
    price = price_info.get('value', 0)

    has_search_term = main_search_term in title
    has_issue = str(issue_number) in title
    has_lot = any(word in title for word in ['lot', 'set of', 'bundle', 'collection'])
    has_graded = 'cgc' in title or 'cbcs' in title or 'graded' in title
    has_reprint = any(word in title for word in ['facsimile', 'reprint', 'replica'])
    price_ok = price and 1.0 <= price <= 10000.0

    passes = has_search_term and has_issue and not has_lot and not has_graded and not has_reprint and price_ok

    print(f"{'✅' if passes else '❌'} {title[:80]}")
    print(f"   Price: ${price:.2f} | Search term: {has_search_term} | Issue: {has_issue} | Lot: {has_lot} | Graded: {has_graded} | Reprint: {has_reprint}")

    if passes:
        filtered_count += 1

print(f"\nFiltered: {filtered_count} / 10")
