#!/usr/bin/env python3
"""
Test script to verify eBay and GoCollect API configurations
"""
import os
import requests
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def test_ebay_token():
    """Test eBay API with current token"""
    print("\n" + "="*70)
    print("TESTING EBAY API")
    print("="*70)

    # Try to get token from token manager
    try:
        from ebay_token_manager import get_ebay_token
        token = get_ebay_token()
        print(f"✓ Token obtained from manager: {token[:50]}...")
    except Exception as e:
        print(f"⚠ Token manager error: {e}")
        token = os.getenv("EBAY_TOKEN")
        print(f"⚠ Falling back to .env token: {token[:50] if token else 'None'}...")

    if not token:
        print("❌ No eBay token available")
        return False

    # Test API call
    url = "https://api.ebay.com/buy/browse/v1/item_summary/search"
    headers = {
        "Authorization": f"Bearer {token}",
        "X-EBAY-C-MARKETPLACE-ID": "EBAY_US"
    }
    params = {
        "q": "Amazing Spider-Man 300",
        "category_ids": "63",
        "limit": "5"
    }

    try:
        response = requests.get(url, headers=headers, params=params, timeout=15)
        print(f"Status Code: {response.status_code}")

        if response.status_code == 200:
            data = response.json()
            listings = data.get("itemSummaries", [])
            print(f"✅ SUCCESS! Found {len(listings)} eBay listings")
            if listings:
                print(f"Sample: {listings[0].get('title', 'N/A')}")
            return True
        else:
            print(f"❌ FAILED: {response.status_code}")
            print(f"Response: {response.text[:200]}")
            return False

    except Exception as e:
        print(f"❌ Exception: {e}")
        return False


def test_gocollect_insights():
    """Test GoCollect Insights API"""
    print("\n" + "="*70)
    print("TESTING GOCOLLECT INSIGHTS API")
    print("="*70)

    api_key = os.getenv("GOCOLLECT_KEY")
    if not api_key:
        print("❌ No GoCollect API key found")
        return False

    print(f"✓ API Key: {api_key[:20]}...")

    # Test with a known GoCollect item ID (Amazing Spider-Man #101)
    item_id = "93358"
    grade = "9.8"

    url = f"https://api.gocollect.com/v1/insights/item/{item_id}"
    headers = {
        "Authorization": f"Bearer {api_key}"
    }
    params = {
        "grade": grade
    }

    print(f"Testing URL: {url}?grade={grade}")

    try:
        response = requests.get(url, headers=headers, params=params, timeout=15)
        print(f"Status Code: {response.status_code}")

        if response.status_code == 200:
            data = response.json()
            print(f"✅ SUCCESS! GoCollect API working")
            print(f"Response keys: {list(data.keys())}")
            if 'value' in data:
                print(f"FMV: ${data.get('value')}")
            return True
        else:
            print(f"❌ FAILED: {response.status_code}")
            print(f"Response: {response.text[:200]}")
            return False

    except requests.exceptions.Timeout:
        print("❌ Request timed out after 15 seconds")
        return False
    except Exception as e:
        print(f"❌ Exception: {e}")
        return False


def test_gocollect_search():
    """Test GoCollect Search API"""
    print("\n" + "="*70)
    print("TESTING GOCOLLECT SEARCH API")
    print("="*70)

    api_key = os.getenv("GOCOLLECT_KEY")
    if not api_key:
        print("❌ No GoCollect API key found")
        return False

    # Test search endpoint
    url = "https://api.gocollect.com/v1/search"
    headers = {
        "Authorization": f"Bearer {api_key}"
    }
    params = {
        "q": "Amazing Spider-Man 300",
        "category": "comics",
        "limit": 5
    }

    print(f"Testing URL: {url}")
    print(f"Query: {params['q']}")

    try:
        response = requests.get(url, headers=headers, params=params, timeout=15)
        print(f"Status Code: {response.status_code}")

        if response.status_code == 200:
            data = response.json()
            print(f"✅ Search endpoint working")
            print(f"Response keys: {list(data.keys())}")
            results = data.get("results", data.get("items", []))
            print(f"Found {len(results)} results")
            return True
        else:
            print(f"⚠ Search endpoint returned: {response.status_code}")
            print(f"Response: {response.text[:200]}")
            return False

    except requests.exceptions.Timeout:
        print("❌ Search request timed out after 15 seconds")
        return False
    except Exception as e:
        print(f"❌ Exception: {e}")
        return False


if __name__ == "__main__":
    print("\n" + "="*70)
    print("API CONFIGURATION TEST")
    print("="*70)

    ebay_ok = test_ebay_token()
    gocollect_insights_ok = test_gocollect_insights()
    gocollect_search_ok = test_gocollect_search()

    print("\n" + "="*70)
    print("SUMMARY")
    print("="*70)
    print(f"eBay API:              {'✅ WORKING' if ebay_ok else '❌ FAILED'}")
    print(f"GoCollect Insights:    {'✅ WORKING' if gocollect_insights_ok else '❌ FAILED'}")
    print(f"GoCollect Search:      {'✅ WORKING' if gocollect_search_ok else '⚠ NEEDS CHECK'}")
    print("="*70 + "\n")
