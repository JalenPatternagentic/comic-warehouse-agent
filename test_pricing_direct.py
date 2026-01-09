#!/usr/bin/env python3
"""
Direct test of pricing functions with existing database comics
"""
import os
import logging
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')

from run_workflow import setup_database, get_raw_comic_value, get_graded_comic_value
from models import Issue, Series

def test_pricing_functions():
    """Test pricing functions directly with database comics"""

    print("\n" + "="*70)
    print("🧪 DIRECT PRICING FUNCTION TEST")
    print("="*70 + "\n")

    db = setup_database()

    # Get a Marvel comic from database
    issue = db.query(Issue).join(Series).filter(Series.title == "Cage").first()

    if not issue:
        print("❌ No comics found in database to test")
        return

    print(f"Testing with: {issue.series.title} #{issue.issue_number}")
    print(f"Publisher: {issue.series.publisher}")
    print(f"-" * 70)

    # Test RAW pricing
    print("\n📊 Testing RAW (ungraded) pricing fallback chain:")
    print("-" * 70)
    raw_value = get_raw_comic_value(db, issue)
    if raw_value:
        print(f"✅ RAW VALUE FOUND: ${raw_value:.2f}")
    else:
        print(f"❌ NO RAW VALUE FOUND")

    # Test GRADED pricing
    print("\n📊 Testing GRADED pricing (9.4):")
    print("-" * 70)
    graded_value = get_graded_comic_value(db, issue, 9.4)
    if graded_value:
        print(f"✅ GRADED VALUE FOUND: ${graded_value:.2f}")
    else:
        print(f"❌ NO GRADED VALUE FOUND")

    # Summary
    print("\n" + "="*70)
    print("📈 SUMMARY")
    print("="*70)
    if raw_value and graded_value:
        roi = graded_value - raw_value - 30  # Minus grading cost
        print(f"Comic: {issue.series.title} #{issue.issue_number}")
        print(f"Raw Value: ${raw_value:.2f}")
        print(f"Graded Value (9.4): ${graded_value:.2f}")
        print(f"Potential ROI: ${roi:.2f}")
        print(f"\n✅ PRICING WORKFLOW WORKING!")
    elif raw_value:
        print(f"⚠️  Found raw pricing (${raw_value:.2f}) but no graded pricing")
        print("   GoCollect may not have this comic in their database")
    elif graded_value:
        print(f"⚠️  Found graded pricing (${graded_value:.2f}) but no raw pricing")
        print("   Unusual - check fallback chain")
    else:
        print("❌ No pricing data available from any source")
        print("   This comic would be SKIPPED (correct behavior)")

    db.close()

    print("\n" + "="*70)
    print("✅ TEST COMPLETE")
    print("="*70 + "\n")

if __name__ == "__main__":
    test_pricing_functions()
