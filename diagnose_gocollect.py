#!/usr/bin/env python3
"""
Comprehensive GoCollect API diagnostic tool
"""
import os
import requests
from dotenv import load_dotenv
import time

load_dotenv()

api_key = os.getenv("GOCOLLECT_KEY")

print(f"\n{'='*70}")
print("🔬 GOCOLLECT API DIAGNOSTIC")
print(f"{'='*70}\n")

print(f"API Key Present: {'✅ Yes' if api_key else '❌ No'}")
if api_key:
    print(f"API Key (first 20 chars): {api_key[:20]}...")
    print(f"API Key Length: {len(api_key)} characters")

# Test 1: Check if GoCollect website is accessible
print("\n1️⃣ Testing GoCollect Website Connectivity:")
print("-" * 70)

try:
    response = requests.get("https://gocollect.com", timeout=5)
    print(f"✅ GoCollect website accessible (Status: {response.status_code})")
except Exception as e:
    print(f"❌ Cannot reach GoCollect website: {e}")

# Test 2: Try API with different methods
print("\n2️⃣ Testing API Endpoints (various methods):")
print("-" * 70)

endpoints = [
    {
        "name": "Insights API (known ID from docs)",
        "url": "https://api.gocollect.com/v1/insights/item/223124",
        "params": {"grade": "9.8"},
        "timeout": 15
    },
    {
        "name": "Collectibles API (minimal)",
        "url": "https://api.gocollect.com/v1/collectibles",
        "params": {"q": "Batman"},
        "timeout": 15
    },
    {
        "name": "Collectibles API (no params)",
        "url": "https://api.gocollect.com/v1/collectibles",
        "params": {},
        "timeout": 15
    }
]

for i, endpoint in enumerate(endpoints, 1):
    print(f"\n  Test {i}: {endpoint['name']}")
    print(f"  URL: {endpoint['url']}")
    print(f"  Params: {endpoint['params']}")

    try:
        headers = {"Authorization": f"Bearer {api_key}"}

        start_time = time.time()
        response = requests.get(
            endpoint['url'],
            headers=headers,
            params=endpoint['params'],
            timeout=endpoint['timeout']
        )
        elapsed = time.time() - start_time

        print(f"  ✅ Response received in {elapsed:.2f}s")
        print(f"  Status Code: {response.status_code}")

        if response.status_code == 200:
            try:
                data = response.json()
                print(f"  Response Type: JSON")
                print(f"  Keys: {list(data.keys()) if isinstance(data, dict) else 'Array'}")
                print(f"  Sample: {str(data)[:200]}...")
            except:
                print(f"  Response Type: Text")
                print(f"  Sample: {response.text[:200]}...")
        elif response.status_code == 401:
            print(f"  ❌ UNAUTHORIZED - API key may be invalid")
            print(f"  Response: {response.text[:200]}")
        elif response.status_code == 403:
            print(f"  ❌ FORBIDDEN - API access may not be enabled")
            print(f"  Response: {response.text[:200]}")
        elif response.status_code == 404:
            print(f"  ❌ NOT FOUND - Endpoint may not exist")
            print(f"  Response: {response.text[:200]}")
        else:
            print(f"  ⚠️  Unexpected status")
            print(f"  Response: {response.text[:200]}")

    except requests.exceptions.Timeout:
        print(f"  ❌ TIMEOUT after {endpoint['timeout']}s")
    except requests.exceptions.ConnectionError as e:
        print(f"  ❌ CONNECTION ERROR: {str(e)[:100]}")
    except Exception as e:
        print(f"  ❌ ERROR: {type(e).__name__}: {str(e)[:100]}")

# Test 3: Check API key format
print("\n\n3️⃣ API Key Validation:")
print("-" * 70)

if api_key:
    # GoCollect API keys should be bearer tokens
    if len(api_key) > 20:
        print(f"✅ Key length looks valid ({len(api_key)} chars)")
    else:
        print(f"⚠️  Key seems short ({len(api_key)} chars)")

    # Check for common issues
    if api_key.startswith("Bearer "):
        print(f"⚠️  Key includes 'Bearer ' prefix (should be removed)")
    if " " in api_key:
        print(f"⚠️  Key contains spaces (may be invalid)")
    if "\n" in api_key or "\r" in api_key:
        print(f"⚠️  Key contains newlines (may be invalid)")
else:
    print("❌ No API key found in .env file")

# Test 4: Try without authentication
print("\n\n4️⃣ Testing API Without Authentication:")
print("-" * 70)

try:
    response = requests.get(
        "https://api.gocollect.com/v1/collectibles",
        params={"q": "Batman"},
        timeout=10
    )
    print(f"Status: {response.status_code}")
    if response.status_code == 401:
        print(f"✅ API requires authentication (expected)")
    else:
        print(f"Response: {response.text[:200]}")
except requests.exceptions.Timeout:
    print(f"❌ TIMEOUT - API may be down")
except Exception as e:
    print(f"❌ Error: {e}")

# Summary
print("\n\n" + "="*70)
print("📊 DIAGNOSIS SUMMARY")
print("="*70)

print("\nLikely Issues:")
print("  1. Check if API key is valid at https://gocollect.com")
print("  2. Verify API access is enabled for your account")
print("  3. Check if you need to request Collectibles API access")
print("  4. GoCollect API may have rate limiting or be temporarily down")

print("\n" + "="*70 + "\n")
