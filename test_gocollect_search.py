#!/usr/bin/env python3
"""
Test GoCollect Collectibles API search functionality
"""
import os
import logging
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')

from data_manager import search_gocollect_collectibles, link_issue_to_gocollect
from run_workflow import setup_database
from models import Issue, Series

def test_gocollect_search():
    """Test GoCollect search and linking"""

    print("\n" + "="*70)
    print("🔍 TESTING GOCOLLECT COLLECTIBLES API")
    print("="*70 + "\n")

    # Test 1: Direct search
    print("1️⃣ Testing direct GoCollect search:")
    print("-" * 70)

    test_cases = [
        ("Amazing Spider-Man", "300"),
        ("Batman", "1"),
        ("Cage", "3"),
    ]

    for series, issue_num in test_cases:
        print(f"\nSearching: {series} #{issue_num}")
        results = search_gocollect_collectibles(series, issue_num)

        if results:
            print(f"  ✅ Found {len(results)} results")
            first = results[0]
            print(f"  Top match:")
            print(f"    - ID: {first.get('id', 'N/A')}")
            print(f"    - Title: {first.get('title', 'N/A')}")
            print(f"    - Name: {first.get('name', 'N/A')}")
        else:
            print(f"  ❌ No results found")

    # Test 2: Link existing comic in database
    print("\n\n2️⃣ Testing database linking:")
    print("-" * 70)

    db = setup_database()
    issue = db.query(Issue).join(Series).filter(Series.title == "Cage").first()

    if issue:
        print(f"\nLinking: {issue.series.title} #{issue.issue_number}")
        success = link_issue_to_gocollect(db, issue)

        if success:
            print(f"  ✅ Successfully linked to GoCollect!")

            # Verify cross-reference was created
            from models import SourceXref, Source
            gocollect_source = db.query(Source).filter(Source.name == "GoCollect").first()
            xref = db.query(SourceXref).filter_by(
                source_id=gocollect_source.id,
                entity_type='issue',
                entity_id=issue.id
            ).first()

            if xref:
                print(f"  GoCollect ID: {xref.external_id}")

                # Test 3: Try to get pricing with the new link
                print("\n3️⃣ Testing pricing with GoCollect link:")
                print("-" * 70)
                from data_manager import get_gocollect_pricing
                pricing = get_gocollect_pricing(xref.external_id, "9.4")

                if pricing and pricing.get('value'):
                    print(f"  ✅ Pricing found: ${pricing['value']}")
                else:
                    print(f"  ⚠️  No pricing data (comic may not have graded sales)")
            else:
                print(f"  ❌ Cross-reference not found in database")
        else:
            print(f"  ❌ Failed to link")
    else:
        print("  ❌ No test comic found in database")

    db.close()

    print("\n" + "="*70)
    print("✅ TEST COMPLETE")
    print("="*70 + "\n")

if __name__ == "__main__":
    test_gocollect_search()
