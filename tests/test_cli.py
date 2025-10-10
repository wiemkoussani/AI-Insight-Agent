#!/usr/bin/env python3
"""
Essential test suite for CLI components
Tests core command-line interface functionality with minimal dependencies
"""

import unittest
import tempfile
import json
import os
import sys
import sqlite3
from pathlib import Path
from unittest.mock import patch, MagicMock, Mock
from io import StringIO

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from cli.main import main, create_parser, validate_config, check_config_exists
    from cli.commands.process import ProcessCommand
    from cli.commands.watch import WatchCommand  # Simplified from WasabiWatchCommand
except ImportError as e:
    print(f"Import error: {e}")
    sys.exit(1)


class TestCLIArgumentParsing(unittest.TestCase):
    """Test CLI argument parsing and validation"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.parser = create_parser()
        
    def test_parser_creation(self):
        """Test that parser is created successfully"""
        self.assertIsNotNone(self.parser)
        
    def test_valid_commands(self):
        """Test core commands are accepted"""
        valid_commands = ['process', 'watch', 'status', 'init']
        
        for command in valid_commands:
            args = self.parser.parse_args([command])
            self.assertEqual(args.command, command)
            
    def test_process_command_with_file(self):
        """Test process command with file argument"""
        args = self.parser.parse_args(['process', '--file', 'test.txt'])
        self.assertEqual(args.command, 'process')
        self.assertEqual(args.file, 'test.txt')
        
    def test_process_command_with_job_id(self):
        """Test process command with job ID argument"""
        args = self.parser.parse_args(['process', '--job-id', '123'])
        self.assertEqual(args.command, 'process')
        self.assertEqual(args.job_id, '123')
        
    def test_config_path_option(self):
        """Test custom config path option"""
        args = self.parser.parse_args(['status', '--config', 'custom.json'])
        self.assertEqual(args.config, 'custom.json')
        
    def test_log_level_option(self):
        """Test log level option"""
        args = self.parser.parse_args(['process', '--log-level', 'DEBUG', '--file', 'test.txt'])
        self.assertEqual(args.log_level, 'DEBUG')


class TestConfigValidation(unittest.TestCase):
    """Test configuration file validation"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.temp_dir = tempfile.mkdtemp()
        self.config_file = os.path.join(self.temp_dir, 'test_config.json')
        
        # Valid test config for SQLite-based system
        self.valid_config = {
            "database": {
                "path": "test.db"
            },
            "groq": {
                "api_key": "test_key",
                "models": {
                    "summarization": "llama3-8b-8192"
                }
            },
            "storage": {
                "local_path": "./data",
                "input_folder": "input",
                "output_folder": "output"
            },
            "processing": {
                "max_retries": 3,
                "retry_delay": 1
            }
        }
        
    def tearDown(self):
        """Clean up test fixtures"""
        import shutil
        shutil.rmtree(self.temp_dir)
        
    def test_config_file_exists_check(self):
        """Test config file existence check"""
        # Non-existent file
        self.assertFalse(check_config_exists('nonexistent.json'))
        
        # Create config file
        with open(self.config_file, 'w') as f:
            json.dump(self.valid_config, f)
            
        self.assertTrue(check_config_exists(self.config_file))
        
    @patch.dict(os.environ, {'GROQ_API_KEY': 'test_key'})
    def test_valid_config_validation(self):
        """Test validation of valid config"""
        with open(self.config_file, 'w') as f:
            json.dump(self.valid_config, f)
            
        self.assertTrue(validate_config(self.config_file))
        
    def test_invalid_json_config(self):
        """Test validation of invalid JSON config"""
        with open(self.config_file, 'w') as f:
            f.write('{"invalid": json}')  # Invalid JSON
            
        self.assertFalse(validate_config(self.config_file))
        
    def test_missing_sections_config(self):
        """Test validation of config with missing sections"""
        incomplete_config = {"groq": {}}  # Missing required sections
        
        with open(self.config_file, 'w') as f:
            json.dump(incomplete_config, f)
            
        self.assertFalse(validate_config(self.config_file))


class TestProcessCommand(unittest.TestCase):
    """Test process command functionality"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.temp_dir = tempfile.mkdtemp()
        self.config_file = os.path.join(self.temp_dir, 'test_config.json')
        
        # Create test config
        test_config = {
            "database": {
                "path": ":memory:"
            },
            "groq": {
                "api_key": "test_key",
                "models": {
                    "summarization": "llama3-8b-8192"
                }
            },
            "storage": {
                "local_path": self.temp_dir,
                "input_folder": "input",
                "output_folder": "output"
            },
            "processing": {
                "max_retries": 3,
                "retry_delay": 0.1
            }
        }
        
        with open(self.config_file, 'w') as f:
            json.dump(test_config, f)
            
        # Create input/output directories
        os.makedirs(os.path.join(self.temp_dir, 'input'), exist_ok=True)
        os.makedirs(os.path.join(self.temp_dir, 'output'), exist_ok=True)
            
    def tearDown(self):
        """Clean up test fixtures"""
        import shutil
        shutil.rmtree(self.temp_dir)
        
    @patch('cli.commands.process.AsyncTranscriptProcessor')
    @patch('sqlite3.connect')
    def test_process_command_initialization(self, mock_sqlite, mock_processor):
        """Test ProcessCommand initialization"""
        mock_conn = Mock()
        mock_sqlite.return_value = mock_conn
        
        cmd = ProcessCommand(self.config_file)
        
        self.assertIsNotNone(cmd.config)
        self.assertIsNotNone(cmd.processor)
        
    @patch('cli.commands.process.AsyncTranscriptProcessor')
    @patch('sqlite3.connect')
    def test_create_job_for_file(self, mock_sqlite, mock_processor):
        """Test job creation for file processing"""
        # Mock SQLite connection
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_cursor.lastrowid = 123
        mock_conn.cursor.return_value = mock_cursor
        mock_sqlite.return_value = mock_conn
        
        cmd = ProcessCommand(self.config_file)
        job_id = cmd._create_job_for_file('test_transcript.txt')
        
        self.assertEqual(job_id, 123)
        mock_cursor.execute.assert_called()
        mock_conn.commit.assert_called()
        
    @patch('cli.commands.process.AsyncTranscriptProcessor')
    @patch('sqlite3.connect')
    def test_process_file_success(self, mock_sqlite, mock_processor):
        """Test successful file processing"""
        # Create test input file
        test_file = os.path.join(self.temp_dir, 'input', 'test.txt')
        with open(test_file, 'w') as f:
            f.write("Test transcript content")
        
        # Mock SQLite and processor
        mock_conn = Mock()
        mock_cursor = Mock()
        mock_cursor.lastrowid = 123
        mock_conn.cursor.return_value = mock_cursor
        mock_sqlite.return_value = mock_conn
        
        mock_processor_instance = Mock()
        mock_processor_instance.process_transcript_basic.return_value = True
        mock_processor.return_value = mock_processor_instance
        
        cmd = ProcessCommand(self.config_file)
        success = cmd.process_file('test.txt')
        
        self.assertTrue(success)


class TestWatchCommand(unittest.TestCase):
    """Test watch command functionality"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.temp_dir = tempfile.mkdtemp()
        self.config_file = os.path.join(self.temp_dir, 'test_config.json')
        
        # Create test config
        test_config = {
            "database": {
                "path": ":memory:"
            },
            "groq": {
                "api_key": "test_key"
            },
            "storage": {
                "local_path": self.temp_dir,
                "input_folder": "input",
                "output_folder": "output"
            },
            "processing": {
                "max_concurrent_files": 3,
                "max_retries": 3,
                "retry_delay": 0.1
            },
            "poll_interval": 30
        }
        
        with open(self.config_file, 'w') as f:
            json.dump(test_config, f)
            
        # Create directories
        os.makedirs(os.path.join(self.temp_dir, 'input'), exist_ok=True)
        os.makedirs(os.path.join(self.temp_dir, 'output'), exist_ok=True)
            
    def tearDown(self):
        """Clean up test fixtures"""
        import shutil
        shutil.rmtree(self.temp_dir)
        
    def test_watch_command_initialization(self):
        """Test WatchCommand initialization"""
        cmd = WatchCommand(self.config_file)
        
        self.assertIsNotNone(cmd.config)
        self.assertEqual(cmd.config['poll_interval'], 30)
        self.assertEqual(cmd.config['processing']['max_concurrent_files'], 3)
        
    def test_set_poll_interval(self):
        """Test setting poll interval"""
        cmd = WatchCommand(self.config_file)
        cmd.set_poll_interval(60)
        
        self.assertEqual(cmd.config['poll_interval'], 60)
        
    def test_set_max_concurrent(self):
        """Test setting max concurrent files"""
        cmd = WatchCommand(self.config_file)
        cmd.set_max_concurrent(5)
        
        self.assertEqual(cmd.config['processing']['max_concurrent_files'], 5)
        
    def test_scan_for_files(self):
        """Test scanning for new files"""
        # Create test files
        test_files = ['file1.txt', 'file2.txt']
        for filename in test_files:
            filepath = os.path.join(self.temp_dir, 'input', filename)
            with open(filepath, 'w') as f:
                f.write("Test content")
        
        cmd = WatchCommand(self.config_file)
        found_files = cmd._scan_for_files()
        
        self.assertEqual(len(found_files), 2)
        self.assertTrue(any('file1.txt' in f for f in found_files))
        self.assertTrue(any('file2.txt' in f for f in found_files))


class TestCLIIntegration(unittest.TestCase):
    """Test CLI integration and end-to-end functionality"""
    
    def setUp(self):
        """Set up test fixtures"""
        self.temp_dir = tempfile.mkdtemp()
        self.config_file = os.path.join(self.temp_dir, 'test_config.json')
        
        # Create test config
        test_config = {
            "database": {
                "path": ":memory:"
            },
            "groq": {
                "api_key": "test_key",
                "models": {
                    "summarization": "llama3-8b-8192"
                }
            },
            "storage": {
                "local_path": self.temp_dir,
                "input_folder": "input",
                "output_folder": "output"
            },
            "processing": {
                "max_retries": 3,
                "retry_delay": 0.1
            }
        }
        
        with open(self.config_file, 'w') as f:
            json.dump(test_config, f)
            
    def tearDown(self):
        """Clean up test fixtures"""
        import shutil
        shutil.rmtree(self.temp_dir)
        
    @patch.dict(os.environ, {'GROQ_API_KEY': 'test_key'})
    @patch('sys.argv', ['cli', 'init'])
    @patch('cli.main.setup_directories')
    @patch('cli.main.initialize_database')
    def test_init_command(self, mock_init_db, mock_setup_dirs):
        """Test init command execution"""
        mock_setup_dirs.return_value = True
        mock_init_db.return_value = True
        
        with patch('sys.exit') as mock_exit:
            main()
            mock_exit.assert_called_with(0)
            
    @patch.dict(os.environ, {'GROQ_API_KEY': 'test_key'})
    @patch('sys.argv', ['cli', 'process', '--file', 'test.txt', '--config', 'test_config.json'])
    @patch('cli.main.ProcessCommand')
    def test_process_command(self, mock_process_cmd):
        """Test process command execution"""
        mock_cmd_instance = Mock()
        mock_cmd_instance.process_file.return_value = True
        mock_process_cmd.return_value = mock_cmd_instance
        
        with patch('sys.exit') as mock_exit:
            main()
            mock_exit.assert_called_with(0)
            
    @patch.dict(os.environ, {'GROQ_API_KEY': 'test_key'})
    def test_status_command(self):
        """Test status command execution"""
        with patch('sys.argv', ['cli', 'status', '--config', self.config_file]):
            with patch('cli.main.get_system_status') as mock_status:
                mock_status.return_value = {
                    'database': 'connected',
                    'storage': 'accessible',
                    'total_jobs': 0,
                    'active_jobs': 0
                }
                
                with patch('sys.exit') as mock_exit:
                    main()
                    mock_exit.assert_called_with(0)


class TestCLIErrorHandling(unittest.TestCase):
    """Test CLI error handling and edge cases"""
    
    def test_missing_config_file(self):
        """Test behavior when config file is missing"""
        with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
            result = check_config_exists('nonexistent.json')
            self.assertFalse(result)
            
    def test_process_without_required_args(self):
        """Test process command without file or job-id"""
        temp_dir = tempfile.mkdtemp()
        config_file = os.path.join(temp_dir, 'config.json')
        
        # Create minimal config
        with open(config_file, 'w') as f:
            json.dump({
                "database": {"path": ":memory:"},
                "groq": {"api_key": "test"},
                "storage": {"local_path": "./data"}
            }, f)
            
        try:
            with patch('sys.argv', ['cli', 'process', '--config', config_file]):
                with patch('sys.exit') as mock_exit:
                    with patch.dict(os.environ, {'GROQ_API_KEY': 'test'}):
                        main()
                        mock_exit.assert_called_with(1)  # Should fail
        finally:
            import shutil
            shutil.rmtree(temp_dir)
            
    @patch('sys.argv', ['cli', 'invalid_command'])
    def test_invalid_command_handling(self):
        """Test handling of invalid commands"""
        with patch('sys.exit') as mock_exit:
            try:
                main()
            except SystemExit:
                pass  # Expected due to invalid command


class TestCLIUtilities(unittest.TestCase):
    """Test CLI utility functions"""
    
    def test_logging_setup(self):
        """Test logging configuration setup"""
        from cli.main import setup_logging
        
        # Test basic setup
        setup_logging('INFO')
        
        # Verify logger is configured
        import logging
        test_logger = logging.getLogger('test')
        self.assertTrue(test_logger.getEffectiveLevel() <= logging.INFO)
        
    def test_directory_creation(self):
        """Test directory creation utility"""
        temp_dir = tempfile.mkdtemp()
        
        try:
            from cli.main import setup_directories
            config = {
                "storage": {
                    "local_path": temp_dir,
                    "input_folder": "input",
                    "output_folder": "output"
                }
            }
            
            result = setup_directories(config)
            self.assertTrue(result)
            
            # Verify directories were created
            self.assertTrue(os.path.exists(os.path.join(temp_dir, 'input')))
            self.assertTrue(os.path.exists(os.path.join(temp_dir, 'output')))
            
        finally:
            import shutil
            shutil.rmtree(temp_dir)


class TestDatabaseOperations(unittest.TestCase):
    """Test database-related CLI operations"""
    
    def test_database_initialization(self):
        """Test database table creation"""
        from cli.main import initialize_database
        
        # Test with in-memory database
        config = {"database": {"path": ":memory:"}}
        result = initialize_database(config)
        
        self.assertTrue(result)
        
    def test_database_connection_error(self):
        """Test handling of database connection errors"""
        from cli.main import initialize_database
        
        # Test with invalid database path
        config = {"database": {"path": "/invalid/path/db.sqlite"}}
        result = initialize_database(config)
        
        self.assertFalse(result)


def run_essential_cli_tests():
    """Run essential CLI tests only"""
    # Create test suite with essential tests
    test_suite = unittest.TestSuite()
    
    # Core test classes
    essential_test_classes = [
        TestCLIArgumentParsing,
        TestConfigValidation,
        TestProcessCommand,
        TestWatchCommand,
        TestCLIIntegration,
        TestCLIErrorHandling,
        TestCLIUtilities,
        TestDatabaseOperations
    ]
    
    for test_class in essential_test_classes:
        tests = unittest.TestLoader().loadTestsFromTestCase(test_class)
        test_suite.addTests(tests)
    
    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(test_suite)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    import sys
    import logging
    
    # Set up minimal logging for tests
    logging.basicConfig(
        level=logging.WARNING,
        format='%(levelname)s - %(message)s'
    )
    
    print("Running essential CLI tests...")
    success = run_essential_cli_tests()
    
    if success:
        print("All essential CLI tests passed!")
        sys.exit(0)
    else:
        print("Some CLI tests failed!")
        sys.exit(1)