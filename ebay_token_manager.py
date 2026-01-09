#!/usr/bin/env python3
"""
eBay OAuth Token Manager with Auto-Refresh

Automatically manages eBay OAuth tokens:
- Checks if token is expired before each use
- Auto-refreshes when needed
- Updates .env file automatically
- Thread-safe token refresh
"""

import os
import requests
import base64
import logging
import time
from datetime import datetime, timedelta
from typing import Optional
import threading

# eBay credentials - load from environment variables
from dotenv import load_dotenv
load_dotenv()

EBAY_CLIENT_ID = os.getenv("EBAY_CLIENT_ID", "")
EBAY_CLIENT_SECRET = os.getenv("EBAY_CLIENT_SECRET", "")

# Token storage file (separate from .env for timestamp tracking)
TOKEN_CACHE_FILE = ".ebay_token_cache"

# Thread lock for token refresh
_token_lock = threading.Lock()


class EbayTokenManager:
    """
    Manages eBay OAuth tokens with automatic refresh
    """

    def __init__(self):
        self.client_id = EBAY_CLIENT_ID
        self.client_secret = EBAY_CLIENT_SECRET
        self.token = None
        self.token_expires_at = None

        # Load cached token if available
        self._load_cached_token()

    def _load_cached_token(self):
        """Load token from cache file if it exists and is valid"""
        if not os.path.exists(TOKEN_CACHE_FILE):
            return

        try:
            with open(TOKEN_CACHE_FILE, 'r') as f:
                lines = f.readlines()
                if len(lines) >= 2:
                    self.token = lines[0].strip()
                    expires_timestamp = float(lines[1].strip())
                    self.token_expires_at = datetime.fromtimestamp(expires_timestamp)

                    # Check if token is still valid
                    if self.is_token_valid():
                        logging.info(f"✅ Loaded cached eBay token (expires in {self._time_until_expiry():.1f} minutes)")
                    else:
                        logging.info("⚠️  Cached eBay token expired, will refresh on first use")
        except Exception as e:
            logging.warning(f"Could not load cached token: {e}")

    def _save_token_to_cache(self):
        """Save token and expiration to cache file"""
        try:
            with open(TOKEN_CACHE_FILE, 'w') as f:
                f.write(f"{self.token}\n")
                f.write(f"{self.token_expires_at.timestamp()}\n")
        except Exception as e:
            logging.warning(f"Could not save token to cache: {e}")

    def _update_env_file(self):
        """Update .env file with new token"""
        env_file = '.env'

        if not os.path.exists(env_file):
            logging.warning(".env file not found, skipping update")
            return

        try:
            # Read current .env
            with open(env_file, 'r') as f:
                lines = f.readlines()

            # Update EBAY_TOKEN line
            updated = False
            for i, line in enumerate(lines):
                if line.startswith('EBAY_TOKEN='):
                    lines[i] = f'EBAY_TOKEN="{self.token}"\n'
                    updated = True
                    break

            # Write back to .env
            with open(env_file, 'w') as f:
                f.writelines(lines)

            if updated:
                logging.info("✅ Updated .env file with new eBay token")
            else:
                logging.warning("EBAY_TOKEN line not found in .env file")

        except Exception as e:
            logging.error(f"Failed to update .env file: {e}")

    def _refresh_token(self) -> bool:
        """
        Request a new OAuth token from eBay

        Returns:
            True if successful, False otherwise
        """
        logging.info("🔄 Refreshing eBay OAuth token...")

        # Encode credentials
        credentials = f"{self.client_id}:{self.client_secret}"
        encoded_credentials = base64.b64encode(credentials.encode()).decode()

        # Request token
        url = "https://api.ebay.com/identity/v1/oauth2/token"
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Authorization": f"Basic {encoded_credentials}"
        }
        data = {
            "grant_type": "client_credentials",
            "scope": "https://api.ebay.com/oauth/api_scope"
        }

        try:
            response = requests.post(url, headers=headers, data=data, timeout=15)

            if response.status_code == 200:
                token_data = response.json()
                self.token = token_data.get("access_token")
                expires_in = token_data.get("expires_in", 7200)  # Default 2 hours

                # Set expiration time (with 5-minute buffer for safety)
                self.token_expires_at = datetime.now() + timedelta(seconds=expires_in - 300)

                # Save to cache and update .env
                self._save_token_to_cache()
                self._update_env_file()

                logging.info(f"✅ eBay token refreshed successfully (valid for {expires_in/3600:.1f} hours)")
                return True

            else:
                logging.error(f"❌ eBay token refresh failed: {response.status_code} - {response.text}")
                return False

        except Exception as e:
            logging.error(f"❌ Error refreshing eBay token: {e}")
            return False

    def is_token_valid(self) -> bool:
        """
        Check if current token is valid (not None and not expired)

        Returns:
            True if token is valid, False otherwise
        """
        if not self.token or not self.token_expires_at:
            return False

        # Add 1-minute buffer
        return datetime.now() < (self.token_expires_at - timedelta(minutes=1))

    def _time_until_expiry(self) -> float:
        """Get minutes until token expires"""
        if not self.token_expires_at:
            return 0

        delta = self.token_expires_at - datetime.now()
        return delta.total_seconds() / 60

    def get_token(self) -> Optional[str]:
        """
        Get a valid eBay OAuth token, refreshing if necessary

        This method is thread-safe and will automatically refresh
        the token if it's expired or about to expire.

        Returns:
            Valid OAuth token, or None if refresh failed
        """
        with _token_lock:
            # Check if token needs refresh
            if not self.is_token_valid():
                logging.info("eBay token expired or missing, refreshing...")
                if not self._refresh_token():
                    logging.error("Failed to refresh eBay token")
                    return None

            return self.token


# Global token manager instance
_token_manager = None


def get_ebay_token() -> Optional[str]:
    """
    Get a valid eBay OAuth token (auto-refreshes if needed)

    This is the main function to use throughout the application.
    It uses a singleton token manager to ensure only one instance
    manages tokens.

    Returns:
        Valid OAuth token, or None if unavailable

    Example:
        token = get_ebay_token()
        if token:
            headers = {"Authorization": f"Bearer {token}"}
    """
    global _token_manager

    if _token_manager is None:
        _token_manager = EbayTokenManager()

    return _token_manager.get_token()


def force_refresh_token() -> bool:
    """
    Force an immediate token refresh (useful for testing)

    Returns:
        True if refresh succeeded, False otherwise
    """
    global _token_manager

    if _token_manager is None:
        _token_manager = EbayTokenManager()

    return _token_manager._refresh_token()


if __name__ == '__main__':
    """
    Test the token manager
    """
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

    print("\n" + "="*70)
    print("🧪 TESTING EBAY TOKEN MANAGER")
    print("="*70 + "\n")

    # Test getting token
    token = get_ebay_token()

    if token:
        print(f"✅ Token retrieved: {token[:50]}...")
        print(f"   Full length: {len(token)} characters\n")

        # Test getting again (should use cached)
        token2 = get_ebay_token()
        print(f"✅ Second call (cached): {token2[:50]}...")
        print(f"   Tokens match: {token == token2}\n")
    else:
        print("❌ Failed to get token\n")

    print("="*70 + "\n")
