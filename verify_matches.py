#!/usr/bin/env python3
"""
Verify Comic Vine matches for scanned comics
Shows top 3 matches for each comic so you can confirm the right one
"""
from dotenv import load_dotenv
load_dotenv()

from vision_processor import analyze_comic_image
from data_manager import search_comicvine_volume
from pathlib import Path

# Test with a few sample comics
sample_dir = Path('sample_comics')
test_images = [
    'IMG_20250822_163548115.jpg',  # Star Wars Tales
    'IMG_20250903_150531634.jpg',   # Fathom
    'IMG_20250827_132055912.jpg',   # Legion of Super-Heroes
]

for img_name in test_images:
    img_path = sample_dir / img_name
    if not img_path.exists():
        continue

    print(f'\n{"="*80}')
    print(f'IMAGE: {img_name}')
    print('='*80)

    # Get vision analysis
    vision_result = analyze_comic_image(str(img_path))
    print(f'\n🔍 VISION EXTRACTED:')
    print(f'   Title: {vision_result["series_title"]}')
    print(f'   Issue: {vision_result["issue_number"]}')
    print(f'   Publisher: {vision_result["publisher"]}')

    # Search Comic Vine
    print(f'\n🔎 COMIC VINE SEARCH RESULTS (Top 3):')
    results = search_comicvine_volume(vision_result["series_title"])

    for i, result in enumerate(results[:3], 1):
        print(f'\n   {i}. {result.get("name")}')
        pub_data = result.get("publisher")
        publisher = pub_data.get("name") if pub_data else "Unknown"
        print(f'      Publisher: {publisher}')
        print(f'      Start Year: {result.get("start_year", "Unknown")}')
        print(f'      Match Score: {result.get("_match_score", 0):.3f}')
        print(f'      Comic Vine ID: {result.get("id")}')

        if i == 1:
            print(f'      ⭐ THIS IS THE ONE THAT WILL BE USED')

    if not results:
        print('   ❌ No Comic Vine matches found')

print(f'\n{"="*80}')
print('Review the matches above. Are they correct for your actual comics?')
print('='*80)
