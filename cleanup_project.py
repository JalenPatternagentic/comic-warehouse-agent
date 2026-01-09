#!/usr/bin/env python3
"""
Project Cleanup Script
Removes irrelevant files from the james-agents-main project
"""
import os
from pathlib import Path

# Base directory
BASE_DIR = Path(__file__).parent

# Files to delete
FILES_TO_DELETE = [
    # File renaming (DONE - 3,093 comics already renamed)
    "rename_comics.py",
    "rename_sample.py",
    "rename_all_live.py",
    "rename_log.txt",

    # Google Sheets/CSV exports (using Odoo now)
    "update_schema.py",
    "scan_10_comics_to_excel.py",
    "generate_validation_csv.py",
    "export_to_odoo.py",

    # GoCollect API (API is down with 522 errors)
    "diagnose_gocollect.py",

    # One-time validation files
    "run_validation_session.py",
    "verify_matches.py",

    # Documentation to consolidate/remove
    "API_STATUS.md",
    "VALIDATION_REPORT.md",
    "REFACTORING_SUMMARY.md",
    "GOOGLE_VISION_SETUP.md",
    "odoo-pricing-comparison.md",
]

def main():
    print("=" * 70)
    print("PROJECT CLEANUP SCRIPT")
    print("=" * 70)
    print()

    deleted_count = 0
    not_found_count = 0

    for filename in FILES_TO_DELETE:
        filepath = BASE_DIR / filename

        if filepath.exists():
            print(f"✓ Deleting: {filename}")
            filepath.unlink()
            deleted_count += 1
        else:
            print(f"⊘ Not found: {filename}")
            not_found_count += 1

    print()
    print("=" * 70)
    print(f"CLEANUP COMPLETE")
    print(f"  Deleted: {deleted_count} files")
    print(f"  Not found: {not_found_count} files")
    print("=" * 70)
    print()
    print("Next steps:")
    print("1. Review remaining files")
    print("2. Consolidate related functionality")
    print("3. Organize into clean structure")

if __name__ == "__main__":
    main()
