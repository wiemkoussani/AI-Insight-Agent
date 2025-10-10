#!/usr/bin/env python3
"""
Main orchestrator for Multichannel AI Content Agent
Coordinates file watching, processing, and content generation
"""
import threading
import time
import os
import sys
import json
import logging
import signal
import argparse
from typing import Dict, Any
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables first
load_dotenv()
import sys
import codecs

# Fix Windows console encoding for Unicode characters
if sys.platform == "win32":
    try:
        # Try to set UTF-8 encoding for Windows console
        sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
        sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')
    except:
        # Fallback if the above fails
        pass

# Import our modules
try:
    from core.wasabi_watcher import FileWatcher
    from processors.transcript_processor import TranscriptProcessor
    from utils.helpers import process_single_file  # Import from the new utils file
    from processors.summarizer import TranscriptSummarizer
except ImportError as e:
    print(f"Import error: {e}")
    print("Make sure all required modules are in the same directory")
    sys.exit(1)

# Configure logging
def setup_logging(log_level: str = "INFO"):
    """Set up centralized logging configuration"""
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    
    # Create logs directory if it doesn't exist
    Path("logs").mkdir(exist_ok=True)
    
    logging.basicConfig(
        level=getattr(logging, log_level.upper()),
        format=log_format,
        handlers=[
            logging.FileHandler(f'logs/multichannel_agent_{int(time.time())}.log'),
            logging.StreamHandler(sys.stdout)
        ]
    )
    
    # Suppress some noisy loggers
    logging.getLogger('boto3').setLevel(logging.WARNING)
    logging.getLogger('botocore').setLevel(logging.WARNING)
    logging.getLogger('urllib3').setLevel(logging.WARNING)

logger = logging.getLogger(__name__)

class MultichannelAIAgent:
    def __init__(self, config_path: str = "config.json"):
        """Initialize the main orchestrator"""
        self.config_path = config_path
        self.config = self._load_config()
        self.file_watcher = None
        self.processor = None
        self.running = False
        self.threads = []
        
        # Set up signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
        
        logger.info("Multichannel AI Content Agent initialized")
        
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from file and environment variables"""
        try:
            if not os.path.exists(self.config_path):
                logger.error(f"Configuration file {self.config_path} not found")
                self._create_default_config()
                logger.info(f"Created default config at {self.config_path}")
                logger.info("Please update the configuration with your settings")
                sys.exit(1)
                
            with open(self.config_path, 'r') as f:
                config = json.load(f)
                
            # Merge with environment variables
            config = self._merge_with_env_vars(config)
            self._validate_config(config)
            logger.info("Configuration loaded and validated successfully")
            return config
            
        except Exception as e:
            logger.error(f"Failed to load configuration: {e}")
            sys.exit(1)

    def _create_default_config(self):
        """Create a default configuration file with correct structure"""
        default_config = {
            "groq": {
                "models": {
                    "summarization": "gpt-oss-120b",
                    "youtube": "gpt-oss-120b",
                    "twitter": "gpt-oss-120b",
                    "telegram": "gpt-oss-20b"
                },
                "fallback_models": {
                    "summarization": ["llama-3.3-70b", "qwen-3-32b"],
                    "youtube": ["llama-3.3-70b", "gpt-oss-20b"],
                    "twitter": ["llama-3.3-70b", "gpt-oss-20b"],
                    "telegram": ["llama-3.3-70b", "qwen-3-32b"]
                }
            },
            "content_generation": {
                "youtube": {
                    "max_title_length": 100,
                    "max_description_length": 5000,
                    "max_tags": 15
                },
                "twitter": {
                    "max_tweets_per_thread": 20,
                    "max_tweet_length": 280
                },
                "telegram": {
                    "max_post_length": 4096
                }
            },
            "processing": {
                "max_retries": 3,
                "retry_delay": 5,
                "chunk_size": 4096,
                "max_file_size_mb": 50
            },
            "brand_validation": {
                "min_similarity_score": 0.7,
                "embedding_model": "BAAI/bge-large-en-v1.5"
            },
            "poll_interval": 30
        }
        
        with open(self.config_path, 'w') as f:
            json.dump(default_config, f, indent=2)

    def _merge_with_env_vars(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Merge environment variables with config"""
        # Ensure config has all required sections
        if 'wasabi' not in config:
            config['wasabi'] = {}
        if 'supabase' not in config:
            config['supabase'] = {}
        if 'groq' not in config:
            config['groq'] = {}
        if 'processing' not in config:
            config['processing'] = {}
        
        # Wasabi configuration
        config['wasabi'] = {
            'endpoint': os.getenv('WASABI_ENDPOINT', 'https://s3.wasabisys.com'),
            'region': os.getenv('WASABI_REGION', 'us-east-1'),
            'access_key': os.getenv('WASABI_ACCESS_KEY', ''),
            'secret_key': os.getenv('WASABI_SECRET_KEY', ''),
            'input_bucket': os.getenv('WASABI_INPUT_BUCKET', 'input-transcripts'),
            'output_bucket': os.getenv('WASABI_OUTPUT_BUCKET', 'output-content')
        }
        
        # Sqlite configuration
        if 'database' not in config:
            config['database'] = {
                'type': 'sqlite',
                'path': 'data/content.db',
                'backup_path': 'data/backups/',
                'auto_backup': True,
                'backup_interval_hours': 24
            }
        
        # Allow database path override from environment
        db_path = os.getenv('DATABASE_PATH')
        if db_path:
            config['database']['path'] = db_path
        
        # Groq configuration - preserve model config from JSON but ensure proper structure
        existing_groq = config.get('groq', {})
        config['groq'] = {
            'api_key': os.getenv('GROQ_API_KEY', ''),
            'models': existing_groq.get('models', {
                "summarization": "gpt-oss-120b",
                "youtube": "gpt-oss-120b", 
                "twitter": "gpt-oss-120b",
                "telegram": "gpt-oss-20b"
            }),
            'fallback_models': existing_groq.get('fallback_models', {
                "summarization": ["llama-3.3-70b", "qwen-3-32b"],
                "youtube": ["llama-3.3-70b", "gpt-oss-20b"],
                "twitter": ["llama-3.3-70b", "gpt-oss-20b"], 
                "telegram": ["llama-3.3-70b", "qwen-3-32b"]
            })
        }
        
        # Processing configuration - preserve settings from JSON
        existing_processing = config.get('processing', {})
        config['processing'] = {
            'max_retries': int(os.getenv('MAX_RETRIES', existing_processing.get('max_retries', 3))),
            'retry_delay': int(os.getenv('RETRY_DELAY', existing_processing.get('retry_delay', 5))),
            'chunk_size': int(os.getenv('CHUNK_SIZE', existing_processing.get('chunk_size', 4096))),
            'max_file_size_mb': int(os.getenv('MAX_FILE_SIZE_MB', existing_processing.get('max_file_size_mb', 50)))
        }
        
        # Content generation settings (preserve from JSON)
        if 'content_generation' not in config:
            config['content_generation'] = {
                "youtube": {
                    "max_title_length": 100,
                    "max_description_length": 5000,
                    "max_tags": 15
                },
                "twitter": {
                    "max_tweets_per_thread": 20,
                    "max_tweet_length": 280
                },
                "telegram": {
                    "max_post_length": 4096
                }
            }
        
        # Add other configurations
        config['poll_interval'] = int(os.getenv('POLL_INTERVAL', config.get('poll_interval', 30)))
        
        # Pinecone configuration (if needed)
        if 'pinecone' not in config:
            config['pinecone'] = {}
        config['pinecone'] = {
            'api_key': os.getenv('PINECONE_API_KEY', ''),
            'environment': os.getenv('PINECONE_ENVIRONMENT', ''),
            'index_name': os.getenv('PINECONE_INDEX_NAME', 'content-embeddings')
        }
        
        # Slack configuration (if needed)
        if 'slack' not in config:
            config['slack'] = {}
        config['slack'] = {
            'webhook_url': os.getenv('SLACK_WEBHOOK_URL', '')
        }
        
        return config
        
    def _validate_config(self, config: Dict[str, Any]):
        """Validate required configuration"""
        required_env_vars = [
            'WASABI_ACCESS_KEY', 'WASABI_SECRET_KEY',
            'GROQ_API_KEY'
        ]
        
        missing_vars = []
        for var in required_env_vars:
            if not os.getenv(var):
                missing_vars.append(var)
                
        if missing_vars:
            raise ValueError(f"Missing required environment variables: {', '.join(missing_vars)}")
                
        logger.info("Configuration validation passed")
            
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully"""
        logger.info(f"Received signal {signum}, initiating graceful shutdown...")
        self.stop()
        
    def initialize_components(self):
        """Initialize all system components"""
        try:
            logger.info("Initializing system components...")
            
            # Initialize file watcher
            self.file_watcher = FileWatcher(self.config)
            logger.info("File watcher initialized")
            
            # Initialize transcript processor
            self.processor = TranscriptProcessor(self.config)
            logger.info("Transcript processor initialized")
            
            logger.info("All components initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize components: {e}")
            raise
            
    def start_file_watcher(self):
        """Start the file watcher in a separate thread"""
        def watcher_thread():
            try:
                logger.info("Starting file watcher thread...")
                self.file_watcher.run()
            except Exception as e:
                logger.error(f"File watcher thread failed: {e}")
                self.running = False
                
        thread = threading.Thread(target=watcher_thread, daemon=True)
        thread.start()
        self.threads.append(thread)
        logger.info("File watcher thread started")
        
    def run_continuous(self):
        """Run the agent in continuous monitoring mode"""
        try:
            self.initialize_components()
            self.running = True
            
            logger.info("Starting Multichannel AI Content Agent in continuous mode")
            
            # Start file watcher
            self.start_file_watcher()
            
            # Main monitoring loop
            while self.running:
                try:
                    # Check system health
                    self._health_check()
                    
                    # Sleep for a bit
                    time.sleep(60)  # Health check every minute
                    
                except KeyboardInterrupt:
                    logger.info("Shutdown initiated by user")
                    break
                except Exception as e:
                    logger.error(f"Error in main loop: {e}")
                    time.sleep(30)  # Wait before continuing
                    
        except Exception as e:
            logger.error(f"Failed to start continuous mode: {e}")
            return False
            
        finally:
            self.stop()
            
        return True
        
    def _health_check(self):
        """Perform basic health checks on system components"""
        try:
            # Check if file watcher is still running
            if self.file_watcher:
                status = self.file_watcher.get_status()
                logger.debug(f"File watcher status: {status}")
                
            # Check if any threads have died
            active_threads = [t for t in self.threads if t.is_alive()]
            if len(active_threads) < len(self.threads):
                logger.warning(f"Some threads have stopped: {len(active_threads)}/{len(self.threads)} active")
                
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            
    def stop(self):
        """Stop the agent gracefully"""
        logger.info("Stopping Multichannel AI Content Agent...")
        self.running = False
        
        # Wait for threads to finish
        for thread in self.threads:
            if thread.is_alive():
                logger.info(f"Waiting for thread {thread.name} to finish...")
                thread.join(timeout=10)
                
        logger.info("Multichannel AI Content Agent stopped")
        
    def process_single_file(self, transcript_key: str) -> bool:
        """Process a single file manually"""
        status = 'processing'
        try:
            logger.info(f"Processing single file: {transcript_key}")
            return process_single_file(transcript_key, self.config_path)
        except Exception as e:
            logger.error(f"Failed to process single file: {e}")
            return False
            
    def test_components(self):
        """Test all system components"""
        logger.info("Testing system components...")
        
        try:
            # Test configuration
            logger.info("✓ Configuration loaded successfully")
            
            # Test Groq API with summarizer
            logger.info("Testing Groq API connection...")
            try:
                from processors.summarizer import TranscriptSummarizer
                summarizer = TranscriptSummarizer(self.config)
                logger.info("✓ Groq API connection successful")
            except Exception as e:
                logger.error(f"Groq API test failed: {e}")
                raise
            
            # Test Wasabi connection
            logger.info("Testing Wasabi connection...")
            self.initialize_components()
            
            # Test file watcher
            status = self.file_watcher.get_status()
            logger.info(f"✓ File watcher status: {status}")
            
            # Test processor stats
            if self.processor:
                stats = self.processor.get_processing_stats()
                logger.info(f"✓ Processor stats: {stats}")
                
            logger.info("All component tests passed!")
            return True
            
        except Exception as e:
            logger.error(f"Component test failed: {e}")
            return False
            
    def get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system status"""
        try:
            status = {
                'running': self.running,
                'config_loaded': bool(self.config),
                'components_initialized': bool(self.file_watcher and self.processor),
                'active_threads': len([t for t in self.threads if t.is_alive()]),
                'total_threads': len(self.threads),
                'timestamp': time.time()
            }
            
            if self.file_watcher:
                status['file_watcher'] = self.file_watcher.get_status()
                
            if self.processor:
                status['processor'] = self.processor.get_processing_stats()
                
            return status
            
        except Exception as e:
            logger.error(f"Failed to get system status: {e}")
            return {'error': str(e)}

def main():
    """Main entry point with command line interface"""
    parser = argparse.ArgumentParser(
        description="Multichannel AI Content Agent - Transform transcripts into social media content"
    )
    
    parser.add_argument(
        'command',
        choices=['run', 'test', 'process', 'status'],
        help='Command to execute'
    )
    
    parser.add_argument(
        '--config', '-c',
        default='config.json',
        help='Configuration file path (default: config.json)'
    )
    
    parser.add_argument(
        '--file', '-f',
        help='Transcript file to process (for process command)'
    )
    
    parser.add_argument(
        '--log-level', '-l',
        default='INFO',
        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
        help='Logging level (default: INFO)'
    )
    
    args = parser.parse_args()
    
    # Set up logging
    setup_logging(args.log_level)
    
    # Create agent instance
    try:
        agent = MultichannelAIAgent(args.config)
    except Exception as e:
        logger.error(f"Failed to initialize agent: {e}")
        sys.exit(1)
        
    # Execute command
    if args.command == 'run':
        logger.info("Starting agent in continuous monitoring mode")
        success = agent.run_continuous()
        sys.exit(0 if success else 1)
        
    elif args.command == 'test':
        logger.info("Testing all system components")
        success = agent.test_components()
        sys.exit(0 if success else 1)
        
    elif args.command == 'process':
        if not args.file:
            logger.error("--file argument required for process command")
            sys.exit(1)
            
        logger.info(f"Processing single file: {args.file}")
        success = agent.process_single_file(args.file)
        sys.exit(0 if success else 1)
        
    elif args.command == 'status':
        logger.info("Getting system status")
        try:
            agent.initialize_components()
            status = agent.get_system_status()
            print(json.dumps(status, indent=2, default=str))
        except Exception as e:
            logger.error(f"Failed to get status: {e}")
            sys.exit(1)

if __name__ == "__main__":
    main()