#!/usr/bin/env python3
"""
Utility functions for the Multichannel AI Content Agent
Updated to use SQLite instead of Supabase
"""

import json
import logging
import time
import sqlite3
import os
from datetime import datetime

logger = logging.getLogger(__name__)

def process_single_file(transcript_key: str, config_path: str = "config.json") -> bool:
    """Process a single transcript file manually with validation"""
    try:
        logger.info(f"Manual processing started for: {transcript_key}")
        
        # Load configuration
        with open(config_path, 'r') as f:
            config = json.load(f)
        
        # Import here to avoid circular imports
        from processors.transcript_processor import TranscriptProcessor
        
        processor = TranscriptProcessor(config)
        
        # Get database configuration and create job record
        db_config = config.get('database', {})
        db_path = db_config.get('path', 'data/content.db')
        
        # Ensure database directory exists
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        
        # Create database and tables if they don't exist
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Create jobs table if it doesn't exist
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                status TEXT NOT NULL DEFAULT 'pending',
                transcript_path TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT,
                error_log TEXT , 
            
            )
        ''')
        
        # Insert job record
        cursor.execute('''
            INSERT INTO jobs (status, transcript_path, created_at)
            VALUES (?, ?, ?)
        ''', ('processing', transcript_key, datetime.now().isoformat()))
        
        job_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        logger.info(f"Created job {job_id} for manual processing")
        
        # Process with validation
        success = processor.process_transcript(job_id, transcript_key)
        
        # Update job status
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        final_status = 'completed' if success else 'failed'
        cursor.execute('''
            UPDATE jobs 
            SET status = ?, updated_at = ?
            WHERE id = ?
        ''', (final_status, datetime.now().isoformat(), job_id))
        
        conn.commit()
        conn.close()
        
        if success:
            logger.info(f"Manual processing completed successfully for job {job_id}")
        else:
            logger.warning(f"Manual processing completed with issues for job {job_id}")
        
        return success
        
    except Exception as e:
        logger.error(f"Manual processing failed: {e}")
        return False

def validate_config(config: dict) -> bool:
    """Validate configuration completeness"""
    required_sections = ['groq', 'wasabi', 'database', 'processing']  # Changed 'supabase' to 'database'
    
    for section in required_sections:
        if section not in config:
            logger.error(f"Missing required config section: {section}")
            return False
    
    # Additional validation for database section
    db_config = config.get('database', {})
    if not db_config.get('path'):
        logger.error("Database path not specified in config")
        return False
    
    return True

def format_processing_time(start_time: float) -> str:
    """Format processing time for logging"""
    elapsed = time.time() - start_time
    if elapsed < 60:
        return f"{elapsed:.2f}s"
    elif elapsed < 3600:
        return f"{elapsed/60:.1f}m"
    else:
        return f"{elapsed/3600:.1f}h"

def safe_json_load(file_path: str) -> dict:
    """Safely load JSON file with error handling"""
    try:
        with open(file_path, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        logger.error(f"Config file not found: {file_path}")
        return {}
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in {file_path}: {e}")
        return {}
    except Exception as e:
        logger.error(f"Error loading {file_path}: {e}")
        return {}

def init_sqlite_database(db_path: str) -> bool:
    """Initialize SQLite database with required tables"""
    try:
        # Ensure directory exists
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Create jobs table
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
        
        # Create indexes for better performance
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_jobs_created_at ON jobs(created_at)')
        
        # Add other tables if needed (content, brand_guidelines, etc.)
        # You can add more CREATE TABLE statements here for your other two tables
        
        conn.commit()
        conn.close()
        
        logger.info(f"SQLite database initialized successfully at: {db_path}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to initialize SQLite database: {e}")
        return False

def get_database_connection(config: dict) -> sqlite3.Connection:
    """Get a connection to the SQLite database"""
    db_config = config.get('database', {})
    db_path = db_config.get('path', 'data/content.db')
    return sqlite3.connect(db_path)