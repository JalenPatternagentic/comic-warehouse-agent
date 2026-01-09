#!/usr/bin/env python3
"""
Simple test to verify GoCollect API access
"""
import os
import requests
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GOCOLLECT_KEY")

print(f"\n{'='*70}")
print("🔍 TESTING GOCOLLECT API ACCESS")
print(f"{'='*70}\n")

print(f"API Key: {api_key[:20]}... (truncated)")

# Test 1: Try Insights API (we know this works)
print("\n1️⃣ Testing Insights API (known working endpoint):")
print("-" * 70)

try:
    url = "https://api.gocollect.com/v1/insights/item/223124"
    headers = {"Authorization": f"Bearer {api_key}"}
    params = {"grade": "9.8"}

    print(f"URL: {url}")
    print(f"Params: {params}")

    response = requests.get(url, headers=headers, params=params, timeout=10)
    print(f"Status Code: {response.status_code}")

    if response.status_code == 200:
        data = response.json()
        print(f"✅ Success!")
        print(f"Response keys: {list(data.keys())[:5]}")
    else:
        print(f"❌ Failed: {response.text[:200]}")

except Exception as e:
    print(f"❌ Error: {e}")

# Test 2: Try Collectibles API with minimal params
print("\n\n2️⃣ Testing Collectibles API (search endpoint):")
print("-" * 70)

try:
    url = "https://api.gocollect.com/v1/collectibles"
    headers = {"Authorization": f"Bearer {api_key}"}
    params = {"q": "Batman 1"}

    print(f"URL: {url}")
    print(f"Params: {params}")

    response = requests.get(url, headers=headers, params=params, timeout=10)
    print(f"Status Code: {response.status_code}")

    if response.status_code == 200:
        data = response.json()
        print(f"✅ Success!")
        print(f"Response: {str(data)[:500]}")
    else:
        print(f"❌ Failed")
        print(f"Response: {response.text[:500]}")

except Exception as e:
    print(f"❌ Error: {e}")

print(f"\n{'='*70}\n")
