#!/usr/bin/env python3
"""Test improved Comic Vine search with multiple comics"""
from dotenv import load_dotenv
load_dotenv()

from data_manager import search_comicvine_volume

test_titles = [
    "MICHAEL TURNER'S FATHOM",
    "SUPERBOY AND THE LEGION OF SUPER-HEROES",
    "EASTMAN AND LAIRD'S TEENAGE MUTANT NINJA TURTLES",
]

for title in test_titles:
    print(f'\n{"="*70}')
    print(f'Searching for: {title}')
    print('='*70)

    results = search_comicvine_volume(title)

    if results:
        top_match = results[0]
        print(f'✅ TOP MATCH: {top_match.get("name")}')
        print(f'   Publisher: {top_match.get("publisher", {}).get("name", "Unknown")}')
        print(f'   Start Year: {top_match.get("start_year", "Unknown")}')
        print(f'   Match Score: {top_match.get("_match_score", 0):.3f}')
    else:
        print('❌ No results found')
