#!/usr/bin/env python3
"""
Debug script to trace exactly why GoCollect isn't working
"""
import os
import logging
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(level=logging.DEBUG, format='%(levelname)s - %(message)s')

from run_workflow import setup_database
from models import Issue, Series, Source, SourceXref

def debug_gocollect():
    """Debug GoCollect cross-reference lookup"""

    print("\n" + "="*70)
    print("🔍 DEBUGGING GOCOLLECT CROSS-REFERENCES")
    print("="*70 + "\n")

    db = setup_database()

    # Get a comic from the database
    issue = db.query(Issue).join(Series).filter(Series.title == "Cage").first()

    if not issue:
        print("❌ No test comic found")
        return

    print(f"Testing with: {issue.series.title} #{issue.issue_number}")
    print(f"Issue ID: {issue.id}")
    print(f"-" * 70)

    # Check if GoCollect source exists
    print("\n1️⃣ Checking if GoCollect source exists in database:")
    gocollect_source = db.query(Source).filter(Source.name == "GoCollect").first()
    if gocollect_source:
        print(f"   ✅ GoCollect source found (ID: {gocollect_source.id})")
    else:
        print(f"   ❌ GoCollect source NOT found in database")
        print(f"   This would be created on first use")

    # Check for ALL sources
    print("\n2️⃣ All sources in database:")
    all_sources = db.query(Source).all()
    for src in all_sources:
        print(f"   - {src.name} (ID: {src.id})")

    # Check for cross-references for this issue
    print(f"\n3️⃣ Cross-references for {issue.series.title} #{issue.issue_number}:")
    xrefs = db.query(SourceXref).filter_by(entity_type='issue', entity_id=issue.id).all()
    if xrefs:
        for xref in xrefs:
            source = db.query(Source).filter_by(id=xref.source_id).first()
            print(f"   - {source.name}: External ID = {xref.external_id}")
    else:
        print(f"   ❌ NO cross-references found for this issue")

    # Check for GoCollect-specific cross-reference
    if gocollect_source:
        print(f"\n4️⃣ Looking for GoCollect cross-reference specifically:")
        gocollect_xref = db.query(SourceXref).filter_by(
            source_id=gocollect_source.id,
            entity_type='issue',
            entity_id=issue.id
        ).first()

        if gocollect_xref:
            print(f"   ✅ GoCollect cross-reference FOUND!")
            print(f"   GoCollect ID: {gocollect_xref.external_id}")
        else:
            print(f"   ❌ GoCollect cross-reference NOT FOUND")
            print(f"   This is why GoCollect pricing fails!")

    # Check ALL GoCollect cross-references
    print(f"\n5️⃣ Total GoCollect cross-references in entire database:")
    if gocollect_source:
        all_gocollect_xrefs = db.query(SourceXref).filter_by(source_id=gocollect_source.id).all()
        print(f"   Count: {len(all_gocollect_xrefs)}")
        if all_gocollect_xrefs:
            print(f"   (GoCollect cross-references exist for other comics)")
        else:
            print(f"   ❌ ZERO GoCollect cross-references in database")
            print(f"   THIS IS THE PROBLEM!")

    # Summary
    print("\n" + "="*70)
    print("📊 DIAGNOSIS")
    print("="*70)

    if not gocollect_source:
        print("Issue: GoCollect source hasn't been created yet")
        print("Solution: Will be auto-created when needed")
    elif gocollect_xref:
        print("✅ GoCollect cross-reference exists - pricing should work")
        print("   If pricing still fails, check API key or GoCollect API")
    else:
        print("❌ CONFIRMED: Missing GoCollect cross-reference")
        print("\nRoot Cause:")
        print("  - Comic Vine creates cross-references automatically")
        print("  - GoCollect does NOT (no search function implemented)")
        print("\nSolution Options:")
        print("  1. Implement GoCollect search to auto-create cross-refs")
        print("  2. Use eBay API instead (has search built-in)")
        print("  3. Manually add GoCollect IDs to database")

    db.close()

    print("\n" + "="*70 + "\n")

if __name__ == "__main__":
    debug_gocollect()
