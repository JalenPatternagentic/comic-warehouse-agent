#!/usr/bin/env python3
"""
Test eBay pricing with new filtering rules
"""
import os
import logging
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')

from run_workflow import setup_database, process_single_comic

def test_ebay_pricing():
    """Test full workflow with eBay pricing"""

    print("\n" + "="*70)
    print("🧪 TESTING FULL WORKFLOW WITH EBAY PRICING")
    print("="*70 + "\n")

    db = setup_database()

    # Test with a real comic image
    test_image = {
        'id': 'sample_comics/IMG_20250903_150531634.jpg',
        'name': 'IMG_20250903_150531634.jpg'
    }

    print(f"Processing: {test_image['name']}")
    print("="*70 + "\n")

    try:
        process_single_comic(db, test_image, progress_tracker=None)
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()

    db.close()

    print("\n" + "="*70)
    print("✅ TEST COMPLETE")
    print("="*70 + "\n")

if __name__ == "__main__":
    test_ebay_pricing()
