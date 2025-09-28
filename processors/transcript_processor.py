#!/usr/bin/env python3
"""
Async Transcript Processor with Parallel Content Generation and Retry Logic
- Generates all platform content in parallel
- Runs brand check and duplicate check simultaneously  
- Retries generation if validation fails
- Maintains timing statistics for performance monitoring
- Uses SQLite with the same logic as the working Supabase version
"""
import asyncio
import time 
import os
import json
import boto3
import logging
import re
from io import BytesIO
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime
import sqlite3
import threading
from contextlib import contextmanager
from processors.summarizer import TranscriptSummarizer
from generators.youtube_generator import YouTubeGenerator
from generators.twitter_generator import TwitterGenerator
from generators.telegram_generator import TelegramGenerator
from generators.short_article_generator import ShortArticleGenerator
from generators.long_article_generator import LongArticleGenerator

# Optional components (will work without them if not available)
try:
    from services.pinecone_upsert import PineconeUpsertManager
    from quality.brand_checker import BrandChecker
    from quality.duplicate_checker import DuplicateChecker
    VALIDATION_AVAILABLE = True
except ImportError:
    PineconeUpsertManager = None
    BrandChecker = None
    DuplicateChecker = None
    VALIDATION_AVAILABLE = False

logger = logging.getLogger(__name__)

def clean_json_response(text):
    return re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)

class AsyncTranscriptProcessor:
    def __init__(self, config: Dict[str, Any]):
        self.config = self._load_config_from_env(config)
        self.s3_client = self._setup_s3_client()
        self.db_path = self._setup_database()
        
        # Ensure HuggingFace API key is available from env if not in config
        if 'huggingface' not in self.config or not self.config['huggingface'].get('api_key'):
            import os
            hf_api_key = os.getenv('HUGGINGFACE_API_KEY')
            if hf_api_key:
                if 'huggingface' not in self.config:
                    self.config['huggingface'] = {}
                self.config['huggingface']['api_key'] = hf_api_key
        
        # Initialize content generators (these stay synchronous - we'll wrap them)
        self.summarizer = TranscriptSummarizer(config)
        self.youtube_gen = YouTubeGenerator(config)
        self.twitter_gen = TwitterGenerator(config)
        self.telegram_gen = TelegramGenerator(config)
        self.short_article_gen = ShortArticleGenerator(config)
        self.long_article_gen = LongArticleGenerator(config)
        
        # Initialize validation checkers if available
        self.validation_enabled = VALIDATION_AVAILABLE
        if self.validation_enabled:
            try:
                self.brand_checker = BrandChecker(config)
                self.duplicate_checker = DuplicateChecker(config)
                self.pinecone_manager = PineconeUpsertManager(config)
                logger.info("Validation components initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize validation components: {e}")
                logger.warning("Validation features will be disabled")
                self.validation_enabled = False
                self.brand_checker = None
                self.duplicate_checker = None
                self.pinecone_manager = None
        else:
            logger.info("Validation components not available - running without validation")
            self.brand_checker = None
            self.duplicate_checker = None
            self.pinecone_manager = None
    
    def _detect_language(self, text: str) -> str:
     if not text or len(text.strip()) < 10:
        return "other"
    
    # Count Arabic characters
     arabic_chars = len([c for c in text if '\u0600' <= c <= '\u06FF'])
    # Count total alphabetic characters  
     alpha_chars = len([c for c in text if c.isalpha()])
    
     if alpha_chars == 0:
        return "other"
    
    # If more than 20% Arabic characters, consider it Arabic
     arabic_ratio = arabic_chars / alpha_chars
    
     return "arabic" if arabic_ratio > 0.2 else "other"

    def _check_brand_guidelines_available(self) -> bool:
        """Check if brand guidelines are available in the system"""
        try:
            if not self.validation_enabled or not self.brand_checker:
                return False
                
            with self._db_connection() as conn:
                cursor = conn.cursor()
                result = cursor.execute('SELECT id FROM brand_guidelines LIMIT 1').fetchone()
                
                if not result:
                    logger.warning("No brand guidelines found in database - skipping validation")
                    return False
                    
                logger.info("Brand guidelines found - validation will proceed")
                return True
                
        except Exception as e:
            logger.warning(f"Could not check brand guidelines: {e} - skipping validation")
            return False
    
    def _check_pinecone_index_empty(self) -> bool:
        """Check if the Pinecone index for content outputs is empty"""
        try:
            if not self.validation_enabled or not self.pinecone_manager:
                return True  # Assume empty if Pinecone not available
                
            with self._db_connection() as conn:
                cursor = conn.cursor()
                result = cursor.execute(
                    'SELECT pinecone_id FROM content_outputs WHERE pinecone_id IS NOT NULL LIMIT 1'
                ).fetchone()
                
                if not result:
                    logger.info("No existing content found in Pinecone index - skipping duplicate check")
                    return True
                    
                logger.info("Existing content found in Pinecone index - duplicate check will proceed")
                return False
                
        except Exception as e:
            logger.warning(f"Could not check Pinecone index status: {e} - assuming empty, skipping duplicate check")
            return True
    
    def _load_config_from_env(self, config: Dict[str, Any]) -> Dict[str, Any]:
        import os
        
        # Wasabi configuration
        if 'wasabi' in config:
            config['wasabi']['access_key'] = os.getenv('WASABI_ACCESS_KEY', config['wasabi'].get('access_key', ''))
            config['wasabi']['secret_key'] = os.getenv('WASABI_SECRET_KEY', config['wasabi'].get('secret_key', ''))
        
        # Groq configuration
        if 'groq' in config:
            config['groq']['api_key'] = os.getenv('GROQ_API_KEY', config['groq'].get('api_key', ''))
        
        # Pinecone configuration
        if 'pinecone' not in config:
            config['pinecone'] = {}
        config['pinecone']['api_key'] = os.getenv('PINECONE_API_KEY', config['pinecone'].get('api_key', ''))
        config['pinecone']['environment'] = os.getenv('PINECONE_ENVIRONMENT', config['pinecone'].get('environment', ''))
        config['pinecone']['index_name'] = os.getenv('PINECONE_INDEX_NAME', config['pinecone'].get('index_name', ''))
        
        # HuggingFace configuration
        if 'huggingface' not in config:
            config['huggingface'] = {}
        config['huggingface']['api_key'] = os.getenv('HUGGINGFACE_API_KEY', config['huggingface'].get('api_key', ''))
        
        # Database path
        if 'database' not in config:
            config['database'] = {}
        config['database']['path'] = os.getenv('DATABASE_PATH', config['database'].get('path', 'data/content.db'))
        
        return config
        
    def _setup_s3_client(self) -> boto3.client:
        """Initialize S3 client for Wasabi"""
        return boto3.client(
            's3',
            endpoint_url=self.config['wasabi']['endpoint'],
            aws_access_key_id=self.config['wasabi']['access_key'],
            aws_secret_access_key=self.config['wasabi']['secret_key'],
            region_name=self.config['wasabi']['region']
        )
        
    def _setup_database(self) -> str:
        db_path = self.config['database']['path']
        
        # Ensure directory exists
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        
        # Create tables
        with sqlite3.connect(db_path) as conn:
            cursor = conn.cursor()
            
            # Jobs table
            cursor.execute('''
        CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY,
            status TEXT NOT NULL CHECK(status IN ('pending', 'processing', 'completed', 'failed', 'approved', 'partial')),
            error_log TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            transcript_path TEXT NOT NULL,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            
        )
            ''')
            
            # Content outputs table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS content_outputs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id TEXT NOT NULL,
        platform TEXT NOT NULL CHECK(platform IN ('youtube', 'twitter', 'telegram', 'short_article', 'long_article')),
        content TEXT NOT NULL,
        pinecone_id TEXT,
        brand_score REAL,
        status TEXT NOT NULL CHECK(status IN ('pending', 'processing', 'completed', 'failed', 'approved', 'partial', 'review_needed')),
        generation_time REAL,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        content_hash TEXT,
        UNIQUE(job_id, platform),
        FOREIGN KEY (job_id) REFERENCES jobs(id)
    )
            ''')
            
            # Brand guidelines table
            cursor.execute('''
                 CREATE TABLE IF NOT EXISTS brand_guidelines (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        guideline_id TEXT UNIQUE NOT NULL,
                        title TEXT NOT NULL,
                        content TEXT NOT NULL,
                        category TEXT,
                        platform TEXT,
                        pinecone_id TEXT,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
            ''')
            
            conn.commit()
            logger.info(f"Database initialized at {db_path}")
        
        return db_path
    
    @contextmanager
    def _db_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Enable dict-like access
        try:
            yield conn
        finally:
            conn.close()  

    async def _stream_file_from_wasabi(self, key: str) -> str:
        """Stream file content directly from Wasabi without local download (async wrapper)"""
        def _sync_stream():
            try:
                bucket = self.config['wasabi']['input_bucket']
                
                # Check file size first
                head_response = self.s3_client.head_object(Bucket=bucket, Key=key)
                file_size = head_response['ContentLength']
                max_size = self.config['processing']['max_file_size_mb'] * 1024 * 1024
                
                if file_size > max_size:
                    raise ValueError(f"File too large: {file_size} bytes > {max_size} bytes")
                    
                # Stream the file content
                response = self.s3_client.get_object(Bucket=bucket, Key=key)
                content_bytes = response['Body'].read()
                
                # Detect encoding and decode
                try:
                    content = content_bytes.decode('utf-8')
                except UnicodeDecodeError:
                    try:
                        content = content_bytes.decode('latin-1')
                    except UnicodeDecodeError:
                        content = content_bytes.decode('utf-8', errors='ignore')
                        logger.warning(f"Used error-ignore decoding for {key}")
                        
                logger.info(f"Successfully streamed {len(content)} characters from {key}")
                return content
                
            except Exception as e:
                logger.error(f"Failed to stream file {key}: {e}")
                raise
        
        # Run in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, _sync_stream)
    
    def _format_tweets_to_md(self, tweets: List[str]) -> str:
        """Convert tweets list to markdown format"""
        md_content = "# Twitter Content\n\n"
        md_content += f"Generated {len(tweets)} tweets:\n\n"
        
        for i, tweet in enumerate(tweets, 1):
            md_content += f"## Tweet {i}\n{tweet}\n\n"
            
        return md_content
    
    def _format_telegram_to_md(self, posts: List[str]) -> str:
        """Convert telegram posts to markdown format"""
        md_content = "# Telegram Content\n\n"
        md_content += f"Generated {len(posts)} posts:\n\n"
        
        for i, post in enumerate(posts, 1):
            md_content += f"## Post {i}\n{post}\n\n"
            
        return md_content
    
    def _extract_text_for_validation(self, platform: str, content: Dict[str, Any]) -> str:
        """Extract text from clean content structure for validation"""
        try:
            if platform == 'youtube':
                # Combine title, description, and tldr for validation
                title = content.get('title', '')
                description = content.get('description', '')
                tldr = content.get('tldr', '')
                return f"{title}\n\n{description}\n\n{tldr}"
                
            elif platform == 'twitter':
                # Combine all tweets
                tweets = content.get('tweets', [])
                return '\n'.join(tweets) if tweets else ""
                
            elif platform == 'telegram':
                # Combine all posts
                posts = content.get('posts', [])
                return '\n'.join(posts) if posts else ""
                
            elif platform == 'short_article':
                # Extract title, intro, takeaways, and conclusion from JSON
                title = content.get('title', '')
                tldr = content.get('tldr', '')
                intro = content.get('intro', '')
                conclusion = content.get('conclusion', '')
                
                takeaways_text = ""
                for takeaway in content.get('takeaways', []):
                    takeaways_text += takeaway.get('heading', '') + " " + takeaway.get('content', '') + "\n"
                
                return f"{title}\n\n{tldr}\n\n{intro}\n\n{takeaways_text}\n\n{conclusion}"
                
            elif platform == 'long_article':
                # For long articles, handle both JSON and markdown formats
                if isinstance(content, str):
                    return content
                elif isinstance(content, dict):
                    if 'content' in content:
                        return content['content']
                    else:
                        # Extract from structured JSON
                        title = content.get('title', '')
                        tldr = content.get('tldr', '')
                        intro = content.get('introduction', '')
                        conclusion = content.get('conclusion', '')
                        
                        sections_text = ""
                        for section in content.get('sections', []):
                            sections_text += section.get('heading', '') + " " + section.get('content', '') + "\n"
                        
                        return f"{title}\n\n{tldr}\n\n{intro}\n\n{sections_text}\n\n{conclusion}"
                return str(content)
                
            else:
                # Generic extraction
                return json.dumps(content)
                
        except Exception as e:
            logger.error(f"Failed to extract text for {platform} validation: {e}")
            return ""
    
    async def _save_content_to_wasabi(self, content: Dict[str, Any], job_id: str, platform: str) -> str:
        """Save generated content to Wasabi in appropriate format (async wrapper)"""
        def _sync_save():
            try:
                # Create organized path structure
                date_str = datetime.now().strftime('%Y-%m-%d')
                timestamp = datetime.now().strftime('%H%M%S')
                
                if platform == 'twitter':
                    # Convert tweets to markdown
                    tweets = content.get('tweets', [])
                    md_content = self._format_tweets_to_md(tweets)
                    filename = f"{job_id}_tweets_{timestamp}.md"
                    output_key = f"{date_str}/{platform}/{filename}"
                    content_body = md_content.encode('utf-8')
                    content_type = 'text/markdown'
                    
                elif platform == 'telegram':
                    # Convert posts to markdown
                    posts = content.get('posts', [])
                    md_content = self._format_telegram_to_md(posts)
                    filename = f"{job_id}_telegram_{timestamp}.md"
                    output_key = f"{date_str}/{platform}/{filename}"
                    content_body = md_content.encode('utf-8')
                    content_type = 'text/markdown'
                    
                elif platform == 'short_article':
                    # Keep short article as JSON
                    filename = f"{job_id}_short_article_{timestamp}.json"
                    output_key = f"{date_str}/{platform}/{filename}"
                    content_body = json.dumps(content, indent=2, ensure_ascii=False).encode('utf-8')
                    content_type = 'application/json'
                    
                elif platform == 'long_article':
                    # Keep long article as JSON (even though it contains markdown)
                    filename = f"{job_id}_long_article_{timestamp}.json"
                    output_key = f"{date_str}/{platform}/{filename}"
                    # Wrap the markdown string in JSON format
                    if isinstance(content, str):
                        content_json = {"content": content}
                    else:
                        content_json = content
                    content_body = json.dumps(content_json, indent=2, ensure_ascii=False).encode('utf-8')
                    content_type = 'application/json'
                    
                elif platform == 'youtube':
                    # Keep as JSON metadata (UNCHANGED - stays as JSON)
                    filename = f"{job_id}_metadata_{timestamp}.json"
                    output_key = f"{date_str}/{platform}/{filename}"
                    content_body = json.dumps(content, indent=2, ensure_ascii=False).encode('utf-8')
                    content_type = 'application/json'
                    
                else:
                    # Fallback to JSON
                    filename = f"{job_id}_{platform}_{timestamp}.json"
                    output_key = f"{date_str}/{platform}/{filename}"
                    content_body = json.dumps(content, indent=2, ensure_ascii=False).encode('utf-8')
                    content_type = 'application/json'
                
                # Upload to Wasabi
                self.s3_client.put_object(
                    Bucket=self.config['wasabi']['output_bucket'],
                    Key=output_key,
                    Body=content_body,
                    ContentType=content_type
                )
                
                logger.info(f"Saved {platform} content to {output_key} ({content_type})")
                return output_key
                
            except Exception as e:
                logger.error(f"Failed to save {platform} content: {e}")
                raise
        
        # Run in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, _sync_save)
    
    async def _store_content_output(self, job_id: str, platform: str, content: Dict[str, Any], 
                        pinecone_id: Optional[str] = None, brand_score: Optional[float] = None,
                        status: str = 'approved', generation_time: Optional[float] = None):
        def _sync_store():
            try:
                with self._db_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute('''
                        INSERT OR REPLACE INTO content_outputs 
                        (job_id, platform, content, pinecone_id, brand_score, status, generation_time)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    ''', (job_id, platform, json.dumps(content), pinecone_id, brand_score, status, generation_time))
                    
                    conn.commit()
                    
                    time_str = f" (generated in {generation_time:.2f}s)" if generation_time else ""
                    logger.info(f"Stored {platform} content output for job {job_id} (status: {status}){time_str}")
                    
            except Exception as e:
                logger.error(f"Failed to store content output: {e}")
                raise
        
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, _sync_store)

    async def _update_job_status(self, job_id: str, status: str, error_log: str = None):
        def _sync_update():
            try:
                valid_statuses = ['pending', 'processing', 'completed', 'failed', 'approved', 'partial']
                if status not in valid_statuses:
                    logger.error(f"Invalid job status '{status}'. Must be one of: {valid_statuses}")
                    final_status = 'failed' if 'fail' in status.lower() else 'completed'
                    logger.info(f"Using fallback status: {final_status}")
                else:
                    final_status = status
                
                with self._db_connection() as conn:
                    cursor = conn.cursor()
                    if error_log:
                        cursor.execute(
                            'UPDATE jobs SET status = ?, error_log = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
                            (final_status, error_log, job_id)
                        )
                    else:
                        cursor.execute(
                            'UPDATE jobs SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?',
                            (final_status, job_id)
                        )
                    conn.commit()
                    logger.info(f"Updated job {job_id} status to {final_status}")
                    
            except Exception as e:
                logger.error(f"Failed to update job status: {e}")
                 
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, _sync_update)
            
    async def _update_content_output_pinecone_id(self, job_id: str, platform: str, pinecone_id: str):
        def _sync_update_pinecone():
            try:
                with self._db_connection() as conn:
                    cursor = conn.cursor()
                    cursor.execute(
                        'UPDATE content_outputs SET pinecone_id = ? WHERE job_id = ? AND platform = ?',
                        (pinecone_id, job_id, platform)
                    )
                    conn.commit()
                    logger.info(f"Updated content_outputs with Pinecone ID for job {job_id}")
                    
            except Exception as e:
                logger.error(f"Failed to update content_outputs with Pinecone ID: {e}")
        
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(None, _sync_update_pinecone)

    async def _generate_content(self, platform: str, summary: str, transcript_content: str) -> Dict[str, Any]:
        """Generate content for a specific platform (async wrapper)"""
        def _sync_generate():
            if platform == 'youtube':
                return self.youtube_gen.generate(summary, transcript_content)
            elif platform == 'twitter':
                return self.twitter_gen.generate(summary, transcript_content)
            elif platform == 'telegram':
                return self.telegram_gen.generate(summary, transcript_content)
            elif platform == 'short_article':
                return self.short_article_gen.generate(summary, transcript_content)
            elif platform == 'long_article':
                return self.long_article_gen.generate(summary, transcript_content)
            else:
                raise ValueError(f"Unknown platform: {platform}")
        
        # Run in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, _sync_generate)

    async def _validate_content_parallel(self, content: Dict[str, Any], platform: str, job_id: str,
                                       should_validate_brand: bool, should_validate_duplicates: bool) -> Tuple[bool, Optional[Dict], Optional[float]]:
        """Run brand check and duplicate check in parallel"""
        async def _brand_validation():
            if not should_validate_brand:
                return {'status': 'approved', 'overall_score': 1.0}
            
            def _sync_brand_check():
                validation_text = self._extract_text_for_validation(platform, content)
                if not validation_text:
                    return {'status': 'approved', 'overall_score': 1.0}
                return self.brand_checker.validate_content(validation_text, platform, job_id)
            
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(None, _sync_brand_check)
        
        async def _duplicate_validation():
            if not should_validate_duplicates:
                return {'is_duplicate': False, 'risk_analysis': {'risk_level': 'low'}}
            
            def _sync_duplicate_check():
                validation_text = self._extract_text_for_validation(platform, content)
                if not validation_text:
                    return {'is_duplicate': False, 'risk_analysis': {'risk_level': 'low'}}
                return self.duplicate_checker.check_for_duplicates(validation_text, platform, job_id)
            
            loop = asyncio.get_event_loop()
            return await loop.run_in_executor(None, _sync_duplicate_check)
        
        # Run both validations in parallel
        brand_result, duplicate_result = await asyncio.gather(
            _brand_validation(),
            _duplicate_validation(),
            return_exceptions=True
        )
        
        # Handle exceptions
        if isinstance(brand_result, Exception):
            logger.error(f"Brand validation failed: {brand_result}")
            brand_result = {'status': 'failed', 'overall_score': 0.0}
            
        if isinstance(duplicate_result, Exception):
            logger.error(f"Duplicate validation failed: {duplicate_result}")
            duplicate_result = {'is_duplicate': True, 'risk_analysis': {'risk_level': 'high'}}
        
        # Check results
        brand_passed = brand_result.get('status') == 'approved'
        duplicate_passed = not duplicate_result.get('is_duplicate', False) and duplicate_result.get('risk_analysis', {}).get('risk_level') in ['low', 'very_low']
        
        validation_passed = brand_passed and duplicate_passed
        brand_score = brand_result.get('overall_score')
        
        if not validation_passed:
            fail_reasons = []
            if not brand_passed:
                fail_reasons.append(f"Brand validation failed (score: {brand_score:.2f})")
            if not duplicate_passed:
                risk_level = duplicate_result.get('risk_analysis', {}).get('risk_level', 'unknown')
                fail_reasons.append(f"Duplicate risk detected (level: {risk_level})")
            
            logger.warning(f"Validation failed for {platform}: {', '.join(fail_reasons)}")
        
        return validation_passed, brand_result if should_validate_brand else None, brand_score

    async def _process_platform_with_retry(self, platform: str, summary: str, transcript_content: str, 
                                         job_id: str, should_validate_brand: bool, should_validate_duplicates: bool) -> Dict[str, Any]:
        """Process a single platform with retry logic for failed validation"""
        max_retries = self.config.get('processing', {}).get('max_retries', 3)
        retry_delay = self.config.get('processing', {}).get('retry_delay', 5)
        
        for attempt in range(max_retries + 1):  # +1 for initial attempt
            try:
                generation_start_time = time.time()
                
                logger.info(f"Generating {platform} content (attempt {attempt + 1})")
                
                # Generate content
                content = await self._generate_content(platform, summary, transcript_content)
                generation_time = time.time() - generation_start_time
                
                if not content:
                    if attempt == max_retries:
                        return {
                            'success': False,
                            'platform': platform,
                            'error': f"No content generated after {max_retries + 1} attempts",
                            'generation_time': generation_time
                        }
                    
                    logger.warning(f"No content generated for {platform}, retrying...")
                    await asyncio.sleep(retry_delay * (attempt + 1))  # Exponential backoff
                    continue
                
                # Skip validation if both are disabled
                if not should_validate_brand and not should_validate_duplicates:
                    logger.info(f"Validation skipped for {platform} - auto-approving")
                    return {
                        'success': True,
                        'platform': platform,
                        'content': content,
                        'generation_time': generation_time,
                        'brand_score': None,
                        'validation_result': None,
                        'attempts': attempt + 1
                    }
                
                # Run parallel validation
                validation_start_time = time.time()
                validation_passed, validation_result, brand_score = await self._validate_content_parallel(
                    content, platform, job_id, should_validate_brand, should_validate_duplicates
                )
                validation_time = time.time() - validation_start_time
                
                logger.info(f"{platform} validation completed in {validation_time:.2f}s")
                
                if validation_passed:
                    logger.info(f"{platform} content approved after {attempt + 1} attempts")
                    return {
                        'success': True,
                        'platform': platform,
                        'content': content,
                        'generation_time': generation_time,
                        'validation_time': validation_time,
                        'brand_score': brand_score,
                        'validation_result': validation_result,
                        'attempts': attempt + 1
                    }
                else:
                    if attempt == max_retries:
                        logger.error(f"{platform} validation failed after {max_retries + 1} attempts")
                        return {
                            'success': False,
                            'platform': platform,
                            'content': content,
                            'generation_time': generation_time,
                            'validation_time': validation_time,
                            'brand_score': brand_score,
                            'validation_result': validation_result,
                            'error': f"Validation failed after {max_retries + 1} attempts",
                            'attempts': attempt + 1,
                            'needs_review': True
                        }
                    
                    logger.info(f"{platform} validation failed, regenerating content... (attempt {attempt + 1})")
                    await asyncio.sleep(retry_delay * (attempt + 1))  # Exponential backoff
                    
            except Exception as e:
                if attempt == max_retries:
                    logger.error(f"Failed to process {platform} after {max_retries + 1} attempts: {e}")
                    return {
                        'success': False,
                        'platform': platform,
                        'error': str(e),
                        'attempts': attempt + 1
                    }
                
                logger.warning(f"Error processing {platform} (attempt {attempt + 1}): {e}, retrying...")
                await asyncio.sleep(retry_delay * (attempt + 1))
                
        # This shouldn't be reached, but just in case
        return {
            'success': False,
            'platform': platform,
            'error': "Max retries exceeded",
            'attempts': max_retries + 1
        }

    async def process_transcript(self, job_id: str, transcript_key: str, platforms: list = None) -> bool:
        """Main async processing pipeline with parallel content generation - SAME LOGIC AS SUPABASE VERSION"""
        try:
            logger.info(f"Starting async processing for job {job_id}: {transcript_key}")
            
            # Update status to processing
            await self._update_job_status(job_id, 'processing')
            
            # Step 1: Stream transcript content
            transcript_content = await self._stream_file_from_wasabi(transcript_key)

            # Step 1.5: Detect language and reinitialize generators if Arabic
            language = self._detect_language(transcript_content)
            logger.info(f"Detected language: {language}")
        
            if language == "arabic":
             logger.info("Reinitializing generators for Arabic content...")
             self.summarizer = TranscriptSummarizer(self.config, language=language)
             self.youtube_gen = YouTubeGenerator(self.config, language=language)  
             self.twitter_gen = TwitterGenerator(self.config, language=language)
             self.telegram_gen = TelegramGenerator(self.config, language=language)
             self.short_article_gen = ShortArticleGenerator(self.config, language=language)
             self.long_article_gen = LongArticleGenerator(self.config, language=language)
            
            # Step 2: Generate summary (synchronous, but wrapped in async)
            logger.info("Generating transcript summary...")
            
            def _sync_summarize():
                return self.summarizer.summarize(transcript_content)
            
            loop = asyncio.get_event_loop()
            summary = await loop.run_in_executor(None, _sync_summarize)
            
            if not summary:
                error_msg = "Failed to generate summary"
                await self._update_job_status(job_id, 'failed', error_msg)
                raise ValueError(error_msg)
            
            # Step 2.5: Check validation prerequisites - SIMPLIFIED LOGIC LIKE SUPABASE
            should_validate_brand = self.validation_enabled and self._check_brand_guidelines_available()
            should_validate_duplicates =  self.validation_enabled and not self._check_pinecone_index_empty()
            
            if not should_validate_brand:
                logger.info("Skipping brand validation - no brand guidelines found or validation disabled")
            
            if not should_validate_duplicates:
                logger.info("Skipping duplicate validation - Pinecone index is empty or validation disabled")
                
            # Step 3: PARALLEL PROCESSING - Generate all platform content simultaneously
            if platforms is None:
                platforms = ['youtube', 'twitter', 'telegram', 'short_article', 'long_article']
            
            logger.info(f"Processing platforms: {platforms}")
            
            logger.info(f"Starting parallel processing of {len(platforms)} platforms with retry logic")
            parallel_start_time = time.time()
            
            # Create tasks for all platforms
            tasks = [
                self._process_platform_with_retry(
                    platform, summary, transcript_content, job_id, 
                    should_validate_brand, should_validate_duplicates
                )
                for platform in platforms
            ]
            
            # Wait for all platforms to complete (with retries)
            platform_results = await asyncio.gather(*tasks, return_exceptions=True)
            
            parallel_total_time = time.time() - parallel_start_time
            logger.info(f"Parallel processing completed in {parallel_total_time:.2f}s")
            
            # Process results and save successful content
            successful_platforms = []
            failed_platforms = []
            review_needed_platforms = []
            
            for result in platform_results:
                if isinstance(result, Exception):
                    logger.error(f"Platform processing exception: {result}")
                    failed_platforms.append(f"unknown ({result})")
                    continue
                
                platform = result['platform']
                
                if result['success']:
                    successful_platforms.append(result)
                    logger.info(f"SUCCESS {platform} - Success after {result['attempts']} attempts")
                elif result.get('needs_review'):
                    review_needed_platforms.append(result)
                    logger.warning(f"[WARNING] {platform} - Needs review after {result['attempts']} attempts")
                else:
                    failed_platforms.append(f"{platform} ({result.get('error', 'unknown error')})")
                    logger.error(f"[ERROR] {platform} - Failed after {result['attempts']} attempts")
            
            # Step 4: Save successful content and handle review cases
            save_tasks = []
            
            # Process successful platforms
            for result in successful_platforms:
                platform = result['platform']
                content = result['content']
                generation_time = result['generation_time']
                brand_score = result.get('brand_score')
                
                # Create save task
                save_task = self._save_and_store_content(
                    job_id, platform, content, generation_time, brand_score, 'approved'
                )
                save_tasks.append(save_task)
            
            # Process review needed platforms
            for result in review_needed_platforms:
                platform = result['platform']
                content = result['content']
                generation_time = result['generation_time']
                brand_score = result.get('brand_score')
                
                # Create save task for review
                save_task = self._save_and_store_content(
                    job_id, platform, content, generation_time, brand_score, 'review_needed'
                )
                save_tasks.append(save_task)
            
            # Execute all saves in parallel
            if save_tasks:
                logger.info(f"Saving {len(save_tasks)} content outputs in parallel...")
                save_results = await asyncio.gather(*save_tasks, return_exceptions=True)
                
                # Check save results
                save_errors = [r for r in save_results if isinstance(r, Exception)]
                if save_errors:
                    logger.error(f"Some saves failed: {save_errors}")
            
            # Step 5: Index in Pinecone (parallel for successful content) - SAME LOGIC AS SUPABASE
            if self.validation_enabled and self.pinecone_manager and successful_platforms:
                logger.info("Starting parallel Pinecone indexing...")
                indexing_tasks = []
                
                for result in successful_platforms:
                    platform = result['platform']
                    content = result['content']
                    
                    indexing_task = self._index_content_in_pinecone(job_id, platform, content)
                    indexing_tasks.append(indexing_task)
                
                # Execute all indexing in parallel
                indexing_results = await asyncio.gather(*indexing_tasks, return_exceptions=True)
                
                # Log indexing results
                for i, idx_result in enumerate(indexing_results):
                    platform = successful_platforms[i]['platform']
                    if isinstance(idx_result, Exception):
                        logger.error(f"Failed to index {platform}: {idx_result}")
                    else:
                        logger.info(f"INDEXED Indexed {platform} content")
            
            # Step 6: Determine final job status
            total_platforms = len(platforms)
            successful_count = len(successful_platforms)
            review_count = len(review_needed_platforms)
            failed_count = len(failed_platforms)
            
            logger.info(f"Processing summary: {successful_count} successful, {review_count} need review, {failed_count} failed")
            
            if successful_count == total_platforms:
                await self._update_job_status(job_id, 'completed')
                logger.info(f"COMPLETED Job {job_id} completed successfully - all platforms generated")
                return True
            elif successful_count + review_count == total_platforms:
                await self._update_job_status(job_id, 'partial', f"All content generated but {review_count} platforms need review")
                logger.info(f"[WARNING] Job {job_id} completed with review needed")
                return True
            elif successful_count > 0:
                error_msg = f"Partial success: {successful_count}/{total_platforms} platforms completed. Failed: {', '.join(failed_platforms)}"
                await self._update_job_status(job_id, 'partial', error_msg)
                logger.warning(f"[WARNING] Job {job_id} partially completed")
                return True
            else:
                error_msg = f"All platforms failed: {', '.join(failed_platforms)}"
                await self._update_job_status(job_id, 'failed', error_msg)
                logger.error(f"[ERROR] Job {job_id} completely failed")
                return False
                
        except Exception as e:
            error_msg = f"Processing failed for job {job_id}: {str(e)}"
            logger.error(error_msg)
            await self._update_job_status(job_id, 'failed', error_msg)
            return False

    async def _save_and_store_content(self, job_id: str, platform: str, content: Dict[str, Any], 
                                    generation_time: float, brand_score: Optional[float], status: str):
        """Save content to Wasabi and store record in database"""
        try:
            # Save to Wasabi
            output_path = await self._save_content_to_wasabi(content, job_id, platform)
            
            # Store in database
            await self._store_content_output(
                job_id, platform, content,
                brand_score=brand_score,
                status=status,
                generation_time=generation_time
            )
            
            logger.info(f"SAVED Saved and stored {platform} content (status: {status})")
            
        except Exception as e:
            logger.error(f"Failed to save/store {platform} content: {e}")
            raise

    async def _index_content_in_pinecone(self, job_id: str, platform: str, content: Dict[str, Any]) -> Optional[str]:
        """Index content in Pinecone (async wrapper)"""
        def _sync_pinecone_upsert():
            try:
                return self.pinecone_manager.upsert_content(job_id, platform, content)
            except Exception as e:
                logger.error(f"Pinecone upsert failed for {platform}: {e}")
                return None
        
        try:
            loop = asyncio.get_event_loop()
            pinecone_id = await loop.run_in_executor(None, _sync_pinecone_upsert)
            
            if pinecone_id:
                await self._update_content_output_pinecone_id(job_id, platform, pinecone_id)
                return pinecone_id
            return None
            
        except Exception as e:
            logger.error(f"Failed to index {platform} content: {e}")
            return None

    async def get_processing_stats(self) -> Dict[str, Any]:
        """Get processing statistics including timing data (async wrapper)"""
        def _sync_get_stats():
            try:
                with self._db_connection() as conn:
                    cursor = conn.cursor()
                    
                    # Get job counts by status
                    cursor.execute('SELECT status, COUNT(*) FROM jobs GROUP BY status')
                    status_counts = {row[0]: row[1] for row in cursor.fetchall()}
                    
                    # Get content output counts by platform and status
                    cursor.execute('SELECT platform, status, generation_time FROM content_outputs')
                    outputs = cursor.fetchall()
                    
                    platform_counts = {}
                    status_counts_output = {}
                    timing_stats = {}
                    
                    for output in outputs:
                        platform = output[0]
                        status = output[1] or 'unknown'
                        gen_time = output[2]
                        
                        platform_counts[platform] = platform_counts.get(platform, 0) + 1
                        status_counts_output[status] = status_counts_output.get(status, 0) + 1
                        
                        # Collect timing statistics
                        if gen_time is not None:
                            if platform not in timing_stats:
                                timing_stats[platform] = []
                            timing_stats[platform].append(gen_time)
                    
                    # Calculate timing averages
                    timing_averages = {}
                    for platform, times in timing_stats.items():
                        if times:
                            timing_averages[platform] = {
                                'avg_time': sum(times) / len(times),
                                'min_time': min(times),
                                'max_time': max(times),
                                'total_generations': len(times)
                            }
                        
                    return {
                        'jobs_by_status': status_counts,
                        'outputs_by_platform': platform_counts,
                        'outputs_by_status': status_counts_output,
                        'generation_timing': timing_averages,
                        'retry_statistics': {
                            'avg_attempts_per_platform': 'calculated_from_logs',
                            'validation_failure_rate': 'calculated_from_review_needed'
                        },
                        'timestamp': datetime.now().isoformat(),
                        'validation_enabled': self.validation_enabled,
                        'brand_guidelines_available': self._check_brand_guidelines_available(),
                        'pinecone_index_empty': self._check_pinecone_index_empty(),
                        'async_processing': True,
                        'database_type': 'sqlite'
                    }
                    
            except Exception as e:
                logger.error(f"Failed to get processing stats: {e}")
                return {'error': str(e)}
        
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, _sync_get_stats)

    # SYNC COMPATIBILITY METHODS (for existing code that calls sync methods)
    def process_transcript_sync(self, job_id: str, transcript_key: str, platforms: list = None) -> bool:
        """Synchronous wrapper for backward compatibility"""
        try:
            # Create new event loop if none exists
            try:
                loop = asyncio.get_event_loop()
                if loop.is_closed():
                    raise RuntimeError("Event loop is closed")
            except RuntimeError:
                # No event loop exists, create a new one
                asyncio.set_event_loop(asyncio.new_event_loop())
                loop = asyncio.get_event_loop()
            
            return loop.run_until_complete(self.process_transcript(job_id, transcript_key, platforms=platforms))
        except Exception as e:
            logger.error(f"Sync wrapper failed: {e}")
            return False

    def get_processing_stats_sync(self) -> Dict[str, Any]:
        """Synchronous wrapper for backward compatibility"""
        try:
            # Create new event loop if none exists
            try:
                loop = asyncio.get_event_loop()
                if loop.is_closed():
                    raise RuntimeError("Event loop is closed")
            except RuntimeError:
                # No event loop exists, create a new one
                asyncio.set_event_loop(asyncio.new_event_loop())
                loop = asyncio.get_event_loop()
            
            return loop.run_until_complete(self.get_processing_stats())
        except Exception as e:
            logger.error(f"Sync wrapper failed: {e}")
            return {'error': str(e)}

# BACKWARD COMPATIBILITY ALIAS
# This allows existing code to use the old class name
TranscriptProcessor = AsyncTranscriptProcessor

if __name__ == "__main__":
    # Example usage with your existing config setup
    import json
    from dotenv import load_dotenv
    
    async def main():
        # Load environment variables from .env file
        load_dotenv()
        
        # Load config from your config/config.json file
        with open('config/config.json', 'r') as f:
            config = json.load(f)
        
        # Initialize processor (will automatically load API keys from .env)
        processor = AsyncTranscriptProcessor(config)
        
        # Use async method
        success = await processor.process_transcript("job123", "path/to/transcript.txt")
        print(f"Processing success: {success}")
        
        # Get stats
        stats = await processor.get_processing_stats()
        print(f"Stats: {stats}")
    
    # Run async example
    # asyncio.run(main())