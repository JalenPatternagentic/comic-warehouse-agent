#!/usr/bin/env python3
"""
Export comic grading data to Odoo-compatible CSV format
Prepares data for import into Odoo Inventory module
"""
import csv
from datetime import datetime
from sqlalchemy import desc
from dotenv import load_dotenv

load_dotenv()

from data_manager import get_db
from models import Series, Issue, HighValueComic

def generate_odoo_export():
    """Generate CSV file for Odoo Inventory import"""
    db = next(get_db())

    # Fetch all processed comics
    comics = (db.query(HighValueComic, Issue, Series)
              .join(Issue, HighValueComic.issue_id == Issue.id)
              .join(Series, Issue.series_id == Series.id)
              .order_by(Series.publisher, Series.title, Issue.issue_number)
              .all())

    if not comics:
        print("❌ No comics found in database. Process comics first.")
        return

    # Define CSV structure for Odoo
    csv_filename = f'odoo_comics_import_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'

    with open(csv_filename, 'w', newline='', encoding='utf-8') as csvfile:
        fieldnames = [
            'Name',                      # Product name in Odoo
            'Internal Reference',        # SKU/Product Code
            'Product Category',          # Category path
            'Sales Price',               # List price
            'Cost',                      # Purchase cost (if applicable)
            'Product Type',              # 'Storable Product' for inventory
            'Barcode',                   # Optional barcode
            'Description',               # Product description
            # Custom fields for comic grading
            'Publisher',                 # Custom field
            'Series',                    # Custom field
            'Issue Number',              # Custom field
            'CGC Grade',                 # Custom field
            'Grade Label',               # Custom field
            'Estimated Graded Value',    # Custom field
            'CGC Recommendation',        # Custom field
            'Expected ROI',              # Custom field
            'Grading Cost',              # Custom field
            'Condition Confidence',      # Custom field
            'Cover Date',                # Custom field
        ]

        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()

        for hvc, issue, series in comics:
            # Generate SKU: PUBLISHER-SERIES-ISSUE-GRADE
            # Example: MARVEL-ASM-300-96 (Amazing Spider-Man #300, Grade 9.6)
            publisher_code = (series.publisher[:4].upper() if series.publisher else 'UNK')
            series_code = ''.join(c for c in series.title if c.isalnum())[:10].upper()
            issue_code = str(issue.issue_number).zfill(4)
            grade_code = str(int(hvc.estimated_grade * 10)).zfill(2)
            sku = f"{publisher_code}-{series_code}-{issue_code}-{grade_code}"

            # Product name: Series Title #Issue (Grade)
            product_name = f"{series.title} #{issue.issue_number} ({hvc.grade_label})"

            # Category path - organizes by publisher
            category = f"Comics / {series.publisher}" if series.publisher else "Comics / Unknown"

            # Description with grading details
            description = f"""Comic Book - Graded and Ready for CGC Submission

Series: {series.title}
Issue: #{issue.issue_number}
Publisher: {series.publisher or 'Unknown'}
Cover Date: {issue.cover_date.strftime('%Y-%m') if issue.cover_date else 'Unknown'}

CGC GRADING ANALYSIS:
- Estimated Grade: {hvc.estimated_grade} ({hvc.grade_label})
- Confidence: {hvc.grade_confidence * 100:.0f}%
- Current Raw Value: ${hvc.estimated_raw_value:.2f}
- Estimated Graded Value: ${hvc.estimated_graded_value:.2f}

CGC SUBMISSION RECOMMENDATION:
- Recommendation: {hvc.cgc_recommendation.upper()}
- Expected ROI: ${hvc.expected_roi:.2f}
- Grading Cost: ${hvc.grading_cost:.2f}
- {hvc.recommendation_reason}

VALUE REASONING:
{hvc.value_reason}
"""

            row = {
                'Name': product_name,
                'Internal Reference': sku,
                'Product Category': category,
                'Sales Price': f"{hvc.estimated_raw_value:.2f}",
                'Cost': '0.00',  # Update if you track acquisition cost
                'Product Type': 'Storable Product',
                'Barcode': '',  # Leave empty or add UPC if available
                'Description': description,
                # Custom fields
                'Publisher': series.publisher or '',
                'Series': series.title,
                'Issue Number': issue.issue_number,
                'CGC Grade': f"{hvc.estimated_grade:.1f}",
                'Grade Label': hvc.grade_label,
                'Estimated Graded Value': f"{hvc.estimated_graded_value:.2f}",
                'CGC Recommendation': hvc.cgc_recommendation.upper(),
                'Expected ROI': f"{hvc.expected_roi:.2f}",
                'Grading Cost': f"{hvc.grading_cost:.2f}",
                'Condition Confidence': f"{hvc.grade_confidence:.2f}",
                'Cover Date': issue.cover_date.strftime('%Y-%m') if issue.cover_date else '',
            }

            writer.writerow(row)

    db.close()

    print(f"✅ Odoo export complete!")
    print(f"📄 File created: {csv_filename}")
    print(f"📊 Exported {len(comics)} comics")
    print(f"\n📋 NEXT STEPS:")
    print(f"1. Open Odoo → Inventory → Configuration → Product Categories")
    print(f"2. Create a 'Comics' category (if it doesn't exist)")
    print(f"3. Create subcategories for each publisher (Marvel, DC Comics, etc.)")
    print(f"4. Go to Inventory → Products")
    print(f"5. Click 'Import' and upload: {csv_filename}")
    print(f"6. Map CSV columns to Odoo fields")
    print(f"7. Import and verify!")

    return csv_filename

if __name__ == "__main__":
    print("🔄 Generating Odoo-compatible export...\n")
    generate_odoo_export()
