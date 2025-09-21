"""
Test suite for core module components
Tests orchestrator and file watcher functionality with SQLite
"""

import pytest
import asyncio
import json
import tempfile
import os
import sqlite3
from unittest.mock import Mock, patch, MagicMock, AsyncMock
from pathlib import Path

# Import modules to test
from core.orchestrator import MultichannelAIAgent
from core.wasabi_watcher import FileWatcher


class TestMultichannelAIAgent:
    """Test cases for MultichannelAIAgent orchestrator"""
    
    @pytest.fixture
    def temp_config_file(self):
        """Create a temporary config file for testing"""
        config_data = {
            "groq": {
                "api_key": "test-key",
                "models": {
                    "summarization": "gpt-oss-120b",
                    "youtube": "gpt-oss-120b",
                    "twitter": "gpt-oss-120b"
                }
            },
            "wasabi": {
                "endpoint": "https://s3.wasabisys.com",
                "region": "us-east-1",
                "access_key": "test-access",
                "secret_key": "test-secret",
                "input_bucket": "test-input",
                "output_bucket": "test-output"
            },
            "database": {
                "path": ":memory:"  # Use in-memory SQLite for tests
            },
            "processing": {
                "max_retries": 3,
                "retry_delay": 5,
                "max_file_size_mb": 50
            },
            "poll_interval": 30
        }
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(config_data, f)
            temp_path = f.name
            
        yield temp_path
        
        # Cleanup
        if os.path.exists(temp_path):
            os.unlink(temp_path)
    
    @pytest.fixture
    def agent(self, temp_config_file):
        """Create agent instance for testing"""
        with patch.dict(os.environ, {
            'GROQ_API_KEY': 'test-key',
            'WASABI_ACCESS_KEY': 'test-access',
            'WASABI_SECRET_KEY': 'test-secret'
        }):
            return MultichannelAIAgent(temp_config_file)
    
    def test_agent_initialization(self, agent):
        """Test agent initializes with correct configuration"""
        assert agent.config is not None
        assert agent.config['groq']['api_key'] == 'test-key'
        assert agent.config['wasabi']['input_bucket'] == 'test-input'
        assert agent.config['database']['path'] == ':memory:'
        assert agent.running is False
        assert agent.threads == []
    
    def test_load_config_missing_file(self):
        """Test config loading with missing file raises error"""
        non_existent_path = "non_existent_config.json"
        
        with patch.dict(os.environ, {
            'GROQ_API_KEY': 'test-key',
            'WASABI_ACCESS_KEY': 'test-access',
            'WASABI_SECRET_KEY': 'test-secret'
        }):
            with pytest.raises(SystemExit):
                MultichannelAIAgent(non_existent_path)
    
    def test_validate_config_missing_env_vars(self, temp_config_file):
        """Test config validation fails with missing environment variables"""
        with pytest.raises(SystemExit):
            MultichannelAIAgent(temp_config_file)
    
    @patch('core.orchestrator.FileWatcher')
    @patch('core.orchestrator.TranscriptProcessor')
    def test_initialize_components(self, mock_processor, mock_watcher, agent):
        """Test component initialization"""
        agent.initialize_components()
        
        mock_watcher.assert_called_once_with(agent.config)
        mock_processor.assert_called_once_with(agent.config)
        assert agent.file_watcher is not None
        assert agent.processor is not None
    
    @patch('core.orchestrator.process_single_file')
    def test_process_single_file(self, mock_process, agent):
        """Test single file processing"""
        mock_process.return_value = True
        
        result = agent.process_single_file("test_transcript.txt")
        
        assert result is True
        mock_process.assert_called_once_with("test_transcript.txt", agent.config_path)
    
    def test_get_system_status_basic(self, agent):
        """Test basic system status retrieval"""
        status = agent.get_system_status()
        
        assert 'running' in status
        assert 'config_loaded' in status
        assert 'components_initialized' in status
        assert 'active_threads' in status
        assert 'total_threads' in status
        assert 'timestamp' in status
        
        assert status['running'] is False
        assert status['config_loaded'] is True
        assert status['components_initialized'] is False
        assert status['active_threads'] == 0
        assert status['total_threads'] == 0


class TestFileWatcher:
    """Test cases for FileWatcher component"""
    
    @pytest.fixture
    def mock_config(self):
        """Mock configuration for file watcher"""
        return {
            "wasabi": {
                "endpoint": "https://s3.wasabisys.com",
                "region": "us-east-1",
                "access_key": "test-access",
                "secret_key": "test-secret",
                "input_bucket": "test-input",
                "output_bucket": "test-output"
            },
            "database": {
                "path": ":memory:"
            },
            "processing": {
                "max_concurrent_files": 3,
                "max_retries": 3,
                "retry_delay": 5
            },
            "poll_interval": 30
        }
    
    @pytest.fixture
    def temp_db(self):
        """Create temporary SQLite database for testing"""
        db_path = tempfile.mktemp(suffix='.db')
        conn = sqlite3.connect(db_path)
        
        # Create jobs table
        conn.execute('''
            CREATE TABLE jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                file_hash TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                error_message TEXT,
                retry_count INTEGER DEFAULT 0
            )
        ''')
        conn.commit()
        conn.close()
        
        yield db_path
        
        # Cleanup
        if os.path.exists(db_path):
            os.unlink(db_path)
    
    @patch('core.wasabi_watcher.boto3.client')
    @patch('core.wasabi_watcher.AsyncTranscriptProcessor')
    def test_watcher_initialization(self, mock_processor, mock_boto, mock_config, temp_db):
        """Test file watcher initialization"""
        mock_config['database']['path'] = temp_db
        
        mock_s3_client = Mock()
        mock_boto.return_value = mock_s3_client
        
        mock_processor_instance = Mock()
        mock_processor.return_value = mock_processor_instance
        
        watcher = FileWatcher(mock_config)
        
        assert watcher.config == mock_config
        assert watcher.s3_client == mock_s3_client
        assert watcher.processor == mock_processor_instance
        assert isinstance(watcher.processed_files, set)
        assert watcher._running is False
        assert watcher.db_path == temp_db
    
    @patch('core.wasabi_watcher.boto3.client')
    @patch('core.wasabi_watcher.AsyncTranscriptProcessor')
    def test_is_transcript_file(self, mock_processor, mock_boto, mock_config):
        """Test transcript file detection"""
        watcher = FileWatcher(mock_config)
        
        # Valid transcript files
        assert watcher._is_transcript_file("transcript.txt")
        assert watcher._is_transcript_file("audio.srt")
        assert watcher._is_transcript_file("video.vtt")
        assert watcher._is_transcript_file("data.json")
        assert watcher._is_transcript_file("notes.md")
        
        # Invalid files
        assert not watcher._is_transcript_file("video.mp4")
        assert not watcher._is_transcript_file("audio.mp3")
        assert not watcher._is_transcript_file("image.jpg")
        assert not watcher._is_transcript_file("directory/")
    
    @patch('core.wasabi_watcher.boto3.client')
    @patch('core.wasabi_watcher.AsyncTranscriptProcessor')
    def test_get_file_hash(self, mock_processor, mock_boto, mock_config):
        """Test file hash generation"""
        mock_s3_client = Mock()
        mock_s3_client.head_object.return_value = {
            'ETag': '"abc123"',
            'ContentLength': 1024,
            'LastModified': '2023-01-01T00:00:00Z'
        }
        mock_boto.return_value = mock_s3_client
        
        watcher = FileWatcher(mock_config)
        
        hash_result = watcher._get_file_hash("test-bucket", "test-key")
        
        assert isinstance(hash_result, str)
        assert len(hash_result) == 32  # MD5 hash length
        mock_s3_client.head_object.assert_called_once_with(Bucket="test-bucket", Key="test-key")
    
    @patch('core.wasabi_watcher.boto3.client')
    @patch('core.wasabi_watcher.AsyncTranscriptProcessor')
    @pytest.mark.asyncio
    async def test_scan_for_new_files(self, mock_processor, mock_boto, mock_config):
        """Test scanning for new files"""
        # Mock S3 client and paginator
        mock_s3_client = Mock()
        mock_paginator = Mock()
        mock_s3_client.get_paginator.return_value = mock_paginator
        
        # Mock page iterator with sample files
        mock_page_iterator = [
            {
                'Contents': [
                    {
                        'Key': 'transcript1.txt',
                        'Size': 1024,
                        'LastModified': '2023-01-01T00:00:00Z'
                    },
                    {
                        'Key': 'transcript2.srt',
                        'Size': 2048,
                        'LastModified': '2023-01-02T00:00:00Z'
                    },
                    {
                        'Key': 'video.mp4',  # Should be filtered out
                        'Size': 1000000,
                        'LastModified': '2023-01-03T00:00:00Z'
                    }
                ]
            }
        ]
        mock_paginator.paginate.return_value = mock_page_iterator
        
        # Mock head_object for file hash generation
        mock_s3_client.head_object.side_effect = [
            {
                'ETag': '"hash1"',
                'ContentLength': 1024,
                'LastModified': '2023-01-01T00:00:00Z'
            },
            {
                'ETag': '"hash2"',
                'ContentLength': 2048,
                'LastModified': '2023-01-02T00:00:00Z'
            }
        ]
        
        mock_boto.return_value = mock_s3_client
        
        watcher = FileWatcher(mock_config)
        
        new_files = await watcher.scan_for_new_files()
        
        assert len(new_files) == 2
        assert new_files[0]['key'] == 'transcript1.txt'
        assert new_files[1]['key'] == 'transcript2.srt'
        assert all('hash' in file_info for file_info in new_files)
    
    @patch('core.wasabi_watcher.boto3.client')
    @patch('core.wasabi_watcher.AsyncTranscriptProcessor')
    @pytest.mark.asyncio
    async def test_create_job_record(self, mock_processor, mock_boto, mock_config, temp_db):
        """Test job record creation in SQLite"""
        mock_config['database']['path'] = temp_db
        
        watcher = FileWatcher(mock_config)
        
        job_id = await watcher._create_job_record("test_transcript.txt", "hash123")
        
        assert isinstance(job_id, int)
        assert job_id > 0
        
        # Verify job was created in database
        conn = sqlite3.connect(temp_db)
        cursor = conn.execute(
            "SELECT filename, file_hash, status FROM jobs WHERE id = ?", 
            (job_id,)
        )
        row = cursor.fetchone()
        conn.close()
        
        assert row is not None
        assert row[0] == "test_transcript.txt"
        assert row[1] == "hash123"
        assert row[2] == "pending"
    
    @patch('core.wasabi_watcher.boto3.client')
    @patch('core.wasabi_watcher.AsyncTranscriptProcessor')
    @pytest.mark.asyncio
    async def test_update_job_status(self, mock_processor, mock_boto, mock_config, temp_db):
        """Test job status update in SQLite"""
        mock_config['database']['path'] = temp_db
        
        watcher = FileWatcher(mock_config)
        
        # Create a job first
        job_id = await watcher._create_job_record("test.txt", "hash123")
        
        # Update its status
        await watcher._update_job_status(job_id, 'completed')
        
        # Verify status was updated
        conn = sqlite3.connect(temp_db)
        cursor = conn.execute("SELECT status FROM jobs WHERE id = ?", (job_id,))
        status = cursor.fetchone()[0]
        conn.close()
        
        assert status == 'completed'
    
    @patch('core.wasabi_watcher.boto3.client')
    @patch('core.wasabi_watcher.AsyncTranscriptProcessor')
    @pytest.mark.asyncio
    async def test_process_file_success(self, mock_processor_class, mock_boto, mock_config, temp_db):
        """Test successful file processing with SQLite"""
        mock_config['database']['path'] = temp_db
        
        # Mock processor
        mock_processor_instance = Mock()
        mock_processor_instance.process_transcript = AsyncMock(return_value=True)
        mock_processor_class.return_value = mock_processor_instance
        
        watcher = FileWatcher(mock_config)
        
        file_info = {
            'key': 'test.txt',
            'hash': 'abc123',
            'size': 1024
        }
        
        result = await watcher.process_file(file_info)
        
        assert result is True
        assert 'abc123' in watcher.processed_files
        mock_processor_instance.process_transcript.assert_called_once()
    
    @patch('core.wasabi_watcher.boto3.client')
    @patch('core.wasabi_watcher.AsyncTranscriptProcessor')
    @pytest.mark.asyncio
    async def test_process_files_batch(self, mock_processor, mock_boto, mock_config):
        """Test batch file processing"""
        watcher = FileWatcher(mock_config)
        
        # Mock the process_file method
        async def mock_process_file(file_info):
            return file_info['key'] != 'fail.txt'  # Simulate one failure
        
        watcher.process_file = mock_process_file
        
        files = [
            {'key': 'file1.txt', 'hash': 'hash1', 'size': 1024},
            {'key': 'file2.txt', 'hash': 'hash2', 'size': 2048},
            {'key': 'fail.txt', 'hash': 'hash3', 'size': 512}
        ]
        
        results = await watcher.process_files_batch(files)
        
        assert results['processed'] == 2
        assert results['failed'] == 1
    
    @patch('core.wasabi_watcher.boto3.client')
    @patch('core.wasabi_watcher.AsyncTranscriptProcessor')
    def test_get_status(self, mock_processor, mock_boto, mock_config):
        """Test status retrieval"""
        watcher = FileWatcher(mock_config)
        
        status = watcher.get_status()
        
        assert 'processed_files_count' in status
        assert 'last_scan' in status
        assert 'running' in status
        assert 'config_loaded' in status
        assert 'connections' in status
        
        assert status['running'] is False
        assert status['config_loaded'] is True


class TestDatabaseOperations:
    """Test SQLite database operations"""
    
    @pytest.fixture
    def temp_db(self):
        """Create temporary SQLite database"""
        db_path = tempfile.mktemp(suffix='.db')
        yield db_path
        if os.path.exists(db_path):
            os.unlink(db_path)
    
    def test_database_initialization(self, temp_db):
        """Test database table creation"""
        config = {
            "database": {"path": temp_db},
            "wasabi": {"input_bucket": "test"},
            "processing": {"max_retries": 3}
        }
        
        with patch('core.wasabi_watcher.boto3.client'):
            with patch('core.wasabi_watcher.AsyncTranscriptProcessor'):
                FileWatcher(config)
        
        # Verify table exists
        conn = sqlite3.connect(temp_db)
        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='jobs'"
        )
        table_exists = cursor.fetchone() is not None
        conn.close()
        
        assert table_exists
    
    def test_job_crud_operations(self, temp_db):
        """Test CRUD operations on jobs table"""
        config = {
            "database": {"path": temp_db},
            "wasabi": {"input_bucket": "test"},
            "processing": {"max_retries": 3}
        }
        
        with patch('core.wasabi_watcher.boto3.client'):
            with patch('core.wasabi_watcher.AsyncTranscriptProcessor'):
                watcher = FileWatcher(config)
        
        # Create job
        conn = sqlite3.connect(temp_db)
        cursor = conn.execute(
            "INSERT INTO jobs (filename, file_hash, status) VALUES (?, ?, ?)",
            ("test.txt", "hash123", "pending")
        )
        job_id = cursor.lastrowid
        conn.commit()
        
        # Read job
        cursor = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,))
        job = cursor.fetchone()
        assert job[1] == "test.txt"  # filename
        assert job[2] == "hash123"   # file_hash
        assert job[3] == "pending"   # status
        
        # Update job
        conn.execute(
            "UPDATE jobs SET status = ? WHERE id = ?",
            ("completed", job_id)
        )
        conn.commit()
        
        cursor = conn.execute("SELECT status FROM jobs WHERE id = ?", (job_id,))
        status = cursor.fetchone()[0]
        assert status == "completed"
        
        conn.close()


class TestErrorHandling:
    """Test error handling in core components"""
    
    def test_agent_init_invalid_json(self):
        """Test agent initialization with invalid JSON config"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            f.write("invalid json content")
            temp_path = f.name
        
        try:
            with pytest.raises(SystemExit):
                MultichannelAIAgent(temp_path)
        finally:
            os.unlink(temp_path)
    
    @patch('core.wasabi_watcher.boto3.client')
    def test_watcher_s3_connection_failure(self, mock_boto):
        """Test file watcher with S3 connection failure"""
        mock_boto.side_effect = Exception("Connection failed")
        
        config = {
            "wasabi": {
                "endpoint": "https://s3.wasabisys.com",
                "access_key": "test",
                "secret_key": "test",
                "input_bucket": "test"
            },
            "database": {"path": ":memory:"}
        }
        
        with pytest.raises(Exception, match="Connection failed"):
            FileWatcher(config)
    
    def test_database_connection_failure(self):
        """Test file watcher with database connection failure"""
        config = {
            "wasabi": {"input_bucket": "test"},
            "database": {"path": "/invalid/path/to/database.db"}
        }
        
        with patch('core.wasabi_watcher.boto3.client'):
            with patch('core.wasabi_watcher.AsyncTranscriptProcessor'):
                with pytest.raises((sqlite3.Error, OSError)):
                    FileWatcher(config)


@pytest.mark.integration
class TestIntegration:
    """Integration tests for core components with SQLite"""
    
    @pytest.fixture
    def full_config(self, temp_db):
        """Complete configuration for integration tests"""
        return {
            "groq": {
                "api_key": "test-groq-key",
                "models": {
                    "summarization": "gpt-oss-120b",
                    "youtube": "gpt-oss-120b",
                    "twitter": "gpt-oss-120b"
                }
            },
            "wasabi": {
                "endpoint": "https://s3.wasabisys.com",
                "region": "us-east-1",
                "access_key": "test-access",
                "secret_key": "test-secret",
                "input_bucket": "test-input",
                "output_bucket": "test-output"
            },
            "database": {
                "path": temp_db
            },
            "processing": {
                "max_retries": 3,
                "max_concurrent_files": 2
            },
            "poll_interval": 5
        }
    
    @pytest.fixture
    def temp_db(self):
        """Create temporary database for integration tests"""
        db_path = tempfile.mktemp(suffix='.db')
        yield db_path
        if os.path.exists(db_path):
            os.unlink(db_path)
    
    @patch('core.orchestrator.FileWatcher')
    @patch('core.orchestrator.TranscriptProcessor')
    def test_agent_component_integration(self, mock_processor, mock_watcher, full_config):
        """Test integration between agent and its components"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(full_config, f)
            config_path = f.name
        
        try:
            with patch.dict(os.environ, {
                'GROQ_API_KEY': 'test-key',
                'WASABI_ACCESS_KEY': 'test-access',
                'WASABI_SECRET_KEY': 'test-secret'
            }):
                agent = MultichannelAIAgent(config_path)
                agent.initialize_components()
                
                # Verify components are initialized with correct config
                mock_watcher.assert_called_once_with(agent.config)
                mock_processor.assert_called_once_with(agent.config)
                
                # Verify system status includes all components
                status = agent.get_system_status()
                assert status['components_initialized'] is True
                
        finally:
            os.unlink(config_path)


if __name__ == "__main__":
    # Run tests with pytest
    pytest.main([__file__, "-v"])