#!/usr/bin/env python3
"""
Duplicate Content Detection using embeddings and Pinecone similarity search
Prevents publishing semantically similar content across platforms
UPDATED: Using SQLite instead of Supabase
FIXED: Using huggingface_hub.InferenceClient with Nebius instead of direct HTTP requests
UPDATED: Removed duplication score storage in database - only performs validation
"""
import os
import json
import logging
import time
import hashlib
import sqlite3
import numpy as np
from typing import Dict, Any, Optional, List, Tuple
from contextlib import contextmanager
from pinecone import Pinecone, ServerlessSpec
from datetime import datetime, timedelta
from huggingface_hub import InferenceClient

logger = logging.getLogger(__name__)

class DuplicateChecker:
    def __init__(self, config: Dict[str, Any]):
        """Initialize the duplicate checker with embeddings and Pinecone"""
        self.config = config
        
        # Get duplicate detection config with defaults
        duplicate_detection = config.get('duplicate_detection', {})
        self.similarity_threshold = duplicate_detection.get('similarity_threshold', 0.85)
        self.time_window_days = duplicate_detection.get('time_window_days', 30)
        self.embedding_model_name = duplicate_detection.get('embedding_model', 'Qwen/Qwen3-Embedding-8B')
        
        # FIXED: Use Hugging Face InferenceClient with Nebius
        hf_api_key = os.environ.get('HUGGINGFACE_API_KEY')
        if not hf_api_key:
            raise ValueError("HUGGINGFACE_API_KEY not found in environment variables")
        
        self.hf_client = InferenceClient(
            model=self.embedding_model_name,
            provider="nebius",
            api_key=hf_api_key
        )
        
        # Set dimension based on model (Qwen3-Embedding-8B uses 4096 dimensions)
        self.embedding_dimension = 4096
        
        # Initialize components
        self._setup_pinecone()
        self._setup_database()

    def _setup_pinecone(self):
        """Setup Pinecone with proper index creation and error handling"""
        try:
            # Read API key from environment
            api_key = os.environ.get('PINECONE_API_KEY')
            if not api_key:
                raise ValueError("PINECONE_API_KEY not found in environment variables")

            self.pc = Pinecone(api_key=api_key)

            # Get content index name from config with fallback
            pinecone_config = self.config.get('pinecone', {})
            index_name = pinecone_config.get('content_index_name') 
            if not index_name:
                index_name = 'content-embeddings' # Use default
                logger.warning("content_index_name not found in config, using default: content-embeddings")

            # Check existing indexes
            existing_indexes = [idx.name for idx in self.pc.list_indexes()]
            logger.info(f"Existing Pinecone indexes: {existing_indexes}")

            # Create index if it doesn't exist
            if index_name not in existing_indexes:
                logger.info(f"Creating Pinecone content index: {index_name} with dimension {self.embedding_dimension}")
                self.pc.create_index(
                    name=index_name,
                    dimension=self.embedding_dimension,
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
                            break
                    except Exception as e:
                        logger.warning(f"Waiting for index to be ready: {e}")
                    
                    time.sleep(5)
                    wait_time += 5
                    
                if wait_time >= max_wait:
                    raise Exception(f"Index {index_name} did not become ready within {max_wait} seconds")

            # Connect to index
            self.index = self.pc.Index(index_name)
            
            # Verify index stats to ensure it's working
            try:
                stats = self.index.describe_index_stats()
                logger.info(f"Connected to Pinecone content index: {index_name} (dimension: {self.embedding_dimension}, vectors: {stats.total_vector_count})")
            except Exception as e:
                logger.warning(f"Could not get index stats: {e}")
                logger.info(f"Connected to Pinecone content index: {index_name} (dimension: {self.embedding_dimension})")

        except Exception as e:
            logger.error(f"Failed to setup Pinecone: {e}")
            raise

    def _setup_database(self):
        """Initialize SQLite database and create tables if they don't exist"""
        # Get database path from config
        database_config = self.config.get('database', {})
        self.db_path = database_config.get('path', 'data/content.db')
        
        # Ensure directory exists
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        
        # Create tables if they don't exist
        with self._db_connection() as conn:
            cursor = conn.cursor()
            
            # Content outputs table (if not already created by main processor)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS content_outputs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT NOT NULL,
                    platform TEXT NOT NULL CHECK(platform IN ('youtube', 'twitter', 'telegram', 'short_article', 'long_article')),
                    content TEXT NOT NULL,
                    content_hash TEXT,
                    pinecone_id TEXT,
                    brand_score REAL,
                    status TEXT NOT NULL CHECK(status IN ('pending', 'processing', 'completed', 'failed', 'approved', 'partial', 'review_needed')),
                    generation_time REAL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (job_id) REFERENCES jobs(id)
                )
            ''')
            
            # Create index on content_hash for faster duplicate lookups
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_content_hash 
                ON content_outputs(content_hash)
            ''')
            
            # Create index on created_at for time-based queries
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_created_at 
                ON content_outputs(created_at)
            ''')
            
            conn.commit()
            logger.info(f"Duplicate checker database initialized at {self.db_path}")

    @contextmanager
    def _db_connection(self):
        """Thread-safe database connection context manager"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Enable dict-like access
        try:
            yield conn
        finally:
            conn.close()

    def _create_content_hash(self, content: str) -> str:
        """Create a hash for exact duplicate detection"""
        clean_content = content.strip().lower()
        return hashlib.sha256(clean_content.encode()).hexdigest()

    def _create_content_embedding(self, content: str, retries: int = 3) -> Optional[np.ndarray]:
        """Create embedding for semantic similarity detection using Hugging Face InferenceClient with Nebius"""
        try:
            clean_content = content.strip()
            if not clean_content:
                raise ValueError("Empty content provided")

            # Truncate very long content to avoid API limits
            if len(clean_content) > 8000:
                clean_content = clean_content[:8000] + "..."
                logger.warning("Content truncated for embedding generation")

            # FIXED: Use InferenceClient.feature_extraction instead of HTTP requests
            for attempt in range(retries):
                try:
                    # Get token-level embeddings
                    token_embeddings = self.hf_client.feature_extraction(clean_content)
                    
                    # Convert to NumPy array
                    token_embeddings = np.array(token_embeddings)
                    
                    # Average over tokens to get single 4096-d vector
                    embedding = token_embeddings.mean(axis=0)

                    # Validate embedding dimension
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

                    logger.debug(f"Created embedding of dimension {len(embedding)}")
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
            return None

    def _search_similar_content(self, embedding: np.ndarray, platform: str = None, top_k: int = 10) -> List[Dict[str, Any]]:
        """Search for similar content in Pinecone with improved error handling"""
        try:
            if embedding is None or len(embedding) == 0:
                logger.error("Invalid embedding provided for search")
                return []

            # Build filter for platform and time window
            filter_dict = {}

            # Time window filter
            cutoff_time = time.time() - (self.time_window_days * 24 * 3600)
            filter_dict["created_at"] = {"$gte": cutoff_time}

            # Platform filter (optional)
            if platform:
                filter_dict["platform"] = {"$eq": platform}

            # Query Pinecone
            query_response = self.index.query(
                vector=embedding.tolist(),
                top_k=top_k,
                namespace="published_content",
                filter=filter_dict,
                include_metadata=True,
                include_values=False
            )

            similar_items = []
            for match in query_response.matches:
                similar_items.append({
                    'id': match.id,
                    'score': float(match.score),  # Ensure score is float
                    'metadata': match.metadata or {}
                })

            logger.debug(f"Found {len(similar_items)} similar items")
            return similar_items

        except Exception as e:
            logger.error(f"Failed to search similar content: {e}")
            return []

    def _check_exact_duplicates(self, content_hash: str) -> List[Dict[str, Any]]:
        """Check for exact duplicates in the SQLite database"""
        try:
            cutoff_date = datetime.now() - timedelta(days=self.time_window_days)
            
            with self._db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT * FROM content_outputs 
                    WHERE content_hash = ? AND created_at >= ?
                    ORDER BY created_at DESC
                ''', (content_hash, cutoff_date.isoformat()))
                
                rows = cursor.fetchall()
                
                duplicates = []
                for row in rows:
                    duplicates.append({
                        'id': row['id'],
                        'job_id': row['job_id'],
                        'platform': row['platform'],
                        'created_at': row['created_at'],
                        'status': row['status']
                    })
                
                return duplicates

        except Exception as e:
            logger.error(f"Failed to check exact duplicates: {e}")
            return []

    def _analyze_duplicate_risk(self, similar_items: List[Dict[str, Any]], exact_duplicates: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze the risk level of duplicate content"""
        try:
            # Check for exact duplicates
            if exact_duplicates:
                return {
                    'risk_level': 'high',
                    'risk_score': 1.0,
                    'reason': 'exact_duplicate',
                    'duplicate_count': len(exact_duplicates),
                    'similar_content': exact_duplicates
                }

            # Check semantic similarity
            if not similar_items:
                return {
                    'risk_level': 'low',
                    'risk_score': 0.0,
                    'reason': 'no_similar_content',
                    'duplicate_count': 0,
                    'similar_content': []
                }

            # Analyze similarity scores
            scores = [item['score'] for item in similar_items if 'score' in item]
            if not scores:
                return {
                    'risk_level': 'low',
                    'risk_score': 0.0,
                    'reason': 'no_valid_scores',
                    'duplicate_count': 0,
                    'similar_content': []
                }

            max_similarity = max(scores)
            high_similarity_count = len([score for score in scores if score >= self.similarity_threshold])

            if max_similarity >= 0.95:
                risk_level = 'high'
                risk_score = max_similarity
                reason = 'very_high_similarity'
            elif max_similarity >= self.similarity_threshold:
                risk_level = 'medium'
                risk_score = max_similarity
                reason = 'high_similarity'
            elif max_similarity >= 0.70:
                risk_level = 'low'
                risk_score = max_similarity
                reason = 'moderate_similarity'
            else:
                risk_level = 'low'
                risk_score = max_similarity
                reason = 'low_similarity'

            return {
                'risk_level': risk_level,
                'risk_score': risk_score,
                'reason': reason,
                'max_similarity': max_similarity,
                'high_similarity_count': high_similarity_count,
                'duplicate_count': 0,
                'similar_content': similar_items[:3]  # Top 3 most similar
            }

        except Exception as e:
            logger.error(f"Failed to analyze duplicate risk: {e}")
            return {
                'risk_level': 'error',
                'risk_score': 0.0,
                'reason': f'analysis_error: {str(e)}',
                'duplicate_count': 0,
                'similar_content': []
            }

    def check_for_duplicates(self, content: str, platform: str, job_id: Optional[str] = None) -> Dict[str, Any]:
        """Main method to check for duplicate content - NO DATABASE STORAGE"""
        try:
            logger.info(f"Checking for duplicates in {platform} content for job {job_id}")
            check_start = time.time()

            # Create content hash for exact duplicate detection
            content_hash = self._create_content_hash(content)

            # Create embedding for semantic similarity
            content_embedding = self._create_content_embedding(content)

            if content_embedding is None:
                logger.error("Failed to create content embedding")
                return {
                    'job_id': job_id,
                    'platform': platform,
                    'content_hash': content_hash,
                    'is_duplicate': False,
                    'risk_analysis': {
                        'risk_level': 'error',
                        'risk_score': 0.0,
                        'reason': 'embedding_failed'
                    },
                    'error_message': 'Failed to create content embedding',
                    'check_timestamp': time.time()
                }

            # Check for exact duplicates
            exact_duplicates = self._check_exact_duplicates(content_hash)

            # Search for similar content
            similar_items = self._search_similar_content(content_embedding, platform)

            # Analyze duplicate risk
            risk_analysis = self._analyze_duplicate_risk(similar_items, exact_duplicates)

            # Compile duplicate check result
            duplicate_result = {
                'job_id': job_id,
                'platform': platform,
                'content_hash': content_hash,
                'is_duplicate': len(exact_duplicates) > 0,
                'risk_analysis': risk_analysis,
                'check_timestamp': time.time(),
                'processing_time': time.time() - check_start,
                'recommendations': self._generate_recommendations(risk_analysis)
            }

            logger.info(f"Duplicate check completed: {risk_analysis['risk_level']} risk (score: {risk_analysis['risk_score']:.3f})")

            # REMOVED: No longer storing duplication score in database
            # The duplicate check result is returned for validation purposes only

            return duplicate_result

        except Exception as e:
            logger.error(f"Duplicate check failed: {e}")
            return {
                'job_id': job_id,
                'platform': platform,
                'is_duplicate': False,
                'risk_analysis': {
                    'risk_level': 'error',
                    'risk_score': 0.0,
                    'reason': str(e)
                },
                'error_message': str(e),
                'check_timestamp': time.time()
            }

    def _generate_recommendations(self, risk_analysis: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on duplicate risk analysis"""
        recommendations = []
        risk_level = risk_analysis.get('risk_level', 'unknown')
        reason = risk_analysis.get('reason', '')

        if risk_level == 'high':
            if reason == 'exact_duplicate':
                recommendations.append("CRITICAL: Exact duplicate detected - DO NOT PUBLISH")
                recommendations.append("Consider creating entirely new content")
            else:
                recommendations.append("HIGH RISK: Very similar content exists")
                recommendations.append("Significantly modify content before publishing")
                recommendations.append("Add unique insights or perspectives")
        elif risk_level == 'medium':
            recommendations.append("MEDIUM RISK: Similar content found")
            recommendations.append("Consider adding unique elements or angles")
            recommendations.append("Modify key phrases and examples")
            recommendations.append("Wait longer before publishing similar content")
        elif risk_level == 'low':
            if reason == 'moderate_similarity':
                recommendations.append("Low risk of duplication")
                recommendations.append("Consider minor modifications for variety")
            else:
                recommendations.append("Content appears unique - safe to publish")
        else:
            recommendations.append("Unable to assess duplication risk")
            recommendations.append("Manual review recommended")

        return recommendations

    def batch_check_duplicates(self, content_items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Check multiple content items for duplicates efficiently"""
        try:
            logger.info(f"Starting batch duplicate check of {len(content_items)} items")
            results = []

            for item in content_items:
                content = item.get('content', '')
                platform = item.get('platform', 'unknown')
                job_id = item.get('job_id')

                if content:
                    result = self.check_for_duplicates(content, platform, job_id)
                    results.append(result)
                    # Add small delay to avoid rate limiting
                    time.sleep(0.1)
                else:
                    logger.warning(f"Skipping empty content for job {job_id}")

            logger.info(f"Completed batch duplicate check: {len(results)} results")
            return results

        except Exception as e:
            logger.error(f"Batch duplicate check failed: {e}")
            return []

    def get_duplicate_stats(self) -> Dict[str, Any]:
        """Get duplicate detection statistics - NOTE: No longer tracks scores in database"""
        try:
            # Since we no longer store duplication scores, return basic stats
            with self._db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT platform, COUNT(*) FROM content_outputs GROUP BY platform')
                platform_counts = {row[0]: row[1] for row in cursor.fetchall()}
                
                cursor.execute('SELECT COUNT(*) FROM content_outputs')
                total_records = cursor.fetchone()[0]

            stats = {
                'total_records': total_records,
                'by_platform': platform_counts,
                'note': 'Duplication scores no longer stored in database - validation only',
                'database_type': 'sqlite',
                'database_path': self.db_path
            }

            return stats

        except Exception as e:
            logger.error(f"Failed to get duplicate stats: {e}")
            return {'error': str(e)}

    def cleanup_old_records(self, days: int = 90) -> int:
        """Clean up old duplicate check records - NOTE: No longer applicable"""
        logger.info("Cleanup not needed - duplication scores are no longer stored in database")
        return 0


def test_duplicate_checker(config_path: str = "config/config.json"):
    """Test the duplicate checker functionality with SQLite"""
    try:
        import os
        from dotenv import load_dotenv

        load_dotenv()

        # Try to load config file
        try:
            with open(config_path, 'r') as f:
                config = json.load(f)
        except FileNotFoundError:
            print(f"Config file {config_path} not found, using minimal config")
            config = {
                'pinecone': {'content_index_name': 'content-embeddings'},
                'duplicate_detection': {'similarity_threshold': 0.85, 'time_window_days': 30},
                'database': {
                    'path': 'data/content.db'
                }
            }

        # Ensure required environment variables are set
        required_env_vars = ['PINECONE_API_KEY', 'HUGGINGFACE_API_KEY']
        missing_vars = [var for var in required_env_vars if not os.environ.get(var)]

        if missing_vars:
            print(f"Missing environment variables: {', '.join(missing_vars)}")
            return False

        # Initialize duplicate checker
        print("Initializing Duplicate Checker with SQLite...")
        duplicate_checker = DuplicateChecker(config)

        # Test duplicate detection
        test_content = "Learn how to improve your productivity with these valuable insights and helpful tips."
        print(f"Testing duplicate check with content: {test_content[:50]}...")
        
        result = duplicate_checker.check_for_duplicates(test_content, "youtube", "test-job-123")

        print(f"Duplicate Check Result: {json.dumps(result, indent=2, default=str)}")
        print("Duplicate checker test completed successfully using SQLite - NO database storage performed")

        return True

    except Exception as e:
        print(f"Duplicate checker test failed: {e}")
        import traceback
        print(traceback.format_exc())
        return False


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "test":
        test_duplicate_checker()
    else:
        print("Usage: python duplicate_check.py test")
        print("Or import and use DuplicateChecker class")
        print("Note: Uses Qwen-3 Embedding model via InferenceClient with Nebius")
        print("Note: Now uses SQLite instead of Supabase")
        print("Note: Duplication scores are no longer stored in database")