#!/usr/bin/env python3
"""
Upload Basic Comic Inventory to Odoo
Simplified version - Vision analysis only, no API lookups
"""
import os
import sys
import logging
from pathlib import Path
from dotenv import load_dotenv
import json

load_dotenv()

from vision_processor import analyze_comic_image
from odoo_integration import get_odoo_connector

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('upload_inventory.log'),
        logging.StreamHandler()
    ]
)

def calculate_grade_from_defects(defects_str):
    """
    Calculate CGC grade based on defects
    Simplified version from the full grading engine
    """
    if not defects_str or defects_str == 'no_defects':
        return 9.8, "Near Mint/Mint"

    # Start at perfect 10.0
    grade = 10.0

    # Defect deductions (simplified)
    defect_deductions = {
        # Cover defects
        'cover_crease_light': -0.5,
        'cover_crease_moderate': -1.0,
        'cover_crease_heavy': -2.0,
        'cover_tear_small': -0.5,
        'cover_tear_large': -2.0,
        'cover_staining': -0.5,
        'cover_chipping': -0.3,
        'cover_writing': -1.0,
        'cover_soiling': -0.3,

        # Spine defects
        'spine_tick': -0.2,
        'spine_stress': -0.5,
        'spine_roll': -0.5,
        'spine_split': -1.5,

        # Corner defects
        'corner_blunt': -0.2,
        'corner_crease': -0.3,
        'corner_missing': -2.0,

        # Page defects
        'pages_yellowing_light': -0.3,
        'pages_yellowing_moderate': -0.5,
        'pages_brittleness': -0.5,
        'pages_staining': -0.5,

        # Other
        'rubbing_light': -0.2,
        'rubbing_moderate': -0.5,
        'restoration': -3.0,
        'staple_rust': -0.3,
        'staple_detached': -1.0,
    }

    # Apply deductions
    defects = defects_str.split(',')
    for defect in defects:
        defect = defect.strip()
        if defect in defect_deductions:
            grade += defect_deductions[defect]

    # Round to valid CGC grade (0.5 increments)
    grade = max(0.5, min(10.0, grade))
    grade = round(grade * 2) / 2

    # Grade labels
    if grade >= 9.9:
        label = "Gem Mint"
    elif grade >= 9.6:
        label = "Near Mint/Mint"
    elif grade >= 9.2:
        label = "Near Mint"
    elif grade >= 9.0:
        label = "Near Mint-"
    elif grade >= 8.5:
        label = "Very Fine/Near Mint"
    elif grade >= 8.0:
        label = "Very Fine"
    elif grade >= 7.5:
        label = "Very Fine-"
    elif grade >= 6.5:
        label = "Fine/Very Fine"
    elif grade >= 6.0:
        label = "Fine"
    else:
        label = "Good/Fine or Lower"

    return grade, label


def upload_comics(sample_dir='sample_comics', limit=None, resume=False):
    """
    Upload comics to Odoo with basic vision analysis only

    Args:
        sample_dir: Directory with comic images
        limit: Max number to process (for testing)
        resume: Skip already processed files
    """
    sample_path = Path(sample_dir)

    if not sample_path.exists():
        print(f"❌ Directory not found: {sample_dir}")
        return

    # Get all image files
    image_files = (
        list(sample_path.glob('*.jpg')) +
        list(sample_path.glob('*.jpeg')) +
        list(sample_path.glob('*.png'))
    )

    # Load progress if resuming
    progress_file = Path('upload_progress.json')
    processed = set()
    if resume and progress_file.exists():
        with open(progress_file, 'r') as f:
            progress = json.load(f)
            processed = set(progress.get('processed', []))
        print(f"📋 Resuming - {len(processed)} already processed")

    # Filter out already processed
    if resume:
        image_files = [f for f in image_files if f.name not in processed]

    # Apply limit
    if limit:
        image_files = image_files[:limit]
        print(f"⚠️  LIMIT: Processing only {limit} images")

    if not image_files:
        print(f"❌ No images to process")
        return

    print(f"\n{'='*80}")
    print(f"BASIC COMIC INVENTORY UPLOAD TO ODOO")
    print(f"{'='*80}")
    print(f"Directory: {sample_dir}")
    print(f"Total images: {len(image_files)}")
    print(f"Already processed: {len(processed)}")
    print(f"To process: {len(image_files)}")
    print(f"{'='*80}\n")

    # Get Odoo connector
    odoo = get_odoo_connector()
    if not odoo.enabled:
        print("❌ Odoo not configured or connection failed")
        return

    stats = {
        'total': len(image_files),
        'uploaded': 0,
        'skipped': 0,
        'errors': 0
    }

    for i, img_path in enumerate(image_files, 1):
        filename = img_path.name

        print(f"\n{i}/{len(image_files)} Processing: {filename}")

        try:
            # Vision analysis
            print(f"   🔍 Analyzing image...")
            metadata = analyze_comic_image(str(img_path))

            series = metadata.get('series_title', 'Unknown Series')
            issue = metadata.get('issue_number', 'Unknown')
            publisher = metadata.get('publisher', 'Unknown')
            defects = metadata.get('defects', 'no_defects')

            print(f"   📖 Series: {series}")
            print(f"   🔢 Issue: #{issue}")
            print(f"   🏢 Publisher: {publisher}")

            # Calculate grade
            grade, grade_label = calculate_grade_from_defects(defects)
            print(f"   🎯 Grade: {grade} ({grade_label})")

            # Prepare data for Odoo
            comic_data = {
                'series': series,
                'issue_number': issue,
                'publisher': publisher,
                'grade': grade,
                'grade_label': grade_label,
                'raw_value': 0,  # No pricing yet
                'graded_value': 0,  # No pricing yet
                'cgc_recommendation': 'PENDING ANALYSIS',
                'expected_roi': 0,
                'grading_cost': 0
            }

            # Upload to Odoo
            print(f"   📤 Uploading to Odoo...")
            product_id = odoo.create_product(comic_data, str(img_path))

            if product_id:
                print(f"   ✅ Uploaded! (Product ID: {product_id})")
                stats['uploaded'] += 1
                processed.add(filename)
            else:
                print(f"   ⚠️  Upload failed (check logs)")
                stats['errors'] += 1

        except Exception as e:
            print(f"   ❌ Error: {e}")
            logging.error(f"Failed to process {filename}: {e}", exc_info=True)
            stats['errors'] += 1

        # Save progress every 10 items
        if i % 10 == 0:
            with open(progress_file, 'w') as f:
                json.dump({'processed': list(processed)}, f)

    # Final progress save
    with open(progress_file, 'w') as f:
        json.dump({'processed': list(processed)}, f)

    # Summary
    print(f"\n{'='*80}")
    print(f"UPLOAD SUMMARY")
    print(f"{'='*80}")
    print(f"Total processed: {stats['total']}")
    print(f"✅ Uploaded: {stats['uploaded']}")
    print(f"⚠️  Errors: {stats['errors']}")
    print(f"{'='*80}\n")

    print(f"✅ Upload complete!")
    print(f"📁 Check your Odoo inventory at: {os.getenv('ODOO_URL')}")
    print(f"📋 Progress saved to: {progress_file}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description='Upload basic comic inventory to Odoo')
    parser.add_argument('--limit', type=int, help='Limit number of comics to process (for testing)')
    parser.add_argument('--resume', action='store_true', help='Resume from previous run')
    parser.add_argument('--yes', '-y', action='store_true', help='Skip confirmation prompts')

    args = parser.parse_args()

    print("\n🚀 Starting basic inventory upload...")
    print("This version uses VISION ONLY - no API lookups")
    print("Comics will be marked as 'Pending Analysis' for pricing\n")

    if args.limit:
        print(f"⚠️  TEST MODE: Processing only {args.limit} comics\n")
        if not args.yes:
            input("Press Enter to continue or Ctrl+C to cancel...")
    else:
        print("📦 This will upload ALL 3,093 comics to Odoo")
        print("⏱️  Estimated time: 3-4 hours\n")
        if not args.yes:
            response = input("Continue? (yes/no): ")
            if response.lower() not in ['yes', 'y']:
                print("Cancelled.")
                sys.exit(0)

    upload_comics(limit=args.limit, resume=args.resume)
