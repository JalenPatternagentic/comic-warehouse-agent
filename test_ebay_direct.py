#!/usr/bin/env python3
"""
Direct test of eBay pricing functions with existing database comic
"""
import os
import logging
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')

from run_workflow import setup_database, get_raw_comic_value, get_graded_comic_value
from models import Issue, Series

def test_ebay_direct():
    """Test eBay pricing directly with existing comic"""

    print("\n" + "="*70)
    print("🧪 TESTING EBAY PRICING (Direct)")
    print("="*70 + "\n")

    db = setup_database()

    # Get Supergirl #10 from database
    issue = db.query(Issue).join(Series).filter(
        Series.title == "Supergirl",
        Issue.issue_number == "10"
    ).first()

    if not issue:
        print("❌ Test comic not found, trying Cage #3...")
        issue = db.query(Issue).join(Series).filter(
            Series.title == "Cage",
            Issue.issue_number == "3"
        ).first()

    if not issue:
        print("❌ No test comics found in database")
        return

    print(f"Testing with: {issue.series.title} #{issue.issue_number}")
    print(f"Publisher: {issue.series.publisher}")
    print(f"Comic ID: {issue.id}\n")
    print("="*70)

    # Test RAW pricing
    print("\n📊 TESTING RAW (UNGRADED) PRICING:")
    print("-" * 70)
    print("Trying pricing sources in order:")
    print("  1. GoCollect RAW")
    print("  2. eBay sold listings (ungraded, filtered)")
    print("  3. Web scraper\n")

    raw_value = get_raw_comic_value(db, issue)

    if raw_value:
        print(f"\n✅ RAW VALUE: ${raw_value:.2f}")
    else:
        print(f"\n❌ NO RAW VALUE FOUND")

    # Test GRADED pricing
    print("\n\n📊 TESTING GRADED PRICING (CGC 9.4):")
    print("-" * 70)
    print("Trying pricing sources in order:")
    print("  1. GoCollect CGC 9.4")
    print("  2. eBay sold listings (CGC 9.4, filtered)\n")

    graded_value = get_graded_comic_value(db, issue, 9.4)

    if graded_value:
        print(f"\n✅ GRADED VALUE: ${graded_value:.2f}")
    else:
        print(f"\n❌ NO GRADED VALUE FOUND")

    # Calculate ROI if we have both
    print("\n\n" + "="*70)
    print("📈 ROI CALCULATION")
    print("="*70)

    if raw_value and graded_value:
        grading_cost = 30  # Approximate
        roi = graded_value - raw_value - grading_cost

        print(f"Comic: {issue.series.title} #{issue.issue_number}")
        print(f"Raw Value (current): ${raw_value:.2f}")
        print(f"Graded Value (CGC 9.4): ${graded_value:.2f}")
        print(f"Grading Cost: ${grading_cost:.2f}")
        print(f"Expected ROI: ${roi:.2f}")

        if roi >= 50:
            print(f"\n✅ RECOMMENDATION: SEND TO CGC")
        elif roi >= 20:
            print(f"\n⚠️  RECOMMENDATION: MARGINAL")
        else:
            print(f"\n❌ RECOMMENDATION: DO NOT SEND")

    elif raw_value:
        print(f"⚠️  Found RAW pricing (${raw_value:.2f}) but no GRADED pricing")
        print("   eBay may not have sold CGC 9.4 copies of this comic")
    elif graded_value:
        print(f"⚠️  Found GRADED pricing (${graded_value:.2f}) but no RAW pricing")
    else:
        print("❌ No pricing data available")
        print("   This comic would be SKIPPED in the workflow")

    db.close()

    print("\n" + "="*70)
    print("✅ TEST COMPLETE")
    print("="*70 + "\n")

if __name__ == "__main__":
    test_ebay_direct()
