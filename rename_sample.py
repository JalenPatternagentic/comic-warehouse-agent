#!/usr/bin/env python3
"""Quick demo: Rename just 5 comics to show how it works"""
import sys
sys.path.insert(0, '/Users/salgado/Desktop/james-agents-main')

from rename_comics import rename_comics, generate_new_filename, sanitize_filename
from vision_processor import analyze_comic_image
from pathlib import Path

sample_dir = Path('sample_comics')
images = list(sample_dir.glob('*.jpg'))[:5]  # Just first 5

print("="*80)
print("QUICK DEMO: Renaming 5 Comics")
print("="*80)
print()

for i, img_path in enumerate(images, 1):
    original = img_path.name
    print(f"{i}/5 Processing: {original}")

    try:
        metadata = analyze_comic_image(str(img_path))

        series = metadata.get('series_title', 'Unknown')
        issue = metadata.get('issue_number', 'N/A')
        evidence = metadata.get('evidence_text', [])

        print(f"   📖 Series: {series}")
        print(f"   🔢 Issue: {issue}")
        print(f"   📝 Evidence: {evidence[:4]}")

        new_name = generate_new_filename(metadata, original)
        print(f"   ➡️  New Name: {new_name}")

        if new_name != original:
            print(f"   💭 Would rename (dry run)")
        else:
            print(f"   ⏭️  No change needed")

    except Exception as e:
        print(f"   ❌ Error: {e}")

    print()

print("="*80)
print("This was a quick demo on 5 comics.")
print("To rename all comics, use: python3 rename_comics.py")
print("="*80)
