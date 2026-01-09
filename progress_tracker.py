#!/usr/bin/env python3
"""
Progress tracker for resumable comic processing
Tracks which images have been processed to allow resume after rate limits
"""
import json
import os
from datetime import datetime

PROGRESS_FILE = 'processing_progress.json'

class ProgressTracker:
    def __init__(self):
        self.progress = self._load_progress()

    def _load_progress(self):
        """Load existing progress or create new"""
        if os.path.exists(PROGRESS_FILE):
            with open(PROGRESS_FILE, 'r') as f:
                return json.load(f)
        return {
            'processed_files': [],
            'failed_files': [],
            'skipped_files': [],
            'started_at': None,
            'last_updated': None,
            'total_processed': 0
        }

    def save(self):
        """Save progress to disk"""
        self.progress['last_updated'] = datetime.now().isoformat()
        with open(PROGRESS_FILE, 'w') as f:
            json.dump(self.progress, f, indent=2)

    def is_processed(self, filename):
        """Check if file already processed"""
        return filename in self.progress['processed_files']

    def mark_processed(self, filename):
        """Mark file as successfully processed"""
        if filename not in self.progress['processed_files']:
            self.progress['processed_files'].append(filename)
            self.progress['total_processed'] = len(self.progress['processed_files'])
            self.save()

    def mark_failed(self, filename, reason=''):
        """Mark file as failed"""
        self.progress['failed_files'].append({
            'filename': filename,
            'reason': reason,
            'timestamp': datetime.now().isoformat()
        })
        self.save()

    def mark_skipped(self, filename, reason=''):
        """Mark file as skipped (e.g., Comic Vine not found)"""
        self.progress['skipped_files'].append({
            'filename': filename,
            'reason': reason,
            'timestamp': datetime.now().isoformat()
        })
        self.save()

    def get_stats(self):
        """Get processing statistics"""
        return {
            'total_processed': len(self.progress['processed_files']),
            'total_failed': len(self.progress['failed_files']),
            'total_skipped': len(self.progress['skipped_files']),
            'started_at': self.progress.get('started_at'),
            'last_updated': self.progress.get('last_updated')
        }

    def get_unprocessed_files(self, all_files):
        """Get list of files that haven't been processed yet"""
        processed_set = set(self.progress['processed_files'])
        return [f for f in all_files if f['name'] not in processed_set]

    def start_session(self):
        """Mark start of new processing session"""
        if not self.progress.get('started_at'):
            self.progress['started_at'] = datetime.now().isoformat()
            self.save()

    def reset(self):
        """Reset all progress (use with caution!)"""
        self.progress = {
            'processed_files': [],
            'failed_files': [],
            'skipped_files': [],
            'started_at': None,
            'last_updated': None,
            'total_processed': 0
        }
        self.save()
