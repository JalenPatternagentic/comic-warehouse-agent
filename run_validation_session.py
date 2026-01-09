#!/usr/bin/env python3
"""
Validation Session - Process exactly 30 comics for testing/validation
Copy of run_workflow.py but limited to 30 comics for manual verification
"""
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
MAX_COMICS = 30  # ONLY PROCESS 30 COMICS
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

def list_image_files(folder_path: str, limit: int = None) -> list:
    """Lists image files in a specified folder, handling errors gracefully."""
    try:
        all_files = [
            {'id': os.path.join(folder_path, f), 'name': f}
            for f in os.listdir(folder_path)
            if f.lower().endswith(('.png', '.jpg', '.jpeg'))
        ]

        # Limit to first N files if specified
        if limit:
            all_files = all_files[:limit]

        return all_files
    except FileNotFoundError:
        logging.error(f"Image directory not found at '{folder_path}'.")
        return []

# Import grading and ROI functions from run_workflow
from run_workflow import (
    apply_grading_rules,
    get_grade_label,
    is_high_value_comic,
    calculate_cgc_roi,
    get_raw_comic_value,
    get_graded_comic_value,
    normalize_series_title
)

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
    """Main function to run the comic processing workflow - LIMITED TO 30 COMICS."""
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

        # Get ONLY 30 image files
        all_image_files = list_image_files(IMAGE_FOLDER, limit=MAX_COMICS)
        logging.info(f"Found {len(all_image_files)} image files (limited to {MAX_COMICS}).")

        # Get unprocessed files only (resume capability)
        image_files = progress.get_unprocessed_files(all_image_files)

        stats = progress.get_stats()
        logging.info(f"Already processed: {stats['total_processed']}")
        logging.info(f"Skipped: {stats['total_skipped']}")
        logging.info(f"Failed: {stats['total_failed']}")
        logging.info(f"Remaining to process: {len(image_files)}")

        if len(image_files) == 0:
            logging.info("✅ All files already processed!")

            # Still generate the validation CSV
            logging.info("\n--- Generating Validation CSV ---")
            try:
                from generate_validation_csv import generate_validation_csv
                csv_file = generate_validation_csv()
                logging.info(f"✅ Validation CSV ready: {csv_file}")
            except Exception as e:
                logging.error(f"Failed to generate validation CSV: {e}")

            return

        # Process each comic using the autonomous agent
        logging.info("\n" + "="*70)
        logging.info(f"🚀 STARTING VALIDATION SESSION - {len(image_files)} COMICS")
        logging.info("="*70 + "\n")

        for file in image_files:
            # Create and run agent for this comic
            agent = ComicBookAgent(db_session, file, progress)
            agent.run()

        verify_processed_data(db_session)

        # Generate validation CSV
        logging.info("\n--- Generating Validation CSV ---")
        try:
            from generate_validation_csv import generate_validation_csv
            csv_file = generate_validation_csv()
            logging.info(f"✅ Validation CSV saved: {csv_file}")
            logging.info("📋 Open this file to manually verify agent pricing accuracy")
        except Exception as e:
            logging.error(f"Failed to generate validation CSV: {e}")

        # Generate final report
        logging.info("\n--- Generating Final Report ---")
        try:
            from generate_report import generate_report
            report_content = generate_report()
            with open('VALIDATION_REPORT.md', 'w') as f:
                f.write(report_content)
            logging.info("✅ Report saved to: VALIDATION_REPORT.md")
        except Exception as e:
            logging.error(f"Failed to generate report: {e}")

    finally:
        if db_session:
            db_session.close()
        logging.info("\n--- Validation Session Complete ---")
        logging.info(f"✅ Processed {MAX_COMICS} comics maximum")
        logging.info("📊 Next: Open the validation CSV to verify pricing accuracy")

if __name__ == "__main__":
    main()
