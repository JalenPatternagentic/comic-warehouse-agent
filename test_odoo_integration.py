#!/usr/bin/env python3
"""
Quick test to verify Odoo integration works with a single comic
"""
import os
import logging
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Import custom modules
from run_workflow import setup_database, list_image_files, process_single_comic
from progress_tracker import ProgressTracker

def test_single_comic():
    """Process just one comic to test the complete workflow including Odoo sync"""

    print("\n" + "="*60)
    print("🧪 TESTING ODOO INTEGRATION WITH SINGLE COMIC")
    print("="*60 + "\n")

    # Setup
    db_session = setup_database()
    progress = ProgressTracker()

    # Get first image file - try to find a well-known comic
    all_images = list_image_files('sample_comics')
    if not all_images:
        print("❌ No images found in sample_comics folder")
        return

    # Find an actual image file (IMG_*.jpg files are real photos)
    test_image = None
    for img in all_images:
        if img['name'].startswith('IMG_'):
            test_image = img
            break

    if not test_image:
        test_image = all_images[0]

    print(f"📸 Test Image: {test_image['name']}\n")

    # Process it
    try:
        process_single_comic(db_session, test_image, progress)
        print("\n" + "="*60)
        print("✅ TEST COMPLETE - Check Odoo to verify product was created!")
        print("="*60)
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db_session.close()

if __name__ == "__main__":
    test_single_comic()
