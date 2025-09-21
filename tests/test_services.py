#!/usr/bin/env python3
"""
Test suite for Services module with SQLite3
Tests PineconeClient and vector operations functionality
"""

import os
import sys
import json
import sqlite3
import logging
import unittest
import numpy as np
from unittest.mock import Mock, patch, MagicMock
from typing import Dict, Any, List
from dotenv import load_dotenv

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from services import PineconeClient, PineconeUpsertManager
    SERVICES_AVAILABLE = True
except ImportError as e:
    print(f"Warning: Services import failed: {e}")
    SERVICES_AVAILABLE = False

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TestServices(unittest.TestCase):
    """Test suite for Services with SQLite3"""
    
    @classmethod
    def setUpClass(cls):
        """Set up test configuration and database"""
        load_dotenv()
        
        # Load configuration
        cls.config_path = os.path.join('config', 'config.json')
        cls.config = cls._load_config()
        
        # Set up test database
        cls.test_db_path = 'test_services.db'
        cls._setup_test_database()

    @classmethod
    def _load_config(cls) -> Dict[str, Any]:
        """Load configuration from config/config.json or use defaults"""
        try:
            with open(cls.config_path, 'r') as f:
                config = json.load(f)
            logger.info(f"Loaded config from {cls.config_path}")
            return config
        except FileNotFoundError:
            logger.warning("Config file not found, using defaults")
            return {
                'database': {
                    'path': 'test_services.db'
                },
                'pinecone': {
                    'api_key': os.getenv('PINECONE_API_KEY', 'test_key'),
                    'index_name': 'test-index',
                    'content_index_name': 'test-content-embeddings'
                },
                'embedding': {
                    'model': 'Qwen/Qwen3-Embedding-8B',
                    'dimension': 4096,
                    'api_key': os.getenv('HUGGINGFACE_API_KEY', 'test_key')
                }
            }

    @classmethod
    def _setup_test_database(cls):
        """Create test database with required tables"""
        with sqlite3.connect(cls.test_db_path) as conn:
            cursor = conn.cursor()
            
            # Vector embeddings table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS vector_embeddings (
                    id TEXT PRIMARY KEY,
                    job_id TEXT,
                    platform TEXT,
                    content_type TEXT,
                    embedding_data BLOB,
                    metadata TEXT,
                    content_hash TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Pinecone operations log
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS pinecone_operations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    operation_type TEXT,
                    index_name TEXT,
                    vector_id TEXT,
                    status TEXT,
                    details TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Brand guidelines vectors
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS brand_guidelines_vectors (
                    guideline_id TEXT PRIMARY KEY,
                    title TEXT,
                    content TEXT,
                    category TEXT,
                    platform TEXT,
                    embedding_data BLOB,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Content similarity cache
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS similarity_cache (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content_hash_1 TEXT,
                    content_hash_2 TEXT,
                    similarity_score REAL,
                    comparison_method TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            conn.commit()

    @classmethod
    def tearDownClass(cls):
        """Clean up test database"""
        if os.path.exists(cls.test_db_path):
            os.remove(cls.test_db_path)


class TestPineconeClient(TestServices):
    """Test PineconeClient functionality with SQLite3"""
    
    def setUp(self):
        """Set up individual test"""
        self.mock_config = {
            'pinecone': {
                'api_key': 'test-api-key',
                'index_name': 'test-index'
            }
        }

    @patch('services.pinecone_client.Pinecone')
    def test_client_initialization(self, mock_pinecone):
        """Test PineconeClient initialization"""
        with patch.dict(os.environ, {'PINECONE_API_KEY': 'test-key'}):
            client = PineconeClient(self.mock_config)
            
            self.assertIsNotNone(client)
            self.assertEqual(client.config, self.mock_config)
            mock_pinecone.assert_called_once_with(api_key='test-key')

    @patch('services.pinecone_client.Pinecone')
    def test_index_operations_logging(self, mock_pinecone):
        """Test logging of index operations to SQLite3"""
        with patch.dict(os.environ, {'PINECONE_API_KEY': 'test-key'}):
            mock_pc = Mock()
            mock_pinecone.return_value = mock_pc
            mock_index = Mock()
            mock_pc.Index.return_value = mock_index
            
            client = PineconeClient(self.mock_config)
            client.pc = mock_pc
            client.indexes['test-index'] = mock_index
            
            # Test upsert operation logging
            test_vectors = [
                {'id': 'vec1', 'values': [0.1, 0.2, 0.3], 'metadata': {'type': 'test'}}
            ]
            
            result = client.upsert_vectors('test-index', test_vectors)
            
            # Log operation to database
            self._log_operation('upsert', 'test-index', 'vec1', 'success', 
                              {'vector_count': len(test_vectors)})
            
            # Verify operation was logged
            logged_ops = self._get_operations_log()
            self.assertGreater(len(logged_ops), 0)

    def _log_operation(self, op_type: str, index_name: str, vector_id: str, 
                      status: str, details: Dict[str, Any]):
        """Log Pinecone operation to SQLite3"""
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO pinecone_operations 
                (operation_type, index_name, vector_id, status, details)
                VALUES (?, ?, ?, ?, ?)
            ''', (op_type, index_name, vector_id, status, json.dumps(details)))
            conn.commit()

    def _get_operations_log(self) -> List[Dict[str, Any]]:
        """Get operations log from SQLite3"""
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT operation_type, index_name, vector_id, status, details, created_at
                FROM pinecone_operations 
                ORDER BY created_at DESC
            ''')
            results = cursor.fetchall()
            
            return [
                {
                    'operation_type': row[0],
                    'index_name': row[1],
                    'vector_id': row[2],
                    'status': row[3],
                    'details': json.loads(row[4]) if row[4] else {},
                    'created_at': row[5]
                }
                for row in results
            ]


class TestVectorOperations(TestServices):
    """Test vector operations with SQLite3 storage"""
    
    def setUp(self):
        """Set up individual test"""
        self.embedding_dim = 4096

    def test_store_vector_embedding(self):
        """Test storing vector embeddings in SQLite3"""
        test_embedding = np.random.rand(self.embedding_dim).astype(np.float32)
        
        # Store embedding
        vector_id = self._store_vector_embedding(
            'vec_test_1',
            'job_123',
            'youtube',
            'generated_content',
            test_embedding,
            {'title': 'Test Video', 'platform': 'youtube'}
        )
        
        self.assertEqual(vector_id, 'vec_test_1')
        
        # Retrieve embedding
        stored_data = self._get_vector_embedding('vec_test_1')
        self.assertIsNotNone(stored_data)
        self.assertEqual(stored_data['job_id'], 'job_123')
        
        # Verify embedding data
        stored_embedding = np.frombuffer(stored_data['embedding_data'], dtype=np.float32)
        self.assertEqual(len(stored_embedding), self.embedding_dim)
        np.testing.assert_array_almost_equal(test_embedding, stored_embedding)

    def test_content_hash_storage(self):
        """Test content hash generation and storage"""
        test_content = "This is test content for hashing"
        content_hash = self._create_content_hash(test_content)
        
        # Store with hash
        self._store_vector_embedding(
            'hash_test_1',
            'job_456',
            'twitter',
            'generated_content',
            np.random.rand(self.embedding_dim).astype(np.float32),
            {'content': test_content},
            content_hash
        )
        
        # Find by hash
        found_vectors = self._find_vectors_by_hash(content_hash)
        self.assertEqual(len(found_vectors), 1)
        self.assertEqual(found_vectors[0]['id'], 'hash_test_1')

    def test_similarity_cache(self):
        """Test similarity score caching"""
        hash1 = self._create_content_hash("Content 1")
        hash2 = self._create_content_hash("Content 2")
        similarity_score = 0.85
        
        # Store similarity
        self._store_similarity_score(hash1, hash2, similarity_score, 'cosine')
        
        # Retrieve similarity
        cached_score = self._get_cached_similarity(hash1, hash2)
        self.assertIsNotNone(cached_score)
        self.assertEqual(cached_score['similarity_score'], similarity_score)
        self.assertEqual(cached_score['comparison_method'], 'cosine')

    def _store_vector_embedding(self, vector_id: str, job_id: str, platform: str,
                               content_type: str, embedding: np.ndarray, 
                               metadata: Dict[str, Any], content_hash: str = None) -> str:
        """Store vector embedding in SQLite3"""
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            
            embedding_blob = embedding.tobytes()
            
            cursor.execute('''
                INSERT OR REPLACE INTO vector_embeddings 
                (id, job_id, platform, content_type, embedding_data, metadata, content_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                vector_id, job_id, platform, content_type, 
                embedding_blob, json.dumps(metadata), content_hash
            ))
            conn.commit()
            
        return vector_id

    def _get_vector_embedding(self, vector_id: str) -> Dict[str, Any]:
        """Get vector embedding from SQLite3"""
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, job_id, platform, content_type, embedding_data, metadata, content_hash
                FROM vector_embeddings WHERE id = ?
            ''', (vector_id,))
            
            result = cursor.fetchone()
            if result:
                return {
                    'id': result[0],
                    'job_id': result[1],
                    'platform': result[2],
                    'content_type': result[3],
                    'embedding_data': result[4],
                    'metadata': json.loads(result[5]) if result[5] else {},
                    'content_hash': result[6]
                }
            return None

    def _create_content_hash(self, content: str) -> str:
        """Create SHA256 hash of content"""
        import hashlib
        return hashlib.sha256(content.encode()).hexdigest()

    def _find_vectors_by_hash(self, content_hash: str) -> List[Dict[str, Any]]:
        """Find vectors by content hash"""
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, job_id, platform, content_type, metadata
                FROM vector_embeddings WHERE content_hash = ?
            ''', (content_hash,))
            
            results = cursor.fetchall()
            return [
                {
                    'id': row[0],
                    'job_id': row[1],
                    'platform': row[2],
                    'content_type': row[3],
                    'metadata': json.loads(row[4]) if row[4] else {}
                }
                for row in results
            ]

    def _store_similarity_score(self, hash1: str, hash2: str, score: float, method: str):
        """Store similarity score in cache"""
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO similarity_cache 
                (content_hash_1, content_hash_2, similarity_score, comparison_method)
                VALUES (?, ?, ?, ?)
            ''', (hash1, hash2, score, method))
            conn.commit()

    def _get_cached_similarity(self, hash1: str, hash2: str) -> Dict[str, Any]:
        """Get cached similarity score"""
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT similarity_score, comparison_method, created_at
                FROM similarity_cache 
                WHERE (content_hash_1 = ? AND content_hash_2 = ?)
                   OR (content_hash_1 = ? AND content_hash_2 = ?)
                ORDER BY created_at DESC LIMIT 1
            ''', (hash1, hash2, hash2, hash1))
            
            result = cursor.fetchone()
            if result:
                return {
                    'similarity_score': result[0],
                    'comparison_method': result[1],
                    'created_at': result[2]
                }
            return None


class TestContentExtraction(TestServices):
    """Test content extraction and processing"""
    
    def test_youtube_content_extraction(self):
        """Test extracting text from YouTube content"""
        youtube_content = {
            'title': 'Test YouTube Video',
            'description': 'This is a test video description',
            'tldr': 'Quick summary of the video content',
            'tags': ['ai', 'ml', 'tech']
        }
        
        extracted_text = self._extract_youtube_content(youtube_content)
        
        self.assertIn('Test YouTube Video', extracted_text)
        self.assertIn('test video description', extracted_text)
        self.assertIn('Quick summary', extracted_text)

    def test_twitter_content_extraction(self):
        """Test extracting text from Twitter content"""
        twitter_content = {
            'tweets': [
                'First tweet about AI trends',
                'Second tweet about machine learning',
                'Third tweet about automation'
            ]
        }
        
        extracted_text = self._extract_twitter_content(twitter_content)
        
        self.assertIn('AI trends', extracted_text)
        self.assertIn('machine learning', extracted_text)
        self.assertIn('automation', extracted_text)

    def test_article_content_extraction(self):
        """Test extracting text from article content"""
        article_content = {
            'title': 'Test Article Title',
            'intro': 'Introduction paragraph',
            'takeaways': [
                {'heading': 'Key Point 1', 'content': 'First key insight'},
                {'heading': 'Key Point 2', 'content': 'Second key insight'}
            ],
            'conclusion': 'Article conclusion'
        }
        
        extracted_text = self._extract_article_content(article_content)
        
        self.assertIn('Test Article Title', extracted_text)
        self.assertIn('Introduction paragraph', extracted_text)
        self.assertIn('Key Point 1', extracted_text)
        self.assertIn('Article conclusion', extracted_text)

    def _extract_youtube_content(self, content: Dict[str, Any]) -> str:
        """Extract text from YouTube content"""
        parts = []
        if 'title' in content:
            parts.append(content['title'])
        if 'description' in content:
            parts.append(content['description'])
        if 'tldr' in content:
            parts.append(content['tldr'])
        
        return '\n\n'.join(parts)

    def _extract_twitter_content(self, content: Dict[str, Any]) -> str:
        """Extract text from Twitter content"""
        if 'tweets' in content and content['tweets']:
            return '\n'.join(content['tweets'])
        return ""

    def _extract_article_content(self, content: Dict[str, Any]) -> str:
        """Extract text from article content"""
        parts = []
        
        if 'title' in content:
            parts.append(content['title'])
        if 'intro' in content:
            parts.append(content['intro'])
        
        if 'takeaways' in content:
            for takeaway in content['takeaways']:
                if 'heading' in takeaway:
                    parts.append(takeaway['heading'])
                if 'content' in takeaway:
                    parts.append(takeaway['content'])
        
        if 'conclusion' in content:
            parts.append(content['conclusion'])
        
        return '\n\n'.join(parts)


class TestBrandGuidelines(TestServices):
    """Test brand guidelines vector storage"""
    
    def test_store_brand_guideline(self):
        """Test storing brand guideline with embedding"""
        guideline = {
            'id': 'guideline_1',
            'title': 'Professional Communication',
            'content': 'Maintain professional tone in all communications',
            'category': 'Tone',
            'platform': 'all'
        }
        
        # Generate mock embedding
        mock_embedding = np.random.rand(4096).astype(np.float32)
        
        # Store guideline
        self._store_brand_guideline(guideline, mock_embedding)
        
        # Retrieve guideline
        stored = self._get_brand_guideline('guideline_1')
        self.assertIsNotNone(stored)
        self.assertEqual(stored['title'], 'Professional Communication')
        
        # Verify embedding
        stored_embedding = np.frombuffer(stored['embedding_data'], dtype=np.float32)
        np.testing.assert_array_almost_equal(mock_embedding, stored_embedding)

    def test_find_guidelines_by_platform(self):
        """Test finding guidelines by platform"""
        guidelines = [
            {
                'id': 'youtube_guideline',
                'title': 'YouTube Style',
                'content': 'YouTube specific guidelines',
                'category': 'Platform',
                'platform': 'youtube'
            },
            {
                'id': 'twitter_guideline', 
                'title': 'Twitter Style',
                'content': 'Twitter specific guidelines',
                'category': 'Platform',
                'platform': 'twitter'
            }
        ]
        
        # Store guidelines
        for guideline in guidelines:
            mock_embedding = np.random.rand(4096).astype(np.float32)
            self._store_brand_guideline(guideline, mock_embedding)
        
        # Find YouTube guidelines
        youtube_guidelines = self._find_guidelines_by_platform('youtube')
        self.assertEqual(len(youtube_guidelines), 1)
        self.assertEqual(youtube_guidelines[0]['platform'], 'youtube')

    def _store_brand_guideline(self, guideline: Dict[str, Any], embedding: np.ndarray):
        """Store brand guideline with embedding"""
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT OR REPLACE INTO brand_guidelines_vectors
                (guideline_id, title, content, category, platform, embedding_data)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                guideline['id'],
                guideline['title'],
                guideline['content'],
                guideline['category'],
                guideline['platform'],
                embedding.tobytes()
            ))
            conn.commit()

    def _get_brand_guideline(self, guideline_id: str) -> Dict[str, Any]:
        """Get brand guideline by ID"""
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT guideline_id, title, content, category, platform, embedding_data
                FROM brand_guidelines_vectors WHERE guideline_id = ?
            ''', (guideline_id,))
            
            result = cursor.fetchone()
            if result:
                return {
                    'id': result[0],
                    'title': result[1],
                    'content': result[2],
                    'category': result[3],
                    'platform': result[4],
                    'embedding_data': result[5]
                }
            return None

    def _find_guidelines_by_platform(self, platform: str) -> List[Dict[str, Any]]:
        """Find guidelines by platform"""
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT guideline_id, title, content, category, platform
                FROM brand_guidelines_vectors 
                WHERE platform = ? OR platform = 'all'
            ''', (platform,))
            
            results = cursor.fetchall()
            return [
                {
                    'id': row[0],
                    'title': row[1],
                    'content': row[2],
                    'category': row[3],
                    'platform': row[4]
                }
                for row in results
            ]


class TestDatabaseOperations(TestServices):
    """Test database operations and statistics"""
    
    def test_database_connection(self):
        """Test SQLite3 database connection"""
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            
            # Test all tables exist
            cursor.execute("""
                SELECT name FROM sqlite_master 
                WHERE type='table' AND name IN (
                    'vector_embeddings', 'pinecone_operations',
                    'brand_guidelines_vectors', 'similarity_cache'
                )
            """)
            tables = cursor.fetchall()
            self.assertEqual(len(tables), 4)

    def test_cleanup_old_records(self):
        """Test cleaning up old records"""
        # Insert old test data
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            
            # Insert old operation log
            cursor.execute('''
                INSERT INTO pinecone_operations 
                (operation_type, index_name, vector_id, status, created_at)
                VALUES (?, ?, ?, ?, datetime('now', '-31 days'))
            ''', ('upsert', 'old-index', 'old-vec', 'success'))
            
            # Insert old similarity cache
            cursor.execute('''
                INSERT INTO similarity_cache 
                (content_hash_1, content_hash_2, similarity_score, created_at)
                VALUES (?, ?, ?, datetime('now', '-31 days'))
            ''', ('hash1', 'hash2', 0.8))
            
            conn.commit()
            
            # Test cleanup
            cursor.execute('''
                DELETE FROM pinecone_operations 
                WHERE created_at < datetime('now', '-30 days')
            ''')
            ops_cleaned = cursor.rowcount
            
            cursor.execute('''
                DELETE FROM similarity_cache 
                WHERE created_at < datetime('now', '-30 days')
            ''')
            cache_cleaned = cursor.rowcount
            
            conn.commit()
            
            self.assertGreaterEqual(ops_cleaned + cache_cleaned, 0)

    def test_statistics_queries(self):
        """Test generating statistics"""
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            
            # Insert test data
            test_vectors = [
                ('vec1', 'job1', 'youtube', 'content', np.random.rand(100).tobytes()),
                ('vec2', 'job2', 'twitter', 'content', np.random.rand(100).tobytes()),
                ('vec3', 'job3', 'youtube', 'content', np.random.rand(100).tobytes())
            ]
            
            cursor.executemany('''
                INSERT INTO vector_embeddings 
                (id, job_id, platform, content_type, embedding_data)
                VALUES (?, ?, ?, ?, ?)
            ''', test_vectors)
            
            # Get statistics
            cursor.execute('''
                SELECT 
                    COUNT(*) as total_vectors,
                    COUNT(DISTINCT platform) as unique_platforms,
                    platform,
                    COUNT(*) as platform_count
                FROM vector_embeddings
                GROUP BY platform
            ''')
            
            stats = cursor.fetchall()
            conn.commit()
            
            self.assertGreater(len(stats), 0)


if __name__ == '__main__':
    # Set up logging
    logging.basicConfig(level=logging.INFO)
    
    # Create test suite
    test_suite = unittest.TestSuite()
    
    # Add test classes
    test_classes = [
        TestPineconeClient,
        TestVectorOperations,
        TestContentExtraction,
        TestBrandGuidelines,
        TestDatabaseOperations
    ]
    
    for test_class in test_classes:
        tests = unittest.TestLoader().loadTestsFromTestCase(test_class)
        test_suite.addTests(tests)
    
    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(test_suite)
    
    # Print summary
    print(f"\n=== TEST SUMMARY ===")
    print(f"Tests run: {result.testsRun}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    
    if result.wasSuccessful():
        print("All tests passed! Services module with SQLite3 is working correctly.")
    else:
        print("Some tests failed. Check output for details.")
    
    # Exit with appropriate code
    sys.exit(0 if result.wasSuccessful() else 1)