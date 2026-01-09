#!/usr/bin/env python3
"""Test eBay pricing for a single comic"""
from dotenv import load_dotenv
load_dotenv()

from data_manager import search_ebay_listings

# Test with Iron Man #286
series_title = "Iron Man"
issue_number = "286"

ebay_query = f"{series_title} {issue_number} comic"
print(f"Searching eBay for: {ebay_query}\n")

listings = search_ebay_listings(ebay_query)

print(f"Found {len(listings)} listings\n")

if listings:
    print("First 5 listings:")
    for i, listing in enumerate(listings[:5], 1):
        title = listing.get('title', 'No title')
        price_info = listing.get('price', {})
        price = price_info.get('value', 'N/A')
        currency = price_info.get('currency', 'USD')

        print(f"{i}. {title}")
        print(f"   Price: {price} {currency}")
        print()
