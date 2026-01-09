import os
import requests
import logging
import time
from datetime import datetime
from sqlalchemy.orm import Session, joinedload
from sqlalchemy.exc import SQLAlchemyError
from typing import Union, Optional, List, Tuple
from models import SessionLocal, Source, Series, Issue, SourceXref, init_db, GradedPrice, MarketListing, PriceSnapshot
from cachetools import TTLCache, cached
from difflib import SequenceMatcher

# --- Environment Setup & Logging ---
API_USER_AGENT = "RooComicAgent/1.0"
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# --- Caching ---
# Cache API responses for 1 hour to reduce redundant lookups
api_cache = TTLCache(maxsize=1024, ttl=3600)

# --- Database Session Management ---
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --- Source Management ---
def get_or_create_source(db: Session, name: str, url: str) -> Source:
    """Gets or creates a data source record with robust error handling."""
    try:
        source = db.query(Source).filter(Source.name == name).first()
        if not source:
            logging.info(f"Creating new source: {name}")
            source = Source(name=name, url=url)
            db.add(source)
            db.commit()
            db.refresh(source)
        return source
    except SQLAlchemyError as e:
        logging.error(f"Database error while getting or creating source '{name}': {e}")
        db.rollback()
        raise

# --- API Request Abstraction with Retry Logic ---
def _make_api_request(url: str, params: dict, headers: dict) -> dict:
    """Makes an API request with caching, error handling, and retries."""
    cache_key = f"{url}?{str(sorted(params.items()))}"
    
    if cache_key in api_cache:
        logging.info(f"Returning cached response for {url}")
        return api_cache[cache_key]

    for attempt in range(3): # Retry up to 3 times
        try:
            response = requests.get(url, params=params, headers=headers, timeout=15)
            response.raise_for_status()
            data = response.json()
            api_cache[cache_key] = data # Cache successful response
            return data
        except requests.exceptions.HTTPError as e:
            logging.warning(f"HTTP Error: {e.response.status_code} for URL {url} on attempt {attempt + 1}")
            if e.response.status_code in [401, 403, 404]:
                break # Don't retry on auth or not found errors
        except requests.exceptions.RequestException as e:
            logging.warning(f"Request failed for {url} on attempt {attempt + 1}: {e}")
        
        time.sleep(2 ** attempt) # Exponential backoff

    logging.error(f"API request failed for {url} after multiple retries.")
    return {}

# --- Comic Vine Integration ---
def _similarity_score(str1: str, str2: str) -> float:
    """Calculate similarity between two strings (0.0 to 1.0)."""
    return SequenceMatcher(None, str1.lower(), str2.lower()).ratio()

def _generate_search_variations(series_title: str) -> List[str]:
    """Generate multiple search variations for better Comic Vine matching."""
    variations = [series_title]

    # Remove special edition markers for broader search
    clean_title = series_title
    for marker in [" - Free Comic Book Day", " Free Comic Book Day", " FCBD", " Annual", " Special"]:
        if marker.lower() in clean_title.lower():
            clean_title = clean_title.replace(marker, "")
            variations.append(clean_title.strip())

    # Try without subtitle (everything before colon)
    if ":" in series_title:
        main_title = series_title.split(":")[0].strip()
        variations.append(main_title)

    # Remove year patterns (e.g., "2002", "1995")
    import re
    no_year = re.sub(r'\b(19|20)\d{2}\b', '', series_title).strip()
    if no_year != series_title:
        variations.append(no_year)

    # Remove possessives for broader match (e.g., "Michael Turner's Fathom" -> "Fathom")
    if "'s " in series_title:
        parts = series_title.split("'s ")
        if len(parts) > 1:
            variations.append(parts[1].strip())

    # For "Creator Name's Title", also try removing "Creator and Creator's"
    # e.g., "Eastman and Laird's Teenage Mutant Ninja Turtles" -> "Teenage Mutant Ninja Turtles"
    if " and " in series_title and "'s " in series_title:
        # Remove everything before "'s "
        parts = series_title.split("'s ", 1)
        if len(parts) > 1:
            variations.append(parts[1].strip())

    # Remove common prefixes
    for prefix in ["The ", "A ", "An "]:
        if series_title.startswith(prefix):
            variations.append(series_title[len(prefix):])

    # Return unique variations, original first
    seen = set()
    unique_variations = []
    for v in variations:
        if v and v not in seen:
            seen.add(v)
            unique_variations.append(v)

    return unique_variations

def search_comicvine_volume(series_title: str, publication_year: str = None) -> list:
    """
    Searches for a volume (series) on Comic Vine with improved matching.

    Returns list of volumes sorted by relevance score.
    """
    api_key = os.getenv("COMICVINE_KEY")
    if not api_key:
        logging.error("COMICVINE_KEY environment variable not set.")
        return []

    all_results = []
    search_variations = _generate_search_variations(series_title)

    logging.info(f"Searching Comic Vine with variations: {search_variations}")

    # Try each search variation
    for variation in search_variations:
        params = {
            "api_key": api_key, "format": "json", "query": variation, "resources": "volume",
        }
        data = _make_api_request("https://comicvine.gamespot.com/api/search/", params, {"User-Agent": API_USER_AGENT})
        results = data.get("results", [])

        # Score each result by similarity to original title
        for result in results:
            result_name = result.get("name", "")
            similarity = _similarity_score(series_title, result_name)
            result['_match_score'] = similarity

            # Boost score if publisher matches expected patterns
            publisher_data = result.get("publisher")
            if publisher_data and isinstance(publisher_data, dict):
                publisher = publisher_data.get("name", "")
                if any(expected in publisher for expected in ["Marvel", "DC Comics", "Image", "Dark Horse", "IDW", "Mirage"]):
                    result['_match_score'] += 0.1

            # Boost score if publication year matches
            if publication_year:
                start_year = result.get("start_year")
                if start_year and abs(int(start_year) - int(publication_year)) <= 1:  # Within 1 year
                    result['_match_score'] += 0.2
                    logging.debug(f"Year match boost for {result_name}: {start_year} ≈ {publication_year}")

        all_results.extend(results)

    # Remove duplicates (same Comic Vine ID)
    unique_results = {}
    for result in all_results:
        cv_id = result.get('id')
        if cv_id not in unique_results or result['_match_score'] > unique_results[cv_id]['_match_score']:
            unique_results[cv_id] = result

    # Sort by match score (highest first)
    sorted_results = sorted(unique_results.values(), key=lambda x: x.get('_match_score', 0), reverse=True)

    if sorted_results:
        logging.info(f"Top Comic Vine match: '{sorted_results[0].get('name')}' (score: {sorted_results[0].get('_match_score', 0):.2f})")

    return sorted_results

def get_comicvine_issues_for_volume(volume_id: int) -> list:
    """Gets all issues for a specific Comic Vine volume ID."""
    api_key = os.getenv("COMICVINE_KEY")
    if not api_key:
        logging.error("COMICVINE_KEY environment variable not set.")
        return []

    params = {
        "api_key": api_key, "format": "json", "filter": f"volume:{volume_id}", "sort": "issue_number:asc",
    }
    data = _make_api_request("https://comicvine.gamespot.com/api/issues/", params, {"User-Agent": API_USER_AGENT})
    return data.get("results", [])

def get_or_create_issue_from_comicvine(
    db: Session, series_title: str, issue_number: str, publication_year: Optional[str] = None
) -> Optional[Issue]:
    """
    High-level function to reliably find or create comic records from Comic Vine
    and persist them in the local database. Optimizes database lookups.

    Args:
        db: Database session
        series_title: Series title from vision extraction
        issue_number: Issue number
        publication_year: Optional publication year to help with matching
    """
    try:
        # Optimized lookup for existing issue
        issue = (
            db.query(Issue)
            .join(Series)
            .filter(Series.title.ilike(f"%{series_title}%"), Issue.issue_number == issue_number)
            .options(joinedload(Issue.series)) # Eager load relationships
            .first()
        )
        if issue:
            logging.info(f"Found existing issue for '{series_title} #{issue_number}' in DB.")
            return issue

        # Find or create the series (pass issue_number and publication_year to help disambiguate)
        series = _get_or_create_series_from_comicvine(db, series_title, issue_number, publication_year)
        if not series:
            return None # Error logged in helper

        # Find or create the issue for that series
        return _get_or_create_issue_for_series(db, series, issue_number)

    except SQLAlchemyError as e:
        logging.error(f"Database error during Comic Vine lookup for '{series_title} #{issue_number}': {e}")
        db.rollback()
        return None
    except Exception as e:
        logging.error(f"An unexpected error occurred during Comic Vine lookup: {e}", exc_info=True)
        db.rollback()
        return None

def _get_or_create_series_from_comicvine(db: Session, series_title: str, issue_number: Optional[str] = None, publication_year: Optional[str] = None) -> Optional[Series]:
    """Helper to find a series in the DB or create it from Comic Vine data."""
    series = db.query(Series).filter(Series.title.ilike(f"%{series_title}%")).first()
    if series:
        return series

    logging.info(f"Series '{series_title}' not in DB. Searching Comic Vine.")
    volumes = search_comicvine_volume(series_title, publication_year)
    if not volumes:
        logging.warning(f"Could not find volume for '{series_title}' on Comic Vine.")
        return None

    # If we have an issue number and multiple matches,
    # check which volume actually contains that issue
    if issue_number and len(volumes) > 1:
        top_matches = [v for v in volumes if v.get('_match_score', 0) >= 0.7]
        if len(top_matches) > 1:
            logging.info(f"Multiple high-scoring matches found. Checking which contains issue #{issue_number}")
            for volume in top_matches:
                issues = get_comicvine_issues_for_volume(volume['id'])
                if any(iss.get('issue_number') == issue_number for iss in issues):
                    cv_volume = volume
                    logging.info(f"Found volume containing issue #{issue_number}: '{cv_volume.get('name')}' ({cv_volume.get('start_year')})")
                    break
            else:
                # None of the matches have this issue, use the top match
                cv_volume = volumes[0]
        else:
            cv_volume = volumes[0]
    else:
        # Use the best match (already sorted by score)
        cv_volume = volumes[0]

    match_score = cv_volume.get('_match_score', 0)

    # Log the match quality
    if match_score < 0.5:
        logging.warning(f"Low confidence match ({match_score:.2f}) for '{series_title}' -> '{cv_volume.get('name')}'")
    else:
        logging.info(f"Good match ({match_score:.2f}) for '{series_title}' -> '{cv_volume.get('name')}'")

    try:
        series = Series(
            title=cv_volume.get("name", series_title),
            publisher=cv_volume.get("publisher", {}).get("name"),
            start_year=int(cv_volume.get("start_year")) if cv_volume.get("start_year") else None,
            cover_url=cv_volume.get("image", {}).get("original_url"),
        )
        db.add(series)
        db.flush()  # Use flush to get series.id for the xref

        cv_source = get_or_create_source(db, name="Comic Vine", url="https://comicvine.gamespot.com")
        xref = SourceXref(
            source_id=cv_source.id, entity_type='series', entity_id=series.id, external_id=str(cv_volume['id'])
        )
        db.add(xref)
        db.commit()
        logging.info(f"Created new series '{series.title}' (ID: {series.id}) from Comic Vine.")
        return series
    except SQLAlchemyError as e:
        logging.error(f"DB error creating series '{series_title}': {e}")
        db.rollback()
        return None


def _get_or_create_issue_for_series(db: Session, series: Series, issue_number: str) -> Optional[Issue]:
    """Helper to create a specific issue for a known series from Comic Vine data."""
    cv_source = get_or_create_source(db, name="Comic Vine", url="https://comicvine.gamespot.com")
    xref_series = db.query(SourceXref).filter_by(source_id=cv_source.id, entity_type='series', entity_id=series.id).first()

    if not xref_series:
        logging.warning(f"Could not find Comic Vine cross-reference for series '{series.title}'")
        return None

    cv_issues = get_comicvine_issues_for_volume(int(xref_series.external_id))
    found_cv_issue = next((iss for iss in cv_issues if iss.get("issue_number") == issue_number), None)

    if not found_cv_issue:
        logging.warning(f"Could not find issue #{issue_number} for '{series.title}' on Comic Vine.")
        return None

    try:
        # Parse cover_date string to datetime object
        cover_date_str = found_cv_issue.get("cover_date")
        cover_date = None
        if cover_date_str:
            try:
                cover_date = datetime.strptime(cover_date_str, "%Y-%m-%d")
            except ValueError:
                logging.warning(f"Could not parse cover_date: {cover_date_str}")
        
        issue = Issue(
            series_id=series.id,
            issue_number=found_cv_issue.get("issue_number", issue_number),
            cover_date=cover_date,
            cover_url=found_cv_issue.get("image", {}).get("original_url"),
        )
        db.add(issue)
        db.flush()

        xref = SourceXref(
            source_id=cv_source.id, entity_type='issue', entity_id=issue.id, external_id=str(found_cv_issue['id'])
        )
        db.add(xref)
        db.commit()
        logging.info(f"Created new issue '{series.title} #{issue.issue_number}' (ID: {issue.id}) from Comic Vine.")
        return issue
    except SQLAlchemyError as e:
        logging.error(f"DB error creating issue '{series.title} #{issue_number}': {e}")
        db.rollback()
        return None


# --- GoCollect & eBay Integration ---
@cached(cache=api_cache)
def search_gocollect_collectibles(series_title: str, issue_number: str) -> list:
    """
    Searches GoCollect API for comics by series and issue number.

    Uses the Collectibles API to find GoCollect item IDs.
    Base URL: https://gocollect.com (NOT api.gocollect.com)

    Args:
        series_title: Series name (e.g., "Amazing Spider-Man")
        issue_number: Issue number (e.g., "300")

    Returns:
        List of matching collectibles with their GoCollect IDs
    """
    api_key = os.getenv("GOCOLLECT_KEY")
    if not api_key:
        logging.error("GOCOLLECT_KEY environment variable not set.")
        return []

    # Build search query - include # for better matching
    query = f"{series_title} #{issue_number}"

    # CORRECT API endpoint and parameters per GoCollect docs
    params = {
        "query": query,      # 'query' not 'q'
        "cam": "Comics",     # 'cam' not 'category' (Collectible Asset Market)
        "limit": 10
    }
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json"
    }

    # CORRECT base URL: https://gocollect.com (NOT api.gocollect.com)
    url = "https://gocollect.com/api/collectibles/v1/item/search"
    data = _make_api_request(url, params, headers)

    if not data:
        logging.debug(f"GoCollect search returned no data for '{query}'")
        return []

    # Response is a list directly, not wrapped in 'results' or 'items'
    if isinstance(data, list):
        logging.info(f"GoCollect found {len(data)} results for '{query}'")
        return data

    return data.get("results", data.get("items", [])) if data else []


def link_issue_to_gocollect(db: Session, issue: Issue) -> bool:
    """
    Searches GoCollect for a comic and creates cross-reference if found.

    Args:
        db: Database session
        issue: Issue object to link

    Returns:
        True if link created, False otherwise
    """
    try:
        # Check if cross-reference already exists
        gocollect_source = get_or_create_source(db, name="GoCollect", url="https://gocollect.com")
        existing_xref = db.query(SourceXref).filter_by(
            source_id=gocollect_source.id,
            entity_type='issue',
            entity_id=issue.id
        ).first()

        if existing_xref:
            logging.debug(f"GoCollect link already exists for {issue.series.title} #{issue.issue_number}")
            return True

        # Search GoCollect for this comic
        results = search_gocollect_collectibles(issue.series.title, issue.issue_number)

        if not results:
            logging.debug(f"No GoCollect results for {issue.series.title} #{issue.issue_number}")
            return False

        # Take the first/best match
        best_match = results[0]
        # API returns 'item_id' not 'id'
        gocollect_id = best_match.get('item_id') or best_match.get('id')

        if not gocollect_id:
            logging.warning(f"GoCollect result has no ID for {issue.series.title} #{issue.issue_number}")
            return False

        # Create cross-reference
        xref = SourceXref(
            source_id=gocollect_source.id,
            entity_type='issue',
            entity_id=issue.id,
            external_id=str(gocollect_id)
        )
        db.add(xref)
        db.commit()

        logging.info(f"✅ Linked {issue.series.title} #{issue.issue_number} to GoCollect ID: {gocollect_id}")
        return True

    except Exception as e:
        logging.error(f"Error linking to GoCollect: {e}")
        db.rollback()
        return False


@cached(cache=api_cache)
def get_gocollect_pricing(comic_id: str, grade: str = None) -> dict:
    """
    Fetches pricing data from GoCollect Insights API.

    Base URL: https://gocollect.com (NOT api.gocollect.com)
    Uses V2 API which can return all grades if grade not specified.

    Args:
        comic_id: GoCollect item_id (e.g., "223124" for Incredible Hulk #181)
        grade: Optional CGC grade (e.g., "9.8"). If None, returns all grades.

    Returns:
        dict with pricing data including FMV and metrics for 30/90/365 days
    """
    api_key = os.getenv("GOCOLLECT_KEY")
    if not api_key:
        logging.error("GOCOLLECT_KEY environment variable not set.")
        return {}

    # Build params - grade is optional in V2
    params = {
        "company": "CGC",
        "label": "Universal"
    }
    if grade:
        params["grade"] = grade

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json"
    }

    # CORRECT base URL: https://gocollect.com (NOT api.gocollect.com)
    # Using V2 API for more flexibility
    url = f"https://gocollect.com/api/insights/v2/item/{comic_id}"

    data = _make_api_request(url, params, headers)

    if data:
        logging.info(f"GoCollect pricing retrieved for item {comic_id}: FMV=${data.get('fmv')}")

    return data

@cached(cache=api_cache)
def search_ebay_listings(query: str) -> list:
    """Searches for comic listings on eBay, with caching and error handling."""
    # Use token manager for auto-refresh capability
    from ebay_token_manager import get_ebay_token

    api_key = get_ebay_token()
    if not api_key:
        logging.debug("eBay token unavailable, skipping eBay pricing.")
        return []

    params = {"q": query, "category_ids": "63", "limit": "50"} # Increased limit for better sampling
    headers = {"Authorization": f"Bearer {api_key}", "X-EBAY-C-MARKETPLACE-ID": "EBAY_US"}
    data = _make_api_request("https://api.ebay.com/buy/browse/v1/item_summary/search", params, headers)
    return data.get("itemSummaries", [])

def update_pricing_for_issue(db: Session, issue: Issue, grade_guess: float):
    """
    Fetches and stores pricing from GoCollect and eBay with improved robustness.
    """
    grade_str = f"{grade_guess:.1f}"
    
    # 1. Update from GoCollect
    _update_gocollect_pricing(db, issue, grade_str)

    # 2. Update from eBay
    _update_ebay_listings(db, issue)

def _update_gocollect_pricing(db: Session, issue: Issue, grade_str: str):
    """
    Helper to handle GoCollect pricing updates.

    Handles V2 API response format:
    - If grade specified: returns single grade with 'fmv' directly
    - If no grade: returns 'grades' array with each grade having its own 'fmv'
    """
    gocollect_source = get_or_create_source(db, name="GoCollect", url="https://gocollect.com")
    xref = db.query(SourceXref).filter_by(source_id=gocollect_source.id, entity_type='issue', entity_id=issue.id).first()

    if not xref:
        logging.warning(f"GoCollect cross-reference not found for '{issue.series.title} #{issue.issue_number}'. Skipping pricing.")
        return

    try:
        pricing_data = get_gocollect_pricing(xref.external_id, grade_str)
        if not pricing_data:
            logging.warning(f"No GoCollect pricing data returned for ID {xref.external_id}.")
            return

        # V2 API response handling
        fmv = None
        metrics = None

        # Check if we got a single grade response or multiple grades
        if 'grades' in pricing_data:
            # Multiple grades returned - find the one matching our grade
            for grade_data in pricing_data.get('grades', []):
                if str(grade_data.get('grade')) == str(grade_str):
                    fmv = grade_data.get('fmv')
                    metrics = grade_data.get('metrics')
                    break
            # If exact grade not found, try closest
            if fmv is None and pricing_data.get('grades'):
                # Just use first available grade with FMV
                for grade_data in pricing_data.get('grades', []):
                    if grade_data.get('fmv'):
                        fmv = grade_data.get('fmv')
                        metrics = grade_data.get('metrics')
                        grade_str = str(grade_data.get('grade'))
                        logging.info(f"Using closest grade {grade_str} with FMV ${fmv}")
                        break
        else:
            # Single grade response
            fmv = pricing_data.get('fmv')
            metrics = pricing_data.get('metrics')

        if not fmv:
            logging.info(f"No GoCollect FMV found for {issue.series.title} #{issue.issue_number} at grade {grade_str}.")
            return

        snapshot = PriceSnapshot(issue_id=issue.id, source_id=gocollect_source.id, payload=pricing_data)
        db.add(snapshot)
        db.flush()

        conservative_value = float(fmv) * 0.8
        graded_price = GradedPrice(
            snapshot_id=snapshot.id, grade_label=grade_str, fmv_usd=fmv, conservative_value_usd=conservative_value
        )
        db.add(graded_price)
        db.commit()

        # Log metrics if available
        if metrics:
            avg_30 = metrics.get('30', {}).get('average_price')
            avg_90 = metrics.get('90', {}).get('average_price')
            logging.info(f"GoCollect pricing for {issue.series.title} #{issue.issue_number} [{grade_str}]: FMV=${fmv}, 30d avg=${avg_30}, 90d avg=${avg_90}")
        else:
            logging.info(f"Successfully logged GoCollect pricing for {issue.series.title} #{issue.issue_number} [{grade_str}]: FMV=${fmv}")

    except SQLAlchemyError as e:
        logging.error(f"DB error updating GoCollect pricing: {e}")
        db.rollback()
    except Exception as e:
        logging.error(f"Unexpected error during GoCollect update: {e}", exc_info=True)
        db.rollback()

def _update_ebay_listings(db: Session, issue: Issue):
    """Helper to handle eBay listing updates."""
    try:
        # Check if eBay is configured
        api_key = os.getenv("EBAY_TOKEN")
        if not api_key or api_key == "your_ebay_oauth_token_here":
            logging.debug("eBay not configured, skipping eBay listings.")
            return

        search_query = f'"{issue.series.title}" "{issue.issue_number}"'
        ebay_listings = search_ebay_listings(search_query)

        if not ebay_listings:
            logging.debug(f"No eBay listings found for '{search_query}'.")
            return

        ebay_source = get_or_create_source(db, name="eBay", url="https://www.ebay.com")
        snapshot = PriceSnapshot(
            issue_id=issue.id, source_id=ebay_source.id, payload={"listings": ebay_listings}
        )
        db.add(snapshot)
        db.flush()

        for item in ebay_listings:
            price_info = item.get("price", {})
            listing = MarketListing(
                snapshot_id=snapshot.id,
                listing_id=item.get("itemId"),
                title=item.get("title"),
                url=item.get("itemWebUrl"),
                price_usd=price_info.get("value"),
                currency=price_info.get("currency"),
                condition=item.get("condition"),
            )
            db.add(listing)
        db.commit()
        logging.info(f"Successfully logged {len(ebay_listings)} eBay listings for {issue.series.title} #{issue.issue_number}")
    except SQLAlchemyError as e:
        logging.error(f"DB error updating eBay listings: {e}")
        db.rollback()
    except Exception as e:
        logging.error(f"Unexpected error during eBay update: {e}", exc_info=True)
        db.rollback()

if __name__ == "__main__":
    logging.info("Running data_manager tests...")
    init_db() 
    db = next(get_db())

    # --- Test Case 1: Fetch a known comic ---
    comic_series = "Amazing Spider-Man"
    comic_issue = "101"
    logging.info(f"--- Attempting to fetch '{comic_series} #{comic_issue}' ---")

    # Ensure API keys are set for the test
    if not all(os.getenv(key) for key in ["COMICVINE_KEY", "GOCOLLECT_KEY", "EBAY_TOKEN"]):
        logging.warning("API keys not set. Skipping live API tests.")
    else:
        # Get issue from Comic Vine
        issue_obj = get_or_create_issue_from_comicvine(db, comic_series, comic_issue)

        if issue_obj:
            logging.info(f"Successfully fetched or created issue: {issue_obj.series.title} #{issue_obj.issue_number}")
            
            # Manually create a GoCollect cross-ref for testing since search is a placeholder
            gocollect_source = get_or_create_source(db, name="GoCollect", url="https://gocollect.com")
            xref = db.query(SourceXref).filter_by(source_id=gocollect_source.id, entity_type='issue', entity_id=issue_obj.id).first()
            if not xref:
                logging.info("Creating mock GoCollect cross-reference for testing.")
                mock_gocollect_id = "93358" # Real ID for ASM #101
                xref = SourceXref(source_id=gocollect_source.id, entity_type='issue', entity_id=issue_obj.id, external_id=mock_gocollect_id)
                db.add(xref)
                db.commit()

            # Update pricing information
            logging.info("--- Updating pricing information ---")
            update_pricing_for_issue(db, issue_obj, 8.0)
            
            # Verify data
            price_entry = db.query(GradedPrice).join(PriceSnapshot).filter(PriceSnapshot.issue_id == issue_obj.id).first()
            if price_entry:
                logging.info(f"Verified pricing entry: Grade {price_entry.grade_label}, FMV: ${price_entry.fmv_usd}")
            else:
                logging.error("Failed to create a pricing entry for the test issue.")
                
        else:
            logging.error(f"Could not fetch or create the test issue '{comic_series} #{comic_issue}'.")

    # --- Test Case 2: Handle a non-existent comic ---
    logging.info("\n--- Attempting to fetch a non-existent comic ---")
    non_existent_issue = get_or_create_issue_from_comicvine(db, "Totally Fake Comic Series 123", "1")
    if not non_existent_issue:
        logging.info("Correctly handled non-existent comic lookup.")
    else:
        logging.error("Test failed: A non-existent comic should not return an issue object.")

    db.close()
    logging.info("\n--- data_manager tests complete ---")
