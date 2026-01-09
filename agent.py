#!/usr/bin/env python3
"""
Comic Book Processing Agent

Agent-based architecture using a Reason-Act loop to process comic book images.
The agent maintains state and uses tools to achieve its goal of fully cataloging
and pricing a comic book.
"""

import logging
from sqlalchemy.orm import Session
from typing import Dict, Any, Optional
from datetime import datetime

# Import data management functions
from data_manager import (
    get_or_create_issue_from_comicvine,
    update_pricing_for_issue,
    search_ebay_listings
)
from models import Issue, HighValueComic

# Import vision processor
try:
    from vision_processor import analyze_comic_image
    VISION_AVAILABLE = True
except ImportError:
    VISION_AVAILABLE = False
    logging.warning("vision_processor not available")


# ============================================================================
# AGENT TOOLS - Each function represents a capability the agent can use
# ============================================================================

def tool_analyze_image(image_path: str) -> Dict[str, Any]:
    """
    Tool: Analyze comic book image using vision AI

    Returns structured data about the comic including:
    - series_title, issue_number, publisher, publication_year
    - defects, condition_confidence
    """
    logging.info(f"🔧 TOOL: Analyzing image '{image_path}'...")

    if VISION_AVAILABLE:
        return analyze_comic_image(image_path)
    else:
        # Fallback mock
        logging.warning("Using mock vision data (vision_processor unavailable)")
        return {
            'series_title': 'Amazing Spider-Man',
            'issue_number': '101',
            'publisher': 'Marvel',
            'publication_year': '1971',
            'defects': 'spine_tick',
            'condition_confidence': 0.85,
            'source': 'mock'
        }


def tool_normalize_title(title: str) -> list:
    """
    Tool: Generate title variations by removing creator names and subtitles

    Examples:
    - "Michael Turner's Fathom" → ["Michael Turner's Fathom", "Fathom"]
    - "TMNT: The Movie" → ["TMNT: The Movie", "TMNT"]
    """
    import re

    variations = [title.strip()]

    # Remove possessive creator names
    patterns = [
        r"^(.+?)'s\s+(.+)$",  # "Name's Title"
        r"^(.+?)\sand\s+(.+?)'s\s+(.+)$",  # "Name and Name's Title"
    ]

    for pattern in patterns:
        match = re.match(pattern, title, re.IGNORECASE)
        if match:
            if len(match.groups()) == 2:
                clean = match.group(2).strip()
                if clean not in variations:
                    variations.append(clean)
            elif len(match.groups()) == 3:
                clean = match.group(3).strip()
                if clean not in variations:
                    variations.append(clean)

    # Remove subtitle after colon
    if ':' in title:
        base = title.split(':')[0].strip()
        if base not in variations:
            variations.append(base)

    return variations


def tool_identify_comic(db: Session, series_title: str, issue_number: str) -> Optional[Issue]:
    """
    Tool: Identify comic in database using Comic Vine

    Tries multiple title variations to handle creator names
    """
    logging.info(f"🔧 TOOL: Identifying '{series_title} #{issue_number}' in Comic Vine...")

    title_variations = tool_normalize_title(series_title)

    for attempt, title_var in enumerate(title_variations, 1):
        if attempt > 1:
            logging.info(f"   Trying variation #{attempt}: '{title_var}'")

        issue = get_or_create_issue_from_comicvine(db, title_var, issue_number)
        if issue:
            if title_var != series_title:
                logging.info(f"   ✅ Found using cleaned title: '{title_var}'")
            return issue

    logging.warning(f"   ❌ Could not identify comic after {len(title_variations)} attempts")
    return None


def tool_calculate_grade(defects: str) -> Dict[str, Any]:
    """
    Tool: Calculate CGC grade from detected defects

    Returns:
        - grade: Float (10.0 to 0.5)
        - grade_label: Human-readable label
        - defect_count: Number of defects
    """
    from run_workflow import apply_grading_rules, get_grade_label

    logging.info(f"🔧 TOOL: Calculating CGC grade for defects: '{defects}'...")

    grade = apply_grading_rules(defects)
    grade_label = get_grade_label(grade)
    defect_count = len(defects.split(',')) if defects != 'no_defects' else 0

    logging.info(f"   Grade: {grade} ({grade_label}), Defects: {defect_count}")

    return {
        'grade': grade,
        'grade_label': grade_label,
        'defect_count': defect_count
    }


def tool_get_pricing(db: Session, issue: Issue, grade: float) -> Dict[str, Optional[float]]:
    """
    Tool: Get market pricing (RAW and GRADED)

    Returns:
        - raw_value: Current market value (ungraded)
        - graded_value: Market value at specified grade
    """
    from run_workflow import get_raw_comic_value, get_graded_comic_value

    logging.info(f"🔧 TOOL: Getting pricing for {issue.series.title} #{issue.issue_number}...")

    raw_value = get_raw_comic_value(db, issue)
    graded_value = get_graded_comic_value(db, issue, grade)

    return {
        'raw_value': raw_value,
        'graded_value': graded_value
    }


def tool_calculate_roi(grade: float, raw_value: float, graded_value: float,
                       defect_count: int, publication_year: str = None) -> Dict[str, Any]:
    """
    Tool: Calculate ROI for CGC grading

    Returns complete ROI analysis with recommendation
    """
    from run_workflow import calculate_cgc_roi

    logging.info(f"🔧 TOOL: Calculating ROI...")

    return calculate_cgc_roi(
        estimated_grade=grade,
        raw_value=raw_value,
        graded_value=graded_value,
        defect_count=defect_count,
        publication_year=publication_year
    )


def tool_check_high_value(series_title: str, issue_number: str, estimated_value: float) -> Dict[str, Any]:
    """
    Tool: Determine if comic is high-value

    Returns tier classification and value analysis
    """
    from run_workflow import is_high_value_comic

    logging.info(f"🔧 TOOL: Checking high-value status...")

    return is_high_value_comic(series_title, issue_number, estimated_value)


def tool_sync_to_odoo(vision_data: dict, grade: float, grade_label: str,
                      raw_value: float, graded_value: float, roi_data: dict,
                      image_path: str) -> bool:
    """
    Tool: Sync comic to Odoo inventory system

    Returns True if successful, False otherwise
    """
    try:
        from odoo_integration import get_odoo_connector

        logging.info(f"🔧 TOOL: Syncing to Odoo...")

        odoo = get_odoo_connector()
        if not odoo.enabled:
            logging.info("   Odoo integration disabled")
            return False

        comic_data = {
            'series': vision_data['series_title'],
            'issue_number': vision_data['issue_number'],
            'publisher': vision_data.get('publisher'),
            'grade': grade,
            'grade_label': grade_label,
            'raw_value': raw_value,
            'graded_value': graded_value,
            'cgc_recommendation': roi_data['recommendation'],
            'expected_roi': roi_data['expected_roi'],
            'grading_cost': roi_data['grading_cost']
        }

        odoo.create_product(comic_data, image_path=image_path)
        logging.info("   ✅ Synced to Odoo successfully")
        return True

    except Exception as e:
        logging.warning(f"   Odoo sync failed: {e}")
        return False


def tool_save_high_value_comic(db: Session, issue: Issue, value_check: dict,
                                raw_value: float, graded_value: float,
                                grade: float, grade_label: str,
                                roi_data: dict) -> Optional[int]:
    """
    Tool: Save high-value comic to database

    Returns high_value_comic ID if saved, None if catalog-only
    """
    if value_check['tier'] == 'catalog_only':
        logging.info("💾 CATALOG ONLY - Not saving to high-value database")
        return None

    logging.info(f"🔧 TOOL: Saving to high-value database...")

    high_value_comic = HighValueComic(
        issue_id=issue.id,
        estimated_raw_value=raw_value,
        estimated_graded_value=graded_value,
        value_reason=value_check['value_reason'],
        market_demand=value_check['market_demand'],
        gocollect_value=None,
        ebay_avg_value=None,
        estimated_grade=grade,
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

    logging.info(f"   ✅ Saved to high-value database (ID: {high_value_comic.id})")
    return high_value_comic.id


# ============================================================================
# COMIC BOOK AGENT - State Machine with Reason-Act Loop
# ============================================================================

class ComicBookAgent:
    """
    An autonomous agent that processes a comic book image end-to-end.

    The agent maintains state and uses tools to achieve its goal:
    1. Analyze image → extract comic details
    2. Identify comic → lookup in Comic Vine
    3. Grade comic → calculate CGC grade from defects
    4. Price comic → get RAW and GRADED market values
    5. Calculate ROI → determine if worth grading
    6. Sync to Odoo → update inventory system
    7. Save to database → persist high-value comics

    The agent uses a Reason-Act loop and can recover from failures.
    """

    def __init__(self, db: Session, image_file: dict, progress_tracker=None):
        """
        Initialize agent with database session and image to process

        Args:
            db: Database session
            image_file: Dict with 'id' (path) and 'name'
            progress_tracker: Optional progress tracker
        """
        self.db = db
        self.image_file = image_file
        self.progress_tracker = progress_tracker

        # Agent state
        self.state = {
            # Core identity
            "image_path": image_file['id'],
            "image_name": image_file['name'],
            "goal": "Fully catalog, grade, and price the comic book",

            # Processing state
            "is_finished": False,
            "is_failed": False,
            "failure_reason": None,
            "skip_reason": None,

            # Vision data
            "series_title": None,
            "issue_number": None,
            "publisher": None,
            "publication_year": None,
            "defects": None,
            "condition_confidence": None,

            # Comic identification
            "issue_id": None,
            "issue": None,

            # Grading
            "grade": None,
            "grade_label": None,
            "defect_count": None,

            # Pricing
            "raw_value": None,
            "graded_value": None,

            # ROI
            "roi_data": None,

            # Value check
            "value_check": None,

            # Integration
            "odoo_synced": False,
            "high_value_id": None,
        }

    def run(self):
        """
        Execute the agent's Reason-Act loop until goal is achieved or failure

        Returns:
            Final state dictionary
        """
        logging.info(f"\n{'='*70}")
        logging.info(f"🤖 AGENT START: {self.state['image_name']}")
        logging.info(f"{'='*70}\n")

        # Check if already processed
        if self.progress_tracker and self.progress_tracker.is_processed(self.image_file['name']):
            logging.info(f"⏭️  Already processed, skipping")
            self.state['is_finished'] = True
            return self.state

        # Main reasoning loop
        while not self.state['is_finished'] and not self.state['is_failed']:
            try:
                self._reason_and_act()
            except Exception as e:
                logging.error(f"❌ Agent encountered unexpected error: {e}", exc_info=True)
                self.state['is_failed'] = True
                self.state['failure_reason'] = str(e)
                self.db.rollback()

                if self.progress_tracker:
                    self.progress_tracker.mark_failed(self.image_file['name'], str(e))

        # Finalize
        if self.state['is_finished'] and not self.state['is_failed']:
            logging.info(f"\n✅ AGENT SUCCESS: {self.state['image_name']}")
            if self.progress_tracker:
                self.progress_tracker.mark_processed(self.image_file['name'])
        elif self.state['skip_reason']:
            logging.info(f"\n⏭️  AGENT SKIPPED: {self.state['skip_reason']}")
        else:
            logging.error(f"\n❌ AGENT FAILED: {self.state['failure_reason']}")

        logging.info(f"{'='*70}\n")
        return self.state

    def _reason_and_act(self):
        """
        Core reasoning engine: decides next action based on current state
        """
        # Step 1: Analyze image (if not done)
        if not self.state.get("series_title"):
            self._step_analyze_image()
            return

        # Step 2: Identify comic (if not done)
        if not self.state.get("issue"):
            self._step_identify_comic()
            return

        # Step 3: Calculate grade (if not done)
        if not self.state.get("grade"):
            self._step_calculate_grade()
            return

        # Step 4: Get pricing (if not done)
        if self.state.get("raw_value") is None:
            self._step_get_pricing()
            return

        # Step 5: Calculate ROI (if not done)
        if not self.state.get("roi_data"):
            self._step_calculate_roi()
            return

        # Step 6: Check high-value status (if not done)
        if not self.state.get("value_check"):
            self._step_check_value()
            return

        # Step 7: Sync to Odoo (if not done)
        if not self.state.get("odoo_synced"):
            self._step_sync_odoo()
            return

        # Step 8: Save to database (if not done)
        if self.state.get("high_value_id") is None and self.state['value_check']['tier'] != 'catalog_only':
            self._step_save_database()
            return

        # All steps complete
        self._display_recommendation()
        self.state['is_finished'] = True

    # ========================================================================
    # AGENT STEPS - Each step uses tools to accomplish a sub-goal
    # ========================================================================

    def _step_analyze_image(self):
        """Step 1: Analyze image with vision AI"""
        logging.info("📸 STEP 1: Analyzing image...")

        vision_data = tool_analyze_image(self.state['image_path'])

        # Update state with vision results
        self.state.update({
            'series_title': vision_data.get('series_title'),
            'issue_number': vision_data.get('issue_number'),
            'publisher': vision_data.get('publisher'),
            'publication_year': vision_data.get('publication_year'),
            'defects': vision_data.get('defects'),
            'condition_confidence': vision_data.get('condition_confidence')
        })

        logging.info(f"   Series: {self.state['series_title']} #{self.state['issue_number']}")
        logging.info(f"   Defects: {self.state['defects']}")

    def _step_identify_comic(self):
        """Step 2: Identify comic in Comic Vine"""
        logging.info("🔍 STEP 2: Identifying comic in Comic Vine...")

        issue = tool_identify_comic(
            self.db,
            self.state['series_title'],
            self.state['issue_number']
        )

        if not issue:
            # Failed to identify - skip this comic
            self.state['is_finished'] = True
            self.state['skip_reason'] = 'Comic Vine lookup failed'

            if self.progress_tracker:
                self.progress_tracker.mark_skipped(
                    self.image_file['name'],
                    'Comic Vine lookup failed'
                )
            return

        self.state['issue'] = issue
        self.state['issue_id'] = issue.id
        logging.info(f"   ✅ Identified: {issue.series.title} #{issue.issue_number}")

    def _step_calculate_grade(self):
        """Step 3: Calculate CGC grade"""
        logging.info("📊 STEP 3: Calculating CGC grade...")

        grade_data = tool_calculate_grade(self.state['defects'])

        self.state.update({
            'grade': grade_data['grade'],
            'grade_label': grade_data['grade_label'],
            'defect_count': grade_data['defect_count']
        })

    def _step_get_pricing(self):
        """Step 4: Get market pricing"""
        logging.info("💰 STEP 4: Getting market pricing...")

        pricing = tool_get_pricing(
            self.db,
            self.state['issue'],
            self.state['grade']
        )

        self.state.update(pricing)

        # Check if we have real pricing data
        if self.state['raw_value'] is None or self.state['graded_value'] is None:
            logging.warning("   ❌ No real pricing data available")
            self.state['is_finished'] = True
            self.state['skip_reason'] = 'No real pricing data available'

            if self.progress_tracker:
                self.progress_tracker.mark_skipped(
                    self.image_file['name'],
                    'No real pricing data available'
                )

    def _step_calculate_roi(self):
        """Step 5: Calculate ROI for CGC grading"""
        logging.info("📈 STEP 5: Calculating ROI...")

        roi_data = tool_calculate_roi(
            grade=self.state['grade'],
            raw_value=self.state['raw_value'],
            graded_value=self.state['graded_value'],
            defect_count=self.state['defect_count'],
            publication_year=self.state['publication_year']
        )

        self.state['roi_data'] = roi_data

    def _step_check_value(self):
        """Step 6: Check if high-value comic"""
        logging.info("💎 STEP 6: Checking high-value status...")

        value_check = tool_check_high_value(
            self.state['series_title'],
            self.state['issue_number'],
            self.state['raw_value']
        )

        self.state['value_check'] = value_check
        logging.info(f"   Tier: {value_check['tier']}")

    def _step_sync_odoo(self):
        """Step 7: Sync to Odoo inventory"""
        logging.info("📦 STEP 7: Syncing to Odoo...")

        vision_data = {
            'series_title': self.state['series_title'],
            'issue_number': self.state['issue_number'],
            'publisher': self.state['publisher']
        }

        success = tool_sync_to_odoo(
            vision_data=vision_data,
            grade=self.state['grade'],
            grade_label=self.state['grade_label'],
            raw_value=self.state['raw_value'],
            graded_value=self.state['graded_value'],
            roi_data=self.state['roi_data'],
            image_path=self.state['image_path']
        )

        self.state['odoo_synced'] = True  # Mark as attempted even if failed

    def _step_save_database(self):
        """Step 8: Save to high-value database"""
        logging.info("💾 STEP 8: Saving to database...")

        high_value_id = tool_save_high_value_comic(
            db=self.db,
            issue=self.state['issue'],
            value_check=self.state['value_check'],
            raw_value=self.state['raw_value'],
            graded_value=self.state['graded_value'],
            grade=self.state['grade'],
            grade_label=self.state['grade_label'],
            roi_data=self.state['roi_data']
        )

        self.state['high_value_id'] = high_value_id

        # Update pricing records
        from run_workflow import update_pricing_for_issue
        update_pricing_for_issue(self.db, self.state['issue'], self.state['grade'])

    def _display_recommendation(self):
        """Display final CGC grading recommendation"""
        roi = self.state['roi_data']

        logging.info(f"\n{'='*60}")
        logging.info(f"🎯 CGC GRADING RECOMMENDATION")
        logging.info(f"{'='*60}")
        logging.info(f"Comic: {self.state['series_title']} #{self.state['issue_number']}")
        logging.info(f"Grade: {self.state['grade']} ({self.state['grade_label']})")
        logging.info(f"Tier: {self.state['value_check']['tier']}")
        logging.info(f"Current Value: ${roi['estimated_raw_value']:.2f}")
        logging.info(f"After CGC: ${roi['estimated_graded_value']:.2f}")
        logging.info(f"Grading Cost: ${roi['grading_cost']:.2f}")
        logging.info(f"Expected ROI: ${roi['expected_roi']:.2f}")
        logging.info(f"Confidence: {roi['confidence']*100:.0f}%")
        logging.info(f"\n{roi['recommendation_reason']}")
        logging.info(f"{'='*60}\n")


if __name__ == '__main__':
    """
    Test the agent with a sample comic
    """
    from data_manager import get_db
    from models import init_db
    import os
    from dotenv import load_dotenv

    load_dotenv()

    # Initialize database
    os.environ.setdefault('DATABASE_URL', 'sqlite:///./comics.db')
    init_db()

    # Get database session
    db = next(get_db())

    # Test with sample image
    test_image = {
        'id': 'sample_comics/IMG_20250903_150531634.jpg',
        'name': 'IMG_20250903_150531634.jpg'
    }

    try:
        agent = ComicBookAgent(db, test_image)
        final_state = agent.run()

        print("\n=== FINAL AGENT STATE ===")
        for key, value in final_state.items():
            if key not in ['issue', 'roi_data', 'value_check'] and value is not None:
                print(f"{key}: {value}")
    finally:
        db.close()
