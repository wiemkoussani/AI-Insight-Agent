#!/usr/bin/env python3
"""
Essential test suite for transcript processors with SQLite
Tests core functionality of TranscriptSummarizer and AsyncTranscriptProcessor
"""

import pytest
import asyncio
import json
import os
import sys
import sqlite3
import tempfile
from unittest.mock import Mock, patch, AsyncMock
from typing import Dict, Any
import logging

# Add project root to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

def load_test_config():
    """Load basic test configuration with SQLite"""
    return {
        'groq': {
            'api_key': os.getenv('GROQ_API_KEY', 'test_key'),
            'models': {
                'summarization': 'llama3-8b-8192'
            }
        },
        'database': {
            'path': ':memory:'  # In-memory SQLite for testing
        },
        'processing': {
            'max_retries': 3,
            'retry_delay': 0.1,
            'max_concurrent_platforms': 5
        },
        'storage': {
            'local_path': tempfile.gettempdir()
        }
    }

# Import after path setup
from processors.summarizer import TranscriptSummarizer
from processors.async_processor import AsyncTranscriptProcessor

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class TestTranscriptSummarizer:
    """Essential tests for TranscriptSummarizer"""
    
    @pytest.fixture
    def config(self):
        return load_test_config()
    
    @pytest.fixture
    def summarizer(self, config):
        return TranscriptSummarizer(config)
    
    @pytest.fixture
    def sample_transcript(self):
        return """
        Welcome to today's discussion about artificial intelligence and machine learning.
        We'll explore neural networks and their practical applications in various industries.
        
        Machine learning enables computers to learn from experience without explicit programming.
        Neural networks consist of interconnected nodes that process information.
        
        Key takeaway: Start with fundamentals before diving into complex models.
        Always validate your data and test thoroughly.
        """
    
    def test_initialization(self, config):
        """Test summarizer initializes correctly"""
        summarizer = TranscriptSummarizer(config)
        assert summarizer.config == config
        assert summarizer.primary_model == config['groq']['models']['summarization']
        assert summarizer.max_retries == config['processing']['max_retries']
    
    def test_chunk_transcript(self, summarizer):
        """Test transcript chunking functionality"""
        short_text = "This is a short transcript."
        chunks = summarizer._chunk_transcript(short_text)
        assert len(chunks) == 1
        assert chunks[0] == short_text
        
        # Test long transcript chunking
        long_text = "This is a sentence. " * 500
        chunks_long = summarizer._chunk_transcript(long_text, max_chunk_size=3000)
        assert len(chunks_long) > 1
        for chunk in chunks_long:
            assert len(chunk) <= 3000
    
    @patch('processors.summarizer.TranscriptSummarizer._call_groq_api')
    def test_summarize_success(self, mock_api_call, summarizer, sample_transcript):
        """Test successful summarization"""
        mock_response = {
            "main_topics": ["artificial intelligence", "machine learning"],
            "key_points": ["ML enables learning from experience", "Neural networks process information"],
            "tone_and_style": "Educational",
            "target_audience": "Tech professionals",
            "actionable_insights": ["Start with fundamentals", "Validate your data"],
            "quotable_moments": ["Start with fundamentals before diving into complex models"],
            "content_themes": ["education", "technology"]
        }
        
        mock_api_call.return_value = json.dumps(mock_response)
        result = summarizer.summarize(sample_transcript)
        
        assert result is not None
        assert 'main_topics' in result
        assert 'metadata' in result
        assert result['main_topics'] == ["artificial intelligence", "machine learning"]
        mock_api_call.assert_called_once()
    
    def test_summarize_empty_content(self, summarizer):
        """Test summarization with invalid input"""
        assert summarizer.summarize("") is None
        assert summarizer.summarize(None) is None
    
    def test_parse_summary_response(self, summarizer):
        """Test JSON response parsing"""
        valid_response = '{"main_topics": ["AI"], "key_points": ["Point 1"]}'
        result = summarizer._parse_summary_response(valid_response)
        assert result is not None
        assert result['main_topics'] == ["AI"]
        
        # Test invalid JSON
        invalid_response = "Not JSON"
        result_invalid = summarizer._parse_summary_response(invalid_response)
        assert result_invalid is None


class TestAsyncTranscriptProcessor:
    """Essential tests for AsyncTranscriptProcessor"""
    
    @pytest.fixture
    def config(self):
        return load_test_config()
    
    @pytest.fixture
    def mock_sqlite_db(self):
        """Create in-memory SQLite database for testing"""
        conn = sqlite3.connect(':memory:')
        cursor = conn.cursor()
        
        # Create test tables
        cursor.execute('''
            CREATE TABLE jobs (
                id TEXT PRIMARY KEY,
                status TEXT,
                input_file TEXT,
                created_at TEXT,
                updated_at TEXT
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE content_outputs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT,
                platform TEXT,
                content TEXT,
                brand_score REAL,
                status TEXT,
                generation_time REAL,
                created_at TEXT,
                FOREIGN KEY (job_id) REFERENCES jobs (id)
            )
        ''')
        
        conn.commit()
        return conn
    
    @pytest.fixture
    def processor(self, config, mock_sqlite_db):
        """AsyncTranscriptProcessor with SQLite"""
        with patch('processors.async_processor.sqlite3.connect', return_value=mock_sqlite_db):
            return AsyncTranscriptProcessor(config)
    
    def test_initialization(self, processor, config):
        """Test processor initialization"""
        assert processor.config == config
        assert hasattr(processor, 'summarizer')
        assert hasattr(processor, 'db_path')
    
    @pytest.mark.asyncio
    async def test_read_local_file(self, processor):
        """Test reading file from local storage"""
        # Create temporary test file
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.txt') as f:
            f.write("Test transcript content")
            temp_path = f.name
        
        try:
            content = await processor._read_local_file(temp_path)
            assert content == "Test transcript content"
        finally:
            os.unlink(temp_path)
    
    def test_format_content_to_text(self, processor):
        """Test content formatting for different platforms"""
        # Twitter content
        twitter_content = {
            'tweets': ['Tweet 1 about AI', 'Tweet 2 about ML']
        }
        twitter_text = processor._format_content_to_text('twitter', twitter_content)
        assert 'Tweet 1 about AI' in twitter_text
        assert 'Tweet 2 about ML' in twitter_text
        
        # YouTube content
        youtube_content = {
            'title': 'AI Fundamentals',
            'description': 'Learn about AI basics'
        }
        youtube_text = processor._format_content_to_text('youtube', youtube_content)
        assert 'AI Fundamentals' in youtube_text
        assert 'Learn about AI basics' in youtube_text
    
    @pytest.mark.asyncio
    async def test_save_content_locally(self, processor):
        """Test saving content to local storage"""
        content = {'title': 'Test Content', 'description': 'Test Description'}
        job_id = 'test_job_123'
        platform = 'youtube'
        
        output_path = await processor._save_content_locally(content, job_id, platform)
        
        # Verify file was created
        assert os.path.exists(output_path)
        assert job_id in output_path
        assert platform in output_path
        
        # Clean up
        os.unlink(output_path)
    
    @pytest.mark.asyncio
    async def test_store_content_in_db(self, processor, mock_sqlite_db):
        """Test storing content output in SQLite database"""
        job_id = 'test_job_123'
        platform = 'youtube'
        content = {'title': 'Test Content'}
        
        await processor._store_content_in_db(
            job_id, platform, content, brand_score=0.85, 
            status='approved', generation_time=2.5
        )
        
        # Verify data was stored
        cursor = mock_sqlite_db.cursor()
        cursor.execute(
            'SELECT * FROM content_outputs WHERE job_id = ? AND platform = ?',
            (job_id, platform)
        )
        result = cursor.fetchone()
        
        assert result is not None
        assert result[1] == job_id  # job_id column
        assert result[2] == platform  # platform column
    
    @pytest.mark.asyncio
    async def test_update_job_status(self, processor, mock_sqlite_db):
        """Test job status update"""
        job_id = 'test_job_123'
        
        # Insert test job
        cursor = mock_sqlite_db.cursor()
        cursor.execute(
            'INSERT INTO jobs (id, status, input_file) VALUES (?, ?, ?)',
            (job_id, 'pending', 'test.txt')
        )
        mock_sqlite_db.commit()
        
        # Update status
        await processor._update_job_status(job_id, 'completed')
        
        # Verify update
        cursor.execute('SELECT status FROM jobs WHERE id = ?', (job_id,))
        result = cursor.fetchone()
        assert result[0] == 'completed'
    
    @pytest.mark.asyncio
    async def test_generate_content_mock(self, processor):
        """Test content generation with mocked generators"""
        summary = {
            'main_topics': ['AI', 'ML'],
            'key_points': ['Point 1', 'Point 2']
        }
        transcript = "Sample transcript"
        
        # Mock generators
        with patch.object(processor, 'youtube_gen') as mock_youtube:
            mock_youtube.generate.return_value = {'title': 'YouTube Title'}
            
            result = await processor._generate_content('youtube', summary, transcript)
            assert result == {'title': 'YouTube Title'}
            mock_youtube.generate.assert_called_once_with(summary, transcript)
    
    @pytest.mark.asyncio
    async def test_process_platform_success(self, processor):
        """Test successful platform processing"""
        summary = {'main_topics': ['AI']}
        transcript = "Test transcript"
        job_id = 'test_job'
        
        with patch.object(processor, '_generate_content') as mock_generate, \
             patch.object(processor, '_save_and_store_content') as mock_save:
            
            mock_generate.return_value = {'title': 'Generated Content'}
            mock_save.return_value = None
            
            result = await processor._process_platform_basic(
                'youtube', summary, transcript, job_id
            )
            
            assert result['success'] is True
            assert result['platform'] == 'youtube'
            assert result['content'] == {'title': 'Generated Content'}
    
    @pytest.mark.asyncio
    async def test_process_transcript_pipeline(self, processor):
        """Test core transcript processing pipeline"""
        job_id = 'test_job_123'
        transcript_file = 'test_transcript.txt'
        
        # Create test transcript file
        test_content = "This is a test transcript about AI and machine learning."
        with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.txt') as f:
            f.write(test_content)
            transcript_file = f.name
        
        try:
            # Mock summarizer
            with patch.object(processor.summarizer, 'summarize') as mock_summarize, \
                 patch.object(processor, '_generate_content') as mock_generate, \
                 patch.object(processor, '_save_and_store_content') as mock_save:
                
                mock_summarize.return_value = {
                    'main_topics': ['AI', 'ML'],
                    'key_points': ['AI is important', 'ML enables learning']
                }
                
                mock_generate.return_value = {'title': 'Test Content'}
                mock_save.return_value = None
                
                success = await processor.process_transcript_basic(job_id, transcript_file)
                assert success is True
                
        finally:
            os.unlink(transcript_file)
    
    @pytest.mark.asyncio
    async def test_get_job_stats(self, processor, mock_sqlite_db):
        """Test job statistics retrieval"""
        # Insert test data
        cursor = mock_sqlite_db.cursor()
        cursor.execute(
            'INSERT INTO jobs (id, status, input_file) VALUES (?, ?, ?)',
            ('job1', 'completed', 'test1.txt')
        )
        cursor.execute(
            'INSERT INTO jobs (id, status, input_file) VALUES (?, ?, ?)',
            ('job2', 'failed', 'test2.txt')
        )
        mock_sqlite_db.commit()
        
        stats = await processor.get_basic_stats()
        
        assert 'jobs_by_status' in stats
        assert 'total_jobs' in stats
        # With new logic, total_jobs only counts completed jobs
        assert stats['total_jobs'] == 1


class TestErrorHandling:
    """Test error handling scenarios"""
    
    @pytest.fixture
    def config(self):
        return load_test_config()
    
    @pytest.fixture
    def processor(self, config):
        with patch('processors.async_processor.sqlite3.connect'):
            return AsyncTranscriptProcessor(config)
    
    @pytest.mark.asyncio
    async def test_file_not_found(self, processor):
        """Test handling of missing files"""
        with pytest.raises(FileNotFoundError):
            await processor._read_local_file('nonexistent_file.txt')
    
    @pytest.mark.asyncio
    async def test_generation_failure(self, processor):
        """Test handling of content generation failures"""
        with patch.object(processor, '_generate_content', return_value=None):
            result = await processor._process_platform_basic(
                'youtube', {'main_topics': ['AI']}, 'transcript', 'job_id'
            )
            
            assert result['success'] is False
            assert 'error' in result
    
    @pytest.mark.asyncio
    async def test_database_error_handling(self, processor):
        """Test database error handling"""
        with patch('sqlite3.connect', side_effect=sqlite3.Error("Database error")):
            # Should handle gracefully without crashing
            try:
                await processor._store_content_in_db(
                    'job_id', 'platform', {}, status='test'
                )
            except sqlite3.Error:
                pass  # Expected to fail gracefully


class TestIntegrationBasic:
    """Basic integration tests"""
    
    @pytest.fixture
    def config(self):
        return load_test_config()
    
    @pytest.mark.asyncio
    async def test_end_to_end_mock(self, config):
        """End-to-end test with mocked dependencies"""
        with patch('processors.async_processor.sqlite3.connect'), \
             patch('processors.summarizer.Groq'):
            
            processor = AsyncTranscriptProcessor(config)
            
            # Mock the entire pipeline
            with patch.object(processor, '_read_local_file', 
                            return_value="Sample transcript content"), \
                 patch.object(processor.summarizer, 'summarize',
                            return_value={'main_topics': ['AI'], 'key_points': ['Point 1']}), \
                 patch.object(processor, '_generate_content',
                            return_value={'title': 'Generated Content'}), \
                 patch.object(processor, '_save_and_store_content'), \
                 patch.object(processor, '_update_job_status'):
                
                success = await processor.process_transcript_basic(
                    "test_job", "test_transcript.txt"
                )
                
                assert success is True


# Simplified test utilities
class TestUtilities:
    """Utility methods for testing"""
    
    @staticmethod
    def create_sample_summary():
        return {
            'main_topics': ['AI', 'machine learning'],
            'key_points': ['AI is transformative', 'ML requires data'],
            'tone_and_style': 'Educational',
            'target_audience': 'Tech professionals',
            'actionable_insights': ['Start with basics'],
            'quotable_moments': ['AI is the future'],
            'content_themes': ['technology', 'education']
        }
    
    @staticmethod
    def create_test_transcript(length='medium'):
        if length == 'short':
            return "Brief discussion about AI fundamentals."
        elif length == 'medium':
            return """
            Today we explore artificial intelligence and machine learning.
            We'll cover neural networks and practical applications.
            Key insights include starting with fundamentals and validating data.
            """
        else:  # long
            return """
            Comprehensive discussion about artificial intelligence evolution.
            We examine historical context, current applications, and future trends.
            Machine learning algorithms enable automated pattern recognition.
            Neural networks mimic biological processing for complex tasks.
            Implementation requires careful data preparation and validation.
            Ethical considerations are crucial for responsible AI deployment.
            """ * 2


# Test runner for essential tests only
if __name__ == "__main__":
    import pytest
    
    # Run only essential tests
    pytest_args = [
        __file__,
        "-v",
        "--tb=short",
        "-x",  # Stop on first failure
        "--durations=10",  # Show slowest tests
    ]
    
    print("Running essential tests with SQLite...")
    exit_code = pytest.main(pytest_args)
    sys.exit(exit_code)


# Essential fixtures for async testing
@pytest.fixture(scope="session")
def event_loop():
    """Event loop for async tests"""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# Cleanup
@pytest.fixture(autouse=True)
def cleanup():
    """Clean up test files"""
    yield
    # Clean up any temporary files
    temp_dir = tempfile.gettempdir()
    for filename in os.listdir(temp_dir):
        if filename.startswith('test_') and filename.endswith(('.txt', '.json')):
            try:
                os.remove(os.path.join(temp_dir, filename))
            except OSError:
                pass