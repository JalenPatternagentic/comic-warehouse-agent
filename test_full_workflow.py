#!/usr/bin/env python3
"""
Test the complete workflow with multiple comics to verify:
1. Web pricing works with reasonable bounds
2. ALL comics sync to Odoo (with images)
3. Only high-value comics save to database
"""
import os
import logging
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Import custom modules
from run_workflow import setup_database, list_image_files, process_single_comic
from progress_tracker import ProgressTracker

def test_workflow():
    """Process first 3 comics to test the complete workflow"""

    print("\n" + "="*60)
    print("🧪 TESTING COMPLETE WORKFLOW")
    print("="*60 + "\n")
    print("Testing:")
    print("  ✓ Web pricing with reasonable bounds ($2-$10,000)")
    print("  ✓ ALL comics → Odoo (with images)")
    print("  ✓ Only high-value → separate database")
    print("\n" + "="*60 + "\n")

    # Setup
    db_session = setup_database()
    progress = ProgressTracker()

    # Get first 3 image files
    all_images = list_image_files('sample_comics')
    if not all_images:
        print("❌ No images found in sample_comics folder")
        return

    # Filter to real images (IMG_*.jpg)
    test_images = [img for img in all_images if img['name'].startswith('IMG_')][:3]

    if not test_images:
        print("❌ No IMG_*.jpg images found")
        return

    print(f"📸 Testing with {len(test_images)} comics:\n")

    # Process them
    for i, test_image in enumerate(test_images, 1):
        print(f"\n{'='*60}")
        print(f"COMIC {i}/{len(test_images)}: {test_image['name']}")
        print(f"{'='*60}\n")

        try:
            process_single_comic(db_session, test_image, progress)
        except Exception as e:
            print(f"\n❌ Failed: {e}")
            import traceback
            traceback.print_exc()

    # Show results
    stats = progress.get_stats()
    print("\n" + "="*60)
    print("📊 TEST RESULTS")
    print("="*60)
    print(f"✅ Processed: {stats['total_processed']}")
    print(f"⏭️  Skipped: {stats['total_skipped']}")
    print(f"❌ Failed: {stats['total_failed']}")
    print(f"\nCheck Odoo inventory to verify:")
    print(f"  - Products created with images")
    print(f"  - Organized in Comics/Publisher categories")
    print(f"  - Both high-value AND catalog comics included")
    print("="*60 + "\n")

    db_session.close()

if __name__ == "__main__":
    test_workflow()
