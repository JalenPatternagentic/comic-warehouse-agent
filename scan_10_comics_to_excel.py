#!/usr/bin/env python3
"""
Scan 10 comic book images and export to Excel
Creates spreadsheet with: Name, Grade, Price
"""
import os
import sys
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

# Import local modules
from vision_processor import analyze_comic_image
from data_manager import search_comicvine_volume

# CGC Grading Standards
CGC_DEFECT_DEDUCTIONS = {
    'cover_crease_light': -0.5, 'cover_crease_moderate': -1.0, 'cover_crease_heavy': -2.0,
    'cover_staining': -0.8, 'cover_tear_small': -1.0, 'cover_tear_large': -2.5,
    'cover_detached': -4.0, 'cover_chipping': -0.4, 'cover_writing': -1.2,
    'cover_soiling': -0.3, 'spine_tick': -0.2, 'spine_stress': -0.5,
    'spine_roll': -0.8, 'spine_split': -1.5, 'corner_blunt': -0.2,
    'corner_crease': -0.4, 'corner_missing': -2.0, 'pages_yellowing_light': -0.1,
    'pages_yellowing_moderate': -0.4, 'pages_brittleness': -1.0,
    'pages_missing': -3.5, 'pages_staining': -0.5, 'rubbing_light': -0.2,
    'rubbing_moderate': -0.5, 'crease_light': -0.5, 'restoration': -2.0,
    'staple_rust': -0.3, 'staple_detached': -1.8, 'no_defects': 0.0,
}

CGC_VALID_GRADES = [10.0, 9.9, 9.8, 9.6, 9.4, 9.2, 9.0, 8.5, 8.0, 7.5, 7.0, 6.5,
                    6.0, 5.5, 5.0, 4.5, 4.0, 3.5, 3.0, 2.5, 2.0, 1.8, 1.5, 1.0, 0.5]

GRADE_LABELS = {
    10.0: "Gem Mint", 9.9: "Mint", 9.8: "Near Mint/Mint", 9.6: "Near Mint+",
    9.4: "Near Mint", 9.2: "Near Mint-", 9.0: "Very Fine/Near Mint",
    8.5: "Very Fine+", 8.0: "Very Fine", 7.5: "Very Fine-", 7.0: "Fine/Very Fine",
    6.5: "Fine+", 6.0: "Fine", 5.5: "Fine-", 5.0: "Very Good/Fine",
    4.5: "Very Good+", 4.0: "Very Good", 3.5: "Very Good-", 3.0: "Good/Very Good",
    2.5: "Good+", 2.0: "Good", 1.8: "Good-", 1.5: "Fair/Good",
    1.0: "Fair", 0.5: "Poor"
}

def calculate_grade(defects: str) -> tuple:
    """Calculate CGC grade from defects. Returns (numeric_grade, grade_label)"""
    base_grade = 10.0

    if not defects or defects.strip() == 'no_defects':
        return (base_grade, GRADE_LABELS[base_grade])

    defect_list = [d.strip() for d in defects.split(',')]
    total_deduction = 0.0
    severity_multiplier = 1.0

    for i, defect in enumerate(defect_list):
        deduction = CGC_DEFECT_DEDUCTIONS.get(defect, 0.0)
        if i > 2:
            severity_multiplier = 1.2
        total_deduction += deduction * severity_multiplier

    raw_grade = base_grade + total_deduction
    raw_grade = max(0.5, raw_grade)

    # Round to nearest valid CGC grade
    cgc_grade = min(CGC_VALID_GRADES, key=lambda x: abs(x - raw_grade))

    return (cgc_grade, GRADE_LABELS.get(cgc_grade, f"Grade {cgc_grade}"))

def filter_ebay_listings(listings: list, series_title: str, issue_number: str, grade: float = None) -> list:
    """Filter eBay listings to get valid prices"""
    import re
    prices = []

    for listing in listings[:50]:
        try:
            title = listing.get('title', '').lower()

            # Handle series names with special characters
            # For example, "Michael Turner's Fathom" -> search for "fathom"
            # Or "Eastman and Laird's TMNT" -> search for core words
            search_terms = series_title.lower().split()
            # Use the most distinctive word (usually the longest one that isn't common)
            main_search_term = max([t for t in search_terms if t not in ['the', 'a', 'an', 'and', 'of', "'s", "turner's", "michael", "eastman", "laird's"]],
                                   key=len, default=series_title.lower())

            # Must contain main series term and issue number
            if main_search_term not in title:
                continue
            if str(issue_number) not in title:
                continue

            # Skip lots, sets, bundles
            if any(word in title for word in ['lot', 'set of', 'bundle', 'collection']):
                continue

            # For RAW/ungraded comics
            if grade and grade < 10.0:
                # Skip graded copies when looking for raw estimate
                if 'cgc' in title or 'cbcs' in title or 'graded' in title:
                    continue

            # Skip reprints and facsimiles
            if any(word in title for word in ['facsimile', 'reprint', 'replica']):
                continue

            # Get price
            price_info = listing.get('price', {})
            price_value = price_info.get('value')

            # Convert to float if it's a string
            if price_value:
                try:
                    price_float = float(price_value)
                    if 1.0 <= price_float <= 10000.0:  # Reasonable range
                        prices.append(price_float)
                except (ValueError, TypeError):
                    pass
        except:
            continue

    return prices

def estimate_price(series_title: str, issue_number: str, grade: float, publisher: str) -> str:
    """
    Estimate price based on eBay sold listings.
    """
    if not issue_number:
        return "N/A - No issue number"

    try:
        from data_manager import search_ebay_listings
        import statistics

        # Search eBay for sold listings
        ebay_query = f"{series_title} {issue_number} comic"
        print(f"      🔍 Searching eBay: {ebay_query}")

        listings = search_ebay_listings(ebay_query)

        if not listings:
            return "No eBay listings found"

        print(f"      📋 Found {len(listings)} eBay listings")

        # Filter to get valid prices
        prices = filter_ebay_listings(listings, series_title, issue_number, grade)

        print(f"      ✅ {len(prices)} prices after filtering")

        if not prices:
            return "No valid eBay prices"

        if len(prices) < 3:
            return f"${prices[0]:.2f} (only {len(prices)} result{'s' if len(prices) > 1 else ''})"

        # Use median of filtered prices
        median_price = statistics.median(prices)
        min_price = min(prices)
        max_price = max(prices)

        print(f"      💰 Found {len(prices)} prices: ${min_price:.2f} - ${max_price:.2f}, median: ${median_price:.2f}")

        return f"${median_price:.2f} (range: ${min_price:.2f}-${max_price:.2f}, {len(prices)} sales)"

    except Exception as e:
        print(f"      ❌ eBay pricing error: {e}")
        return f"Error: {str(e)}"

def process_comic_image(image_path: str, image_num: int) -> dict:
    """Process a single comic image and return data dict"""
    print(f"\n{image_num}. Processing: {Path(image_path).name}")

    # Step 1: Vision analysis
    print(f"   🔍 Analyzing image with AI...")
    vision_data = analyze_comic_image(image_path)

    series_title = vision_data.get('series_title', 'Unknown')
    issue_number = vision_data.get('issue_number', '')
    publisher = vision_data.get('publisher', 'Unknown')
    defects = vision_data.get('defects', 'no_defects')

    print(f"   📖 Extracted: {series_title} #{issue_number}")

    # Step 2: Comic Vine lookup for proper name
    print(f"   🔎 Looking up in Comic Vine...")
    cv_results = search_comicvine_volume(series_title)

    search_title = series_title  # Default for eBay search
    if cv_results:
        cv_match = cv_results[0]
        comic_name = cv_match.get('name', series_title)
        search_title = comic_name  # Use Comic Vine name for eBay search
        cv_publisher = cv_match.get('publisher', {})
        if cv_publisher and isinstance(cv_publisher, dict):
            publisher = cv_publisher.get('name', publisher)
        start_year = cv_match.get('start_year', '')
        match_score = cv_match.get('_match_score', 0)

        full_name = f"{comic_name} #{issue_number}" if issue_number else comic_name
        print(f"   ✅ Matched: {full_name} ({publisher}, {start_year}) [score: {match_score:.2f}]")
    else:
        full_name = f"{series_title} #{issue_number}" if issue_number else series_title
        print(f"   ⚠️  No Comic Vine match - using extracted name")

    # Step 3: Calculate grade
    grade, grade_label = calculate_grade(defects)
    print(f"   📊 Grade: {grade} ({grade_label})")
    print(f"   🔧 Defects: {defects}")

    # Step 4: Estimate price from eBay
    # Use the Comic Vine matched name for better eBay results
    estimated_price = estimate_price(search_title, issue_number, grade, publisher)
    print(f"   💰 Price: {estimated_price}")

    return {
        'Image File': Path(image_path).name,
        'Comic Name': full_name,
        'Publisher': publisher,
        'Issue Number': issue_number,
        'Grade (Numeric)': grade,
        'Grade (Label)': grade_label,
        'Estimated Price': estimated_price,
        'Defects': defects,
        'Vision Confidence': vision_data.get('condition_confidence', 0),
    }

def main():
    """Main function to scan 10 comics and create Excel spreadsheet"""
    print("="*80)
    print("COMIC SCANNER - Process 10 Images to Excel")
    print("="*80)

    # Find comic images
    sample_dir = Path('sample_comics')
    if not sample_dir.exists():
        print(f"\n❌ ERROR: Directory '{sample_dir}' not found!")
        sys.exit(1)

    # Get first 10 images
    image_files = list(sample_dir.glob('*.jpg'))[:10]

    if len(image_files) == 0:
        print(f"\n❌ ERROR: No .jpg files found in '{sample_dir}'")
        sys.exit(1)

    print(f"\n📁 Found {len(image_files)} images to process")
    print("="*80)

    # Process each comic
    results = []
    for i, img_path in enumerate(image_files, 1):
        try:
            comic_data = process_comic_image(str(img_path), i)
            results.append(comic_data)
        except Exception as e:
            print(f"   ❌ ERROR processing image: {e}")
            # Add error entry
            results.append({
                'Image File': img_path.name,
                'Comic Name': 'ERROR',
                'Publisher': 'N/A',
                'Issue Number': 'N/A',
                'Grade (Numeric)': 0,
                'Grade (Label)': 'N/A',
                'Estimated Price': 'ERROR',
                'Defects': str(e),
                'Vision Confidence': 0,
            })

    # Create Excel file
    print(f"\n{'='*80}")
    print("📊 Creating Excel spreadsheet...")
    print("="*80)

    try:
        import pandas as pd

        # Create DataFrame
        df = pd.DataFrame(results)

        # Generate filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        excel_filename = f'comic_scan_results_{timestamp}.xlsx'

        # Export to Excel
        df.to_excel(excel_filename, index=False, sheet_name='Comic Scan Results')

        print(f"\n✅ SUCCESS!")
        print(f"📄 Excel file created: {excel_filename}")
        print(f"📊 Comics processed: {len(results)}")
        print(f"\n{'='*80}")
        print("SUMMARY:")
        print(f"{'='*80}")
        for i, result in enumerate(results, 1):
            print(f"{i}. {result['Comic Name']}")
            print(f"   Grade: {result['Grade (Label)']} ({result['Grade (Numeric)']})")
            print(f"   Price: {result['Estimated Price']}")

    except ImportError:
        print("\n❌ ERROR: pandas not installed!")
        print("Install with: pip install pandas openpyxl")
        print("\nFalling back to CSV export...")

        # Fallback to CSV
        import csv
        csv_filename = f'comic_scan_results_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
        with open(csv_filename, 'w', newline='', encoding='utf-8') as f:
            if results:
                writer = csv.DictWriter(f, fieldnames=results[0].keys())
                writer.writeheader()
                writer.writerows(results)

        print(f"✅ CSV file created: {csv_filename}")

if __name__ == "__main__":
    main()
