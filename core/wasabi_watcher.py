#!/usr/bin/env python3
"""
Async File Watcher for Multichannel AI Content Agent
Monitors Wasabi bucket for new transcript files and triggers async processing
Updated to use SQLite instead of Supabase
"""

import os
import time
import json
import boto3
import hashlib
import asyncio
import sqlite3
from datetime import datetime
from typing import Set, Dict, Any, Optional, List
from pathlib import Path
import logging

# Import the async processor
from processors.transcript_processor import AsyncTranscriptProcessor
# Import the config manager
from config import get_database_config

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('file_watcher.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class FileWatcher:
    def __init__(self, config: Dict[str, Any]):
        """Initialize the async file watcher with configuration"""
        self.config = config
        self.s3_client = self._setup_s3_client()
        self.db_path = self._setup_database()
        self.processor = AsyncTranscriptProcessor(self.config)
        self.processed_files: Set[str] = set()
        self.state_file = "processed_files.json"
        self._load_processed_files()
        self._running = False
        self._status_cache: Dict[str, Any] = {}
        self._last_status_update = 0
        
    def _setup_s3_client(self) -> boto3.client:
        """Initialize S3 client for Wasabi"""
        try:
            return boto3.client(
                's3',
                endpoint_url=self.config['wasabi']['endpoint'],
                aws_access_key_id=self.config['wasabi']['access_key'],
                aws_secret_access_key=self.config['wasabi']['secret_key'],
                region_name=self.config['wasabi']['region']
            )
        except KeyError as e:
            logger.error(f"Missing Wasabi configuration: {e}")
            raise
        except Exception as e:
            logger.error(f"Failed to initialize S3 client: {e}")
            raise
        
    def _setup_database(self) -> str:
        """Initialize SQLite database and create tables"""
        try:
            # Get database config from the configuration manager
            db_config = self.config.get('database', {})
            db_path = db_config.get('path', 'data/content.db')
            
            # Ensure directory exists
            os.makedirs(os.path.dirname(db_path), exist_ok=True)
            
            # Create database and tables if they don't exist
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            # Create jobs table (equivalent to Supabase jobs table)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    status TEXT NOT NULL DEFAULT 'pending',
                    transcript_path TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT,
                    error_log TEXT 
                    
                )
            ''')
            
            # Create index for better performance
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON jobs(created_at)')
            
            conn.commit()
            conn.close()
            
            logger.info(f"SQLite database initialized at: {db_path}")
            return db_path
            
        except Exception as e:
            logger.error(f"Failed to initialize SQLite database: {e}")
            raise
        
    def _load_processed_files(self):
        """Load previously processed files from state file"""
        if os.path.exists(self.state_file):
            try:
                with open(self.state_file, 'r') as f:
                    data = json.load(f)
                    self.processed_files = set(data) if isinstance(data, list) else set()
                logger.info(f"Loaded {len(self.processed_files)} previously processed files")
            except (json.JSONDecodeError, TypeError) as e:
                logger.warning(f"Could not load processed files state: {e}, starting fresh")
                self.processed_files = set()
        else:
            logger.info("No previous state file found, starting fresh")
            self.processed_files = set()
        
    def _save_processed_files(self):
        """Save processed files state to disk"""
        try:
            with open(self.state_file, 'w') as f:
                json.dump(list(self.processed_files), f, indent=2)
            logger.debug(f"Saved {len(self.processed_files)} processed files to state")
        except Exception as e:
            logger.error(f"Failed to save processed files state: {e}")
            
    def _get_file_hash(self, bucket: str, key: str) -> str:
        """Generate a unique hash for file identification"""
        try:
            response = self.s3_client.head_object(Bucket=bucket, Key=key)
            etag = response.get('ETag', '').strip('"')
            size = response.get('ContentLength', 0)
            modified = response.get('LastModified', datetime.now()).isoformat()
            
            # Create hash from key, etag, size, and modified date
            file_signature = f"{key}:{etag}:{size}:{modified}"
            return hashlib.md5(file_signature.encode()).hexdigest()
        except Exception as e:
            logger.error(f"Failed to get file hash for {key}: {e}")
            # Fallback to simple key hash
            return hashlib.md5(key.encode()).hexdigest()
            
    async def _create_job_record(self, transcript_path: str) -> int:
        """Create a new job record in SQLite database (async wrapper)"""
        def _sync_create_job():
            try:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                cursor.execute('''
                    INSERT INTO jobs (status, transcript_path, created_at)
                    VALUES (?, ?, ?)
                ''', ('pending', transcript_path, datetime.now().isoformat()))
                
                job_id = cursor.lastrowid
                conn.commit()
                conn.close()
                
                logger.info(f"Created job record: {job_id} for {transcript_path}")
                return job_id
            except Exception as e:
                logger.error(f"Failed to create job record for {transcript_path}: {e}")
                raise
        
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, _sync_create_job)
            
    async def _update_job_status(self, job_id: int, status: str, error_log: Optional[str] = None):
        """Update job status in SQLite database (async wrapper)"""
        def _sync_update_job():
            try:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                if error_log:
                    cursor.execute('''
                        UPDATE jobs 
                        SET status = ?, updated_at = ?, error_log = ?
                        WHERE id = ?
                    ''', (status, datetime.now().isoformat(), error_log, job_id))
                else:
                    cursor.execute('''
                        UPDATE jobs 
                        SET status = ?, updated_at = ?
                        WHERE id = ?
                    ''', (status, datetime.now().isoformat(), job_id))
                
                conn.commit()
                conn.close()
                
                logger.info(f"Updated job {job_id} status to {status}")
                return True
            except Exception as e:
                logger.error(f"Failed to update job status for {job_id}: {e}")
                return False
        
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, _sync_update_job)
            
    async def scan_for_new_files(self) -> List[Dict[str, Any]]:
        """Scan the input bucket for new transcript files (async wrapper)"""
        def _sync_scan():
            new_files = []
            
            try:
                bucket = self.config['wasabi']['input_bucket']
                logger.debug(f"Scanning bucket: {bucket}")
                
                # Use paginator for large buckets
                paginator = self.s3_client.get_paginator('list_objects_v2')
                page_iterator = paginator.paginate(Bucket=bucket)
                
                file_count = 0
                for page in page_iterator:
                    if 'Contents' not in page:
                        continue
                        
                    for obj in page['Contents']:
                        key = obj['Key']
                        file_count += 1
                        
                        # Skip directories and non-transcript files
                        if key.endswith('/') or not self._is_transcript_file(key):
                            continue
                            
                        file_hash = self._get_file_hash(bucket, key)
                        
                        if file_hash not in self.processed_files:
                            new_files.append({
                                'key': key,
                                'hash': file_hash,
                                'size': obj['Size'],
                                'modified': obj['LastModified']
                            })
                            logger.info(f"Found new file: {key} ({obj['Size']} bytes)")
                
                logger.debug(f"Scanned {file_count} total files, found {len(new_files)} new files")
                        
            except Exception as e:
                logger.error(f"Error scanning for files: {e}")
                
            return new_files
        
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, _sync_scan)
        
    def _is_transcript_file(self, key: str) -> bool:
        """Check if file is a valid transcript file"""
        valid_extensions = {'.txt', '.md', '.json', '.srt', '.vtt'}
        file_extension = Path(key.lower()).suffix
        return file_extension in valid_extensions
        
    async def process_file(self, file_info: Dict[str, Any]) -> bool:
        """Process a single transcript file asynchronously"""
        key = file_info['key']
        file_hash = file_info['hash']
        size = file_info['size']
        job_id = None
        
        start_time = time.time()
        
        try:
            logger.info(f"Starting processing of {key} ({size} bytes)")
            
            # Create job record
            job_id = await self._create_job_record(key)
            
            # Update status to processing
            await self._update_job_status(job_id, 'processing')
            
            # Process the transcript asynchronously
            logger.info(f"Processing transcript for job {job_id}")
            success = await self.processor.process_transcript(job_id, key)
            
            processing_time = time.time() - start_time
            
            if success:
                await self._update_job_status(job_id, 'completed')
                self.processed_files.add(file_hash)
                self._save_processed_files()
                logger.info(f"Successfully processed {key} in {processing_time:.2f}s")
                return True
            else:
                await self._update_job_status(job_id, 'failed', "Processing returned False")
                logger.error(f"Failed to process {key} after {processing_time:.2f}s")
                return False
                
        except Exception as e:
            processing_time = time.time() - start_time
            error_msg = f"Exception during processing: {str(e)}"
            logger.error(f"Error processing {key} after {processing_time:.2f}s: {error_msg}")
            
            if job_id:
                try:
                    await self._update_job_status(job_id, 'failed', error_msg)
                except Exception as update_error:
                    logger.error(f"Failed to update job status after error: {update_error}")
                
            return False

    async def process_files_batch(self, new_files: List[Dict[str, Any]]) -> Dict[str, int]:
        """Process multiple files in parallel with controlled concurrency"""
        if not new_files:
            return {'processed': 0, 'failed': 0}
            
        max_concurrent = self.config.get('processing', {}).get('max_concurrent_files', 3)
        
        processed_count = 0
        failed_count = 0
        
        if len(new_files) <= max_concurrent:
            # Process all files in parallel if under the limit
            logger.info(f"Processing {len(new_files)} files in parallel")
            tasks = [self.process_file(file_info) for file_info in new_files]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Count results
            for i, result in enumerate(results):
                key = new_files[i]['key']
                if isinstance(result, Exception):
                    logger.error(f"Exception processing {key}: {result}")
                    failed_count += 1
                elif result:
                    processed_count += 1
                else:
                    failed_count += 1
        else:
            # Process files in batches
            logger.info(f"Processing {len(new_files)} files in batches of {max_concurrent}")
            
            for i in range(0, len(new_files), max_concurrent):
                batch = new_files[i:i + max_concurrent]
                batch_num = i // max_concurrent + 1
                total_batches = (len(new_files) + max_concurrent - 1) // max_concurrent
                
                logger.info(f"Processing batch {batch_num}/{total_batches}: {len(batch)} files")
                
                tasks = [self.process_file(file_info) for file_info in batch]
                results = await asyncio.gather(*tasks, return_exceptions=True)
                
                # Count batch results
                for j, result in enumerate(results):
                    key = batch[j]['key']
                    if isinstance(result, Exception):
                        logger.error(f"Exception processing {key}: {result}")
                        failed_count += 1
                    elif result:
                        processed_count += 1
                    else:
                        failed_count += 1
                
                # Small delay between batches to avoid overwhelming the system
                if i + max_concurrent < len(new_files):
                    logger.debug("Waiting between batches...")
                    await asyncio.sleep(2)
        
        return {'processed': processed_count, 'failed': failed_count}
            
    async def run_async(self):
        """Main async loop - continuously monitor for new files"""
        logger.info("Starting async file watcher...")
        poll_interval = self.config.get('poll_interval', 30)
        self._running = True
        
        logger.info(f"Poll interval: {poll_interval}s")
        logger.info(f"Max concurrent files: {self.config.get('processing', {}).get('max_concurrent_files', 3)}")
        
        scan_count = 0
        
        while self._running:
            try:
                scan_count += 1
                logger.debug(f"Scan #{scan_count}: Checking for new files...")
                
                new_files = await self.scan_for_new_files()
                
                if new_files:
                    logger.info(f"Found {len(new_files)} new files to process")
                    
                    # Process files
                    results = await self.process_files_batch(new_files)
                    
                    logger.info(f"Batch complete: {results['processed']} processed, {results['failed']} failed")
                else:
                    logger.debug("No new files found")
                    
            except KeyboardInterrupt:
                logger.info("File watcher stopped by user")
                self._running = False
                break
            except Exception as e:
                logger.error(f"Unexpected error in main loop: {e}")
                # Continue running even after errors
                
            if self._running:
                logger.debug(f"Sleeping for {poll_interval}s...")
                await asyncio.sleep(poll_interval)
        
        logger.info("File watcher shut down")

    def run(self):
        """Main entry point - runs the async file watcher"""
        try:
            logger.info("Initializing async file watcher...")
            asyncio.run(self.run_async())
        except KeyboardInterrupt:
            logger.info("File watcher stopped by user")
        except Exception as e:
            logger.error(f"Failed to run async file watcher: {e}")
            raise
            
    def stop(self):
        """Stop the file watcher gracefully"""
        logger.info("Stopping file watcher...")
        self._running = False
            
    async def get_status_async(self) -> Dict[str, Any]:
        """Get current watcher status (async version)"""
        try:
            # Get some basic stats
            stats = await self.processor.get_processing_stats()
        except Exception as e:
            logger.error(f"Failed to get processor stats: {e}")
            stats = {'error': str(e)}
        
        return {
            'processed_files_count': len(self.processed_files),
            'last_scan': datetime.now().isoformat(),
            'running': self._running,
            'config_loaded': bool(self.config),
            'connections': {
                'wasabi': bool(self.s3_client),
                'database': os.path.exists(self.db_path),
                'processor': bool(self.processor)
            },
            'processor_stats': stats,
            'async_mode': True,
            'database_path': self.db_path
        }

    def get_status(self) -> Dict[str, Any]:
        """Synchronous status method - returns cached status or updates if stale"""
        current_time = time.time()
        
        # Cache status for 5 seconds to avoid frequent async calls
        if not self._status_cache or (current_time - self._last_status_update) > 5:
            try:
                # Run the async status method synchronously
                self._status_cache = asyncio.run(self.get_status_async())
                self._last_status_update = current_time
            except Exception as e:
                logger.error(f"Failed to get status: {e}")
                self._status_cache = {'error': str(e)}
        
        return self._status_cache

if __name__ == "__main__":
    import signal
    import sys
    
    # Load your existing config.json instead of hardcoding
    try:
        with open('config/config.json', 'r') as f:
            config = json.load(f)
        logger.info("Loaded configuration from config/config.json")
    except FileNotFoundError:
        logger.error("config/config.json not found. Please create a config file.")
        sys.exit(1)
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in config/config.json: {e}")
        sys.exit(1)
    
    watcher = None
    
    def signal_handler(signum, frame):
        logger.info(f"Received signal {signum}, initiating graceful shutdown...")
        if watcher:
            watcher.stop()
        sys.exit(0)
    
    # Register signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    try:
        watcher = FileWatcher(config)
        watcher.run()
    except Exception as e:
        logger.error(f"Failed to start file watcher: {e}")
        sys.exit(1)