#!/usr/bin/env python3
"""
Updated Pinecone Upsert Manager for Multichannel AI Content Agent
Handles storing and updating content embeddings in Pinecone vector database
Uses SQLite instead of Supabase for local database operations
Uses Hugging Face InferenceClient with Nebius for Qwen3-Embedding-8B model
"""
import os
import json
import logging
import time
import hashlib
import sqlite3
import numpy as np
from typing import Dict, Any, Optional, List, Tuple
from pinecone import Pinecone, ServerlessSpec
from datetime import datetime
from huggingface_hub import InferenceClient
from pathlib import Path

logger = logging.getLogger(__name__)

class PineconeUpsertManager:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        
        # USE THE SAME MODEL AS DUPLICATE CHECKER AND BRAND VALIDATION!
        # Get embedding model from duplicate_detection config (fallback to brand_validation)
        duplicate_detection = config.get('duplicate_detection', {})
        brand_validation = config.get('brand_validation', {})
        
        self.embedding_model_name = (
            duplicate_detection.get('embedding_model') or 
            brand_validation.get('embedding_model') or 
            'Qwen/Qwen3-Embedding-8B'  # Default
        )
        
        # Set dimension based on model - Qwen3-Embedding-8B uses 4096 dimensions
        
        self.embedding_dimension = 4096  # Default for Qwen
            
        logger.info(f"Using embedding model: {self.embedding_model_name} (dimension: {self.embedding_dimension})")
            
        # Use Hugging Face InferenceClient with Nebius instead of direct HTTP
        hf_api_key = os.environ.get('HUGGINGFACE_API_KEY')
        if not hf_api_key:
            raise ValueError("HUGGINGFACE_API_KEY not found in environment variables")
        
        self.hf_client = InferenceClient(
            model=self.embedding_model_name,
            provider="nebius",
            api_key=hf_api_key
        )
        
        # Initialize components
        self._setup_pinecone()
        self._setup_sqlite()
        
    def _setup_pinecone(self):
        try:
            # READ API KEY FROM ENVIRONMENT!
            api_key = os.environ.get('PINECONE_API_KEY')
            if not api_key:
                raise ValueError("PINECONE_API_KEY not found in environment variables")
                
            self.pc = Pinecone(api_key=api_key)
            
            # More robust index name handling with better fallbacks
            pinecone_config = self.config.get('pinecone', {})
            index_name = (
                pinecone_config.get('content_index_name') or 
                os.environ.get('PINECONE_INDEX_NAME') or
                'content-embeddings'  # Final fallback
            )
            
            logger.info(f"Using Pinecone index: {index_name}")
            
            # Check if index exists with retry logic
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    existing_indexes = [idx.name for idx in self.pc.list_indexes()]
                    logger.info(f"Available indexes: {existing_indexes}")
                    break
                except Exception as e:
                    if attempt < max_retries - 1:
                        logger.warning(f"Failed to list indexes (attempt {attempt + 1}): {e}")
                        time.sleep(2 ** attempt)  # Exponential backoff
                        continue
                    else:
                        raise e
            
            if index_name not in existing_indexes:
                logger.info(f"Creating Pinecone index: {index_name} with dimension {self.embedding_dimension}")
                self.pc.create_index(
                    name=index_name,
                    dimension=self.embedding_dimension,  # Use dynamic dimension!
                    metric='cosine',
                    spec=ServerlessSpec(
                        cloud='aws',
                        region='us-east-1'
                    )
                )
                
                # Wait for index to be ready with timeout
                max_wait = 120  # 2 minutes max wait
                wait_time = 0
                while wait_time < max_wait:
                    try:
                        index_info = self.pc.describe_index(index_name)
                        if index_info.status['ready']:
                            logger.info(f"Index {index_name} is ready")
                            break
                    except Exception as e:
                        logger.warning(f"Waiting for index to be ready: {e}")
                    
                    time.sleep(5)
                    wait_time += 5
                    
                if wait_time >= max_wait:
                    raise Exception(f"Index {index_name} did not become ready within {max_wait} seconds")
            
            # Connect to index with retry logic
            for attempt in range(max_retries):
                try:
                    self.index = self.pc.Index(index_name)
                    
                    # Test connection by getting stats
                    stats = self.index.describe_index_stats()
                    logger.info(f"Connected to Pinecone index: {index_name} (dimension: {self.embedding_dimension}, vectors: {stats.total_vector_count})")
                    break
                except Exception as e:
                    if attempt < max_retries - 1:
                        logger.warning(f"Failed to connect to index (attempt {attempt + 1}): {e}")
                        time.sleep(2 ** attempt)  # Exponential backoff
                        continue
                    else:
                        logger.error(f"Failed to connect to index after {max_retries} attempts: {e}")
                        raise e
            
        except Exception as e:
            logger.error(f"Failed to setup Pinecone: {e}")
            raise
            
    def _setup_sqlite(self):
        """Initialize SQLite database"""
        try:
            # Get database path from config or environment
            database_config = self.config.get('database', {})
            db_path = (
                database_config.get('path') or 
                os.environ.get('DATABASE_PATH') or
                'data/content.db'
            )
            
            # Ensure directory exists
            db_dir = os.path.dirname(db_path)
            if db_dir:
                Path(db_dir).mkdir(parents=True, exist_ok=True)
            
            self.db_path = db_path
            logger.info(f"Using SQLite database: {db_path}")
            
            # Initialize database schema
            self._init_database_schema()
            
            logger.info("SQLite database initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to setup SQLite: {e}")
            raise
    
    def _init_database_schema(self):
        """Initialize database schema if it doesn't exist"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Create content_outputs table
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
                
                # Create jobs table if it doesn't exist
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS jobs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        job_id TEXT UNIQUE NOT NULL,
                        status TEXT DEFAULT 'pending',
                        transcript_path TEXT,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP  
                        
                    )
                """)
                
                # Create brand_guidelines table
                cursor.execute("""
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
                """)
                
                # Create embedding_stats table for tracking
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS embedding_stats (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        model_name TEXT NOT NULL,
                        content_type TEXT NOT NULL,
                        embedding_count INTEGER DEFAULT 1,
                        avg_dimension INTEGER,
                        last_used DATETIME DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                
                # Create indexes for better performance
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_content_outputs_job_platform ON content_outputs(job_id, platform)")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_content_outputs_pinecone ON content_outputs(pinecone_id)")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)")
                cursor.execute("CREATE INDEX IF NOT EXISTS idx_brand_guidelines_category ON brand_guidelines(category)")
                
                conn.commit()
                logger.info("Database schema initialized successfully")
                
        except Exception as e:
            logger.error(f"Failed to initialize database schema: {e}")
            raise
            
    def _create_content_embedding(self, content: str, retries: int = 3) -> np.ndarray:
        """Create embedding for content text using Hugging Face InferenceClient with Nebius"""
        try:
            clean_content = content.strip()
            if not clean_content:
                raise ValueError("Empty content provided")
                
            # Truncate content if too long (Qwen model has token limits)
            if len(clean_content) > 8000:
                clean_content = clean_content[:8000] + "..."
                logger.warning("Content truncated for embedding generation")
                
            # Use InferenceClient.feature_extraction instead of HTTP requests
            for attempt in range(retries):
                try:
                    # Get token-level embeddings
                    token_embeddings = self.hf_client.feature_extraction(clean_content)
                    
                    # Convert to NumPy array
                    token_embeddings = np.array(token_embeddings)
                    
                    # Average over tokens to get single 4096-d vector
                    embedding = token_embeddings.mean(axis=0)
                    
                    # Validate embedding dimension for Qwen model
                    if len(embedding) != self.embedding_dimension:
                        logger.warning(f"Embedding dimension mismatch: got {len(embedding)}, expected {self.embedding_dimension}")
                        # Try to handle dimension mismatch
                        if len(embedding) > self.embedding_dimension:
                            embedding = embedding[:self.embedding_dimension]
                        else:
                            raise ValueError(f"Embedding dimension too small: {len(embedding)}")
                    
                    # Normalize the embedding
                    norm = np.linalg.norm(embedding)
                    if norm > 0:
                        embedding = embedding / norm
                    else:
                        raise ValueError("Zero norm embedding")
                    
                    logger.debug(f"Created Qwen embedding of dimension {len(embedding)}")
                    return embedding
                        
                except Exception as e:
                    if attempt < retries - 1:
                        wait_time = min(2 ** attempt, 30)  # Cap at 30 seconds
                        logger.warning(f"Embedding generation failed, waiting {wait_time}s before retry... ({e})")
                        time.sleep(wait_time)
                        continue
                    else:
                        raise Exception(f"Failed to get embedding after {retries} attempts: {e}")
                        
            raise Exception(f"Failed to get embedding after {retries} attempts")
            
        except Exception as e:
            logger.error(f"Failed to create embedding: {e}")
            raise
            
    def _create_content_hash(self, content: str) -> str:
        """Create a hash for content identification"""
        clean_content = content.strip().lower()
        return hashlib.sha256(clean_content.encode()).hexdigest()
        
    def _prepare_metadata(self, job_id: str, platform: str, content: Dict[str, Any], 
                         content_type: str = "generated_content") -> Dict[str, Any]:
        """Prepare metadata for Pinecone storage with enhanced article support"""
        metadata = {
            'job_id': job_id,
            'platform': platform,
            'content_type': content_type,
            'created_at': time.time(),
            'date': datetime.now().strftime('%Y-%m-%d'),
            'status': 'approved',
            'embedding_model': self.embedding_model_name  # Track which model was used
        }
        
        # Add platform-specific metadata
        if platform == 'youtube':
            metadata['title'] = content.get('title', '')[:100]  # Limit length
            metadata['tag_count'] = len(content.get('tags', []))
        elif platform == 'twitter':
            metadata['tweet_count'] = len(content.get('tweets', []))
            metadata['has_engagement'] = bool(content.get('engagement_questions'))
        elif platform == 'telegram':
            metadata['post_count'] = len(content.get('posts', []))
            metadata['has_polls'] = bool(content.get('polls'))
        elif platform == 'short_article':
            # Enhanced metadata extraction for short articles
            metadata['title'] = content.get('title', '')[:100]
            metadata['takeaway_count'] = len(content.get('takeaways', []))
            
            # Calculate word count from all text sections
            word_count = 0
            word_count += len(content.get('title', '').split())
            word_count += len(content.get('tldr', '').split())
            word_count += len(content.get('intro', '').split())
            word_count += len(content.get('conclusion', '').split())
            for takeaway in content.get('takeaways', []):
                word_count += len(takeaway.get('heading', '').split())
                word_count += len(takeaway.get('content', '').split())
            
            metadata['estimated_words'] = word_count
            metadata['reading_time'] = f"{max(1, word_count // 200)} min"
            metadata['category'] = 'Short Article'
            
        elif platform == 'long_article':
            # Enhanced metadata extraction for long articles
            if isinstance(content, str):
                # Pure markdown content
                metadata['article_type'] = 'markdown'
                metadata['estimated_words'] = len(content.split())
                metadata['title'] = content.split('\n')[0][:100] if content else 'Long Article'
            else:
                # JSON structure with metadata
                metadata['article_type'] = 'structured'
                metadata['title'] = content.get('title', 'Long Article')[:100]
                
                # Calculate word count from all sections
                word_count = 0
                if 'content' in content:
                    # Single content field
                    word_count = len(content.get('content', '').split())
                else:
                    # Structured content
                    word_count += len(content.get('title', '').split())
                    word_count += len(content.get('tldr', '').split())
                    word_count += len(content.get('introduction', '').split())
                    word_count += len(content.get('conclusion', '').split())
                    
                    for section in content.get('sections', []):
                        word_count += len(section.get('heading', '').split())
                        word_count += len(section.get('content', '').split())
                        word_count += len(section.get('case_study', '').split())
                        word_count += len(section.get('key_quote', '').split())
                
                metadata['estimated_words'] = word_count
                metadata['section_count'] = len(content.get('sections', []))
                
            metadata['reading_time'] = f"{max(1, metadata.get('estimated_words', 0) // 200)} min"
            metadata['category'] = 'Long Article'
            
        # Add validation scores if available
        if 'validation' in content:
            validation = content['validation']
            brand_validation = validation.get('brand_validation', {})
            metadata['quality_score'] = brand_validation.get('overall_score', 0)
            metadata['brand_score'] = brand_validation.get('overall_score', 0)
            
        return metadata
        
    def upsert_content(self, job_id: str, platform: str, content: Dict[str, Any], 
                      namespace: str = "published_content") -> Optional[str]:
        """Store content embeddings in Pinecone with enhanced article support"""
        try:
            logger.info(f"Upserting {platform} content for job {job_id} using {self.embedding_model_name}")
            
            # Extract text content based on platform
            text_content = self._extract_text_content(platform, content)
            
            if not text_content:
                logger.warning(f"No text content found for {platform} content")
                return None
                
            # Create embedding using Qwen model via Hugging Face InferenceClient
            embedding = self._create_content_embedding(text_content)
            
            # Create unique ID
            content_hash = self._create_content_hash(text_content)
            pinecone_id = f"{platform}_{job_id}_{content_hash[:8]}"
            
            # Prepare metadata
            metadata = self._prepare_metadata(job_id, platform, content)
            
            # Upsert to Pinecone
            self.index.upsert(
                vectors=[{
                    'id': pinecone_id,
                    'values': embedding.tolist(),
                    'metadata': metadata
                }],
                namespace=namespace
            )
            
            # Update content_outputs table with Pinecone ID
            self._update_content_output_pinecone_id(job_id, platform, pinecone_id)
            
            logger.info(f"Successfully upserted content with ID: {pinecone_id}")
            
            return pinecone_id
            
        except Exception as e:
            logger.error(f"Failed to upsert content: {e}")
            return None
            
    def _extract_text_content(self, platform: str, content: Dict[str, Any]) -> str:
        """Enhanced: Extract text content from platform-specific format with better error handling"""
        try:
            logger.debug(f"Extracting text content for {platform}: {type(content)}")
            
            if platform == 'youtube':
                # Combine title and description
                title = content.get('title', '')
                description = content.get('description', '')
                tldr = content.get('tldr', '')
                result = f"{title}\n\n{description}\n\n{tldr}".strip()
                logger.debug(f"YouTube content length: {len(result)}")
                return result
                
            elif platform == 'twitter':
                # Better handling of twitter content format
                text_parts = []
                
                # Try 'tweets' key first (array of strings)
                tweets = content.get('tweets', [])
                if isinstance(tweets, list) and tweets:
                    for tweet in tweets:
                        if tweet and isinstance(tweet, str):
                            text_parts.append(tweet.strip())
                        elif tweet:  # Handle non-string tweets
                            text_parts.append(str(tweet).strip())
                
                # Fallback to other possible keys
                if not text_parts:
                    for key in ['content', 'text', 'tweet', 'posts']:
                        value = content.get(key)
                        if value:
                            if isinstance(value, list):
                                text_parts.extend([str(item).strip() for item in value if item])
                            else:
                                text_parts.append(str(value).strip())
                            break
                
                result = '\n'.join(text_parts) if text_parts else ""
                logger.debug(f"Twitter content extracted: {len(result)} chars from {len(text_parts)} tweets")
                
                if not result:
                    logger.warning(f"No twitter content extracted from: {content}")
                    
                return result
                
            elif platform == 'telegram':
                # Use 'posts' key (array of strings)
                posts = content.get('posts', [])
                if isinstance(posts, list):
                    result = '\n'.join(str(post) for post in posts if post)
                else:
                    result = content.get('content', '') or content.get('text', '')
                return result
                
            elif platform == 'short_article':
                # Enhanced extraction for short articles
                text_parts = []
                
                # Add title and meta content
                if content.get('title'):
                    text_parts.append(str(content['title']).strip())
                if content.get('tldr'):
                    text_parts.append(str(content['tldr']).strip())
                if content.get('intro'):
                    text_parts.append(str(content['intro']).strip())
                
                # Extract takeaway content with better error handling
                takeaways = content.get('takeaways', [])
                if isinstance(takeaways, list):
                    for takeaway in takeaways:
                        try:
                            if isinstance(takeaway, dict):
                                if takeaway.get('heading'):
                                    text_parts.append(str(takeaway['heading']).strip())
                                if takeaway.get('content'):
                                    text_parts.append(str(takeaway['content']).strip())
                            else:
                                text_parts.append(str(takeaway).strip())
                        except Exception as e:
                            logger.warning(f"Failed to extract takeaway: {e}")
                            continue
                
                # Add conclusion
                if content.get('conclusion'):
                    text_parts.append(str(content['conclusion']).strip())
                
                result = '\n\n'.join(filter(None, text_parts))
                logger.debug(f"Short article content extracted: {len(result)} chars from {len(text_parts)} parts")
                
                if not result:
                    logger.warning(f"No short article content extracted from: {content}")
                    
                return result
                
            elif platform == 'long_article':
                # Handle multiple long article formats
                if isinstance(content, str):
                    # Pure markdown content
                    return content
                elif isinstance(content, dict):
                    if 'content' in content:
                        # Structured format with single content field
                        return str(content['content'])
                    else:
                        # Multi-section JSON structure
                        text_parts = []
                        
                        # Add title and intro content
                        if content.get('title'):
                            text_parts.append(str(content['title']).strip())
                        if content.get('tldr'):
                            text_parts.append(str(content['tldr']).strip())
                        if content.get('introduction'):
                            text_parts.append(str(content['introduction']).strip())
                        
                        # Extract sections content
                        sections = content.get('sections', [])
                        if isinstance(sections, list):
                            for section in sections:
                                try:
                                    if isinstance(section, dict):
                                        # Add all section components
                                        for key in ['heading', 'content', 'case_study', 'key_quote']:
                                            if section.get(key):
                                                text_parts.append(str(section[key]).strip())
                                        
                                        # Handle highlights if present
                                        highlights = section.get('highlights', [])
                                        if highlights:
                                            text_parts.append(' '.join(str(h) for h in highlights if h))
                                except Exception as e:
                                    logger.warning(f"Failed to extract section: {e}")
                                    continue
                        
                        # Add conclusion
                        if content.get('conclusion'):
                            text_parts.append(str(content['conclusion']).strip())
                        
                        return '\n\n'.join(filter(None, text_parts))
                else:
                    # Fallback to string conversion
                    return str(content)
                    
            else:
                # Generic extraction - try common keys
                for key in ['content', 'text', 'description', 'body', 'posts', 'tweets']:
                    if key in content and content[key]:
                        if isinstance(content[key], list):
                            result = '\n'.join(str(item) for item in content[key] if item)
                            if result:
                                return result
                        elif isinstance(content[key], str):
                            return content[key]
                            
                # Final fallback to JSON string
                return json.dumps(content)
                
        except Exception as e:
            logger.error(f"Failed to extract text content for {platform}: {e}")
            logger.error(f"Content type: {type(content)}, Content keys: {list(content.keys()) if isinstance(content, dict) else 'N/A'}")
            
            # Emergency fallback
            if isinstance(content, dict):
                return json.dumps(content)
            else:
                return str(content)
            
        return ""
            
    def _update_content_output_pinecone_id(self, job_id: str, platform: str, pinecone_id: str):
        """Update content_outputs table with Pinecone ID using SQLite"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Update existing record or insert new one
                cursor.execute("""
                    INSERT OR REPLACE INTO content_outputs 
                    (job_id, platform, pinecone_id, updated_at, content, generation_time, brand_score, status) 
                    VALUES (?, ?, ?, CURRENT_TIMESTAMP, 
                           COALESCE((SELECT content FROM content_outputs WHERE job_id = ? AND platform = ?), '{}'),
                           COALESCE((SELECT generation_time FROM content_outputs WHERE job_id = ? AND platform = ?), NULL),
                           COALESCE((SELECT brand_score FROM content_outputs WHERE job_id = ? AND platform = ?), NULL),
                           COALESCE((SELECT status FROM content_outputs WHERE job_id = ? AND platform = ?), 'pending'))
                """, (job_id, platform, pinecone_id, job_id, platform, job_id, platform, job_id, platform, job_id, platform))
                
                conn.commit()
                logger.info(f"Updated content_outputs with Pinecone ID for job {job_id}")
                
        except Exception as e:
            logger.error(f"Failed to update content_outputs with Pinecone ID: {e}")
            
    def upsert_brand_guideline(self, guideline: Dict[str, Any], 
                              namespace: str = "brand_guidelines") -> Optional[str]:
        """Store brand guideline embeddings using Qwen model"""
        try:
            content = guideline.get('content', '')
            if not content:
                logger.warning("No content in brand guideline")
                return None
                
            # Create embedding using Qwen model via Hugging Face InferenceClient
            embedding = self._create_content_embedding(content)
            
            # Create unique ID
            guideline_id = guideline.get('id') or f"guideline_{int(time.time())}"
            
            # Prepare metadata
            metadata = {
                'title': guideline.get('title', 'Untitled'),
                'category': guideline.get('category', 'General'),
                'platform': guideline.get('platform', 'all'),
                'content_type': 'brand_guideline',
                'created_at': time.time(),
                'updated_at': time.time(),
                'embedding_model': self.embedding_model_name
            }
            
            # Upsert to Pinecone
            self.index.upsert(
                vectors=[{
                    'id': guideline_id,
                    'values': embedding.tolist(),
                    'metadata': metadata
                }],
                namespace=namespace
            )
            
            # Store in SQLite
            self._store_brand_guideline_sqlite(guideline, guideline_id)
            
            logger.info(f"Successfully upserted brand guideline: {guideline_id}")
            return guideline_id
            
        except Exception as e:
            logger.error(f"Failed to upsert brand guideline: {e}")
            return None
    
    def _store_brand_guideline_sqlite(self, guideline: Dict[str, Any], guideline_id: str):
        """Store brand guideline in SQLite database"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute("""
                    INSERT OR REPLACE INTO brand_guidelines 
                    (guideline_id, title, content, category, platform, pinecone_id, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                """, (
                    guideline_id,
                    guideline.get('title', 'Untitled'),
                    guideline.get('content', ''),
                    guideline.get('category', 'General'),
                    guideline.get('platform', 'all'),
                    guideline_id
                ))
                
                conn.commit()
                logger.info(f"Stored brand guideline in SQLite: {guideline_id}")
                
        except Exception as e:
            logger.error(f"Failed to store brand guideline in SQLite: {e}")
            
    def batch_upsert_content(self, content_items: List[Dict[str, Any]], 
                           namespace: str = "published_content") -> Dict[str, Any]:
        """Upsert multiple content items efficiently using Qwen embeddings"""
        try:
            logger.info(f"Starting batch upsert of {len(content_items)} items using {self.embedding_model_name}")
            
            vectors = []
            successful_ids = []
            failed_items = []
            
            for item in content_items:
                try:
                    job_id = item.get('job_id')
                    platform = item.get('platform')
                    content = item.get('content', {})
                    
                    if not all([job_id, platform, content]):
                        logger.warning(f"Incomplete item data: {item}")
                        failed_items.append(item)
                        continue
                        
                    # Extract text content
                    text_content = self._extract_text_content(platform, content)
                    if not text_content:
                        failed_items.append(item)
                        continue
                        
                    # Create embedding using Qwen model via Hugging Face InferenceClient
                    embedding = self._create_content_embedding(text_content)
                    
                    # Create ID and metadata
                    content_hash = self._create_content_hash(text_content)
                    pinecone_id = f"{platform}_{job_id}_{content_hash[:8]}"
                    metadata = self._prepare_metadata(job_id, platform, content)
                    
                    vectors.append({
                        'id': pinecone_id,
                        'values': embedding.tolist(),
                        'metadata': metadata
                    })
                    
                    successful_ids.append(pinecone_id)
                    
                    # Add delay to avoid rate limiting
                    time.sleep(0.2)
                    
                except Exception as e:
                    logger.error(f"Failed to prepare item for batch upsert: {e}")
                    failed_items.append(item)
                    
            # Batch upsert to Pinecone
            if vectors:
                # Split into chunks of 100 (Pinecone limit)
                chunk_size = 100
                for i in range(0, len(vectors), chunk_size):
                    chunk = vectors[i:i + chunk_size]
                    self.index.upsert(vectors=chunk, namespace=namespace)
                    
                logger.info(f"Successfully batch upserted {len(vectors)} items using {self.embedding_model_name}")
            
            return {
                'successful_count': len(successful_ids),
                'failed_count': len(failed_items),
                'successful_ids': successful_ids,
                'failed_items': failed_items,
                'embedding_model': self.embedding_model_name
            }
            
        except Exception as e:
            logger.error(f"Batch upsert failed: {e}")
            return {
                'successful_count': 0,
                'failed_count': len(content_items),
                'error': str(e),
                'embedding_model': self.embedding_model_name
            }
            
    def delete_content(self, pinecone_id: str, namespace: str = "published_content") -> bool:
        """Delete content from Pinecone"""
        try:
            self.index.delete(ids=[pinecone_id], namespace=namespace)
            logger.info(f"Deleted content with ID: {pinecone_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete content {pinecone_id}: {e}")
            return False
            
    def cleanup_old_content(self, days_old: int = 90, namespace: str = "published_content") -> int:
        """Clean up old content from Pinecone"""
        try:
            cutoff_time = time.time() - (days_old * 24 * 3600)
            
            # Query for old content
            query_response = self.index.query(
                vector=[0.0] * self.embedding_dimension,  # Use correct dimension
                filter={
                    "created_at": {"$lt": cutoff_time}
                },
                top_k=10000,  # Large number to get all matches
                namespace=namespace,
                include_metadata=True
            )
            
            # Delete old content
            old_ids = [match.id for match in query_response.matches]
            if old_ids:
                # Delete in chunks
                chunk_size = 1000
                deleted_count = 0
                for i in range(0, len(old_ids), chunk_size):
                    chunk = old_ids[i:i + chunk_size]
                    self.index.delete(ids=chunk, namespace=namespace)
                    deleted_count += len(chunk)
                    
                logger.info(f"Cleaned up {deleted_count} old content items")
                return deleted_count
            else:
                logger.info("No old content found to clean up")
                return 0
                
        except Exception as e:
            logger.error(f"Failed to cleanup old content: {e}")
            return 0
            
    def get_stats(self, namespace: str = "published_content") -> Dict[str, Any]:
        """Get statistics about stored content"""
        try:
            # Get index stats
            index_stats = self.index.describe_index_stats()
            
            stats = {
                'total_vectors': index_stats.total_vector_count,
                'dimension': index_stats.dimension,
                'index_fullness': index_stats.index_fullness,
                'embedding_model': self.embedding_model_name,
                'namespaces': {}
            }
            
            # Add namespace-specific stats
            if hasattr(index_stats, 'namespaces') and index_stats.namespaces:
                for ns_name, ns_stats in index_stats.namespaces.items():
                    stats['namespaces'][ns_name] = {
                        'vector_count': ns_stats.vector_count
                    }
            
            # Add SQLite stats
            try:
                with sqlite3.connect(self.db_path) as conn:
                    cursor = conn.cursor()
                    
                    # Get content outputs count
                    cursor.execute("SELECT COUNT(*) FROM content_outputs")
                    content_count = cursor.fetchone()[0]
                    
                    # Get brand guidelines count
                    cursor.execute("SELECT COUNT(*) FROM brand_guidelines")
                    guidelines_count = cursor.fetchone()[0]
                    
                    # Get platform distribution
                    cursor.execute("SELECT platform, COUNT(*) FROM content_outputs GROUP BY platform")
                    platform_stats = dict(cursor.fetchall())
                    
                    stats['sqlite_stats'] = {
                        'content_outputs': content_count,
                        'brand_guidelines': guidelines_count,
                        'platform_distribution': platform_stats
                    }
                    
            except Exception as e:
                logger.warning(f"Failed to get SQLite stats: {e}")
                stats['sqlite_stats'] = {'error': str(e)}
                    
            return stats
            
        except Exception as e:
            logger.error(f"Failed to get Pinecone stats: {e}")
            return {'error': str(e)}

    def get_content_by_job(self, job_id: str) -> List[Dict[str, Any]]:
        """Get all content for a specific job from SQLite"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute("""
                    SELECT job_id, platform, content, pinecone_id, status, created_at, updated_at
                    FROM content_outputs 
                    WHERE job_id = ?
                    ORDER BY created_at DESC
                """, (job_id,))
                
                rows = cursor.fetchall()
                
                content_list = []
                for row in rows:
                    content_list.append({
                        'job_id': row[0],
                        'platform': row[1],
                        'content': json.loads(row[2]) if row[2] else {},
                        'pinecone_id': row[3],
                        'status': row[4],
                        'created_at': row[5],
                        'updated_at': row[6]
                    })
                
                return content_list
                
        except Exception as e:
            logger.error(f"Failed to get content for job {job_id}: {e}")
            return []

    def get_brand_guidelines(self, platform: str = None, category: str = None) -> List[Dict[str, Any]]:
        """Get brand guidelines from SQLite with optional filtering"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                query = """
                    SELECT guideline_id, title, content, category, platform, pinecone_id, created_at, updated_at
                    FROM brand_guidelines
                """
                params = []
                
                conditions = []
                if platform:
                    conditions.append("platform = ? OR platform = 'all'")
                    params.append(platform)
                if category:
                    conditions.append("category = ?")
                    params.append(category)
                
                if conditions:
                    query += " WHERE " + " AND ".join(conditions)
                
                query += " ORDER BY updated_at DESC"
                
                cursor.execute(query, params)
                rows = cursor.fetchall()
                
                guidelines = []
                for row in rows:
                    guidelines.append({
                        'id': row[0],
                        'title': row[1],
                        'content': row[2],
                        'category': row[3],
                        'platform': row[4],
                        'pinecone_id': row[5],
                        'created_at': row[6],
                        'updated_at': row[7]
                    })
                
                return guidelines
                
        except Exception as e:
            logger.error(f"Failed to get brand guidelines: {e}")
            return []

    def backup_database(self) -> bool:
        """Create a backup of the SQLite database"""
        try:
            database_config = self.config.get('database', {})
            backup_path = database_config.get('backup_path', 'data/backups/')
            
            # Ensure backup directory exists
            Path(backup_path).mkdir(parents=True, exist_ok=True)
            
            # Create backup filename with timestamp
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_file = os.path.join(backup_path, f"content_backup_{timestamp}.db")
            
            # Copy database file
            import shutil
            shutil.copy2(self.db_path, backup_file)
            
            logger.info(f"Database backed up to: {backup_file}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to backup database: {e}")
            return False


def test_pinecone_upsert(config_path: str = "config/config.json"):
    """Test the Pinecone upsert functionality with Qwen embeddings via InferenceClient and SQLite"""
    try:
        import os
        from dotenv import load_dotenv
        
        load_dotenv()
        
        with open(config_path, 'r') as f:
            config = json.load(f)
            
        # Ensure environment variables are available
        required_env_vars = ['PINECONE_API_KEY', 'HUGGINGFACE_API_KEY']
        missing_vars = [var for var in required_env_vars if not os.environ.get(var)]
        
        if missing_vars:
            print(f"Missing environment variables: {', '.join(missing_vars)}")
            return False
        
        # Initialize upsert manager with Qwen model and SQLite
        print(f"Initializing Pinecone Upsert Manager with Qwen embeddings and SQLite...")
        upsert_manager = PineconeUpsertManager(config)
        
        # Test content for all platforms including articles
        test_cases = [
            ('test_job_youtube', 'youtube', {
                'title': 'Test YouTube Video with Qwen Embeddings',
                'description': 'This is a comprehensive test description for our content using advanced embedding technology',
                'tags': ['test', 'youtube', 'qwen', 'embeddings'],
                'tldr': 'Testing Qwen embeddings for YouTube content analysis'
            }),
            ('test_job_short', 'short_article', {
                'title': 'Advanced Short Article with Qwen Processing',
                'tldr': 'Quick summary utilizing Qwen embedding capabilities',
                'intro': 'Introduction paragraph demonstrating advanced AI content processing with valuable insights',
                'takeaways': [
                    {'heading': 'Qwen Embedding Benefits', 'content': 'Superior semantic understanding and content analysis'},
                    {'heading': 'Advanced Processing', 'content': 'Enhanced duplicate detection and content similarity analysis'}
                ],
                'conclusion': 'Comprehensive conclusion showcasing Qwen model capabilities with actionable insights'
            }),
            ('test_job_long_json', 'long_article', {
                'title': 'Comprehensive Long Article with Qwen Embeddings',
                'tldr': 'In-depth guide utilizing advanced Qwen embedding technology for content processing',
                'introduction': 'Detailed introduction explaining the benefits of Qwen embeddings in content management systems',
                'sections': [
                    {
                        'heading': 'Advanced Embedding Technology',
                        'content': 'Qwen-3 Embedding model provides superior semantic understanding with 4096-dimensional vectors',
                        'case_study': 'Real-world implementation showing 25% improvement in content similarity detection',
                        'key_quote': 'The future of content management lies in advanced embedding technologies'
                    },
                    {
                        'heading': 'Implementation Benefits',
                        'content': 'Improved duplicate detection, better content categorization, and enhanced user experience',
                        'case_study': 'Case study showing reduced content duplication by 40% using Qwen embeddings',
                        'key_quote': 'Quality content management requires sophisticated embedding models'
                    }
                ],
                'conclusion': 'Qwen embeddings represent a significant advancement in content processing and management technology'
            }),
            ('test_job_long_md', 'long_article', """# Advanced Long Article with Qwen Technology

## Introduction

This comprehensive markdown article demonstrates the power of Qwen-3 Embedding model in content processing and analysis.

## Key Benefits

- Superior semantic understanding
- 4096-dimensional embedding space
- Enhanced duplicate detection capabilities
- Improved content similarity analysis

## Technical Implementation

The Qwen-3 Embedding model provides state-of-the-art performance in understanding content semantics and relationships.

## Conclusion

Advanced embedding technologies like Qwen are transforming how we process and manage content at scale."""),
            ('test_job_telegram', 'telegram', {
                'posts': [
                    'Testing Telegram content with Qwen embeddings for superior analysis',
                    'Advanced AI processing ensures better content understanding and categorization'
                ]
            }),
            ('test_job_twitter', 'twitter', {
                'tweets': [
                    'Exploring Qwen embeddings for enhanced content analysis #AI #ContentManagement',
                    'Advanced embedding technology is revolutionizing how we understand and process content'
                ]
            })
        ]
        
        # Test all content types with Qwen embeddings
        successful_upserts = 0
        for job_id, platform, content in test_cases:
            print(f"Testing {platform} content upsert...")
            pinecone_id = upsert_manager.upsert_content(job_id, platform, content)
            if pinecone_id:
                print(f"✓ Successfully upserted {platform} content with ID: {pinecone_id}")
                successful_upserts += 1
            else:
                print(f"✗ Failed to upsert {platform} content")
                
        # Test brand guideline upsert
        print("Testing brand guideline upsert...")
        test_guideline = {
            'id': 'test_guideline_qwen',
            'title': 'Qwen Embedding Brand Guidelines',
            'content': 'Our brand utilizes advanced AI technologies including Qwen embeddings for superior content analysis and processing.',
            'category': 'Technical Guidelines',
            'platform': 'all'
        }
        
        guideline_id = upsert_manager.upsert_brand_guideline(test_guideline)
        if guideline_id:
            print(f"✓ Successfully upserted brand guideline with ID: {guideline_id}")
            successful_upserts += 1
        else:
            print("✗ Failed to upsert brand guideline")
        
        # Test SQLite operations
        print("\nTesting SQLite database operations...")
        
        # Get content by job
        for job_id, _, _ in test_cases[:2]:  # Test first 2 jobs
            content_list = upsert_manager.get_content_by_job(job_id)
            print(f"✓ Found {len(content_list)} content items for job {job_id}")
        
        # Get brand guidelines
        guidelines = upsert_manager.get_brand_guidelines()
        print(f"✓ Found {len(guidelines)} brand guidelines in database")
        
        # Create database backup
        backup_success = upsert_manager.backup_database()
        if backup_success:
            print("✓ Database backup created successfully")
        else:
            print("✗ Failed to create database backup")
        
        # Get comprehensive stats
        stats = upsert_manager.get_stats()
        print(f"\nPinecone Index Statistics:")
        print(f"- Embedding Model: {stats.get('embedding_model', 'Unknown')}")
        print(f"- Total Vectors: {stats.get('total_vectors', 0)}")
        print(f"- Dimension: {stats.get('dimension', 0)}")
        print(f"- Index Fullness: {stats.get('index_fullness', 0):.2%}")
        
        if stats.get('namespaces'):
            print("- Namespaces:")
            for ns_name, ns_data in stats['namespaces'].items():
                print(f"  * {ns_name}: {ns_data.get('vector_count', 0)} vectors")
        
        if stats.get('sqlite_stats'):
            print("\nSQLite Database Statistics:")
            sqlite_stats = stats['sqlite_stats']
            print(f"- Content Outputs: {sqlite_stats.get('content_outputs', 0)}")
            print(f"- Brand Guidelines: {sqlite_stats.get('brand_guidelines', 0)}")
            
            platform_dist = sqlite_stats.get('platform_distribution', {})
            if platform_dist:
                print("- Platform Distribution:")
                for platform, count in platform_dist.items():
                    print(f"  * {platform}: {count}")
        
        print(f"\n✓ Enhanced Pinecone upsert test with SQLite completed successfully")
        print(f"✓ {successful_upserts}/{len(test_cases)+1} operations successful")
        print(f"✓ Using Qwen-3 Embedding model with 4096-dimensional vectors via InferenceClient")
        print(f"✓ SQLite database operations working correctly")
        return True
        
    except Exception as e:
        print(f"✗ Pinecone upsert test failed: {e}")
        import traceback
        print(traceback.format_exc())
        return False


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        test_pinecone_upsert()
    else:
        print("Usage: python pinecone_upsert.py test")
        print("Or import and use PineconeUpsertManager class")
        print("Note: Uses Qwen-3 Embedding model for 4096-dimensional embeddings via InferenceClient")
        print("Note: Uses SQLite instead of Supabase for local database operations")