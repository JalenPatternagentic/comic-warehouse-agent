#!/usr/bin/env python3
import os
import logging
from typing import Optional
from sqlalchemy.orm import Session
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Import custom modules
from data_manager import get_db, get_or_create_issue_from_comicvine, update_pricing_for_issue
from models import init_db, Issue, GradedPrice, Series, PriceSnapshot, HighValueComic
from sqlalchemy.orm import joinedload
from datetime import datetime
from odoo_integration import get_odoo_connector

# --- Configuration & Initialization ---
IMAGE_FOLDER = 'sample_comics'
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def setup_database():
    """Initializes the database and returns a session."""
    logging.info("Initializing database...")
    # Use a local SQLite DB by default
    os.environ.setdefault('DATABASE_URL', 'sqlite:///./comics.db')
    init_db()
    logging.info("Database ready.")
    return next(get_db())

# --- Vision Processing (Real or Mock) ---
# Import the vision processor
try:
    from vision_processor import analyze_comic_image
    VISION_PROCESSOR_AVAILABLE = True
except ImportError:
    VISION_PROCESSOR_AVAILABLE = False
    logging.warning("vision_processor.py not found, using inline mock")

def process_comic_image(image_path: str) -> dict:
    """
    Process comic image using Google Vision API or mock data
    
    Tries real Vision API first, falls back to mock if unavailable
    """
    if VISION_PROCESSOR_AVAILABLE:
        # Use real vision processor (which handles its own fallback to mock)
        return analyze_comic_image(image_path)
    else:
        # Fallback inline mock (shouldn't happen since we created vision_processor.py)
        return _inline_mock(image_path)

def _inline_mock(image_path: str) -> dict:
    """Inline mock as last resort fallback"""
    image_name = os.path.basename(image_path)
    logging.info(f"Using inline mock for: {image_name}")
    
    return {
        'series_title': 'Amazing Spider-Man',
        'issue_number': '101',
        'publisher': 'Marvel',
        'publication_year': '1971',
        'defects': 'spine_tick',
        'condition_confidence': 0.85,
        'source': 'inline_mock'
    }
    
def list_image_files(folder_path: str) -> list:
    """Lists image files in a specified folder, handling errors gracefully."""
    try:
        return [
            {'id': os.path.join(folder_path, f), 'name': f}
            for f in os.listdir(folder_path)
            if f.lower().endswith(('.png', '.jpg', '.jpeg'))
        ]
    except FileNotFoundError:
        logging.error(f"Image directory not found at '{folder_path}'.")
        return []

# --- CGC Grading Standards ---
# Based on official CGC (Certified Guaranty Company) grading criteria
# Grade scale: 10.0 (Gem Mint) to 0.5 (Poor)

CGC_DEFECT_DEDUCTIONS = {
    # Cover defects
    'cover_crease_light': -0.5,
    'cover_crease_moderate': -1.0,
    'cover_crease_heavy': -2.0,
    'cover_staining': -0.8,
    'cover_tear_small': -1.0,
    'cover_tear_large': -2.5,
    'cover_detached': -4.0,
    'cover_chipping': -0.4,
    'cover_writing': -1.2,
    'cover_soiling': -0.3,
    
    # Spine defects
    'spine_tick': -0.2,
    'spine_stress': -0.5,
    'spine_roll': -0.8,
    'spine_split': -1.5,
    
    # Corner defects
    'corner_blunt': -0.2,
    'corner_crease': -0.4,
    'corner_missing': -2.0,
    
    # Page defects
    'pages_yellowing_light': -0.1,
    'pages_yellowing_moderate': -0.4,
    'pages_brittleness': -1.0,
    'pages_missing': -3.5,
    'pages_staining': -0.5,
    
    # Other structural defects
    'rubbing_light': -0.2,
    'rubbing_moderate': -0.5,
    'crease_light': -0.5,  # Alias for cover_crease_light
    'restoration': -2.0,
    'staple_rust': -0.3,
    'staple_detached': -1.8,
    
    # Perfect condition
    'no_defects': 0.0,
}

# Valid CGC grade increments
CGC_VALID_GRADES = [10.0, 9.9, 9.8, 9.6, 9.4, 9.2, 9.0, 8.5, 8.0, 7.5, 7.0, 6.5,
                    6.0, 5.5, 5.0, 4.5, 4.0, 3.5, 3.0, 2.5, 2.0, 1.8, 1.5, 1.0, 0.5]

def apply_grading_rules(defects: str) -> float:
    """
    Calculates CGC-standard grade based on detected defects.
    
    Args:
        defects: Comma-separated string of defect identifiers
        
    Returns:
        Float grade rounded to valid CGC increment
    """
    base_grade = 10.0
    
    if not defects or defects.strip() == 'no_defects':
        return base_grade
    
    # Parse defects
    defect_list = [d.strip() for d in defects.split(',')]
    
    # Calculate total deduction
    total_deduction = 0.0
    severity_multiplier = 1.0
    
    for i, defect in enumerate(defect_list):
        deduction = CGC_DEFECT_DEDUCTIONS.get(defect, 0.0)
        
        # Multiple defects compound (increase severity after 2 defects)
        if i > 2:
            severity_multiplier = 1.2
        
        total_deduction += deduction * severity_multiplier
        
        if deduction == 0.0 and defect != 'no_defects':
            logging.warning(f"Unknown defect type: {defect}")
    
    # Calculate raw grade
    raw_grade = base_grade + total_deduction  # deductions are negative
    raw_grade = max(0.5, raw_grade)  # Minimum CGC grade is 0.5
    
    # Round to nearest valid CGC grade
    cgc_grade = min(CGC_VALID_GRADES, key=lambda x: abs(x - raw_grade))
    
    return cgc_grade

def get_grade_label(grade: float) -> str:
    """Get human-readable CGC grade label"""
    grade_labels = {
        10.0: "Gem Mint",
        9.9: "Mint",
        9.8: "Near Mint/Mint",
        9.6: "Near Mint+",
        9.4: "Near Mint",
        9.2: "Near Mint-",
        9.0: "Very Fine/Near Mint",
        8.5: "Very Fine+",
        8.0: "Very Fine",
        7.5: "Very Fine-",
        7.0: "Fine/Very Fine",
        6.5: "Fine+",
        6.0: "Fine",
        5.5: "Fine-",
        5.0: "Very Good/Fine",
        4.5: "Very Good+",
        4.0: "Very Good",
        3.5: "Very Good-",
        3.0: "Good/Very Good",
        2.5: "Good+",
        2.0: "Good",
        1.8: "Good-",
        1.5: "Fair/Good",
        1.0: "Fair",
        0.5: "Poor"
    }
    return grade_labels.get(grade, f"Grade {grade}")

# --- ROI SYSTEM ---

# Key Issue Database (expandable)
KEY_ISSUES = {
    'Amazing Spider-Man': {
        '1': {'reason': 'First appearance of Spider-Man', 'min_value': 50000},
        '129': {'reason': 'First appearance of Punisher', 'min_value': 5000},
        '300': {'reason': 'First full appearance of Venom', 'min_value': 400},
    },
    'Batman': {
        '1': {'reason': 'First appearance of Batman and Joker', 'min_value': 500000},
        '251': {'reason': 'First Joker story', 'min_value': 1000},
    },
    'X-Men': {
        '1': {'reason': 'First appearance of X-Men', 'min_value': 40000},
        '94': {'reason': 'New X-Men begin', 'min_value': 2000},
        '101': {'reason': 'First appearance Phoenix', 'min_value': 800},
    }
}

def is_high_value_comic(series_title: str, issue_number: str, estimated_value: float) -> dict:
    """
    Determines if comic is worth CGC grading consideration
    
    Three-tier system:
    - Under $20: Catalog only
    - $20-$500: ROI check
    - Key issue or >$500: Always analyze
    """
    # Check if it's a known key issue
    key_issue_data = KEY_ISSUES.get(series_title, {}).get(issue_number)
    
    if key_issue_data:
        return {
            'is_high_value': True,
            'estimated_value': max(estimated_value, key_issue_data

['min_value']),
            'value_reason': key_issue_data['reason'],
            'market_demand': 'high',
            'tier': 'key_issue'
        }
    
    # Value-based tiering
    if estimated_value < 20:
        return {
            'is_high_value': False,
            'estimated_value': estimated_value,
            'value_reason': 'Low value - catalog only',
            'market_demand': 'low',
            'tier': 'catalog_only'
        }
    elif estimated_value >= 500:
        return {
            'is_high_value': True,
            'estimated_value': estimated_value,
            'value_reason': 'High market value comic',
            'market_demand': 'high',
            'tier': 'high_value'
        }
    else:  # $20-$500 range
        return {
            'is_high_value': True,  # Worth checking ROI
            'estimated_value': estimated_value,
            'value_reason': 'Mid-range value - ROI check needed',
            'market_demand': 'medium',
            'tier': 'roi_check'
        }


def calculate_cgc_roi(estimated_grade: float, raw_value: float, graded_value: float, defect_count: int, publication_year: str = None) -> dict:
    """
    Calculate expected ROI for CGC grading using REAL market pricing

    Args:
        estimated_grade: Predicted CGC grade
        raw_value: Current market value (ungraded)
        graded_value: Market value after CGC grading
        defect_count: Number of defects found
        publication_year: Year published (for grading tier)

    Returns:
        ROI analysis with recommendation (send/marginal/hold)
        Uses year-based pricing: $25 for 1975+, $44 for pre-1975
    """
    # Determine grading fee based on publication year
    try:
        year = int(publication_year) if publication_year else 9999
        if year >= 1975:
            grading_fee = 25.00
            tier = 'modern (1975+)'
        else:
            grading_fee = 44.00
            tier = 'vintage (pre-1975)'
    except (ValueError, TypeError):
        # Default to modern if year unknown
        grading_fee = 25.00
        tier = 'modern (year unknown)'

    # Calculate total costs (no shipping per user request)
    insurance = raw_value * 0.01  # 1% insurance on current value
    total_cost = grading_fee + insurance

    # Calculate ROI: (Graded Value) - (Raw Value) - (Grading Cost)
    expected_roi = graded_value - raw_value - total_cost

    # Confidence based on defects and grade
    if defect_count == 0 and estimated_grade >= 9.6:
        confidence = 0.90
    elif defect_count <= 2 and estimated_grade >= 9.0:
        confidence = 0.80
    elif defect_count <= 4:
        confidence = 0.70
    else:
        confidence = 0.60

    # Decision: Must net at least $50 profit
    if expected_roi >= 50:
        send_to_cgc = True
        recommendation = 'send'
        reason = f"✅ SEND TO CGC - Expected profit: ${expected_roi:.2f}"
    elif expected_roi >= 20:
        send_to_cgc = False
        recommendation = 'marginal'
        reason = f"⚠️  MARGINAL - Small profit: ${expected_roi:.2f} (below $50 threshold)"
    else:
        send_to_cgc = False
        recommendation = 'hold'
        reason = f"❌ DO NOT SEND - Loss/minimal gain: ${expected_roi:.2f}"

    return {
        'send_to_cgc': send_to_cgc,
        'expected_roi': expected_roi,
        'grading_cost': total_cost,
        'estimated_raw_value': raw_value,
        'estimated_graded_value': graded_value,
        'confidence': confidence,
        'recommendation': recommendation,
        'recommendation_reason': reason,
        'cost_breakdown': {
            'tier': tier,
            'grading_fee': grading_fee,
            'insurance': insurance,
            'total': total_cost
        }
    }

# --- Pricing Helper Functions ---

def is_outlier_listing(title: str, description: str = "") -> bool:
    """
    Check if a listing should be filtered out as an outlier.

    Args:
        title: Listing title
        description: Listing description

    Returns:
        True if listing should be filtered out
    """
    text = (title + " " + description).lower()

    # Outlier keywords
    outliers = [
        "signed", "autograph", "cgc ss", "cbcs ss",  # Signed copies
        "lot of", "lot -", "bundle", "set of",  # Multiple comics
        "reader copy", "reading copy", "beater",  # Low quality
        "incomplete", "coverless", "pages missing",  # Damaged
        "replica", "reprint", "facsimile edition",  # Not originals (when looking for originals)
        "custom", "sketch", "commission",  # Modified
        "graded raw", "cracked case",  # Weird situations
    ]

    return any(keyword in text for keyword in outliers)


def filter_ebay_listings(listings: list, series_title: str, issue_number: str,
                        grade: Optional[float] = None, variant: str = None) -> list:
    """
    Filter eBay listings with strict matching rules.

    Args:
        listings: Raw eBay listings
        series_title: Expected series (e.g., "Amazing Spider-Man")
        issue_number: Expected issue number
        grade: Expected CGC grade (e.g., 9.8) or None for raw
        variant: Variant edition name or None

    Returns:
        Filtered list of valid prices
    """
    import re

    prices = []

    for listing in listings[:50]:  # Top 50 results
        try:
            title = listing.get('title', '').lower()

            # Must contain series name and issue number
            if series_title.lower() not in title:
                continue
            if str(issue_number) not in title:
                continue

            # Filter outliers
            if is_outlier_listing(title):
                continue

            # For GRADED comics: match grading company + grade
            if grade is not None:
                # Looking for graded copy
                if 'cgc' not in title and 'cbcs' not in title:
                    continue  # Skip ungraded

                # Extract grade from title
                grade_match = re.search(r'(cgc|cbcs)\s*(\d+\.?\d*)', title)
                if not grade_match:
                    continue

                listed_grade = float(grade_match.group(2))
                # Allow small variance (0.2 points)
                if abs(listed_grade - grade) > 0.2:
                    continue
            else:
                # Looking for RAW/ungraded copy
                if 'cgc' in title or 'cbcs' in title or 'graded' in title:
                    continue  # Skip graded

            # Variant matching (if specified)
            if variant:
                if variant.lower() not in title:
                    continue

            # Facsimile check - original vs facsimile
            has_facsimile_keyword = any(word in title for word in ['facsimile', 'reprint', 'replica'])
            # If looking for original and found facsimile, skip
            # (Note: would need to know if we want facsimile or not - defaulting to original)
            if has_facsimile_keyword:
                continue

            # Extract price
            price_str = listing.get('price', {}).get('value')
            if price_str:
                price = float(price_str)
                if 1.0 <= price <= 100000:  # Reasonable range
                    prices.append(price)

        except (ValueError, TypeError, KeyError):
            continue

    return prices


def get_raw_comic_value(db: Session, issue: Issue) -> Optional[float]:
    """
    Get current market value for RAW/UNGRADED comic

    Smart fallback chain:
    1. GoCollect with grade "RAW" or lowest available (4.0)
    2. eBay sold listings (ungraded)
    3. Web scraper (MyComicShop)
    4. If all fail, return None

    Args:
        db: Database session
        issue: Issue object

    Returns:
        Raw value in USD, or None if no real pricing available
    """
    from models import SourceXref, Source
    from data_manager import get_gocollect_pricing, search_ebay_listings
    from web_pricing import search_web_comic_price
    import statistics

    series_title = issue.series.title
    issue_number = issue.issue_number

    # 1. Try GoCollect for RAW/ungraded pricing (DISABLED - API not working)
    # GoCollect API is timing out, skip to eBay
    logging.debug(f"Skipping GoCollect (API unavailable), trying eBay...")

    # 2. Try eBay sold listings (ungraded with strict filtering)
    try:
        ebay_query = f"{series_title} {issue_number} comic"
        listings = search_ebay_listings(ebay_query)
        if listings:
            # Apply strict filtering: no graded, no outliers, match series/issue
            prices = filter_ebay_listings(listings, series_title, issue_number, grade=None)

            if len(prices) >= 3:  # Need at least 3 valid results
                # Use median of top 20-50 results
                top_prices = sorted(prices)[:min(50, len(prices))]
                if len(top_prices) >= 3:
                    raw_value = statistics.median(top_prices)
                    logging.info(f"   eBay RAW (median of {len(top_prices)} filtered sold listings): ${raw_value:.2f}")
                    return raw_value
    except Exception as e:
        logging.debug(f"eBay RAW pricing failed: {e}")

    # 3. Try web scraper
    try:
        web_result = search_web_comic_price(series_title, issue_number, grade=None)
        if web_result.get('estimated_value'):
            raw_value = web_result['estimated_value']
            # Discount by 30% since web prices are asking prices, not sold
            raw_value = raw_value * 0.70
            logging.info(f"   Web Scraper RAW (discounted 30%): ${raw_value:.2f}")
            return raw_value
    except Exception as e:
        logging.debug(f"Web scraper RAW pricing failed: {e}")

    # All pricing sources failed
    logging.warning(f"   ❌ No RAW pricing found for {series_title} #{issue_number}")
    return None


def get_graded_comic_value(db: Session, issue: Issue, grade: float) -> Optional[float]:
    """
    Get market value for CGC GRADED comic at specified grade

    Args:
        db: Database session
        issue: Issue object
        grade: CGC grade (e.g., 9.4)

    Returns:
        Graded value in USD, or None if no real pricing available
    """
    from models import SourceXref, Source
    from data_manager import get_gocollect_pricing, search_ebay_listings
    import statistics

    series_title = issue.series.title
    issue_number = issue.issue_number

    # Try GoCollect for graded pricing (DISABLED - API not working)
    # GoCollect API is timing out, skip to eBay
    logging.debug(f"Skipping GoCollect (API unavailable), trying eBay...")

    # Try eBay sold listings (graded with strict filtering)
    try:
        grade_str = f"{grade:.1f}"
        ebay_query = f"{series_title} {issue_number} CGC {grade_str}"
        listings = search_ebay_listings(ebay_query)
        if listings:
            # Apply strict filtering: must match grade + grading company, no outliers
            prices = filter_ebay_listings(listings, series_title, issue_number, grade=grade)

            if len(prices) >= 3:  # Need at least 3 valid results
                # Use median of top 20-50 results
                top_prices = sorted(prices)[:min(50, len(prices))]
                if len(top_prices) >= 3:
                    graded_value = statistics.median(top_prices)
                    logging.info(f"   eBay CGC {grade_str} (median of {len(top_prices)} filtered sold listings): ${graded_value:.2f}")
                    return graded_value
    except Exception as e:
        logging.debug(f"eBay graded pricing failed: {e}")

    # No graded pricing available
    logging.warning(f"   ❌ No GRADED pricing found for {series_title} #{issue_number} at {grade}")
    return None

def normalize_series_title(title: str) -> list:
    """
    Normalize series title by removing creator names and generating variations.

    Vision AI often includes creator names like:
    - "Michael Turner's Fathom" → should be "Fathom"
    - "Eastman and Laird's Teenage Mutant Ninja Turtles" → should be "Teenage Mutant Ninja Turtles"
    - "Stan Lee's Silver Surfer" → should be "Silver Surfer"

    Returns list of title variations to try (most likely first)
    """
    import re

    variations = []

    # Original title (try first)
    variations.append(title.strip())

    # Remove possessive creator names: "Name's Title" or "Name and Name's Title"
    # Pattern: one or more names + possessive + title
    patterns = [
        r"^(.+?)'s\s+(.+)$",  # "Michael Turner's Fathom"
        r"^(.+?)\sand\s+(.+?)'s\s+(.+)$",  # "Eastman and Laird's TMNT"
    ]

    for pattern in patterns:
        match = re.match(pattern, title, re.IGNORECASE)
        if match:
            if len(match.groups()) == 2:
                # Single creator: "Name's Title" → "Title"
                clean_title = match.group(2).strip()
                if clean_title not in variations:
                    variations.append(clean_title)
            elif len(match.groups()) == 3:
                # Multiple creators: "Name and Name's Title" → "Title"
                clean_title = match.group(3).strip()
                if clean_title not in variations:
                    variations.append(clean_title)

    # Remove subtitle/edition markers
    # "Title: The Movie" → "Title"
    if ':' in title:
        base_title = title.split(':')[0].strip()
        if base_title not in variations:
            variations.append(base_title)

    return variations


# --- Core Workflow Functions ---
def process_single_comic(db: Session, image_file: dict, progress_tracker=None):
    """Orchestrates the processing for a single comic book image with ROI analysis."""
    logging.info(f"--- Processing {image_file['name']} ---")

    # Check if already processed
    if progress_tracker and progress_tracker.is_processed(image_file['name']):
        logging.info(f"⏭️  Already processed, skipping: {image_file['name']}")
        return

    try:
        # 1. Get comic details from vision processor (real or mock)
        vision_data = process_comic_image(image_file['id'])  # Use full path
        logging.info(f"Vision Result: {vision_data['series_title']} #{vision_data['issue_number']}, Defects: {vision_data['defects']}")

        # 2. Get or create the issue record from Comic Vine
        # Try multiple title variations to handle creator names
        original_title = vision_data['series_title']
        title_variations = normalize_series_title(original_title)

        issue = None
        for attempt_num, title_variation in enumerate(title_variations, 1):
            if attempt_num > 1:
                logging.info(f"   Trying title variation #{attempt_num}: '{title_variation}'")

            issue = get_or_create_issue_from_comicvine(db, title_variation, vision_data['issue_number'])
            if issue:
                if title_variation != original_title:
                    logging.info(f"   ✅ Found using cleaned title: '{title_variation}'")
                break

        if not issue:
            logging.warning(f"Failed to get or create issue for {image_file['name']}. Skipping.")
            if progress_tracker:
                progress_tracker.mark_skipped(image_file['name'], 'Comic Vine lookup failed')
            return

        # 2b. Link to GoCollect for pricing data (DISABLED - API timing out)
        # from data_manager import link_issue_to_gocollect
        # link_issue_to_gocollect(db, issue)

        # 3. Apply CGC grading standards
        grade_guess = apply_grading_rules(vision_data['defects'])
        grade_label = get_grade_label(grade_guess)
        logging.info(f"CGC Grade: {grade_guess} ({grade_label})")

        # 4. Get pricing data - RAW (current) and GRADED (after CGC)
        logging.info(f"Looking up pricing...")
        raw_value = get_raw_comic_value(db, issue)
        graded_value = get_graded_comic_value(db, issue, grade_guess)

        # Skip comic if we can't get REAL pricing data
        if raw_value is None or graded_value is None:
            logging.warning(f"❌ Skipping {image_file['name']} - No real pricing data available")
            if progress_tracker:
                progress_tracker.mark_skipped(image_file['name'], 'No real pricing data available')
            return

        # 5. Check if high value based on RAW price
        value_check = is_high_value_comic(
            series_title=vision_data['series_title'],
            issue_number=vision_data['issue_number'],
            estimated_value=raw_value
        )

        # 6. Calculate ROI for ALL comics (needed for Odoo)
        defect_count = len(vision_data['defects'].split(',')) if vision_data['defects'] != 'no_defects' else 0

        roi_data = calculate_cgc_roi(
            estimated_grade=grade_guess,
            raw_value=raw_value,
            graded_value=graded_value,
            defect_count=defect_count,
            publication_year=vision_data.get('publication_year')
        )

        # 7. Display recommendation (for all comics)
        logging.info(f"\n{'='*60}")
        logging.info(f"🎯 CGC GRADING RECOMMENDATION")
        logging.info(f"{'='*60}")
        logging.info(f"Comic: {vision_data['series_title']} #{vision_data['issue_number']}")
        logging.info(f"Grade: {grade_guess} ({grade_label})")
        logging.info(f"Tier: {value_check['tier']}")
        logging.info(f"Current Value: ${roi_data['estimated_raw_value']:.2f}")
        logging.info(f"After CGC: ${roi_data['estimated_graded_value']:.2f}")
        logging.info(f"Grading Cost: ${roi_data['grading_cost']:.2f}")
        logging.info(f"Expected ROI: ${roi_data['expected_roi']:.2f}")
        logging.info(f"Confidence: {roi_data['confidence']*100:.0f}%")
        logging.info(f"\n{roi_data['recommendation_reason']}")
        logging.info(f"{'='*60}\n")

        # 8. Sync ALL comics to Odoo Inventory (both high-value and catalog)
        try:
            odoo = get_odoo_connector()
            if odoo.enabled:
                comic_data = {
                    'series': vision_data['series_title'],
                    'issue_number': vision_data['issue_number'],
                    'publisher': vision_data.get('publisher'),
                    'grade': grade_guess,
                    'grade_label': grade_label,
                    'raw_value': raw_value,
                    'graded_value': graded_value,
                    'cgc_recommendation': roi_data['recommendation'],
                    'expected_roi': roi_data['expected_roi'],
                    'grading_cost': roi_data['grading_cost']
                }
                # Pass image path for upload to Odoo
                odoo.create_product(comic_data, image_path=image_file['id'])
        except Exception as odoo_error:
            logging.warning(f"Odoo sync failed (comic still saved locally): {odoo_error}")

        # 9. Save ONLY high-value comics to separate database
        if value_check['tier'] != 'catalog_only':
            high_value_comic = HighValueComic(
                issue_id=issue.id,
                estimated_raw_value=raw_value,
                estimated_graded_value=graded_value,
                value_reason=value_check['value_reason'],
                market_demand=value_check['market_demand'],
                gocollect_value=None,  # TODO: Get from pricing APIs
                ebay_avg_value=None,
                estimated_grade=grade_guess,
                grade_label=grade_label,
                grade_confidence=roi_data['confidence'],
                expected_roi=roi_data['expected_roi'],
                grading_cost=roi_data['grading_cost'],
                cgc_recommendation=roi_data['recommendation'],
                recommendation_reason=roi_data['recommendation_reason'],
                user_decision='pending'
            )
            db.add(high_value_comic)
            db.commit()
            logging.info(f"✅ Saved to high-value database (ID: {high_value_comic.id})")
        else:
            logging.info(f"💾 CATALOG ONLY - Not saved to high-value database")

        # 10. Update pricing for records
        update_pricing_for_issue(db, issue, grade_guess)

        # Mark as successfully processed
        if progress_tracker:
            progress_tracker.mark_processed(image_file['name'])

    except Exception as e:
        logging.error(f"An unexpected error occurred while processing {image_file['name']}: {e}", exc_info=True)
        db.rollback()
        if progress_tracker:
            progress_tracker.mark_failed(image_file['name'], str(e))

def verify_processed_data(db: Session):
    """Queries and prints the processed data for verification."""
    logging.info("\n--- Verification Step ---")
    
    try:
        issues = (db.query(Issue)
                    .join(Series)
                    .options(joinedload(Issue.series))
                    .order_by(Series.title, Issue.issue_number)
                    .all())
        if not issues:
            logging.info("No issues found in the database to verify.")
            return

        for issue in issues:
            logging.info(f"\nVerifying data for: {issue.series.title} #{issue.issue_number}")
            
            # Eager load pricing data to avoid N+1 queries
            prices = (db.query(GradedPrice)
                        .join(PriceSnapshot)
                        .filter(PriceSnapshot.issue_id == issue.id)
                        .all())
            
            if prices:
                logging.info("  Found Graded Pricing Data:")
                for p in prices:
                    logging.info(f"    - Grade: {p.grade_label}, FMV: ${p.fmv_usd}, Conservative: ${p.conservative_value_usd}")
            else:
                logging.info("  No graded pricing found for this issue.")

    except Exception as e:
        logging.error(f"An error occurred during verification: {e}", exc_info=True)

# --- Main Execution ---
def main():
    """Main function to run the comic processing workflow using agent-based architecture."""
    from progress_tracker import ProgressTracker
    from agent import ComicBookAgent

    db_session = None
    progress = None

    try:
        if not all(os.getenv(k) for k in ['COMICVINE_KEY', 'GOCOLLECT_KEY', 'EBAY_TOKEN']):
            logging.warning("One or more API keys are not set. Please create a .env file or set them manually.")

        db_session = setup_database()

        # Initialize progress tracker
        progress = ProgressTracker()
        progress.start_session()

        # Get all image files
        all_image_files = list_image_files(IMAGE_FOLDER)
        logging.info(f"Found {len(all_image_files)} total image files.")

        # Get unprocessed files only (resume capability)
        image_files = progress.get_unprocessed_files(all_image_files)

        stats = progress.get_stats()
        logging.info(f"Already processed: {stats['total_processed']}")
        logging.info(f"Skipped: {stats['total_skipped']}")
        logging.info(f"Failed: {stats['total_failed']}")
        logging.info(f"Remaining to process: {len(image_files)}")

        if len(image_files) == 0:
            logging.info("✅ All files already processed!")
            return

        # Process each comic using the autonomous agent
        logging.info("\n" + "="*70)
        logging.info("🚀 STARTING AGENT-BASED WORKFLOW")
        logging.info("="*70 + "\n")

        for file in image_files:
            # Create and run agent for this comic
            agent = ComicBookAgent(db_session, file, progress)
            agent.run()

        verify_processed_data(db_session)

        # Generate final report
        logging.info("\n--- Generating Final Report ---")
        try:
            from generate_report import generate_report
            report_content = generate_report()
            with open('COLLECTION_REPORT.md', 'w') as f:
                f.write(report_content)
            logging.info("✅ Report saved to: COLLECTION_REPORT.md")
        except Exception as e:
            logging.error(f"Failed to generate report: {e}")

        # Generate Odoo export
        logging.info("\n--- Generating Odoo Export ---")
        try:
            from export_to_odoo import generate_odoo_export
            csv_file = generate_odoo_export()
            logging.info(f"✅ Odoo CSV saved to: {csv_file}")
            logging.info("📦 Ready to import into Odoo Inventory!")
        except Exception as e:
            logging.error(f"Failed to generate Odoo export: {e}")

    finally:
        if db_session:
            db_session.close()
        logging.info("\n--- Workflow Complete ---")
        logging.info("📊 Check COLLECTION_REPORT.md for full analysis")

if __name__ == "__main__":
    main()