#!/usr/bin/env python3
"""
Run live rename on all comics without interactive prompt
"""
import sys
sys.path.insert(0, '/Users/salgado/Desktop/james-agents-main')

from rename_comics import rename_comics

print("Starting live rename of all comics...")
print("This will take approximately 7.4 hours")
print("Log will be saved to rename_log.txt")
print()

# Run the rename in LIVE mode (dry_run=False)
rename_comics(sample_dir='sample_comics', dry_run=False, limit=None)

print("\n✅ Live rename completed!")
