#!/usr/bin/env python3
"""
Process command for manual transcript processing
Allows processing individual files or specific jobs
Uses SQLite instead of Supabase for database operations
"""

import json
import logging
import sys
import os
import sqlite3
import time
import hashlib
from pathlib import Path
from typing import Dict, Any, Optional
import asyncio

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

try:
    from processors.transcript_processor import AsyncTranscriptProcessor
except ImportError as e:
    print(f"Import error: {e}")
    print("Make sure all required modules are available")
    sys.exit(1)

logger = logging.getLogger(__name__)

class ProcessCommand:
    def __init__(self, config_path: str):
        """Initialize process command with configuration"""
        self.config_path = config_path
        self.config = self._load_config()
        self.processor = AsyncTranscriptProcessor(self.config)
        self.db_path = self._setup_sqlite()
        
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from file"""
        try:
            with open(self.config_path, 'r') as f:
                config = json.load(f)
            
            # Merge with environment variables
            config = self._merge_with_env_vars(config)
            return config
            
        except Exception as e:
            logger.error(f"Failed to load configuration: {e}")
            raise
            
    def _merge_with_env_vars(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Merge environment variables with config"""
        # Wasabi configuration
        if 'wasabi' not in config:
            config['wasabi'] = {}
        config['wasabi'].update({
            'endpoint': os.getenv('WASABI_ENDPOINT', config['wasabi'].get('endpoint', 'https://s3.wasabisys.com')),
            'region': os.getenv('WASABI_REGION', config['wasabi'].get('region', 'us-east-1')),
            'access_key': os.getenv('WASABI_ACCESS_KEY', config['wasabi'].get('access_key', '')),
            'secret_key': os.getenv('WASABI_SECRET_KEY', config['wasabi'].get('secret_key', '')),
            'input_bucket': os.getenv('WASABI_INPUT_BUCKET', config['wasabi'].get('input_bucket', 'input-transcripts')),
            'output_bucket': os.getenv('WASABI_OUTPUT_BUCKET', config['wasabi'].get('output_bucket', 'output-content'))
        })
        
        # Database configuration
        if 'database' not in config:
            config['database'] = {}
        config['database'].update({
            'type': 'sqlite',
            'path': os.getenv('DATABASE_PATH', config['database'].get('path', 'data/content.db')),
            'backup_path': config['database'].get('backup_path', 'data/backups/'),
            'auto_backup': config['database'].get('auto_backup', True),
            'backup_interval_hours': config['database'].get('backup_interval_hours', 24)
        })

        # Ensure database directory exists
        db_path = config['database']['path']
        db_dir = os.path.dirname(db_path)
        if db_dir:
            Path(db_dir).mkdir(parents=True, exist_ok=True)
        
        # Groq configuration
        if 'groq' not in config:
            config['groq'] = {}
        config['groq']['api_key'] = os.getenv('GROQ_API_KEY', config['groq'].get('api_key', ''))
        
        return config
        
    def _setup_sqlite(self) -> str:
        """Initialize SQLite database and return path"""
        try:
            db_path = self.config['database']['path']
            
            # Initialize database schema if needed
            with sqlite3.connect(db_path) as conn:
                cursor = conn.cursor()
                
                # Create jobs table if it doesn't exist
                cursor.execute("""
    CREATE TABLE IF NOT EXISTS jobs (
        id TEXT PRIMARY KEY,
        
        status TEXT DEFAULT 'pending',
        transcript_path TEXT,
        error_log TEXT,
        
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
                """)
                
                # Create content_outputs table if it doesn't exist
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS content_outputs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        job_id TEXT NOT NULL,
                        platform TEXT NOT NULL,
                        content TEXT NOT NULL,
                        pinecone_id TEXT,
                        status TEXT DEFAULT 'pending',
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                        content_hash TEXT , 
                        UNIQUE(job_id, platform)
                    )
                """)
                
                # Create indexes for better performance
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_jobs_id ON jobs(id)")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_content_outputs_job_platform ON content_outputs(job_id, platform)")
                
                conn.commit()
            
            logger.info(f"SQLite database initialized: {db_path}")
            return db_path
            
        except Exception as e:
            logger.error(f"Failed to initialize SQLite database: {e}")
            raise
            
    def _create_job_for_file(self, transcript_path: str) -> str:
        """Create a new job record for manual processing"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Generate a unique job_id based on transcript path and timestamp
                timestamp = str(int(time.time()))
                job_content = f"{transcript_path}_{timestamp}"
                job_id = hashlib.md5(job_content.encode()).hexdigest()[:12]  # 12 char hash
                
                cursor.execute("""
                    INSERT INTO jobs (id, status, transcript_path, created_at)
                    VALUES (?, ?, ?, CURRENT_TIMESTAMP)
                """, (job_id, 'pending', transcript_path))
                
                conn.commit()
                
            logger.info(f"Created job record: {job_id} for {transcript_path}")
            return job_id
            
        except Exception as e:
            logger.error(f"Failed to create job record: {e}")
            raise
            
    def _get_job_info(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get job information from database"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute("""
                    SELECT id, job_id, status, transcript_path, created_at, updated_at
                    FROM jobs WHERE id = ?
                """, (job_id,))
                
                row = cursor.fetchone()
                
                if not row:
                    logger.error(f"Job {job_id} not found")
                    return None
                
                return {
                    'id': row[0],
                    
                    'status': row[1],
                    'transcript_path': row[2],
                    'created_at': row[3],
                    'updated_at': row[4]
                }
            
        except Exception as e:
            logger.error(f"Failed to get job info: {e}")
            return None
    
    def _update_job_status(self, job_id: str, status: str) -> bool:
        """Update job status in database"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute("""
                    UPDATE jobs 
                    SET status = ?, updated_at = CURRENT_TIMESTAMP 
                    WHERE id = ?
                """, (status, job_id))
                
                conn.commit()
                
                if cursor.rowcount > 0:
                    logger.info(f"Updated job {job_id} status to {status}")
                    return True
                else:
                    logger.warning(f"No job found with ID {job_id} to update")
                    return False
                
        except Exception as e:
            logger.error(f"Failed to update job status: {e}")
            return False
    
    def get_job_status(self, job_id: str) -> Optional[str]:
        """Get current job status"""
        job_info = self._get_job_info(job_id)
        return job_info['status'] if job_info else None
    
    def list_jobs(self, status: str = None, limit: int = 10) -> list:
        """List recent jobs with optional status filter"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                if status:
                    query = """
                        SELECT job_id, status, transcript_path, created_at, updated_at
                        FROM jobs WHERE status = ?
                        ORDER BY created_at DESC LIMIT ?
                    """
                    cursor.execute(query, (status, limit))
                else:
                    query = """
                        SELECT job_id, status, transcript_path, created_at, updated_at
                        FROM jobs
                        ORDER BY created_at DESC LIMIT ?
                    """
                    cursor.execute(query, (limit,))
                
                rows = cursor.fetchall()
                
                jobs = []
                for row in rows:
                    jobs.append({
                        'job_id': row[0],
                        'status': row[1],
                        'transcript_path': row[2],
                        'created_at': row[3],
                        'updated_at': row[4]
                    })
                
                return jobs
                
        except Exception as e:
            logger.error(f"Failed to list jobs: {e}")
            return []
            
    def process_file(self, transcript_path: str, async_mode: bool = True, platforms: list = None) -> bool:
        """Process a single transcript file"""
        try:
            logger.info(f"Processing file: {transcript_path}")
            
            # Create job record
            job_id = self._create_job_for_file(transcript_path)
            
            # Update status to processing
            self._update_job_status(job_id, 'processing')
            
            # Process the file
            if async_mode:
                logger.info("Using async processing mode")
                success = asyncio.run(self.processor.process_transcript(job_id, transcript_path, platforms=platforms))
            else:
                logger.info("Using sync processing mode")
                success = self.processor.process_transcript_sync(job_id, transcript_path, platforms=platforms)
            
            # Update final status
            final_status = 'completed' if success else 'failed'
            self._update_job_status(job_id, final_status)
            
            if success:
                print(f"✓ Successfully processed {transcript_path}")
                print(f"  Job ID: {job_id}")
                print(f"  Status: {final_status}")
            else:
                print(f"✗ Failed to process {transcript_path}")
                print(f"  Job ID: {job_id}")
                print(f"  Status: {final_status}")
                
            return success
            
        except Exception as e:
            logger.error(f"Failed to process file {transcript_path}: {e}")
            print(f"Processing failed: {e}")
            return False
            
    def process_job(self, job_id: str, async_mode: bool = True, platforms: list = None) -> bool:
        """Process an existing job by ID"""
        try:
            logger.info(f"Processing job: {job_id}")
            
            # Get job info
            job_info = self._get_job_info(job_id)
            if not job_info:
                print(f"Job {job_id} not found")
                return False
                
            transcript_path = job_info['transcript_path']
            current_status = job_info['status']
            
            logger.info(f"Job {job_id} transcript: {transcript_path}")
            logger.info(f"Current status: {current_status}")
            
            # Update status to processing
            self._update_job_status(job_id, 'processing')
            
            # Process the job
            if async_mode:
                logger.info("Using async processing mode")
                success = asyncio.run(self.processor.process_transcript(job_id, transcript_path, platforms=platforms))
            else:
                logger.info("Using sync processing mode")
                success = self.processor.process_transcript_sync(job_id, transcript_path, platforms=platforms)
            
            # Update final status
            final_status = 'completed' if success else 'failed'
            self._update_job_status(job_id, final_status)
            
            if success:
                print(f"✓ Successfully processed job {job_id}")
                print(f"  Transcript: {transcript_path}")
                print(f"  Status: {current_status} → {final_status}")
            else:
                print(f"✗ Failed to process job {job_id}")
                print(f"  Transcript: {transcript_path}")
                print(f"  Status: {current_status} → {final_status}")
                
            return success
            
        except Exception as e:
            logger.error(f"Failed to process job {job_id}: {e}")
            print(f"Job processing failed: {e}")
            return False

    def get_database_stats(self) -> Dict[str, Any]:
        """Get database statistics"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Get job counts by status
                cursor.execute("SELECT status, COUNT(*) FROM jobs GROUP BY status")
                job_stats = dict(cursor.fetchall())
                
                # Get total job count
                cursor.execute("SELECT COUNT(*) FROM jobs")
                total_jobs = cursor.fetchone()[0]
                
                # Get content output counts
                cursor.execute("SELECT COUNT(*) FROM content_outputs")
                total_content = cursor.fetchone()[0]
                
                # Get content by platform
                cursor.execute("SELECT platform, COUNT(*) FROM content_outputs GROUP BY platform")
                platform_stats = dict(cursor.fetchall())
                
                return {
                    'total_jobs': total_jobs,
                    'job_status_breakdown': job_stats,
                    'total_content_outputs': total_content,
                    'content_by_platform': platform_stats,
                    'database_path': self.db_path
                }
                
        except Exception as e:
            logger.error(f"Failed to get database stats: {e}")
            return {'error': str(e)}

# Utility functions for the command
def process_single_file(transcript_key: str, config_path: str = "config/config.json") -> bool:
    """Utility function to process a single file - used by other modules"""
    try:
        cmd = ProcessCommand(config_path)
        return cmd.process_file(transcript_key, async_mode=True)
    except Exception as e:
        logger.error(f"Failed to process single file: {e}")
        return False

if __name__ == "__main__":
    # Direct execution for testing
    import argparse
    
    parser = argparse.ArgumentParser(description="Process transcript files")
    parser.add_argument('--config', '-c', default='config/config.json', help='Config file path')
    parser.add_argument('--file', '-f', help='Transcript file path')
    parser.add_argument('--job-id', '-j', help='Job ID to process')
    parser.add_argument('--sync', action='store_true', help='Use sync mode instead of async')
    parser.add_argument('--list-jobs', action='store_true', help='List recent jobs')
    parser.add_argument('--status', help='Filter jobs by status (pending, processing, completed, failed)')
    parser.add_argument('--stats', action='store_true', help='Show database statistics')
    parser.add_argument('--limit', type=int, default=10, help='Limit number of jobs to list')
    
    args = parser.parse_args()
    
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    
    try:
        cmd = ProcessCommand(args.config)
        
        if args.stats:
            stats = cmd.get_database_stats()
            print("=== Database Statistics ===")
            print(json.dumps(stats, indent=2))
            sys.exit(0)
        elif args.list_jobs:
            jobs = cmd.list_jobs(status=args.status, limit=args.limit)
            print(f"=== Recent Jobs ({len(jobs)}) ===")
            for job in jobs:
                print(f"ID: {job['job_id']} | Status: {job['status']} | Path: {job['transcript_path']} | Created: {job['created_at']}")
            sys.exit(0)
        elif args.file:
            success = cmd.process_file(args.file, async_mode=not args.sync)
            sys.exit(0 if success else 1)
        elif args.job_id:
            success = cmd.process_job(args.job_id, async_mode=not args.sync)
            sys.exit(0 if success else 1)
        else:
            parser.print_help()
            sys.exit(1)
            
    except Exception as e:
        logger.error(f"Command failed: {e}")
        sys.exit(1)