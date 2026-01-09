#!/usr/bin/env python3
"""
Generate comprehensive markdown report of comic grading results
"""
import os
from datetime import datetime
from sqlalchemy import func, desc
from dotenv import load_dotenv

load_dotenv()

from data_manager import get_db
from models import Series, Issue, HighValueComic, PriceSnapshot, GradedPrice

def generate_report():
    """Generate comprehensive markdown report"""
    db = next(get_db())

    report = []
    report.append("# Comic Collection Grading Report")
    report.append(f"\nGenerated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    report.append("---\n")

    # Summary Statistics
    report.append("## 📊 Summary Statistics\n")

    total_processed = db.query(Issue).count()
    total_high_value = db.query(HighValueComic).count()

    # CGC recommendations
    send_count = db.query(HighValueComic).filter(HighValueComic.cgc_recommendation == 'send').count()
    hold_count = db.query(HighValueComic).filter(HighValueComic.cgc_recommendation == 'hold').count()
    marginal_count = db.query(HighValueComic).filter(HighValueComic.cgc_recommendation == 'marginal').count()

    # Total values
    total_raw_value = db.query(func.sum(HighValueComic.estimated_raw_value)).scalar() or 0
    total_graded_value = db.query(func.sum(HighValueComic.estimated_graded_value)).scalar() or 0
    total_roi = db.query(func.sum(HighValueComic.expected_roi)).scalar() or 0

    report.append(f"- **Total Comics Processed**: {total_processed:,}")
    report.append(f"- **High-Value Comics**: {total_high_value:,}")
    report.append(f"- **Recommended for CGC**: {send_count:,}")
    report.append(f"- **Hold (Negative ROI)**: {hold_count:,}")
    report.append(f"- **Marginal**: {marginal_count:,}")
    report.append(f"- **Total Collection Value**: ${total_raw_value:,.2f}")
    report.append(f"- **Potential Graded Value**: ${total_graded_value:,.2f}")
    report.append(f"- **Total Expected ROI**: ${total_roi:,.2f}\n")

    # Grade Distribution
    report.append("## 📈 Grade Distribution\n")

    grade_dist = db.query(
        HighValueComic.estimated_grade,
        func.count(HighValueComic.id)
    ).group_by(HighValueComic.estimated_grade).order_by(desc(HighValueComic.estimated_grade)).all()

    report.append("| Grade | Count | Percentage |")
    report.append("|-------|-------|------------|")
    for grade, count in grade_dist:
        pct = (count / total_high_value * 100) if total_high_value > 0 else 0
        report.append(f"| {grade} | {count} | {pct:.1f}% |")
    report.append("")

    # Top 20 Most Valuable Comics
    report.append("## 💎 Top 20 Most Valuable Comics\n")

    top_comics = (db.query(HighValueComic, Issue, Series)
                  .join(Issue, HighValueComic.issue_id == Issue.id)
                  .join(Series, Issue.series_id == Series.id)
                  .order_by(desc(HighValueComic.estimated_raw_value))
                  .limit(20)
                  .all())

    report.append("| Rank | Series | Issue | Grade | Value | CGC Value | ROI | Recommendation |")
    report.append("|------|--------|-------|-------|-------|-----------|-----|----------------|")

    for idx, (hvc, issue, series) in enumerate(top_comics, 1):
        rec_emoji = "✅" if hvc.cgc_recommendation == 'send' else "❌" if hvc.cgc_recommendation == 'hold' else "⚠️"
        report.append(
            f"| {idx} | {series.title} | #{issue.issue_number} | "
            f"{hvc.estimated_grade} | ${hvc.estimated_raw_value:,.2f} | "
            f"${hvc.estimated_graded_value:,.2f} | ${hvc.expected_roi:,.2f} | "
            f"{rec_emoji} {hvc.cgc_recommendation.upper()} |"
        )
    report.append("")

    # Comics to Send to CGC
    report.append("## 🎯 Comics Recommended for CGC Grading\n")

    send_comics = (db.query(HighValueComic, Issue, Series)
                   .join(Issue, HighValueComic.issue_id == Issue.id)
                   .join(Series, Issue.series_id == Series.id)
                   .filter(HighValueComic.cgc_recommendation == 'send')
                   .order_by(desc(HighValueComic.expected_roi))
                   .all())

    if send_comics:
        report.append(f"**Total to Send**: {len(send_comics)} comics\n")
        report.append("| Series | Issue | Grade | Current Value | After CGC | Cost | Profit |")
        report.append("|--------|-------|-------|---------------|-----------|------|--------|")

        for hvc, issue, series in send_comics:
            report.append(
                f"| {series.title} | #{issue.issue_number} | {hvc.estimated_grade} | "
                f"${hvc.estimated_raw_value:.2f} | ${hvc.estimated_graded_value:.2f} | "
                f"${hvc.grading_cost:.2f} | ${hvc.expected_roi:.2f} |"
            )
        report.append("")
    else:
        report.append("*No comics currently recommended for CGC grading.*\n")

    # Publisher Breakdown
    report.append("## 📚 Publisher Breakdown\n")

    publisher_stats = (db.query(Series.publisher, func.count(Issue.id))
                      .join(Issue, Series.id == Issue.series_id)
                      .group_by(Series.publisher)
                      .order_by(desc(func.count(Issue.id)))
                      .limit(10)
                      .all())

    report.append("| Publisher | Comics |")
    report.append("|-----------|--------|")
    for publisher, count in publisher_stats:
        pub_name = publisher if publisher else "Unknown"
        report.append(f"| {pub_name} | {count} |")
    report.append("")

    # Most Common Defects
    report.append("## 🔍 Most Common Defects\n")

    defects_count = {}
    all_hvcs = db.query(HighValueComic).all()
    for hvc in all_hvcs:
        # This would need the defects from vision data - for now skip
        pass

    report.append("*(Defect tracking requires additional data collection)*\n")

    # Value Tiers
    report.append("## 💰 Value Distribution\n")

    under_50 = db.query(HighValueComic).filter(HighValueComic.estimated_raw_value < 50).count()
    b50_100 = db.query(HighValueComic).filter(
        HighValueComic.estimated_raw_value >= 50,
        HighValueComic.estimated_raw_value < 100
    ).count()
    b100_500 = db.query(HighValueComic).filter(
        HighValueComic.estimated_raw_value >= 100,
        HighValueComic.estimated_raw_value < 500
    ).count()
    b500_1k = db.query(HighValueComic).filter(
        HighValueComic.estimated_raw_value >= 500,
        HighValueComic.estimated_raw_value < 1000
    ).count()
    over_1k = db.query(HighValueComic).filter(HighValueComic.estimated_raw_value >= 1000).count()

    report.append("| Value Range | Count |")
    report.append("|-------------|-------|")
    report.append(f"| Under $50 | {under_50} |")
    report.append(f"| $50 - $100 | {b50_100} |")
    report.append(f"| $100 - $500 | {b100_500} |")
    report.append(f"| $500 - $1,000 | {b500_1k} |")
    report.append(f"| Over $1,000 | {over_1k} |")
    report.append("")

    # Processing Info
    report.append("## ℹ️ Processing Information\n")
    report.append("- **Vision Analysis**: Gemini 2.5 Flash via Google AI API")
    report.append("- **Comic Database**: Comic Vine API")
    report.append("- **Pricing Sources**: GoCollect API, eBay (when available)")
    report.append("- **Grading Standards**: Official CGC criteria")
    report.append("- **ROI Calculation**: Cost-benefit analysis with grading fees\n")

    report.append("---\n")
    report.append("*Report generated by Comic Grading System*\n")

    db.close()

    return "\n".join(report)

if __name__ == "__main__":
    print("Generating report...")
    report_content = generate_report()

    output_file = "COLLECTION_REPORT.md"
    with open(output_file, 'w') as f:
        f.write(report_content)

    print(f"✅ Report saved to: {output_file}")
    print(f"📄 Report has {len(report_content.split(chr(10)))} lines")
