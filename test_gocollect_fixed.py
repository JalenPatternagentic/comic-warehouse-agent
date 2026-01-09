#!/usr/bin/env python3
"""
Test the FIXED GoCollect integration in data_manager.py
"""
import os
import sys
from dotenv import load_dotenv

load_dotenv()

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from data_manager import search_gocollect_collectibles, get_gocollect_pricing

print("=" * 60)
print("TEST: Fixed GoCollect Integration in data_manager.py")
print("=" * 60)

# Test 1: Search for a comic
print("\n[TEST 1] Search for 'Amazing Spider-Man' #300")
print("-" * 60)

results = search_gocollect_collectibles("Amazing Spider-Man", "300")

if results:
    print(f"SUCCESS! Found {len(results)} results:")
    for r in results[:3]:
        item_id = r.get('item_id')
        name = r.get('name')
        print(f"  - ID: {item_id} | {name}")

    # Get first item_id for pricing test
    test_id = results[0].get('item_id')
else:
    print("No results found")
    test_id = 93358  # Known ID for ASM #300

# Test 2: Get pricing for the comic
print(f"\n[TEST 2] Get pricing for item_id={test_id} at grade 9.8")
print("-" * 60)

pricing = get_gocollect_pricing(str(test_id), "9.8")

if pricing:
    print("SUCCESS! Pricing data:")
    print(f"  Title: {pricing.get('title')} #{pricing.get('issue_number')}")
    print(f"  FMV: ${pricing.get('fmv')}")

    # Check for metrics
    metrics = pricing.get('metrics', {})
    if metrics:
        if '30' in metrics:
            m30 = metrics['30']
            print(f"  30-day: {m30.get('sold_count')} sales, avg ${m30.get('average_price')}")
        if '90' in metrics:
            m90 = metrics['90']
            print(f"  90-day: {m90.get('sold_count')} sales, avg ${m90.get('average_price')}")

    # Check for grades array (V2 response without specific grade)
    grades = pricing.get('grades', [])
    if grades:
        print(f"  Available grades: {len(grades)}")
        for g in grades[:5]:
            print(f"    Grade {g.get('grade')}: FMV ${g.get('fmv')}")
else:
    print("No pricing data returned")

# Test 3: Get ALL grades (no specific grade)
print(f"\n[TEST 3] Get ALL grades for item_id={test_id}")
print("-" * 60)

all_pricing = get_gocollect_pricing(str(test_id))  # No grade = all grades

if all_pricing:
    grades = all_pricing.get('grades', [])
    if grades:
        print(f"SUCCESS! Found {len(grades)} grade levels:")
        # Show grades with FMV
        grades_with_fmv = [g for g in grades if g.get('fmv')]
        print(f"  Grades with FMV data: {len(grades_with_fmv)}")
        for g in grades_with_fmv[:5]:
            print(f"    Grade {g.get('grade')}: FMV ${g.get('fmv')}")
    else:
        print(f"  Single grade response: FMV ${all_pricing.get('fmv')}")
else:
    print("No pricing data returned")

print("\n" + "=" * 60)
print("TESTS COMPLETE")
print("=" * 60)
