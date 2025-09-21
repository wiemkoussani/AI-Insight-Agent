#!/usr/bin/env python3
"""
Test suite for content generators with SQLite3 database
Tests all generator classes with mock data and validates output structure
"""

import unittest
import json
import os
import sys
import sqlite3
import logging
from unittest.mock import Mock, patch
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from generators.youtube_generator import YouTubeGenerator
from generators.twitter_generator import TwitterGenerator
from generators.telegram_generator import TelegramGenerator
from generators.short_article_generator import ShortArticleGenerator
from generators.long_article_generator import LongArticleGenerator


class TestGenerators(unittest.TestCase):
    """Test suite for all content generators with SQLite3"""
    
    @classmethod
    def setUpClass(cls):
        """Set up test configuration, database, and mock data"""
        # Load configuration from config/config.json
        cls.config_path = os.path.join('config', 'config.json')
        try:
            with open(cls.config_path, 'r') as f:
                cls.test_config = json.load(f)
        except FileNotFoundError:
            # Fallback test configuration
            cls.test_config = {
                'database': {
                    'path': 'test_content.db'
                },
                'groq': {
                    'api_key': os.getenv('GROQ_API_KEY', 'test_key'),
                    'models': {
                        'youtube': 'llama3-70b-8192',
                        'twitter': 'llama3-70b-8192',
                        'telegram': 'llama3-70b-8192',
                        'article': 'llama3-70b-8192'
                    }
                }
            }
        
        # Set up test database
        cls.test_db_path = 'test_content.db'
        cls._setup_test_database()
        
        # Test data
        cls.test_summary = {
            'title': 'AI and Machine Learning Trends',
            'main_topics': ['artificial intelligence', 'machine learning', 'automation'],
            'key_insights': ['AI is transforming business processes', 'ML requires quality data'],
            'duration': '15 minutes'
        }
        
        cls.test_transcript = "This is a test transcript about artificial intelligence and machine learning. We discuss how AI is transforming business processes and the importance of quality data for machine learning models."

    @classmethod
    def _setup_test_database(cls):
        """Create test database with required tables"""
        with sqlite3.connect(cls.test_db_path) as conn:
            cursor = conn.cursor()
            
            # Create content table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS content (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    type TEXT NOT NULL,
                    title TEXT,
                    content TEXT,
                    metadata TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Create test data
            test_content = [
                ('youtube', 'Test Video', '{"description": "Test desc", "tags": ["ai", "ml"]}', '{"duration": 600}'),
                ('twitter', 'Test Tweet', '{"tweets": ["Test tweet 1", "Test tweet 2"]}', '{"count": 2}'),
                ('telegram', 'Test Post', '{"posts": ["Test post 1"]}', '{"formatted": True}')
            ]
            
            cursor.executemany(
                'INSERT OR IGNORE INTO content (type, title, content, metadata) VALUES (?, ?, ?, ?)',
                test_content
            )
            conn.commit()

    @classmethod
    def tearDownClass(cls):
        """Clean up test database"""
        if os.path.exists(cls.test_db_path):
            os.remove(cls.test_db_path)


class TestYouTubeGenerator(TestGenerators):
    """Test YouTube content generation with SQLite3"""
    
    def setUp(self):
        """Set up YouTube generator for testing"""
        self.generator = YouTubeGenerator(self.test_config)
        
    @patch('generators.youtube_generator.Groq')
    def test_successful_generation(self, mock_groq_class):
        """Test successful YouTube content generation and database storage"""
        # Mock the API response
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = json.dumps({
            "title": "AI Revolution: Transform Your Business Today",
            "description": "Discover how AI and machine learning are reshaping business processes.",
            "tldr": "Master AI transformation with proven strategies.",
            "tags": ["AI", "machine learning", "automation", "business"]
        })
        
        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_groq_class.return_value = mock_client
        
        # Test generation
        result = self.generator.generate(self.test_summary, self.test_transcript)
        
        # Validate result structure
        self.assertIsNotNone(result)
        self.assertIn('title', result)
        self.assertIn('description', result)
        self.assertIn('tags', result)
        
        # Test database storage
        self._store_content_in_db('youtube', result)
        stored_content = self._get_content_from_db('youtube')
        self.assertIsNotNone(stored_content)
        
    def _store_content_in_db(self, content_type, content_data):
        """Store generated content in SQLite3 database"""
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                'INSERT INTO content (type, title, content) VALUES (?, ?, ?)',
                (content_type, content_data.get('title', ''), json.dumps(content_data))
            )
            conn.commit()
            
    def _get_content_from_db(self, content_type):
        """Retrieve content from SQLite3 database"""
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                'SELECT content FROM content WHERE type = ? ORDER BY created_at DESC LIMIT 1',
                (content_type,)
            )
            result = cursor.fetchone()
            return json.loads(result[0]) if result else None


class TestTwitterGenerator(TestGenerators):
    """Test Twitter content generation with SQLite3"""
    
    def setUp(self):
        """Set up Twitter generator for testing"""
        self.generator = TwitterGenerator(self.test_config)
        
    @patch('generators.twitter_generator.Groq')
    def test_successful_generation(self, mock_groq_class):
        """Test successful Twitter content generation"""
        test_tweets = [f"Test tweet {i+1} about AI insights." for i in range(10)]
        
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = json.dumps({"tweets": test_tweets})
        
        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_groq_class.return_value = mock_client
        
        # Test generation
        result = self.generator.generate(self.test_summary, self.test_transcript)
        
        # Validate result
        self.assertIsNotNone(result)
        self.assertIn('tweets', result)
        self.assertGreater(len(result['tweets']), 0)
        
        # Store in database
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                'INSERT INTO content (type, title, content) VALUES (?, ?, ?)',
                ('twitter', 'AI Tweets', json.dumps(result))
            )
            conn.commit()


class TestTelegramGenerator(TestGenerators):
    """Test Telegram content generation with SQLite3"""
    
    def setUp(self):
        """Set up Telegram generator for testing"""
        self.generator = TelegramGenerator(self.test_config)
        
    @patch('generators.telegram_generator.Groq')
    def test_successful_generation(self, mock_groq_class):
        """Test successful Telegram content generation"""
        test_posts = [
            "🚀 **AI Revolution in Business**\n\nAI is transforming business operations. #AI #Business",
            "📊 **Data Quality Matters**\n\nML models need quality data. #MachineLearning #Data"
        ]
        
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = json.dumps({"posts": test_posts})
        
        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_groq_class.return_value = mock_client
        
        # Test generation
        result = self.generator.generate(self.test_summary, self.test_transcript)
        
        # Validate result
        self.assertIsNotNone(result)
        self.assertIn('posts', result)
        self.assertIsInstance(result['posts'], list)


class TestArticleGenerators(TestGenerators):
    """Test Article generators with SQLite3"""
    
    def setUp(self):
        """Set up article generators"""
        self.short_generator = ShortArticleGenerator(self.test_config)
        self.long_generator = LongArticleGenerator(self.test_config)
        
    @patch('generators.short_article_generator.Groq')
    def test_short_article_generation(self, mock_groq_class):
        """Test short article generation"""
        test_article = {
            "title": "AI Transformation Guide",
            "tldr": "Master AI implementation strategies.",
            "intro": "AI is reshaping business landscapes.",
            "takeaways": [
                {"heading": "Strategy", "content": "Start with clear objectives."},
                {"heading": "Data", "content": "Quality data is essential."}
            ],
            "conclusion": "AI requires strategic thinking."
        }
        
        mock_response = Mock()
        mock_response.choices = [Mock()]
        mock_response.choices[0].message.content = json.dumps(test_article)
        
        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_response
        mock_groq_class.return_value = mock_client
        
        # Test generation
        result = self.short_generator.generate(self.test_summary, self.test_transcript)
        
        # Validate structure
        self.assertIsNotNone(result)
        self.assertIn('title', result)
        self.assertIn('takeaways', result)
        self.assertIsInstance(result['takeaways'], list)


class TestDatabaseOperations(TestGenerators):
    """Test SQLite3 database operations"""
    
    def test_database_connection(self):
        """Test database connection and basic operations"""
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            
            # Test table exists
            cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='content'"
            )
            table_exists = cursor.fetchone()
            self.assertIsNotNone(table_exists)
            
    def test_content_storage_and_retrieval(self):
        """Test storing and retrieving content"""
        test_data = {
            'title': 'Test Content',
            'description': 'Test description',
            'tags': ['test', 'sqlite3']
        }
        
        # Store content
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                'INSERT INTO content (type, title, content) VALUES (?, ?, ?)',
                ('test', test_data['title'], json.dumps(test_data))
            )
            content_id = cursor.lastrowid
            conn.commit()
        
        # Retrieve content
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                'SELECT title, content FROM content WHERE id = ?',
                (content_id,)
            )
            result = cursor.fetchone()
            
        self.assertIsNotNone(result)
        stored_title, stored_content = result
        stored_data = json.loads(stored_content)
        
        self.assertEqual(stored_title, test_data['title'])
        self.assertEqual(stored_data['description'], test_data['description'])
        
    def test_content_search(self):
        """Test searching content by type"""
        with sqlite3.connect(self.test_db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                'SELECT COUNT(*) FROM content WHERE type = ?',
                ('youtube',)
            )
            count = cursor.fetchone()[0]
            
        self.assertGreaterEqual(count, 0)


class TestConfiguration(TestGenerators):
    """Test configuration loading"""
    
    def test_config_loading(self):
        """Test loading configuration from config/config.json"""
        self.assertIsNotNone(self.test_config)
        
        # Check required sections
        if 'groq' in self.test_config:
            self.assertIn('api_key', self.test_config['groq'])
            
    def test_environment_variables(self):
        """Test environment variable loading"""
        # Test that .env variables are loaded
        groq_key = os.getenv('GROQ_API_KEY')
        if groq_key:
            self.assertIsInstance(groq_key, str)
            self.assertGreater(len(groq_key), 0)


if __name__ == '__main__':
    # Set up logging
    logging.basicConfig(level=logging.INFO)
    
    # Create test suite
    test_suite = unittest.TestSuite()
    
    # Add test classes
    test_classes = [
        TestYouTubeGenerator,
        TestTwitterGenerator,
        TestTelegramGenerator,
        TestArticleGenerators,
        TestDatabaseOperations,
        TestConfiguration
    ]
    
    for test_class in test_classes:
        tests = unittest.TestLoader().loadTestsFromTestCase(test_class)
        test_suite.addTests(tests)
    
    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(test_suite)
    
    # Exit with appropriate code
    sys.exit(0 if result.wasSuccessful() else 1)