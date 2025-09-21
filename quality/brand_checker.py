#!/usr/bin/env python3
"""
Brand Voice Validation using Qwen3-Embedding-8B embeddings and Pinecone similarity search
Ensures generated content aligns with established brand guidelines
UPDATED: Using SQLite instead of Supabase
FIXED: Using huggingface_hub.InferenceClient with Nebius instead of direct HTTP requests
"""
import os
import json
import logging
import time
import sqlite3
import numpy as np
from typing import Dict, Any, Optional, List, Tuple
from contextlib import contextmanager
from pinecone import Pinecone, ServerlessSpec
from huggingface_hub import InferenceClient

logger = logging.getLogger(__name__)

class BrandChecker:
    def __init__(self, config: Dict[str, Any]):
        """Initialize the brand checker with embeddings and Pinecone"""
        self.config = config
        
        # Get brand validation config with defaults
        brand_validation = config.get('brand_validation', {})
        self.min_similarity_score = brand_validation.get('min_similarity_score', 0.7)
        self.embedding_model_name = brand_validation.get('embedding_model', 'Qwen/Qwen3-Embedding-8B')
        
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
            
            # Get brand index name from config with fallback
            pinecone_config = self.config.get('pinecone', {})
            if not pinecone_config:
                raise ValueError("pinecone configuration section not found in config")
    
            index_name = pinecone_config.get('brand_index_name') 
            if not index_name:
                index_name = 'brand-embeddings' # Use default
                logger.warning("brand_index_name not found in config, using default: brand-embeddings")
            
            # Check existing indexes
            existing_indexes = [idx.name for idx in self.pc.list_indexes()]
            logger.info(f"Existing Pinecone indexes: {existing_indexes}")
            
            # Create index if it doesn't exist
            if index_name not in existing_indexes:
                logger.info(f"Creating Pinecone brand index: {index_name} with dimension {self.embedding_dimension}")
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
                logger.info(f"Connected to Pinecone brand index: {index_name} (dimension: {self.embedding_dimension}, vectors: {stats.total_vector_count})")
            except Exception as e:
                logger.warning(f"Could not get index stats: {e}")
                logger.info(f"Connected to Pinecone brand index: {index_name} (dimension: {self.embedding_dimension})")
            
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
        
        # Create tables
        with self._db_connection() as conn:
            cursor = conn.cursor()
            
            # Brand guidelines table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS brand_guidelines (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    category TEXT DEFAULT 'General',
                    platform TEXT DEFAULT 'all',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            conn.commit()
            logger.info(f"Brand guidelines database initialized at {self.db_path}")

    @contextmanager
    def _db_connection(self):
        """Thread-safe database connection context manager"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Enable dict-like access
        try:
            yield conn
        finally:
            conn.close()
            
    def _get_brand_guidelines(self) -> List[Dict[str, Any]]:
        """Retrieve brand guidelines from SQLite database"""
        try:
            with self._db_connection() as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM brand_guidelines ORDER BY created_at DESC')
                rows = cursor.fetchall()
                
                guidelines = []
                for row in rows:
                    guidelines.append({
                        'id': row['id'],
                        'title': row['title'],
                        'content': row['content'],
                        'category': row['category'],
                        'platform': row['platform'],
                        'created_at': row['created_at'],
                        'updated_at': row['updated_at']
                    })
                
                if guidelines:
                    logger.info(f"Retrieved {len(guidelines)} brand guidelines")
                else:
                    logger.warning("No brand guidelines found in database")
                    
                return guidelines
                
        except Exception as e:
            logger.error(f"Failed to retrieve brand guidelines: {e}")
            return []
            
    def _create_content_embedding(self, content: str, retries: int = 3) -> Optional[np.ndarray]:
        """Create embedding for content text using Hugging Face InferenceClient with Nebius"""
        try:
            # Clean and prepare text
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
            
    def _search_similar_content(self, embedding: np.ndarray, 
                              namespace: str = "brand_guidelines", 
                              top_k: int = 5) -> List[Dict[str, Any]]:
        """Search for similar content in Pinecone with error handling"""
        try:
            # Validate embedding
            if embedding is None or len(embedding) == 0:
                logger.error("Invalid embedding provided for search")
                return []
                
            # Query Pinecone with error handling
            query_response = self.index.query(
                vector=embedding.tolist(),
                top_k=top_k,
                namespace=namespace,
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
                
            logger.debug(f"Found {len(similar_items)} similar items in namespace '{namespace}'")
            return similar_items
            
        except Exception as e:
            logger.error(f"Failed to search similar content: {e}")
            return []
            
    def _calculate_brand_alignment(self, content_embedding: np.ndarray) -> Dict[str, Any]:
        """Calculate how well content aligns with brand guidelines"""
        try:
            if content_embedding is None:
                logger.error("No content embedding provided for brand alignment calculation")
                return {
                    'alignment_score': 0.0,
                    'confidence': 'error',
                    'matched_guidelines': [],
                    'recommendations': ['Failed to generate content embedding']
                }
                
            # Search for similar brand guidelines
            similar_guidelines = self._search_similar_content(
                content_embedding, 
                namespace="brand_guidelines",
                top_k=10
            )
            
            if not similar_guidelines:
                logger.warning("No brand guidelines found for comparison")
                return {
                    'alignment_score': 0.0,
                    'confidence': 'low',
                    'matched_guidelines': [],
                    'recommendations': ['No brand guidelines available for comparison']
                }
                
            # Calculate alignment metrics
            scores = [item['score'] for item in similar_guidelines if 'score' in item]
            if not scores:
                logger.warning("No valid similarity scores found")
                return {
                    'alignment_score': 0.0,
                    'confidence': 'low',
                    'matched_guidelines': [],
                    'recommendations': ['No valid similarity scores available']
                }
                
            max_score = max(scores)
            avg_score = sum(scores) / len(scores)
            
            # Determine confidence level
            if max_score >= 0.8:
                confidence = 'high'
            elif max_score >= 0.6:
                confidence = 'medium'
            else:
                confidence = 'low'
                        
            # Create recommendations
            recommendations = []
            if max_score < self.min_similarity_score:
                recommendations.append(f"Content may not align with brand voice (score: {max_score:.2f})")
                recommendations.append("Consider revising to match established brand guidelines")
                
            if avg_score < 0.5:
                recommendations.append("Overall brand alignment is weak across guidelines")
            else:
                recommendations.append("Content shows good alignment with brand guidelines")
                
            # Get top matched guidelines
            matched_guidelines = []
            for item in similar_guidelines[:3]:  # Top 3 matches
                if item.get('metadata'):
                    matched_guidelines.append({
                        'guideline': item['metadata'].get('title', 'Unknown'),
                        'score': item['score'],
                        'category': item['metadata'].get('category', 'General')
                    })
                    
            return {
                'alignment_score': max_score,
                'average_score': avg_score,
                'confidence': confidence,
                'matched_guidelines': matched_guidelines,
                'recommendations': recommendations
            }
            
        except Exception as e:
            logger.error(f"Failed to calculate brand alignment: {e}")
            return {
                'alignment_score': 0.0,
                'confidence': 'error',
                'matched_guidelines': [],
                'recommendations': [f'Error calculating alignment: {str(e)}']
            }
            
    def _check_content_appropriateness(self, content: str, platform: str) -> Dict[str, Any]:
        """Check if content is appropriate for the platform and brand"""
        issues = []
        suggestions = []
        
        try:
            content_lower = content.lower()
            
            # Platform-specific checks
            if platform == 'twitter':
                if len(content) > 280:
                    issues.append("Content exceeds Twitter character limit")
                if '@' in content and not content.startswith('@'):
                    suggestions.append("Consider placing mentions at the beginning")
                    
            elif platform == 'youtube':
                if len(content) < 100:
                    suggestions.append("YouTube descriptions perform better with more detail")
                if 'subscribe' not in content_lower:
                    suggestions.append("Consider adding a subscription call-to-action")
                    
            elif platform == 'telegram':
                if len(content) > 4096:
                    issues.append("Content exceeds Telegram message limit")
                    
            # General brand checks
            inappropriate_words = ['spam', 'clickbait', 'guaranteed', 'instant']
            found_issues = [word for word in inappropriate_words if word in content_lower]
            if found_issues:
                issues.append(f"Contains potentially inappropriate words: {', '.join(found_issues)}")
                
            # Positive signals
            positive_signals = ['learn', 'discover', 'insight', 'valuable', 'helpful']
            positive_count = sum(1 for word in positive_signals if word in content_lower)
            
            appropriateness_score = max(0, 1.0 - (len(issues) * 0.2))
            if positive_count > 0:
                appropriateness_score = min(1.0, appropriateness_score + (positive_count * 0.1))
                
            return {
                'appropriateness_score': appropriateness_score,
                'issues': issues,
                'suggestions': suggestions,
                'positive_signals': positive_count
            }
            
        except Exception as e:
            logger.error(f"Content appropriateness check failed: {e}")
            return {
                'appropriateness_score': 0.5,
                'issues': [f'Check failed: {str(e)}'],
                'suggestions': [],
                'positive_signals': 0
            }
            
    def validate_content(self, content: str, platform: str, 
                        job_id: Optional[str] = None) -> Dict[str, Any]:
        """Main method to validate content against brand guidelines"""
        try:
            logger.info(f"Validating {platform} content for job {job_id}")
            
            validation_start = time.time()
            
            # Create content embedding
            content_embedding = self._create_content_embedding(content)
            
            if content_embedding is None:
                logger.error("Failed to create content embedding")
                return {
                    'job_id': job_id,
                    'platform': platform,
                    'status': 'error',
                    'overall_score': 0.0,
                    'error_message': 'Failed to create content embedding',
                    'validation_timestamp': time.time()
                }
            
            # Calculate brand alignment
            brand_alignment = self._calculate_brand_alignment(content_embedding)
            
            # Check content appropriateness
            appropriateness = self._check_content_appropriateness(content, platform)
            
            # Calculate overall validation score
            overall_score = (
                brand_alignment['alignment_score'] * 0.7 + 
                appropriateness['appropriateness_score'] * 0.3
            )
            
            # Determine validation status
            if overall_score >= self.min_similarity_score:
                status = 'approved'
            elif overall_score >= 0.5:
                status = 'needs_review'
            else:
                status = 'rejected'
                    
            # Compile validation result
            validation_result = {
                'job_id': job_id,
                'platform': platform,
                'status': status,
                'overall_score': overall_score,
                'brand_alignment': brand_alignment,
                'appropriateness': appropriateness,
                'validation_timestamp': time.time(),
                'processing_time': time.time() - validation_start
            }
            
            logger.info(f"Content validation completed: {status} (score: {overall_score:.2f})")
            
            return validation_result
            
        except Exception as e:
            logger.error(f"Content validation failed: {e}")
            return {
                'job_id': job_id,
                'platform': platform,
                'status': 'error',
                'overall_score': 0.0,
                'error_message': str(e),
                'validation_timestamp': time.time()
            }
            
    def batch_validate_content(self, content_items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Validate multiple content items efficiently"""
        try:
            logger.info(f"Starting batch validation of {len(content_items)} items")
            
            results = []
            for item in content_items:
                content = item.get('content', '')
                platform = item.get('platform', 'unknown')
                job_id = item.get('job_id')
                
                if content:
                    result = self.validate_content(content, platform, job_id)
                    results.append(result)
                    # Add small delay to avoid rate limiting
                    time.sleep(0.1)
                else:
                    logger.warning(f"Skipping empty content for job {job_id}")
                    
            logger.info(f"Completed batch validation: {len(results)} results")
            return results
            
        except Exception as e:
            logger.error(f"Batch validation failed: {e}")
            return []
            
    def get_validation_stats(self) -> Dict[str, Any]:
        """Get validation statistics"""
        logger.info("Validation stats requested - returning basic info")
        try:
            # Try to get some basic stats from SQLite
            guidelines = self._get_brand_guidelines()
            return {
                'total_validations': 0, 
                'brand_guidelines_count': len(guidelines),
                'note': 'detailed_stats_available_after_validation_runs',
                'embedding_model': self.embedding_model_name,
                'min_similarity_score': self.min_similarity_score,
                'database_type': 'sqlite',
                'database_path': self.db_path
            }
        except Exception as e:
            logger.error(f"Failed to get validation stats: {e}")
            return {
                'error': str(e),
                'total_validations': 0
            }
            
    def update_brand_guidelines(self, guidelines: List[Dict[str, Any]]) -> bool:
        """Update brand guidelines in the system using InferenceClient"""
        try:
            logger.info(f"Updating {len(guidelines)} brand guidelines")
            
            vectors = []
            successful_embeddings = 0
            
            # First, store guidelines in SQLite database
            with self._db_connection() as conn:
                cursor = conn.cursor()
                
                for guideline in guidelines:
                    # Store in database
                    cursor.execute('''
                        INSERT OR REPLACE INTO brand_guidelines 
                        (title, content, category, platform, updated_at)
                        VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
                    ''', (
                        guideline.get('title', 'Untitled'),
                        guideline.get('content', ''),
                        guideline.get('category', 'General'),
                        guideline.get('platform', 'all')
                    ))
                    
                    # Create embedding for Pinecone
                    content = guideline.get('content', '')
                    if content:
                        embedding = self._create_content_embedding(content)
                        
                        if embedding is not None:
                            # Prepare vector for batch upsert
                            vectors.append({
                                'id': guideline.get('id', f"guideline_{int(time.time())}_{successful_embeddings}"),
                                'values': embedding.tolist(),
                                'metadata': {
                                    'title': guideline.get('title', 'Untitled'),
                                    'category': guideline.get('category', 'General'),
                                    'platform': guideline.get('platform', 'all'),
                                    'updated_at': time.time(),
                                    'embedding_model': self.embedding_model_name
                                }
                            })
                            successful_embeddings += 1
                            
                            # Add delay to avoid rate limiting
                            time.sleep(0.2)
                        else:
                            logger.warning(f"Failed to create embedding for guideline: {guideline.get('title', 'Unknown')}")
                
                conn.commit()
                logger.info(f"Stored {len(guidelines)} guidelines in SQLite database")
            
            # Batch upsert to Pinecone
            if vectors:
                try:
                    # Upsert in batches to avoid limits
                    batch_size = 100
                    for i in range(0, len(vectors), batch_size):
                        batch = vectors[i:i + batch_size]
                        self.index.upsert(vectors=batch, namespace="brand_guidelines")
                        logger.info(f"Upserted batch {i//batch_size + 1}: {len(batch)} vectors")
                        time.sleep(1)  # Small delay between batches
                    
                    logger.info(f"Successfully updated {successful_embeddings} brand guidelines using {self.embedding_model_name}")
                    return True
                except Exception as e:
                    logger.error(f"Failed to upsert brand guidelines to Pinecone: {e}")
                    return False
            else:
                logger.warning("No valid embeddings created for brand guidelines")
                return False
                    
        except Exception as e:
            logger.error(f"Failed to update brand guidelines: {e}")
            return False


def test_brand_checker(config_path: str = "config/config.json"):
    """Test the brand checker functionality with InferenceClient and SQLite"""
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
                'pinecone': {'brand_index_name': 'brand-embeddings'},
                'brand_validation': {
                    'min_similarity_score': 0.7,
                    'embedding_model': 'Qwen/Qwen3-Embedding-8B'
                },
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
            
        # Initialize brand checker
        print("Initializing Brand Checker with InferenceClient and SQLite...")
        brand_checker = BrandChecker(config)
        
        # Test brand guideline storage first
        print("Testing brand guideline update...")
        test_guidelines = [
            {
                'id': 'test_guideline_1',
                'title': 'Brand Voice Guidelines',
                'content': 'Our brand voice is professional, helpful, and educational. We focus on providing valuable insights and actionable advice.',
                'category': 'Voice',
                'platform': 'all'
            },
            {
                'id': 'test_guideline_2',
                'title': 'Content Quality Standards',
                'content': 'All content should be high-quality, well-researched, and provide clear value to our audience. Avoid clickbait and focus on substance.',
                'category': 'Quality',
                'platform': 'all'
            }
        ]
        
        guidelines_updated = brand_checker.update_brand_guidelines(test_guidelines)
        if guidelines_updated:
            print("Successfully updated brand guidelines")
        else:
            print("Failed to update brand guidelines")
        
        # Test content validation
        test_content = "Learn how to improve your productivity with these valuable insights and helpful tips for better time management."
        print(f"Testing validation with content: {test_content[:50]}...")
        
        result = brand_checker.validate_content(test_content, "youtube")
        
        print(f"Validation Result:")
        print(f"- Status: {result.get('status', 'unknown')}")
        print(f"- Overall Score: {result.get('overall_score', 0):.2f}")
        print(f"- Brand Alignment Score: {result.get('brand_alignment', {}).get('alignment_score', 0):.2f}")
        print(f"- Processing Time: {result.get('processing_time', 0):.2f}s")
        
        # Test with different content that might not align as well
        print("\nTesting with less aligned content...")
        poor_content = "CLICK HERE NOW! GUARANTEED instant results with this amazing trick! Don't miss out on this limited time offer!"
        
        result2 = brand_checker.validate_content(poor_content, "twitter")
        print(f"Poor Content Validation:")
        print(f"- Status: {result2.get('status', 'unknown')}")
        print(f"- Overall Score: {result2.get('overall_score', 0):.2f}")
        print(f"- Issues Found: {len(result2.get('appropriateness', {}).get('issues', []))}")
        
        print("\nBrand checker test completed successfully using InferenceClient and SQLite")
        return True
        
    except Exception as e:
        print(f"Brand checker test failed: {e}")
        import traceback
        print(traceback.format_exc())
        return False


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        test_brand_checker()
    else:
        print("Usage: python brand_check.py test")
        print("Or import and use BrandChecker class")
        print("Note: Uses Qwen-3 Embedding model via InferenceClient with Nebius")
        print("Note: Now uses SQLite instead of Supabase")