#!/usr/bin/env python3
"""
Comic Vision Processor using Claude 3.5 Sonnet via Vertex AI Model Garden
Analyzes comic book covers for metadata and physical condition assessment
"""
import os
import logging
import re
import json
import base64
from typing import Dict, Optional
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Try to import Google AI (Gemini)
try:
    import google.generativeai as genai
    from PIL import Image
    GENAI_AVAILABLE = True
except ImportError:
    GENAI_AVAILABLE = False
    logging.warning("google-generativeai not installed. Run: pip install google-generativeai pillow")

class ComicVisionProcessor:
    """Process comic book images using Gemini Pro Vision via Google AI API"""

    def __init__(self):
        self.use_vision = False
        self.model = None

        # Try to initialize Google AI with Gemini
        if GENAI_AVAILABLE:
            api_key = os.getenv('GOOGLE_API_KEY')

            if api_key:
                try:
                    genai.configure(api_key=api_key)
                    # Use Gemini 2.5 Flash for fast, accurate vision analysis
                    self.model = genai.GenerativeModel('gemini-2.5-flash')
                    self.use_vision = True
                    logging.info("✅ Gemini 2.5 Flash Vision via Google AI API initialized")
                except Exception as e:
                    logging.warning(f"Failed to initialize Google AI: {e}. Using mock data.")
            else:
                logging.info("ℹ️  GOOGLE_API_KEY not set")
                logging.info("📝 Using mock vision data")

        if not self.use_vision:
            logging.info("📝 Using mock vision data (set GOOGLE_API_KEY and install google-generativeai)")
    
    def analyze_comic_image(self, image_path: str) -> Dict:
        """
        Analyze a comic book cover image using Gemini Pro Vision

        Args:
            image_path: Path to comic image

        Returns:
            Dict with series_title, issue_number, defects, etc.
        """
        if self.use_vision:
            try:
                return self._analyze_with_gemini(image_path)
            except Exception as e:
                logging.error(f"Gemini API failed: {e}. Falling back to mock.")
                return self._analyze_mock(image_path)
        else:
            return self._analyze_mock(image_path)

    def _analyze_with_gemini(self, image_path: str) -> Dict:
        """Analyze comic image using Gemini Pro Vision via Google AI API"""
        from PIL import Image as PILImage

        # Load image
        img = PILImage.open(image_path)

        # Comprehensive prompt for comic analysis - EXTREME ACCURACY REQUIRED
        prompt = """You are analyzing a comic book cover to extract structured metadata.

CRITICAL RULES:
- ONLY report what you can ACTUALLY READ on the cover
- DO NOT infer, guess, or assume anything
- If you cannot read something clearly → use null
- evidence_text MUST contain the LITERAL text strings you see on the cover

Return analysis in this EXACT JSON format:

{
  "series_title": null,
  "issue_number": null,
  "publication_year": null,
  "publisher": null,
  "subtitle": null,
  "special_type": null,
  "special_year": null,
  "variant_hint": null,
  "evidence_text": [],
  "metadata_confidence": 0.0,
  "defects": "",
  "condition_notes": ""
}

FIELD EXTRACTION RULES:

1. series_title (string or null):
   - The MAIN title text EXACTLY as printed on the cover
   - Include possessives if present ("Michael Turner's Fathom")
   - DO NOT add subtitles, promotional text, or story names
   - Example: "TEENAGE MUTANT NINJA TURTLES"

2. issue_number (string or null):
   - ONLY if you see #, Issue, No., or similar indicator
   - Extract just the number: "#286" → "286"
   - If no clear indicator visible → null

3. publication_year (string or null):
   - ONLY if you see a 4-digit year printed
   - Common locations: copyright ©, date stamp
   - If not visible → null

4. publisher (string or null):
   - ONLY if you can READ the publisher name or see a clear logo
   - Examples: "Marvel", "DC Comics", "Image", "Dark Horse", "IDW"
   - If unclear → null

5. subtitle (string or null):
   - ONLY if there's a clear story arc name that helps identify the issue
   - Example: "A Jedi's Weapon"
   - DO NOT include promotional text
   - If none → null

6. special_type (string or null):
   - ONLY for special editions: "Annual", "Free Comic Book Day", "Special"
   - For normal ongoing series → null

7. special_year (string or null):
   - Year for special editions if visible
   - Otherwise → null

8. variant_hint (string or null):
   - ONLY if you can read: "Variant Cover", "Direct Edition", "Newsstand", "1:25", "Foil"
   - If not visible → null

9. evidence_text (list of strings - REQUIRED):
   - The LITERAL text strings you read from the cover
   - This prevents hallucinations
   - Example: ["TEENAGE MUTANT NINJA TURTLES", "ISSUE 28", "FEB. 1990", "©1990"]
   - Must include at least the title text you found

10. metadata_confidence (0.0-1.0):
    - 0.9-1.0: Very clear
    - 0.7-0.9: Readable
    - 0.5-0.7: Difficult
    - <0.5: Very unclear

11. defects (comma-separated string):
    Valid types: cover_crease_light, cover_crease_moderate, cover_crease_heavy, cover_staining, cover_tear_small, cover_tear_large, cover_chipping, cover_writing, cover_soiling, spine_tick, spine_stress, spine_roll, spine_split, corner_blunt, corner_crease, corner_missing, pages_yellowing_light, pages_yellowing_moderate, pages_brittleness, pages_staining, rubbing_light, rubbing_moderate, restoration, staple_rust, staple_detached, no_defects

12. condition_notes (string):
    - Any uncertainty about the metadata or condition

KEY PRINCIPLE: When in doubt → USE NULL. Better to return null than incorrect data."""

        # Generate response with Gemini (temperature=0 for consistency)
        generation_config = {
            "temperature": 0,
            "response_mime_type": "application/json"
        }
        response = self.model.generate_content(
            [prompt, img],
            generation_config=generation_config
        )

        # Parse JSON from response
        response_text = response.text.strip()

        # Extract JSON from response (Gemini might wrap it)
        json_match = re.search(r'\{[\s\S]*\}', response_text)
        if json_match:
            json_str = json_match.group(0)
            metadata = json.loads(json_str)
        else:
            # Fallback parsing if JSON not found
            logging.warning(f"Could not parse JSON from Gemini response: {response_text[:200]}")
            return self._analyze_mock(image_path)

        # === POST-PARSING VALIDATION ===
        # Validate issue_number against evidence
        if metadata.get('issue_number'):
            evidence = metadata.get('evidence_text', [])
            evidence_str = ' '.join(evidence).upper()
            issue_num = str(metadata['issue_number'])
            # Check if evidence contains #, Issue, No., etc. with that number
            has_issue_indicator = any([
                f"#{issue_num}" in evidence_str,
                f"ISSUE {issue_num}" in evidence_str,
                f"NO. {issue_num}" in evidence_str,
                f"NUMBER {issue_num}" in evidence_str
            ])
            if not has_issue_indicator:
                logging.warning(f"Issue number '{issue_num}' not found in evidence, setting to null")
                metadata['issue_number'] = None

        # Validate publication_year against evidence
        if metadata.get('publication_year'):
            evidence = metadata.get('evidence_text', [])
            evidence_str = ' '.join(evidence)
            year = str(metadata['publication_year'])
            if year not in evidence_str:
                logging.warning(f"Publication year '{year}' not found in evidence, setting to null")
                metadata['publication_year'] = None

        # Force special_type if FCBD in evidence
        evidence = metadata.get('evidence_text', [])
        evidence_str = ' '.join(evidence).upper()
        if 'FREE COMIC BOOK DAY' in evidence_str or 'FCBD' in evidence_str:
            metadata['special_type'] = 'Free Comic Book Day'
            logging.info("Detected Free Comic Book Day in evidence")

        # Ensure evidence_text is a list
        if not isinstance(metadata.get('evidence_text'), list):
            metadata['evidence_text'] = []

        # Map metadata_confidence to condition_confidence for backwards compatibility
        metadata['condition_confidence'] = metadata.get('metadata_confidence', 0.5)

        # Add source metadata
        metadata['source'] = 'gemini_pro_vision'

        logging.info(f"✅ Gemini Analysis: {metadata.get('series_title')} #{metadata.get('issue_number')}, Evidence: {metadata.get('evidence_text')[:3]}, Defects: {metadata.get('defects')}")

        return metadata
    
    def _analyze_mock(self, image_path: str) -> Dict:
        """
        Generate mock vision data based on filename
        Used as fallback or when Vertex AI is not available

        Generates realistic data that varies per image
        """
        image_name = Path(image_path).name

        # Use hash of filename to deterministically generate varied data
        import hashlib
        name_hash = int(hashlib.md5(image_name.encode()).hexdigest(), 16)

        # Realistic comic series pool (all exist in Comic Vine)
        comics = [
            {'series': 'Amazing Spider-Man', 'issue': '300', 'publisher': 'Marvel', 'year': '1988',
             'defects': 'spine_tick,corner_blunt', 'confidence': 0.75},
            {'series': 'Batman', 'issue': '1', 'publisher': 'DC Comics', 'year': '1940',
             'defects': 'pages_yellowing_moderate,spine_stress', 'confidence': 0.65},
            {'series': 'X-Men', 'issue': '1', 'publisher': 'Marvel', 'year': '1963',
             'defects': 'cover_crease_light,rubbing_light', 'confidence': 0.70},
            {'series': 'Detective Comics', 'issue': '27', 'publisher': 'DC Comics', 'year': '1939',
             'defects': 'pages_yellowing_moderate,cover_staining', 'confidence': 0.60},
            {'series': 'Fantastic Four', 'issue': '1', 'publisher': 'Marvel', 'year': '1961',
             'defects': 'spine_tick,corner_blunt', 'confidence': 0.68},
            {'series': 'Incredible Hulk', 'issue': '181', 'publisher': 'Marvel', 'year': '1974',
             'defects': 'spine_tick', 'confidence': 0.80},
            {'series': 'Iron Man', 'issue': '1', 'publisher': 'Marvel', 'year': '1968',
             'defects': 'corner_blunt,rubbing_light', 'confidence': 0.75},
            {'series': 'Action Comics', 'issue': '1', 'publisher': 'DC Comics', 'year': '1938',
             'defects': 'pages_yellowing_moderate,spine_stress,corner_blunt', 'confidence': 0.55},
            {'series': 'Avengers', 'issue': '1', 'publisher': 'Marvel', 'year': '1963',
             'defects': 'spine_tick,cover_crease_light', 'confidence': 0.72},
            {'series': 'Superman', 'issue': '75', 'publisher': 'DC Comics', 'year': '1992',
             'defects': 'no_defects', 'confidence': 0.92},
        ]

        # Select comic based on hash (consistent per filename)
        comic = comics[name_hash % len(comics)]

        # Check for specific patterns in filename that override
        if "Batman" in image_name or "batman" in image_name:
            comic = {'series': 'Batman', 'issue': '423', 'publisher': 'DC Comics', 'year': '1988',
                    'defects': 'spine_tick,corner_blunt', 'confidence': 0.75}
        elif "spider" in image_name.lower() or "spiderman" in image_name.lower():
            comic = {'series': 'Amazing Spider-Man', 'issue': '300', 'publisher': 'Marvel', 'year': '1988',
                    'defects': 'spine_tick', 'confidence': 0.80}
        elif "xmen" in image_name.lower() or "x-men" in image_name.lower():
            comic = {'series': 'X-Men', 'issue': '94', 'publisher': 'Marvel', 'year': '1975',
                    'defects': 'corner_blunt', 'confidence': 0.78}

        metadata = {
            'series_title': comic['series'],
            'issue_number': comic['issue'],
            'publisher': comic['publisher'],
            'publication_year': comic['year'],
            'defects': comic['defects'],
            'condition_confidence': comic['confidence'],
            'source': 'mock_data',
            'condition_notes': f"Mock analysis for {image_name} - using fallback data"
        }

        logging.info(f"Mock data: {metadata['series_title']} #{metadata['issue_number']}")

        return metadata


# Global instance
_vision_processor = None

def get_vision_processor():
    """Get or create vision processor instance"""
    global _vision_processor
    if _vision_processor is None:
        _vision_processor = ComicVisionProcessor()
    return _vision_processor


def analyze_comic_image(image_path: str) -> Dict:
    """
    Convenience function to analyze a comic image

    Args:
        image_path: Path to the comic image

    Returns:
        Dictionary with comic metadata (includes new fields: metadata_confidence, evidence_text, etc.)
    """
    processor = get_vision_processor()
    return processor.analyze_comic_image(image_path)


if __name__ == "__main__":
    # Test the vision processor
    logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')
    
    print("\n=== Testing Vision Processor ===\n")
    
    processor = ComicVisionProcessor()
    
    # Test with first available image
    sample_dir = Path("sample_comics")
    if sample_dir.exists():
        images = list(sample_dir.glob("*.jpg"))[:3]  # Test first 3
        
        for img in images:
            print(f"\nAnalyzing: {img.name}")
            result = processor.analyze_comic_image(str(img))
            
            print(f"  Series: {result['series_title']}")
            print(f"  Issue: #{result['issue_number']}")
            print(f"  Publisher: {result['publisher']}")
            print(f"  Source: {result.get('source', 'unknown')}")
    else:
        print("sample_comics directory not found")