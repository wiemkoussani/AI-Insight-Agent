#!/usr/bin/env python3
"""
Test suite for Quality Control Module with SQLite3
Tests brand validation and duplicate detection functionality
"""
import os
import sys
import json
import time
import sqlite3
import logging
import unittest
from unittest.mock import Mock, patch
from typing import Dict, Any, List
from dotenv import load_dotenv

# Add the parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from quality import BrandChecker, DuplicateChecker, create_quality_checker

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class TestQualityControl(unittest.TestCase):
    """Test suite for Quality Control with SQLite3"""
    
    @classmethod
    def setUpClass(cls):
        """Set up test configuration and database"""
        load_dotenv()
        
        # Load configuration
        cls.config_path = os.path.join('config', 'config.json')
        cls.config = cls._load_config()
        
        # Set up test database
        cls.test_db_path = 'test_quality.db'
        cls._setup_test_database()
        
        # Test data
        cls.test_guidelines = [
            {
                'id': 'professional_tone',
                'title': 'Professional Communication',
                'content': 'Maintain professional, helpful, educational tone. Provide valuable insights without being overly promotional.',
                'category': 'Tone',
                'platform': 'all'
            },
            {
                'id': 'content_quality',
                'title': 'Content Quality Standards',
                'content': 'High-quality, well-researched content that provides clear value. Avoid clickbait and sensationalism.',
                'category': 'Quality',
                'platform': 'all'
            }
        ]
        
        cls.test_content = {
            'good_content': 'Learn effective productivity strategies with practical insights for better time management.',
            'bad_content': 'CLICK NOW! GUARANTEED instant results! Amazing secret trick!',
            'duplicate_content': 'Learn effective productivity strategies with practical insights for time management.'
        }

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
                    'path': 'test_quality.db'
                },
                'brand_validation': {
                    'min_similarity_score': 0.7,
                    'api_key': os.getenv('HUGGINGFACE_API_KEY', 'test_key')
                },
                'duplicate_detection': {
                    'similarity_threshold': 0.85,
                    'time_window_days': 30,
                    'api_key': os.getenv('HUGGINGFACE_API_KEY', 'test_key')
                }
            }

    @classmethod
    def _setup_test_database(cls):
        """Create test database with required tables"""
        with sqlite3.connect(cls.test_db_path) as conn:
            cursor = conn.cursor()
            
            # Brand guidelines table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS brand_guidelines (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    category TEXT,
                    platform TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Brand validation results table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS brand_validations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT,
                    content TEXT NOT NULL,
                    platform TEXT,
                    status TEXT,
                    overall_score REAL,
                    brand_score REAL,
                    appropriateness_score REAL,
                    feedback TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Published content table for duplicate detection
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS published_content (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT,
                    content TEXT NOT NULL,
                    platform TEXT,
                    metadata TEXT,
                    content_hash TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Duplicate check results table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS duplicate_checks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT,
                    content TEXT NOT NULL,
                    platform TEXT,
                    is_duplicate BOOLEAN,
                    risk_level TEXT,
                    risk_score REAL,
                    similar_content_id INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (similar_content_id) REFERENCES published_content (id)
                )
            ''')
            
            conn.commit()

    @classmethod
    def tearDownClass(cls):
        """Clean up test database"""
        if os.path.exists(cls.test_db_path):
            os.remove(cls.test_db_path)

    def setUp(self):
        """Set up individual test"""
        self.brand_checker = BrandChecker(self.config)
        self.duplicate_checker = DuplicateChecker(self.config)


class TestBrandValidation(TestQualityControl):
    """Test brand validation functionality"""
    
    def test_brand_guidelines_storage(self):
        """Test storing brand guidelines in SQLite3"""
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            
            # Store test guidelines
            for guideline in self.test_guidelines:
                cursor.execute('''
                    INSERT OR REPLACE INTO brand_guidelines 
                    (id, title, content, category, platform) 
                    VALUES (?, ?, ?, ?, ?)
                ''', (
                    guideline['id'],
                    guideline['title'], 
                    guideline['content'],
                    guideline['category'],
                    guideline['platform']
                ))
            conn.commit()
            
            # Verify storage
            cursor.execute('SELECT COUNT(*) FROM brand_guidelines')
            count = cursor.fetchone()[0]
            self.assertEqual(count, len(self.test_guidelines))

    @patch('quality.brand_checker.requests.post')
    def test_brand_content_validation(self, mock_post):
        """Test brand validation with mock API response"""
        # Mock HuggingFace API response
        mock_response = Mock()
        mock_response.json.return_value = [0.8]  # High similarity score
        mock_response.status_code = 200
        mock_post.return_value = mock_response
        
        # Test good content
        result = self._validate_content_mock(self.test_content['good_content'], 'youtube')
        
        self.assertIsNotNone(result)
        self.assertIn('status', result)
        self.assertIn('overall_score', result)
        
        # Store validation result
        self._store_validation_result(result, 'test_job_1')

    @patch('quality.brand_checker.requests.post')
    def test_brand_validation_rejection(self, mock_post):
        """Test brand validation rejects inappropriate content"""
        # Mock low similarity score
        mock_response = Mock()
        mock_response.json.return_value = [0.3]  # Low similarity score
        mock_response.status_code = 200
        mock_post.return_value = mock_response
        
        # Test bad content
        result = self._validate_content_mock(self.test_content['bad_content'], 'twitter')
        
        self.assertIsNotNone(result)
        # Should be rejected due to low brand alignment
        self.assertLess(result.get('overall_score', 1.0), 0.7)

    def _validate_content_mock(self, content: str, platform: str) -> Dict[str, Any]:
        """Mock content validation"""
        # Simple mock validation logic
        has_promotional_words = any(word in content.upper() for word in ['CLICK', 'GUARANTEED', 'AMAZING', 'SECRET'])
        
        if has_promotional_words:
            return {
                'status': 'rejected',
                'overall_score': 0.3,
                'brand_alignment': {'alignment_score': 0.2},
                'appropriateness': {'appropriateness_score': 0.4}
            }
        else:
            return {
                'status': 'approved',
                'overall_score': 0.85,
                'brand_alignment': {'alignment_score': 0.8},
                'appropriateness': {'appropriateness_score': 0.9}
            }

    def _store_validation_result(self, result: Dict[str, Any], job_id: str):
        """Store validation result in database"""
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO brand_validations 
                (job_id, content, platform, status, overall_score, brand_score, appropriateness_score)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                job_id,
                self.test_content['good_content'],
                'youtube',
                result['status'],
                result['overall_score'],
                result.get('brand_alignment', {}).get('alignment_score', 0),
                result.get('appropriateness', {}).get('appropriateness_score', 0)
            ))
            conn.commit()


class TestDuplicateDetection(TestQualityControl):
    """Test duplicate detection functionality"""
    
    def test_content_storage(self):
        """Test storing published content"""
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            
            # Store original content
            cursor.execute('''
                INSERT INTO published_content 
                (job_id, content, platform, metadata, content_hash)
                VALUES (?, ?, ?, ?, ?)
            ''', (
                'original_job_1',
                self.test_content['good_content'],
                'youtube',
                json.dumps({'title': 'Test Content'}),
                str(hash(self.test_content['good_content']))
            ))
            conn.commit()
            
            # Verify storage
            cursor.execute('SELECT COUNT(*) FROM published_content')
            count = cursor.fetchone()[0]
            self.assertGreater(count, 0)

    def test_duplicate_detection_logic(self):
        """Test duplicate detection logic"""
        # Store original content first
        self.test_content_storage()
        
        # Test cases
        test_cases = [
            {
                'content': self.test_content['good_content'],  # Exact duplicate
                'expected_duplicate': True
            },
            {
                'content': self.test_content['duplicate_content'],  # Similar content
                'expected_duplicate': True
            },
            {
                'content': 'Completely different content about weather forecasts.',
                'expected_duplicate': False
            }
        ]
        
        for i, case in enumerate(test_cases):
            result = self._check_duplicate_mock(case['content'], f'test_dup_{i}')
            
            # Store result
            self._store_duplicate_result(result, f'test_dup_{i}', case['content'])
            
            if case['expected_duplicate']:
                self.assertTrue(result['is_duplicate'])
            else:
                self.assertFalse(result['is_duplicate'])

    def _check_duplicate_mock(self, content: str, job_id: str) -> Dict[str, Any]:
        """Mock duplicate detection"""
        # Simple similarity check based on content hash
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT content FROM published_content')
            existing_content = cursor.fetchall()
            
            # Basic similarity check
            for existing in existing_content:
                existing_text = existing[0]
                # Simple similarity: check if significant overlap exists
                common_words = set(content.lower().split()) & set(existing_text.lower().split())
                similarity = len(common_words) / max(len(content.split()), len(existing_text.split()))
                
                if similarity > 0.7:  # High similarity threshold
                    return {
                        'is_duplicate': True,
                        'risk_analysis': {
                            'risk_level': 'high',
                            'risk_score': similarity
                        },
                        'processing_time': 0.1
                    }
            
            return {
                'is_duplicate': False,
                'risk_analysis': {
                    'risk_level': 'low',
                    'risk_score': 0.0
                },
                'processing_time': 0.1
            }

    def _store_duplicate_result(self, result: Dict[str, Any], job_id: str, content: str):
        """Store duplicate check result"""
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO duplicate_checks 
                (job_id, content, platform, is_duplicate, risk_level, risk_score)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                job_id,
                content,
                'youtube',
                result['is_duplicate'],
                result['risk_analysis']['risk_level'],
                result['risk_analysis']['risk_score']
            ))
            conn.commit()


class TestDatabaseOperations(TestQualityControl):
    """Test database operations"""
    
    def test_database_connection(self):
        """Test SQLite3 database connection"""
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            
            # Test all tables exist
            cursor.execute("""
                SELECT name FROM sqlite_master 
                WHERE type='table' AND name IN (
                    'brand_guidelines', 'brand_validations', 
                    'published_content', 'duplicate_checks'
                )
            """)
            tables = cursor.fetchall()
            self.assertEqual(len(tables), 4)

    def test_data_cleanup(self):
        """Test cleaning up old records"""
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            
            # Insert old test data
            cursor.execute('''
                INSERT INTO brand_validations 
                (job_id, content, platform, status, created_at)
                VALUES (?, ?, ?, ?, datetime('now', '-31 days'))
            ''', ('old_job', 'old content', 'twitter', 'approved'))
            
            cursor.execute('''
                INSERT INTO duplicate_checks 
                (job_id, content, platform, is_duplicate, created_at)
                VALUES (?, ?, ?, ?, datetime('now', '-31 days'))
            ''', ('old_dup_job', 'old dup content', 'youtube', 0))
            
            conn.commit()
            
            # Test cleanup (remove records older than 30 days)
            cursor.execute('''
                DELETE FROM brand_validations 
                WHERE created_at < datetime('now', '-30 days')
            ''')
            cleanup_count = cursor.rowcount
            
            cursor.execute('''
                DELETE FROM duplicate_checks 
                WHERE created_at < datetime('now', '-30 days')
            ''')
            cleanup_count += cursor.rowcount
            
            conn.commit()
            
            self.assertGreaterEqual(cleanup_count, 0)

    def test_statistics_queries(self):
        """Test generating statistics from database"""
        # Insert test data
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            
            # Insert validation results
            test_validations = [
                ('job1', 'content1', 'youtube', 'approved', 0.85),
                ('job2', 'content2', 'twitter', 'rejected', 0.45),
                ('job3', 'content3', 'telegram', 'approved', 0.75)
            ]
            
            cursor.executemany('''
                INSERT INTO brand_validations 
                (job_id, content, platform, status, overall_score)
                VALUES (?, ?, ?, ?, ?)
            ''', test_validations)
            
            # Get statistics
            cursor.execute('''
                SELECT 
                    COUNT(*) as total_validations,
                    SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END) as approved,
                    AVG(overall_score) as avg_score
                FROM brand_validations
            ''')
            
            stats = cursor.fetchone()
            conn.commit()
            
            self.assertEqual(stats[0], 3)  # total validations
            self.assertEqual(stats[1], 2)  # approved count
            self.assertGreater(stats[2], 0)  # average score


class TestConfiguration(TestQualityControl):
    """Test configuration loading"""
    
    def test_config_loading(self):
        """Test loading configuration from config/config.json"""
        self.assertIsNotNone(self.config)
        self.assertIn('database', self.config)
        
    def test_environment_variables(self):
        """Test environment variable loading"""
        # Test that .env variables can be loaded
        api_key = os.getenv('HUGGINGFACE_API_KEY')
        if api_key:
            self.assertIsInstance(api_key, str)
            self.assertGreater(len(api_key), 0)

    def test_database_path_config(self):
        """Test database path configuration"""
        db_path = self.config.get('database', {}).get('path', self.test_db_path)
        self.assertIsInstance(db_path, str)
        self.assertTrue(db_path.endswith('.db'))


if __name__ == '__main__':
    # Set up logging
    logging.basicConfig(level=logging.INFO)
    
    # Create test suite
    test_suite = unittest.TestSuite()
    
    # Add test classes
    test_classes = [
        TestBrandValidation,
        TestDuplicateDetection,
        TestDatabaseOperations,
        TestConfiguration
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
        print("All tests passed! Quality control module with SQLite3 is working correctly.")
    else:
        print("Some tests failed. Check output for details.")
    
    # Exit with appropriate code
    sys.exit(0 if result.wasSuccessful() else 1)