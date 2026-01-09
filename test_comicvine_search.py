#!/usr/bin/env python3
"""Test improved Comic Vine search"""
from dotenv import load_dotenv
load_dotenv()

from data_manager import search_comicvine_volume

# Test with the extracted title from vision
extracted_title = "Star Wars Tales: A Jedi's Weapon - Free Comic Book Day"

print(f'Searching for: {extracted_title}')
print('='*70)

results = search_comicvine_volume(extracted_title)

print(f'\nFound {len(results)} results:\n')

for i, result in enumerate(results[:5]):  # Show top 5
    print(f'{i+1}. {result.get("name")}')
    print(f'   Publisher: {result.get("publisher", {}).get("name", "Unknown")}')
    print(f'   Start Year: {result.get("start_year", "Unknown")}')
    print(f'   Match Score: {result.get("_match_score", 0):.3f}')
    print()
