#!/usr/bin/env python3
"""
Test script to verify new pricing workflow
"""
import os
import logging
from dotenv import load_dotenv

load_dotenv()

# Setup logging to see what's happening
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

from run_workflow import setup_database, process_single_comic

def test_pricing():
    """Test new pricing logic on a single comic"""

    print("\n" + "="*70)
    print("🧪 TESTING NEW PRICING WORKFLOW")
    print("="*70 + "\n")

    # Initialize database
    db = setup_database()

    # Test with Batman - major title that should have GoCollect pricing
    test_images = [
        {'id': 'sample_comics/Batman_No_Mans_Land_1.jpg', 'name': 'Batman_No_Mans_Land_1.jpg'},
    ]

    print("📝 NOTE: Testing with Batman (major title)")
    print("         Should test full pricing chain with GoCollect data\n")

    for image in test_images:
        print(f"\n{'='*70}")
        print(f"Testing: {image['name']}")
        print(f"{'='*70}\n")

        try:
            process_single_comic(db, image, progress_tracker=None)
        except Exception as e:
            print(f"\n❌ ERROR: {e}")
            import traceback
            traceback.print_exc()

    db.close()

    print("\n" + "="*70)
    print("✅ TEST COMPLETE")
    print("="*70 + "\n")

if __name__ == "__main__":
    test_pricing()
