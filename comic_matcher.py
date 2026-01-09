#!/usr/bin/env python3
"""
Comic Book Matching Agent

Implements rigorous matching rules for comic book identification.
Never invents data - only uses scan evidence and candidate metadata.
"""

import re
import logging
from typing import Dict, List, Optional, Any
from difflib import SequenceMatcher


class ComicMatcher:
    """
    Evaluates comic book candidates against scan evidence with hard rules.

    Hard Rules:
    1. Never invent title/issue/year/variant - only use scan or candidate data
    2. MATCH requires ≥2 strong signals (title, issue, publisher, date, credits, barcode)
    3. Title OR issue conflict = NO_MATCH
    4. Incomplete evidence = POSSIBLE_MATCH with needs list
    5. Handle OCR errors (O/0, I/1, S/5) but don't force matches
    6. Variants only if evidence shows it (DF, foil, convention, different barcode)
    """

    # Common OCR confusions
    OCR_SUBSTITUTIONS = {
        'O': '0', '0': 'O',
        'I': '1', '1': 'I',
        'S': '5', '5': 'S',
        'Z': '2', '2': 'Z',
        'B': '8', '8': 'B'
    }

    # Variant indicators
    VARIANT_KEYWORDS = [
        'df', 'dynamic forces', 'variant', 'foil', 'convention', 'exclusive',
        'retailer', 'incentive', 'sketch', 'virgin', 'trade dress',
        'ratio', '1:', 'blank', 'ashcan'
    ]

    def __init__(self):
        self.logger = logging.getLogger(__name__)

    def evaluate_match(self, scan_evidence: Dict[str, Any], candidate: Dict[str, Any]) -> Dict[str, Any]:
        """
        Evaluate if candidate matches scan evidence using hard rules

        Args:
            scan_evidence: Data extracted from comic scan
                {
                    'series': str or None,
                    'issue': str or None,
                    'publisher': str or None,
                    'cover_date': str or None,
                    'variant_indicators': list,
                    'barcode': str or None,
                    'price': str or None,
                    'credits': list,
                    'confidence': dict  # per-field confidence
                }

            candidate: Comic Vine candidate metadata
                {
                    'name': str (series),
                    'issue_number': str,
                    'publisher': str,
                    'cover_date': str,
                    'volume_id': int
                }

        Returns:
            Structured match evaluation
        """
        result = {
            "status": "NO_MATCH",  # Will be upgraded if criteria met
            "confidence": 0.0,
            "normalized": {
                "series": None,
                "issue": None,
                "publisher": None,
                "imprint": None,
                "cover_date": None,
                "variant": None
            },
            "evidence": [],
            "mismatches": [],
            "needs": [],
            "notes": ""
        }

        # Collect strong signals
        strong_signals = []

        # 1. Check series title
        series_match = self._check_series(scan_evidence, candidate)
        if series_match['match']:
            strong_signals.append('series')
            result['evidence'].append({
                'field': 'series',
                'from_scan': scan_evidence.get('series'),
                'why_strong': series_match['strong']
            })
            result['normalized']['series'] = candidate['name']
        elif series_match['conflict']:
            # HARD CONFLICT: Title mismatch = NO_MATCH
            result['mismatches'].append({
                'field': 'series',
                'scan': scan_evidence.get('series'),
                'candidate': candidate['name'],
                'severity': 'hard'
            })
            result['notes'] = "Series title conflict - cannot match"
            return result

        # 2. Check issue number
        issue_match = self._check_issue(scan_evidence, candidate)
        if issue_match['match']:
            strong_signals.append('issue')
            result['evidence'].append({
                'field': 'issue',
                'from_scan': scan_evidence.get('issue'),
                'why_strong': issue_match['strong']
            })
            result['normalized']['issue'] = candidate['issue_number']
        elif issue_match['conflict']:
            # HARD CONFLICT: Issue mismatch = NO_MATCH
            result['mismatches'].append({
                'field': 'issue',
                'scan': scan_evidence.get('issue'),
                'candidate': candidate['issue_number'],
                'severity': 'hard'
            })
            result['notes'] = "Issue number conflict - cannot match"
            return result

        # 3. Check publisher
        publisher_match = self._check_publisher(scan_evidence, candidate)
        if publisher_match['match']:
            strong_signals.append('publisher')
            result['evidence'].append({
                'field': 'publisher',
                'from_scan': scan_evidence.get('publisher'),
                'why_strong': publisher_match['strong']
            })
            result['normalized']['publisher'] = candidate.get('publisher')

        # 4. Check cover date
        date_match = self._check_date(scan_evidence, candidate)
        if date_match['match']:
            strong_signals.append('date')
            result['evidence'].append({
                'field': 'cover_date',
                'from_scan': scan_evidence.get('cover_date'),
                'why_strong': date_match['strong']
            })
            result['normalized']['cover_date'] = candidate.get('cover_date')

        # 5. Check variant indicators
        variant = self._check_variant(scan_evidence)
        if variant:
            result['normalized']['variant'] = variant

        # 6. Determine match status based on strong signals
        result['confidence'] = len(strong_signals) / 6.0  # Max 6 possible signals

        if len(strong_signals) >= 2:
            # MATCH: At least 2 strong signals
            result['status'] = 'MATCH'
            result['notes'] = f"Strong match with {len(strong_signals)} signals: {', '.join(strong_signals)}"
        elif len(strong_signals) == 1:
            # POSSIBLE_MATCH: Only 1 signal, need more evidence
            result['status'] = 'POSSIBLE_MATCH'
            result['notes'] = f"Only 1 strong signal ({strong_signals[0]}), need more evidence"
            result['needs'] = self._determine_needs(scan_evidence)
        else:
            # NO_MATCH: No strong signals
            result['status'] = 'NO_MATCH'
            result['notes'] = "Insufficient evidence - no strong signals"
            result['needs'] = self._determine_needs(scan_evidence)

        return result

    def _check_series(self, scan: Dict, candidate: Dict) -> Dict[str, bool]:
        """Check series title match"""
        scan_title = scan.get('series')
        candidate_title = candidate.get('name')

        if not scan_title or not candidate_title:
            return {'match': False, 'conflict': False, 'strong': False}

        # Normalize for comparison
        scan_norm = self._normalize_title(scan_title)
        cand_norm = self._normalize_title(candidate_title)

        # Exact match
        if scan_norm == cand_norm:
            return {'match': True, 'conflict': False, 'strong': True}

        # Very similar (>0.85 similarity)
        similarity = SequenceMatcher(None, scan_norm, cand_norm).ratio()
        if similarity > 0.85:
            return {'match': True, 'conflict': False, 'strong': similarity > 0.95}

        # Check if scan title is contained in candidate (e.g., "Fathom" in "Michael Turner's Fathom")
        if scan_norm in cand_norm or cand_norm in scan_norm:
            return {'match': True, 'conflict': False, 'strong': True}

        # Low similarity = conflict
        if similarity < 0.5:
            return {'match': False, 'conflict': True, 'strong': False}

        # Moderate similarity = no match but not conflict
        return {'match': False, 'conflict': False, 'strong': False}

    def _check_issue(self, scan: Dict, candidate: Dict) -> Dict[str, bool]:
        """Check issue number match with OCR error handling"""
        scan_issue = scan.get('issue')
        candidate_issue = candidate.get('issue_number')

        if not scan_issue or not candidate_issue:
            return {'match': False, 'conflict': False, 'strong': False}

        # Normalize
        scan_norm = str(scan_issue).strip().upper()
        cand_norm = str(candidate_issue).strip().upper()

        # Exact match
        if scan_norm == cand_norm:
            return {'match': True, 'conflict': False, 'strong': True}

        # Try OCR corrections
        scan_corrected = self._apply_ocr_corrections(scan_norm)
        if cand_norm in scan_corrected:
            return {'match': True, 'conflict': False, 'strong': True}

        # Check numeric match (strip letters)
        scan_num = re.sub(r'[^0-9.]', '', scan_norm)
        cand_num = re.sub(r'[^0-9.]', '', cand_norm)
        if scan_num and cand_num and scan_num == cand_num:
            return {'match': True, 'conflict': False, 'strong': True}

        # Different numbers = hard conflict
        if scan_num and cand_num and scan_num != cand_num:
            return {'match': False, 'conflict': True, 'strong': False}

        return {'match': False, 'conflict': False, 'strong': False}

    def _check_publisher(self, scan: Dict, candidate: Dict) -> Dict[str, bool]:
        """Check publisher/imprint match"""
        scan_pub = scan.get('publisher')
        candidate_pub = candidate.get('publisher')

        if not scan_pub or not candidate_pub:
            return {'match': False, 'conflict': False, 'strong': False}

        scan_norm = scan_pub.upper()
        cand_norm = candidate_pub.upper()

        # Check for publisher abbreviations/variants
        publisher_aliases = {
            'DC': ['DC COMICS', 'DC', 'DETECTIVE COMICS'],
            'MARVEL': ['MARVEL COMICS', 'MARVEL'],
            'IMAGE': ['IMAGE COMICS', 'IMAGE'],
            'DARK HORSE': ['DARK HORSE COMICS', 'DARK HORSE'],
            'IDW': ['IDW PUBLISHING', 'IDW'],
        }

        for key, aliases in publisher_aliases.items():
            if any(alias in scan_norm for alias in aliases) and any(alias in cand_norm for alias in aliases):
                return {'match': True, 'conflict': False, 'strong': True}

        # Partial match
        if scan_norm in cand_norm or cand_norm in scan_norm:
            return {'match': True, 'conflict': False, 'strong': True}

        return {'match': False, 'conflict': False, 'strong': False}

    def _check_date(self, scan: Dict, candidate: Dict) -> Dict[str, bool]:
        """Check cover date match"""
        scan_date = scan.get('cover_date')
        candidate_date = candidate.get('cover_date')

        if not scan_date or not candidate_date:
            return {'match': False, 'conflict': False, 'strong': False}

        # Extract year
        scan_year = re.search(r'(19|20)\d{2}', str(scan_date))
        cand_year = re.search(r'(19|20)\d{2}', str(candidate_date))

        if scan_year and cand_year:
            if scan_year.group() == cand_year.group():
                return {'match': True, 'conflict': False, 'strong': True}

        return {'match': False, 'conflict': False, 'strong': False}

    def _check_variant(self, scan: Dict) -> Optional[str]:
        """
        Check for variant indicators in scan evidence

        Returns variant label only if evidence exists
        """
        variant_indicators = scan.get('variant_indicators', [])

        if not variant_indicators:
            return None

        # Check for specific variant types
        for indicator in variant_indicators:
            indicator_lower = indicator.lower()
            for keyword in self.VARIANT_KEYWORDS:
                if keyword in indicator_lower:
                    return indicator  # Return actual evidence

        return None

    def _normalize_title(self, title: str) -> str:
        """Normalize title for comparison"""
        # Remove possessives, articles, punctuation
        normalized = title.upper()
        normalized = re.sub(r"'S\b", '', normalized)  # Remove 's
        normalized = re.sub(r'\bTHE\b', '', normalized)  # Remove "THE"
        normalized = re.sub(r'\bA\b', '', normalized)  # Remove "A"
        normalized = re.sub(r'\bAN\b', '', normalized)  # Remove "AN"
        normalized = re.sub(r'[^\w\s]', '', normalized)  # Remove punctuation
        normalized = re.sub(r'\s+', ' ', normalized).strip()  # Normalize spaces
        return normalized

    def _apply_ocr_corrections(self, text: str) -> List[str]:
        """Generate possible OCR corrections"""
        variations = [text]

        for i, char in enumerate(text):
            if char in self.OCR_SUBSTITUTIONS:
                corrected = text[:i] + self.OCR_SUBSTITUTIONS[char] + text[i+1:]
                variations.append(corrected)

        return variations

    def _determine_needs(self, scan: Dict) -> List[str]:
        """Determine what evidence is needed for better matching"""
        needs = []

        if not scan.get('series'):
            needs.append('Clear series title or logo')
        if not scan.get('issue'):
            needs.append('Visible issue number')
        if not scan.get('publisher'):
            needs.append('Publisher logo or name')
        if not scan.get('cover_date'):
            needs.append('Cover date or price box')

        return needs


# Convenience function
def evaluate_comic_match(scan_evidence: Dict, candidate: Dict) -> Dict:
    """
    Evaluate if a Comic Vine candidate matches scan evidence

    Args:
        scan_evidence: Extracted scan data
        candidate: Comic Vine candidate metadata

    Returns:
        Structured match evaluation
    """
    matcher = ComicMatcher()
    return matcher.evaluate_match(scan_evidence, candidate)


if __name__ == '__main__':
    """Test the matcher"""
    logging.basicConfig(level=logging.INFO)

    # Test case 1: Strong match
    scan1 = {
        'series': 'Fathom',
        'issue': '14',
        'publisher': 'Aspen',
        'cover_date': '2000',
        'variant_indicators': [],
        'confidence': {'series': 0.95, 'issue': 0.98}
    }
    candidate1 = {
        'name': 'Fathom',
        'issue_number': '14',
        'publisher': 'Aspen MLT',
        'cover_date': '2000-08'
    }

    print("\n" + "="*70)
    print("TEST 1: Strong Match")
    print("="*70)
    result = evaluate_comic_match(scan1, candidate1)
    print(f"Status: {result['status']}")
    print(f"Confidence: {result['confidence']:.2f}")
    print(f"Evidence: {result['evidence']}")
    print(f"Notes: {result['notes']}")

    # Test case 2: Issue conflict
    scan2 = {
        'series': 'Amazing Spider-Man',
        'issue': '300',
        'publisher': 'Marvel',
        'confidence': {'series': 0.95, 'issue': 0.98}
    }
    candidate2 = {
        'name': 'Amazing Spider-Man',
        'issue_number': '301',
        'publisher': 'Marvel Comics'
    }

    print("\n" + "="*70)
    print("TEST 2: Issue Conflict")
    print("="*70)
    result = evaluate_comic_match(scan2, candidate2)
    print(f"Status: {result['status']}")
    print(f"Mismatches: {result['mismatches']}")
    print(f"Notes: {result['notes']}")

    # Test case 3: Incomplete evidence
    scan3 = {
        'series': 'Cage',
        'issue': None,  # Blurry/missing
        'publisher': None,
        'confidence': {'series': 0.70}
    }
    candidate3 = {
        'name': 'Cage',
        'issue_number': '3',
        'publisher': 'Marvel Comics'
    }

    print("\n" + "="*70)
    print("TEST 3: Incomplete Evidence")
    print("="*70)
    result = evaluate_comic_match(scan3, candidate3)
    print(f"Status: {result['status']}")
    print(f"Confidence: {result['confidence']:.2f}")
    print(f"Needs: {result['needs']}")
    print(f"Notes: {result['notes']}")
    print("="*70 + "\n")
