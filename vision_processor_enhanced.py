#!/usr/bin/env python3
"""
Enhanced Comic Vision Processor with Barcode-First Approach
Priority: Barcode → Comic Vine API → Vision Analysis (fallback)
"""
import os
import logging
from typing import Dict
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Import existing modules
from barcode_scanner import scan_comic_barcode
from vision_processor import ComicVisionProcessor

class EnhancedComicProcessor:
    """
    Enhanced comic processor with barcode-first approach

    Workflow:
    1. Try barcode scan + Comic Vine lookup
    2. If successful, optionally enhance with vision analysis for defects
    3. If failed, fall back to full vision analysis
    """

    def __init__(self, enable_barcode=True, enhance_with_vision=True):
        """
        Args:
            enable_barcode: Enable barcode scanning (default: True)
            enhance_with_vision: When barcode succeeds, still use vision for defects (default: True)
        """
        self.enable_barcode = enable_barcode
        self.enhance_with_vision = enhance_with_vision
        self.vision_processor = ComicVisionProcessor()

        logging.info(f"Enhanced Comic Processor initialized")
        logging.info(f"  Barcode scanning: {'✅ Enabled' if enable_barcode else '❌ Disabled'}")
        logging.info(f"  Vision enhancement: {'✅ Enabled' if enhance_with_vision else '❌ Disabled'}")

    def analyze_comic_image(self, image_path: str) -> Dict:
        """
        Analyze comic image with barcode-first approach

        Args:
            image_path: Path to comic image

        Returns:
            Dict with comic metadata
        """
        filename = Path(image_path).name

        # STEP 1: Try barcode scanning first
        if self.enable_barcode:
            logging.info(f"🔍 Step 1: Scanning barcode for {filename}")
            barcode_data = scan_comic_barcode(image_path)

            if barcode_data:
                logging.info(f"✅ Barcode lookup successful: {barcode_data['series_title']} #{barcode_data['issue_number']}")

                # If we want to enhance with vision analysis for defects
                if self.enhance_with_vision:
                    logging.info(f"🔍 Step 2: Enhancing with vision analysis for condition...")
                    vision_data = self.vision_processor.analyze_comic_image(image_path)

                    # Merge: Keep barcode metadata, add vision defects
                    merged_data = {
                        'series_title': barcode_data['series_title'],
                        'issue_number': barcode_data['issue_number'],
                        'publisher': barcode_data.get('publisher') or vision_data.get('publisher'),
                        'publication_year': barcode_data.get('publication_year') or vision_data.get('publication_year'),
                        'defects': vision_data.get('defects', 'no_defects'),
                        'condition_confidence': vision_data.get('condition_confidence', 0.9),
                        'metadata_confidence': 1.0,  # Barcode is 100% accurate for ID
                        'evidence_text': [barcode_data.get('upc', '')],
                        'source': 'barcode_enhanced_with_vision',
                        'comicvine_id': barcode_data.get('comicvine_id'),
                        'upc': barcode_data.get('upc')
                    }

                    logging.info(f"✅ Enhanced data: Barcode ID + Vision defects: {merged_data.get('defects')}")
                    return merged_data
                else:
                    # Use barcode data only, no defects
                    barcode_data['defects'] = 'no_defects'  # No condition assessment
                    barcode_data['condition_confidence'] = 0.5
                    barcode_data['metadata_confidence'] = 1.0
                    return barcode_data

        # STEP 2: Barcode failed or disabled - fall back to vision analysis
        logging.info(f"🔍 {'Step 2' if self.enable_barcode else 'Step 1'}: Using vision analysis (barcode {'not found' if self.enable_barcode else 'disabled'})")
        vision_data = self.vision_processor.analyze_comic_image(image_path)
        vision_data['source'] = 'vision_only'

        return vision_data


# Global instance
_enhanced_processor = None

def get_enhanced_processor(enable_barcode=True, enhance_with_vision=True):
    """Get or create enhanced processor instance"""
    global _enhanced_processor
    if _enhanced_processor is None:
        _enhanced_processor = EnhancedComicProcessor(enable_barcode, enhance_with_vision)
    return _enhanced_processor


def analyze_comic_image(image_path: str, use_barcode=True, enhance_with_vision=True) -> Dict:
    """
    Convenience function to analyze comic with enhanced processor

    Args:
        image_path: Path to comic image
        use_barcode: Try barcode scanning first (default: True)
        enhance_with_vision: Enhance barcode results with vision for defects (default: True)

    Returns:
        Dict with comic metadata
    """
    processor = get_enhanced_processor(use_barcode, enhance_with_vision)
    return processor.analyze_comic_image(image_path)


if __name__ == "__main__":
    # Test the enhanced processor
    import sys
    from pathlib import Path

    logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')

    if len(sys.argv) > 1:
        test_image = sys.argv[1]
    else:
        # Try first few images in sample_comics
        sample_dir = Path("sample_comics")
        images = list(sample_dir.glob("*.jpg"))[:3]

        if not images:
            print("No test images found in sample_comics/")
            sys.exit(1)

        print(f"\n{'='*70}")
        print(f"TESTING ENHANCED COMIC PROCESSOR (Barcode-First)")
        print(f"{'='*70}\n")

        for img_path in images:
            print(f"\n{'─'*70}")
            print(f"Testing: {img_path.name}")
            print(f"{'─'*70}\n")

            result = analyze_comic_image(str(img_path))

            print(f"Source: {result.get('source')}")
            print(f"Series: {result.get('series_title')}")
            print(f"Issue: #{result.get('issue_number')}")
            print(f"Publisher: {result.get('publisher')}")
            print(f"Defects: {result.get('defects')}")
            print(f"Metadata Confidence: {result.get('metadata_confidence', 0):.2f}")

            if result.get('upc'):
                print(f"UPC: {result['upc']}")

        print(f"\n{'='*70}\n")
        sys.exit(0)

    # Single image test
    print(f"\n{'='*70}")
    print(f"TESTING: {test_image}")
    print(f"{'='*70}\n")

    result = analyze_comic_image(test_image)

    print(f"Result:")
    for key, value in result.items():
        print(f"  {key}: {value}")

    print(f"\n{'='*70}\n")
