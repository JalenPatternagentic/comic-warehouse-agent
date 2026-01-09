#!/usr/bin/env python3
"""
Rename comic image files based on their actual titles and issue numbers
Creates backup mapping file in case you need to revert
"""
import os
import json
from pathlib import Path
from dotenv import load_dotenv
import re

load_dotenv()

from vision_processor import analyze_comic_image

def sanitize_filename(name: str) -> str:
    """Convert a comic title to a safe filename"""
    # Remove or replace problematic characters
    name = name.replace("'", "")
    name = name.replace('"', '')
    name = name.replace(':', '-')
    name = name.replace('/', '-')
    name = name.replace('\\', '-')
    name = name.replace('?', '')
    name = name.replace('*', '')
    name = name.replace('<', '')
    name = name.replace('>', '')
    name = name.replace('|', '')

    # Replace multiple spaces with single underscore
    name = re.sub(r'\s+', '_', name)

    # Remove special characters, keep only alphanumeric, underscore, hyphen
    name = re.sub(r'[^\w\-]', '', name)

    # Limit length
    if len(name) > 100:
        name = name[:100]

    return name

def generate_new_filename(metadata: dict, original_filename: str) -> str:
    """
    Generate a new filename from comic metadata

    Format: SeriesTitle_IssueNumber.jpg
    Example: Iron_Man_286.jpg
            TMNT_28.jpg
            Fathom_14.jpg
    """
    series = metadata.get('series_title', '') or ''
    issue = metadata.get('issue_number', '') or ''

    # Handle None values
    if series:
        series = series.strip()
    if issue:
        issue = issue.strip()

    # Get file extension
    ext = Path(original_filename).suffix

    # If we don't have series title, use original
    if not series:
        return original_filename

    # Sanitize series name
    series_clean = sanitize_filename(series)

    # Build new name
    if issue:
        new_name = f"{series_clean}_{issue}{ext}"
    else:
        new_name = f"{series_clean}{ext}"

    return new_name

def rename_comics(sample_dir: str = 'sample_comics', dry_run: bool = True, limit: int = None):
    """
    Rename all comic files in the directory

    Args:
        sample_dir: Directory containing comic images
        dry_run: If True, only show what would be renamed (don't actually rename)
        limit: Maximum number of files to process (for testing)
    """
    sample_path = Path(sample_dir)

    if not sample_path.exists():
        print(f"❌ Directory not found: {sample_dir}")
        return

    # Get all image files
    image_files = list(sample_path.glob('*.jpg')) + list(sample_path.glob('*.jpeg')) + list(sample_path.glob('*.png'))

    # Apply limit if specified
    if limit:
        image_files = image_files[:limit]
        print(f"⚠️  LIMIT: Processing only first {limit} images")

    if not image_files:
        print(f"❌ No image files found in {sample_dir}")
        return

    print(f"{'='*80}")
    print(f"COMIC FILE RENAMING TOOL")
    print(f"{'='*80}")
    print(f"Mode: {'DRY RUN (no changes)' if dry_run else 'LIVE (will rename files)'}")
    print(f"Directory: {sample_dir}")
    print(f"Found {len(image_files)} images")
    print(f"{'='*80}\n")

    rename_mapping = {}
    rename_count = 0
    skip_count = 0

    # Tracking validation stats
    stats = {
        'total': len(image_files),
        'successful': 0,
        'validation_failures': [],
        'errors': [],
        'missing_issue_numbers': 0,
        'missing_series_titles': 0,
        'complete_metadata': 0
    }

    for i, img_path in enumerate(image_files, 1):
        original_name = img_path.name

        print(f"{i}/{len(image_files)} Processing: {original_name}")

        try:
            # Analyze the comic
            print(f"   🔍 Scanning comic...")
            metadata = analyze_comic_image(str(img_path))

            series = metadata.get('series_title', 'Unknown')
            issue = metadata.get('issue_number', 'No issue')
            evidence = metadata.get('evidence_text', [])
            confidence = metadata.get('metadata_confidence', 0)

            print(f"   📖 Found: {series} #{issue}")
            print(f"   📝 Evidence: {evidence[:3]}...")
            print(f"   🎯 Confidence: {confidence:.2f}")

            # Track validation stats
            if not series or series == 'Unknown':
                stats['missing_series_titles'] += 1
                stats['validation_failures'].append({
                    'file': original_name,
                    'reason': 'Missing series title',
                    'evidence': evidence
                })

            if not issue or issue == 'No issue':
                stats['missing_issue_numbers'] += 1
                if series and series != 'Unknown':
                    stats['validation_failures'].append({
                        'file': original_name,
                        'reason': 'Missing issue number (validation rejected)',
                        'series': series,
                        'evidence': evidence
                    })

            if series and series != 'Unknown' and issue and issue != 'No issue':
                stats['complete_metadata'] += 1

            # Generate new filename
            new_name = generate_new_filename(metadata, original_name)

            # Check if name would change
            if new_name == original_name:
                print(f"   ⏭️  Keeping original name (no metadata to use)")
                skip_count += 1
                continue

            stats['successful'] += 1

            # Check for conflicts
            new_path = sample_path / new_name
            if new_path.exists() and new_path != img_path:
                # Add number suffix to avoid conflict
                base = new_path.stem
                ext = new_path.suffix
                counter = 1
                while new_path.exists():
                    new_name = f"{base}_{counter}{ext}"
                    new_path = sample_path / new_name
                    counter += 1
                print(f"   ⚠️  Conflict detected, using: {new_name}")

            print(f"   ➡️  New name: {new_name}")

            # Store mapping
            rename_mapping[original_name] = {
                'new_name': new_name,
                'series': series,
                'issue': issue,
                'evidence': evidence
            }

            # Actually rename (if not dry run)
            if not dry_run:
                img_path.rename(new_path)
                print(f"   ✅ Renamed!")
            else:
                print(f"   💭 Would rename (dry run)")

            rename_count += 1

        except Exception as e:
            print(f"   ❌ Error: {e}")
            skip_count += 1

        print()

    # Save mapping file
    mapping_file = Path(sample_dir) / 'rename_mapping.json'
    with open(mapping_file, 'w') as f:
        json.dump(rename_mapping, f, indent=2)

    print(f"{'='*80}")
    print(f"SUMMARY")
    print(f"{'='*80}")
    print(f"{'Would rename' if dry_run else 'Renamed'}: {rename_count} files")
    print(f"Skipped: {skip_count} files")
    print(f"Mapping saved to: {mapping_file}")

    if dry_run:
        print(f"\n⚠️  This was a DRY RUN. No files were actually renamed.")
        print(f"To rename for real, run with dry_run=False")
    else:
        print(f"\n✅ Files have been renamed!")
        print(f"📁 Check your {sample_dir} folder")

    print(f"{'='*80}")

def undo_rename(sample_dir: str = 'sample_comics'):
    """Undo the renaming using the mapping file"""
    mapping_file = Path(sample_dir) / 'rename_mapping.json'

    if not mapping_file.exists():
        print("❌ No rename_mapping.json found. Cannot undo.")
        return

    with open(mapping_file, 'r') as f:
        mapping = json.load(f)

    print(f"Reverting {len(mapping)} files...")

    for original_name, info in mapping.items():
        new_name = info['new_name']
        new_path = Path(sample_dir) / new_name
        original_path = Path(sample_dir) / original_name

        if new_path.exists():
            new_path.rename(original_path)
            print(f"✅ {new_name} → {original_name}")
        else:
            print(f"⚠️  {new_name} not found, skipping")

    print(f"\n✅ Undo complete!")

if __name__ == "__main__":
    import sys

    # Check arguments
    if len(sys.argv) > 1 and sys.argv[1] == '--undo':
        undo_rename()
    elif len(sys.argv) > 1 and sys.argv[1] == '--live':
        print("⚠️  LIVE MODE - Files will be renamed!")
        input("Press Enter to continue or Ctrl+C to cancel...")
        rename_comics(dry_run=False)
    else:
        print("Running in DRY RUN mode (safe - no changes will be made)")
        print("To see what would happen...\n")
        rename_comics(dry_run=True)
        print("\nTo actually rename files, run: python3 rename_comics.py --live")
        print("To undo renames, run: python3 rename_comics.py --undo")
