#!/usr/bin/env python3
"""
Test GoCollect API with CORRECT base URL
Base URL: https://gocollect.com (NOT https://api.gocollect.com)
"""
import os
import requests
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GOCOLLECT_KEY")

print("=" * 60)
print("GOCOLLECT API TEST - Correct Base URL")
print("=" * 60)

if not api_key:
    print("\n[ERROR] No GOCOLLECT_KEY found in .env file")
    print("Add: GOCOLLECT_KEY=your_api_token_here")
    exit(1)

print(f"\nAPI Key: {api_key[:20]}...{api_key[-5:]}")

headers = {
    "Authorization": f"Bearer {api_key}",
    "Content-Type": "application/json",
    "Accept": "application/json"
}

# =============================================================================
# TEST 1: Search for a comic (Collectibles API)
# =============================================================================
print("\n" + "-" * 60)
print("TEST 1: Search API - Find 'Incredible Hulk #181'")
print("-" * 60)

search_url = "https://gocollect.com/api/collectibles/v1/item/search"
search_params = {
    "query": "Incredible Hulk #181",
    "cam": "Comics",
    "limit": 5
}

try:
    response = requests.get(search_url, headers=headers, params=search_params, timeout=30)
    print(f"Status Code: {response.status_code}")

    if response.status_code == 200:
        data = response.json()
        print(f"SUCCESS! Found {len(data)} results:")
        for item in data[:3]:
            print(f"  - ID: {item.get('item_id')} | {item.get('name')}")

        # Save the first item_id for Test 2
        if data:
            test_item_id = data[0].get('item_id')
            print(f"\nUsing item_id {test_item_id} for pricing test...")
    elif response.status_code == 204:
        print("No results found (empty response)")
        test_item_id = 223124  # Use known ID
    elif response.status_code == 429:
        print("RATE LIMITED - Too many requests")
        print(f"Response: {response.text}")
        test_item_id = 223124
    else:
        print(f"Error: {response.text[:500]}")
        test_item_id = 223124  # Use known ID from docs

except requests.exceptions.Timeout:
    print("TIMEOUT - Request took too long")
    test_item_id = 223124
except Exception as e:
    print(f"ERROR: {e}")
    test_item_id = 223124

# =============================================================================
# TEST 2: Get Pricing Insights (Insights API V2)
# =============================================================================
print("\n" + "-" * 60)
print(f"TEST 2: Insights API V2 - Get pricing for item_id={test_item_id}")
print("-" * 60)

insights_url = f"https://gocollect.com/api/insights/v2/item/{test_item_id}"
insights_params = {
    "grade": "9.8",
    "company": "CGC",
    "label": "Universal"
}

try:
    response = requests.get(insights_url, headers=headers, params=insights_params, timeout=30)
    print(f"Status Code: {response.status_code}")

    if response.status_code == 200:
        data = response.json()
        print(f"SUCCESS!")
        print(f"  Title: {data.get('title')} #{data.get('issue_number')}")
        print(f"  Grade: {data.get('grade')}")
        print(f"  FMV: ${data.get('fmv')}")

        metrics = data.get('metrics', {})
        if '30' in metrics:
            m30 = metrics['30']
            print(f"  30-day: {m30.get('sold_count')} sales, avg ${m30.get('average_price')}")
        if '90' in metrics:
            m90 = metrics['90']
            print(f"  90-day: {m90.get('sold_count')} sales, avg ${m90.get('average_price')}")
        if '365' in metrics:
            m365 = metrics['365']
            print(f"  365-day: {m365.get('sold_count')} sales, avg ${m365.get('average_price')}")
    elif response.status_code == 429:
        print("RATE LIMITED - Too many requests")
        print(f"Response: {response.text}")
    else:
        print(f"Error: {response.text[:500]}")

except requests.exceptions.Timeout:
    print("TIMEOUT - Request took too long")
except Exception as e:
    print(f"ERROR: {e}")

# =============================================================================
# TEST 3: Try V2 without grade (get all grades)
# =============================================================================
print("\n" + "-" * 60)
print(f"TEST 3: Insights API V2 - Get ALL grades for item_id={test_item_id}")
print("-" * 60)

insights_url_v2 = f"https://gocollect.com/api/insights/v2/item/{test_item_id}"
insights_params_v2 = {
    "company": "CGC",
    "label": "Universal"
    # No grade = returns all grades
}

try:
    response = requests.get(insights_url_v2, headers=headers, params=insights_params_v2, timeout=30)
    print(f"Status Code: {response.status_code}")

    if response.status_code == 200:
        data = response.json()
        print(f"SUCCESS!")
        print(f"  Title: {data.get('title')} #{data.get('issue_number')}")

        grades = data.get('grades', [])
        if grades:
            print(f"  Found {len(grades)} grade levels:")
            for g in grades[:5]:  # Show first 5
                grade = g.get('grade')
                fmv = g.get('fmv')
                print(f"    Grade {grade}: FMV ${fmv}")
            if len(grades) > 5:
                print(f"    ... and {len(grades) - 5} more grades")
    elif response.status_code == 429:
        print("RATE LIMITED")
    else:
        print(f"Error: {response.text[:500]}")

except Exception as e:
    print(f"ERROR: {e}")

# =============================================================================
# SUMMARY
# =============================================================================
print("\n" + "=" * 60)
print("SUMMARY")
print("=" * 60)
print("""
If tests passed:
  - GoCollect API is working with correct base URL
  - Base URL: https://gocollect.com (NOT api.gocollect.com)

If 429 errors:
  - Rate limited (50-100 requests/day)
  - Wait until tomorrow or request limit increase

If 401/403 errors:
  - Check API key is valid
  - Check API access is enabled on your GoCollect account

If timeouts:
  - GoCollect server may be slow
  - Try again later
""")
