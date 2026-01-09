#!/usr/bin/env python3
"""
Web Search-Based Pricing Module
Searches the web for comic book pricing data without requiring eBay API
"""
import os
import re
import logging
from typing import Dict, List, Optional
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
import statistics
import time

load_dotenv()

class WebPricingSearcher:
    """Search the web for comic book pricing data"""

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        })

    def search_comic_prices(self, series: str, issue_number: str, grade: float = None) -> Dict:
        """
        Search web for comic pricing data

        Args:
            series: Comic series name (e.g., "Amazing Spider-Man")
            issue_number: Issue number
            grade: Optional grade to search for graded prices

        Returns:
            Dict with estimated_value, price_range, source
        """
        prices = []

        # Build search query
        grade_str = f"{grade:.1f}" if grade else ""
        query = f"{series} {issue_number} comic book sold price"
        if grade and grade >= 8.0:
            query += f" CGC {grade_str}"

        logging.info(f"🔍 Searching web for: {query}")

        # Focus on comic-specific sources only
        # MyComicShop and ComicBookRealm are actual comic dealers
        prices.extend(self._search_mycomicshop(series, issue_number))

        # Skip generic web search - too many false positives
        # prices.extend(self._google_search_pricing(series, issue_number, grade))

        if prices:
            # Remove outliers (prices beyond 2 standard deviations)
            prices = self._remove_outliers(prices)

            # Apply reasonable price bounds for comics
            # Most comics range from $2 to $10,000
            # Extreme high-end keys can go higher, but for general pricing:
            MIN_REASONABLE_PRICE = 2.0
            MAX_REASONABLE_PRICE = 10000.0

            prices = [p for p in prices if MIN_REASONABLE_PRICE <= p <= MAX_REASONABLE_PRICE]

            if prices:
                estimated_value = statistics.median(prices)

                # Additional sanity check on median
                # If median is still unreasonable, don't return it
                if not (MIN_REASONABLE_PRICE <= estimated_value <= MAX_REASONABLE_PRICE):
                    logging.warning(f"   Median price ${estimated_value:.2f} outside reasonable range, discarding")
                    return {'estimated_value': None, 'source': 'web_search', 'confidence': 0.0}

                price_range = {
                    'min': min(prices),
                    'max': max(prices),
                    'median': estimated_value,
                    'samples': len(prices)
                }

                logging.info(f"   Found {len(prices)} prices: ${min(prices):.2f} - ${max(prices):.2f}")
                logging.info(f"   Estimated Value: ${estimated_value:.2f}")

                return {
                    'estimated_value': estimated_value,
                    'price_range': price_range,
                    'source': 'web_search',
                    'confidence': min(0.95, 0.5 + (len(prices) * 0.1))  # Higher confidence with more samples
                }

        logging.warning(f"   No web pricing found for {series} #{issue_number}")
        return {'estimated_value': None, 'source': 'web_search', 'confidence': 0.0}

    def _search_mycomicshop(self, series: str, issue_number: str) -> List[float]:
        """Search MyComicShop.com for pricing data"""
        prices = []
        try:
            # Clean series name for URL
            series_clean = series.lower().replace(' ', '-').replace("'", '')
            url = f"https://www.mycomicshop.com/search?q={series}+{issue_number}"

            response = self.session.get(url, timeout=10)
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')

                # Look for price elements
                price_elements = soup.find_all('span', class_=re.compile(r'price|Price'))
                for elem in price_elements:
                    price_text = elem.get_text()
                    # Extract price like "$25.00"
                    match = re.search(r'\$?([\d,]+\.?\d*)', price_text)
                    if match:
                        price = float(match.group(1).replace(',', ''))
                        if 1.0 <= price <= 100000:  # Reasonable range
                            prices.append(price)
                            if len(prices) >= 3:  # Limit samples per site
                                break

                logging.debug(f"MyComicShop: Found {len(prices)} prices")

        except Exception as e:
            logging.debug(f"MyComicShop search failed: {e}")

        return prices

    def _search_comicbookrealm(self, series: str, issue_number: str) -> List[float]:
        """Search ComicBookRealm.com for pricing data"""
        prices = []
        try:
            # Search their database
            search_url = "https://comicbookrealm.com/search"
            params = {'q': f"{series} {issue_number}"}

            response = self.session.get(search_url, params=params, timeout=10)
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')

                # Look for price information
                price_patterns = [
                    r'FMV[:\s]*\$?([\d,]+\.?\d*)',
                    r'Value[:\s]*\$?([\d,]+\.?\d*)',
                    r'\$\s*([\d,]+\.?\d*)'
                ]

                text = soup.get_text()
                for pattern in price_patterns:
                    matches = re.findall(pattern, text)
                    for match in matches:
                        try:
                            price = float(match.replace(',', ''))
                            if 1.0 <= price <= 100000:
                                prices.append(price)
                                if len(prices) >= 3:
                                    break
                        except ValueError:
                            continue

                logging.debug(f"ComicBookRealm: Found {len(prices)} prices")

        except Exception as e:
            logging.debug(f"ComicBookRealm search failed: {e}")

        return prices

    def _google_search_pricing(self, series: str, issue_number: str, grade: float = None) -> List[float]:
        """
        Use Google search to find pricing mentions
        Note: This is a simplified version. For production, consider using Google Custom Search API
        """
        prices = []

        try:
            # Build search query
            grade_str = f"CGC {grade:.1f}" if grade and grade >= 8.0 else ""
            query = f"{series} {issue_number} {grade_str} sold price".strip()

            # Use DuckDuckGo HTML search (no API key needed)
            url = "https://html.duckduckgo.com/html/"
            data = {'q': query}

            response = self.session.post(url, data=data, timeout=10)
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')

                # Extract prices from search results snippets
                snippets = soup.find_all('a', class_='result__snippet')
                for snippet in snippets[:10]:  # Check first 10 results
                    text = snippet.get_text()

                    # Look for price patterns like "$25", "$1,234.56"
                    price_matches = re.findall(r'\$\s*([\d,]+\.?\d{0,2})', text)
                    for match in price_matches:
                        try:
                            price = float(match.replace(',', ''))
                            # Filter reasonable comic prices
                            if 1.0 <= price <= 100000:
                                prices.append(price)
                                if len(prices) >= 5:
                                    break
                        except ValueError:
                            continue

                logging.debug(f"Web search: Found {len(prices)} prices")

        except Exception as e:
            logging.debug(f"Web search failed: {e}")

        return prices

    def _remove_outliers(self, prices: List[float]) -> List[float]:
        """Remove statistical outliers from price list"""
        if len(prices) < 3:
            return prices

        mean = statistics.mean(prices)
        stdev = statistics.stdev(prices)

        # Keep prices within 2 standard deviations
        filtered = [p for p in prices if abs(p - mean) <= 2 * stdev]

        return filtered if filtered else prices


# Global instance
_web_pricer = None

def get_web_pricer():
    """Get or create web pricing searcher instance"""
    global _web_pricer
    if _web_pricer is None:
        _web_pricer = WebPricingSearcher()
    return _web_pricer


def search_web_comic_price(series: str, issue_number: str, grade: float = None) -> Dict:
    """
    Convenience function to search for comic pricing

    Args:
        series: Comic series name
        issue_number: Issue number
        grade: Optional CGC grade

    Returns:
        Dict with estimated_value, price_range, source, confidence
    """
    pricer = get_web_pricer()
    return pricer.search_comic_prices(series, issue_number, grade)


if __name__ == "__main__":
    # Test the web pricing searcher
    logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')

    print("\n" + "="*60)
    print("🧪 TESTING WEB PRICING SEARCH")
    print("="*60 + "\n")

    # Test with well-known comics
    test_cases = [
        ("Amazing Spider-Man", "300", 9.6),
        ("Batman", "1", 8.0),
        ("X-Men", "94", 9.0),
    ]

    for series, issue, grade in test_cases:
        print(f"\n--- Searching: {series} #{issue} (Grade {grade}) ---")
        result = search_web_comic_price(series, issue, grade)
        print(f"Result: {result}")
        time.sleep(2)  # Be polite to servers

    print("\n" + "="*60)
    print("Test Complete")
    print("="*60)
