#!/usr/bin/env python3
"""
Generate eBay OAuth token using Client ID and Client Secret
"""
import os
import requests
import base64
from dotenv import load_dotenv

load_dotenv()

# eBay credentials - load from .env
CLIENT_ID = os.getenv("EBAY_CLIENT_ID", "")
CLIENT_SECRET = os.getenv("EBAY_CLIENT_SECRET", "")

print("\n" + "="*70)
print("🔑 GENERATING EBAY OAUTH TOKEN")
print("="*70 + "\n")

print(f"Client ID: {CLIENT_ID}")
print(f"Client Secret: {CLIENT_SECRET[:20]}...\n")

# Step 1: Encode credentials
credentials = f"{CLIENT_ID}:{CLIENT_SECRET}"
encoded_credentials = base64.b64encode(credentials.encode()).decode()

print("✅ Credentials encoded\n")

# Step 2: Request OAuth token
url = "https://api.ebay.com/identity/v1/oauth2/token"
headers = {
    "Content-Type": "application/x-www-form-urlencoded",
    "Authorization": f"Basic {encoded_credentials}"
}
data = {
    "grant_type": "client_credentials",
    "scope": "https://api.ebay.com/oauth/api_scope"
}

print("📡 Requesting OAuth token from eBay...")

try:
    response = requests.post(url, headers=headers, data=data, timeout=15)

    print(f"Status Code: {response.status_code}\n")

    if response.status_code == 200:
        token_data = response.json()
        access_token = token_data.get("access_token")
        expires_in = token_data.get("expires_in", 0)

        print("✅ SUCCESS! OAuth token generated\n")
        print("="*70)
        print("ACCESS TOKEN:")
        print("="*70)
        print(access_token)
        print("="*70)
        print(f"\nToken expires in: {expires_in} seconds ({expires_in/3600:.1f} hours)\n")

        # Create .env update instructions
        print("\n" + "="*70)
        print("📝 UPDATE YOUR .ENV FILE")
        print("="*70)
        print("\nReplace the EBAY_TOKEN line in your .env file with:\n")
        print(f'EBAY_TOKEN="{access_token}"')
        print("\n" + "="*70 + "\n")

        # Save to file for easy copying
        with open('ebay_token.txt', 'w') as f:
            f.write(access_token)

        print("💾 Token also saved to: ebay_token.txt\n")

    elif response.status_code == 400:
        print("❌ BAD REQUEST - Invalid credentials or parameters")
        print(f"Response: {response.text}\n")
    elif response.status_code == 401:
        print("❌ UNAUTHORIZED - Client ID or Secret is incorrect")
        print(f"Response: {response.text}\n")
    else:
        print(f"❌ Error: {response.status_code}")
        print(f"Response: {response.text}\n")

except requests.exceptions.Timeout:
    print("❌ REQUEST TIMEOUT - eBay API not responding\n")
except Exception as e:
    print(f"❌ ERROR: {e}\n")

print("="*70 + "\n")
