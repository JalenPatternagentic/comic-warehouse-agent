#!/usr/bin/env python3
"""
Barcode Scanner for Comic Books
Reads UPC barcodes from comic images and looks them up in Comic Vine
"""
import os
import logging
import cv2
import numpy as np
from pyzbar import pyzbar
from PIL import Image
from pathlib import Path
from typing import Optional, Dict
import requests
from dotenv import load_dotenv

load_dotenv()

class ComicBarcodeScanner:
    """Scan and lookup comic barcodes"""

    def __init__(self):
        self.comicvine_key = os.getenv('COMICVINE_KEY')
        if not self.comicvine_key:
            logging.warning("COMICVINE_KEY not set - barcode lookups will fail")

    def scan_barcode(self, image_path: str) -> Optional[str]:
        """
        Scan barcode from comic image

        Returns:
            UPC barcode string or None if no barcode found
        """
        try:
            # Read image with OpenCV
            img = cv2.imread(image_path)
            if img is None:
                logging.warning(f"Could not read image: {image_path}")
                return None

            # Try scanning original image
            barcode = self._decode_barcode(img)
            if barcode:
                logging.info(f"✅ Barcode found: {barcode}")
                return barcode

            # Try preprocessing for better detection
            # Convert to grayscale
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            barcode = self._decode_barcode(gray)
            if barcode:
                logging.info(f"✅ Barcode found (grayscale): {barcode}")
                return barcode

            # Try with adaptive thresholding
            thresh = cv2.adaptiveThreshold(
                gray, 255,
                cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                cv2.THRESH_BINARY,
                11, 2
            )
            barcode = self._decode_barcode(thresh)
            if barcode:
                logging.info(f"✅ Barcode found (threshold): {barcode}")
                return barcode

            # Try with edge detection (barcodes on spine)
            edges = cv2.Canny(gray, 50, 150)
            barcode = self._decode_barcode(edges)
            if barcode:
                logging.info(f"✅ Barcode found (edges): {barcode}")
                return barcode

            # No barcode found with any method
            logging.debug(f"No barcode found in: {Path(image_path).name}")
            return None

        except Exception as e:
            logging.error(f"Error scanning barcode from {image_path}: {e}")
            return None

    def _decode_barcode(self, image) -> Optional[str]:
        """
        Decode barcode from image array

        Returns:
            Barcode data or None
        """
        try:
            barcodes = pyzbar.decode(image)

            if not barcodes:
                return None

            # Get the first barcode (usually there's only one)
            barcode = barcodes[0]
            barcode_data = barcode.data.decode('utf-8')
            barcode_type = barcode.type

            logging.debug(f"Detected {barcode_type} barcode: {barcode_data}")

            # Comic books typically use UPC-A (12 digits) or EAN-13 (13 digits)
            if barcode_type in ['EAN13', 'UPCA', 'EAN8', 'CODE128']:
                return barcode_data

            return None

        except Exception as e:
            logging.debug(f"Barcode decode error: {e}")
            return None

    def lookup_by_upc(self, upc: str) -> Optional[Dict]:
        """
        Look up comic in Comic Vine by UPC barcode

        Args:
            upc: UPC barcode string

        Returns:
            Comic metadata dict or None
        """
        if not self.comicvine_key:
            return None

        try:
            # Comic Vine search by UPC
            # Note: Comic Vine doesn't have a dedicated UPC search, but we can
            # search by resources and filter

            # Try searching with UPC in the query
            url = "https://comicvine.gamespot.com/api/search/"
            params = {
                'api_key': self.comicvine_key,
                'format': 'json',
                'query': upc,
                'resources': 'issue',
                'field_list': 'id,volume,issue_number,name,cover_date,image'
            }
            headers = {'User-Agent': 'RooComicAgent/1.0'}

            logging.info(f"Looking up UPC in Comic Vine: {upc}")
            response = requests.get(url, params=params, headers=headers, timeout=10)
            response.raise_for_status()
            data = response.json()

            if data.get('status_code') == 1 and data.get('results'):
                results = data['results']

                # Comic Vine might return multiple results
                # The first one is usually the best match
                if len(results) > 0:
                    issue = results[0]
                    volume = issue.get('volume', {})

                    metadata = {
                        'series_title': volume.get('name', 'Unknown'),
                        'issue_number': issue.get('issue_number', 'Unknown'),
                        'publisher': None,  # Not always in search results
                        'publication_year': issue.get('cover_date', '')[:4] if issue.get('cover_date') else None,
                        'comicvine_id': issue.get('id'),
                        'volume_id': volume.get('id'),
                        'source': 'barcode_lookup',
                        'upc': upc
                    }

                    logging.info(f"✅ Found via UPC: {metadata['series_title']} #{metadata['issue_number']}")
                    return metadata

            logging.info(f"No Comic Vine results for UPC: {upc}")
            return None

        except Exception as e:
            logging.error(f"Error looking up UPC {upc}: {e}")
            return None

    def scan_and_lookup(self, image_path: str) -> Optional[Dict]:
        """
        Complete workflow: scan barcode and lookup comic

        Args:
            image_path: Path to comic image

        Returns:
            Comic metadata dict or None
        """
        # Step 1: Scan barcode
        upc = self.scan_barcode(image_path)

        if not upc:
            logging.debug("No barcode found - will use vision analysis fallback")
            return None

        # Step 2: Lookup by UPC
        metadata = self.lookup_by_upc(upc)

        if metadata:
            logging.info(f"✅ Barcode lookup successful: {metadata['series_title']} #{metadata['issue_number']}")
            return metadata
        else:
            logging.info("Barcode found but lookup failed - will use vision fallback")
            return None


# Global instance
_barcode_scanner = None

def get_barcode_scanner():
    """Get or create barcode scanner instance"""
    global _barcode_scanner
    if _barcode_scanner is None:
        _barcode_scanner = ComicBarcodeScanner()
    return _barcode_scanner


def scan_comic_barcode(image_path: str) -> Optional[Dict]:
    """
    Convenience function to scan and lookup comic barcode

    Args:
        image_path: Path to comic image

    Returns:
        Comic metadata dict or None
    """
    scanner = get_barcode_scanner()
    return scanner.scan_and_lookup(image_path)


if __name__ == "__main__":
    # Test the barcode scanner
    import sys

    logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')

    if len(sys.argv) > 1:
        test_image = sys.argv[1]
    else:
        # Try first image in sample_comics
        sample_dir = Path("sample_comics")
        images = list(sample_dir.glob("*.jpg"))
        if images:
            test_image = str(images[0])
        else:
            print("No test image provided and no images in sample_comics/")
            sys.exit(1)

    print(f"\n{'='*70}")
    print(f"TESTING BARCODE SCANNER")
    print(f"{'='*70}\n")
    print(f"Image: {test_image}\n")

    scanner = ComicBarcodeScanner()

    # Test barcode scanning
    upc = scanner.scan_barcode(test_image)
    if upc:
        print(f"✅ Barcode detected: {upc}")

        # Test lookup
        metadata = scanner.lookup_by_upc(upc)
        if metadata:
            print(f"\n✅ Comic Vine Lookup Successful:")
            print(f"   Series: {metadata['series_title']}")
            print(f"   Issue: #{metadata['issue_number']}")
            print(f"   Year: {metadata.get('publication_year', 'N/A')}")
            print(f"   Comic Vine ID: {metadata['comicvine_id']}")
        else:
            print(f"\n❌ Lookup failed for UPC: {upc}")
    else:
        print(f"❌ No barcode found in image")

    print(f"\n{'='*70}\n")
