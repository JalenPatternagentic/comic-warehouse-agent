#!/usr/bin/env python3
"""
Generate validation CSV for testing agent pricing accuracy
Includes columns for manual eBay verification
"""
import csv
from datetime import datetime
from urllib.parse import quote
from dotenv import load_dotenv

load_dotenv()

from data_manager import get_db
from models import Series, Issue, HighValueComic

def generate_validation_csv():
    """Generate CSV with manual verification columns"""
    db = next(get_db())

    # Fetch all processed comics
    comics = (db.query(HighValueComic, Issue, Series)
              .join(Issue, HighValueComic.issue_id == Issue.id)
              .join(Series, Issue.series_id == Series.id)
              .order_by(Series.title, Issue.issue_number)
              .all())

    if not comics:
        print("❌ No comics found. Run the agent first: python3 run_workflow.py")
        return None

    # Define CSV with validation columns
    csv_filename = f'agent_validation_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'

    with open(csv_filename, 'w', newline='', encoding='utf-8') as csvfile:
        fieldnames = [
            # Comic Info
            'Series',
            'Issue',
            'Publisher',
            'Grade',
            'Grade_Label',

            # Agent Estimates
            'Agent_Raw_Price',
            'Agent_Graded_Price',
            'Agent_ROI',
            'Agent_Recommendation',

            # Manual Verification (FILL THESE IN)
            'eBay_Raw_Price',
            'eBay_Graded_Price',
            'Price_Difference_Raw',
            'Price_Difference_Graded',
            'Accuracy_Rating',
            'Notes',

            # Helper Links
            'eBay_Raw_Search_Link',
            'eBay_Graded_Search_Link',
            'GoCollect_Link',
        ]

        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()

        for hvc, issue, series in comics:
            # Create eBay search URLs for easy verification
            series_clean = series.title.replace(' ', '+')
            issue_clean = str(issue.issue_number)

            # Raw comic search (ungraded)
            ebay_raw_query = f"{series_clean}+{issue_clean}+comic"
            ebay_raw_link = f"https://www.ebay.com/sch/i.html?_nkw={ebay_raw_query}&LH_Complete=1&LH_Sold=1&_sop=13"

            # Graded comic search (CGC)
            ebay_graded_query = f"{series_clean}+{issue_clean}+CGC+{hvc.estimated_grade:.1f}"
            ebay_graded_link = f"https://www.ebay.com/sch/i.html?_nkw={ebay_graded_query}&LH_Complete=1&LH_Sold=1&_sop=13"

            # GoCollect link (generic search)
            gocollect_query = quote(f"{series.title} {issue.issue_number}")
            gocollect_link = f"https://gocollect.com/search?q={gocollect_query}"

            row = {
                # Comic Info
                'Series': series.title,
                'Issue': issue.issue_number,
                'Publisher': series.publisher or '',
                'Grade': f"{hvc.estimated_grade:.1f}",
                'Grade_Label': hvc.grade_label,

                # Agent Estimates
                'Agent_Raw_Price': f"{hvc.estimated_raw_value:.2f}",
                'Agent_Graded_Price': f"{hvc.estimated_graded_value:.2f}",
                'Agent_ROI': f"{hvc.expected_roi:.2f}",
                'Agent_Recommendation': hvc.cgc_recommendation.upper(),

                # Manual Verification (EMPTY - user fills in)
                'eBay_Raw_Price': '',
                'eBay_Graded_Price': '',
                'Price_Difference_Raw': '',
                'Price_Difference_Graded': '',
                'Accuracy_Rating': '',  # Good/Fair/Poor
                'Notes': '',

                # Helper Links
                'eBay_Raw_Search_Link': ebay_raw_link,
                'eBay_Graded_Search_Link': ebay_graded_link,
                'GoCollect_Link': gocollect_link,
            }

            writer.writerow(row)

    db.close()

    print(f"\n{'='*70}")
    print(f"✅ VALIDATION CSV CREATED")
    print(f"{'='*70}")
    print(f"\n📄 File: {csv_filename}")
    print(f"📊 Comics: {len(comics)}")
    print(f"\n📋 HOW TO USE THIS CSV:")
    print(f"\n1. Open in Excel/Google Sheets")
    print(f"2. For each comic:")
    print(f"   - Click the eBay_Raw_Search_Link")
    print(f"   - Find median sold price for raw (ungraded) comics")
    print(f"   - Enter in 'eBay_Raw_Price' column")
    print(f"   - Click the eBay_Graded_Search_Link")
    print(f"   - Find median sold price for CGC graded comics at that grade")
    print(f"   - Enter in 'eBay_Graded_Price' column")
    print(f"3. Calculate differences:")
    print(f"   - Price_Difference_Raw = eBay_Raw_Price - Agent_Raw_Price")
    print(f"   - Price_Difference_Graded = eBay_Graded_Price - Agent_Graded_Price")
    print(f"4. Rate accuracy:")
    print(f"   - Good: Within 10% of actual price")
    print(f"   - Fair: Within 25% of actual price")
    print(f"   - Poor: More than 25% off")
    print(f"5. Add notes for any major discrepancies")
    print(f"\n💡 TIP: Focus on the first 10-30 comics for initial validation")
    print(f"{'='*70}\n")

    return csv_filename

if __name__ == "__main__":
    print("🔄 Generating agent validation CSV...\n")
    generate_validation_csv()
