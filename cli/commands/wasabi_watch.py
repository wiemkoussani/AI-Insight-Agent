# cli/commands/wasabi_watch.py
#!/usr/bin/env python3
"""
Wasabi Watch command for monitoring bucket and triggering processing
Dedicated command for running the file watcher independently
"""

import json
import logging
import sys
import os
import signal
from pathlib import Path
from typing import Dict, Any
import asyncio
from pathlib import Path

# Add parent directory to path for imports  
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

try:
    from core.wasabi_watcher import FileWatcher
except ImportError as e:
    print(f"Import error: {e}")
    print("Make sure all required modules are available")
    sys.exit(1)

logger = logging.getLogger(__name__)

class WasabiWatchCommand:
    def __init__(self, config_path: str):
        """Initialize Wasabi watch command"""
        self.config_path = config_path
        self.config = self._load_config()
        self.file_watcher = None
        self.running = False
        
        # Set up signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
        
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from file"""
        try:
            with open(self.config_path, 'r') as f:
                config = json.load(f)
            
            # Merge with environment variables
            config = self._merge_with_env_vars(config)
            return config
            
        except Exception as e:
            logger.error(f"Failed to load configuration: {e}")
            raise
            
    def _merge_with_env_vars(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Merge environment variables with config"""
        # Wasabi configuration
        if 'wasabi' not in config:
            config['wasabi'] = {}
        config['wasabi'].update({
            'endpoint': os.getenv('WASABI_ENDPOINT', config['wasabi'].get('endpoint', 'https://s3.wasabisys.com')),
            'region': os.getenv('WASABI_REGION', config['wasabi'].get('region', 'us-east-1')),
            'access_key': os.getenv('WASABI_ACCESS_KEY', config['wasabi'].get('access_key', '')),
            'secret_key': os.getenv('WASABI_SECRET_KEY', config['wasabi'].get('secret_key', '')),
            'input_bucket': os.getenv('WASABI_INPUT_BUCKET', config['wasabi'].get('input_bucket', 'input-transcripts')),
            'output_bucket': os.getenv('WASABI_OUTPUT_BUCKET', config['wasabi'].get('output_bucket', 'output-content'))
        })
        
        # Database configuration
        if 'database' not in config:
            config['database'] = {}
        config['database'].update({
             'type': 'sqlite',
             'path': os.getenv('DATABASE_PATH', config['database'].get('path', 'data/content.db')),
             'backup_path': config['database'].get('backup_path', 'data/backups/'),
             'auto_backup': config['database'].get('auto_backup', True),
             'backup_interval_hours': config['database'].get('backup_interval_hours', 24)
})

# Ensure database directory exists
        db_path = config['database']['path']
        db_dir = os.path.dirname(db_path)
        if db_dir:
           Path(db_dir).mkdir(parents=True, exist_ok=True)
        
        # Groq configuration
        if 'groq' not in config:
            config['groq'] = {}
        config['groq']['api_key'] = os.getenv('GROQ_API_KEY', config['groq'].get('api_key', ''))
        
        # Processing configuration
        if 'processing' not in config:
            config['processing'] = {}
        config['processing'].update({
            'max_concurrent_files': int(os.getenv('MAX_CONCURRENT_FILES', config['processing'].get('max_concurrent_files', 3))),
            'max_retries': int(os.getenv('MAX_RETRIES', config['processing'].get('max_retries', 3))),
            'retry_delay': int(os.getenv('RETRY_DELAY', config['processing'].get('retry_delay', 5)))
        })
        
        # Polling configuration
        config['poll_interval'] = int(os.getenv('POLL_INTERVAL', config.get('poll_interval', 30)))
        
        return config
        
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully"""
        logger.info(f"Received signal {signum}, stopping watcher...")
        self.stop()
        
    def set_poll_interval(self, interval: int):
        """Override poll interval from command line"""
        self.config['poll_interval'] = interval
        logger.info(f"Poll interval set to {interval}s")
        
    def set_max_concurrent(self, max_concurrent: int):
        """Override max concurrent files from command line"""
        if 'processing' not in self.config:
            self.config['processing'] = {}
        self.config['processing']['max_concurrent_files'] = max_concurrent
        logger.info(f"Max concurrent files set to {max_concurrent}")
        
    def stop(self):
        """Stop the file watcher gracefully"""
        self.running = False
        if self.file_watcher:
            self.file_watcher.stop()
            
    def watch(self) -> int:
        """Start watching Wasabi bucket for new files"""
        try:
            logger.info("Starting Wasabi bucket watcher")
            logger.info(f"Configuration:")
            logger.info(f"  Bucket: {self.config['wasabi']['input_bucket']}")
            logger.info(f"  Poll interval: {self.config['poll_interval']}s")
            logger.info(f"  Max concurrent: {self.config['processing']['max_concurrent_files']}")
            
            # Initialize file watcher
            self.file_watcher = FileWatcher(self.config)
            self.running = True
            
            # Start watching
            self.file_watcher.run()
            
            return 0
            
        except KeyboardInterrupt:
            logger.info("Watcher stopped by user")
            return 0
        except Exception as e:
            logger.error(f"Failed to start watcher: {e}")
            print(f"Watch failed: {e}")
            return 1
            
    def test_connection(self) -> bool:
        """Test connection to Wasabi bucket"""
        try:
            logger.info("Testing Wasabi connection...")
            
            # Initialize file watcher (this tests the connection)
            test_watcher = FileWatcher(self.config)
            
            # Try to list objects (this will fail if credentials are wrong)
            import boto3
            s3_client = boto3.client(
                's3',
                endpoint_url=self.config['wasabi']['endpoint'],
                aws_access_key_id=self.config['wasabi']['access_key'],
                aws_secret_access_key=self.config['wasabi']['secret_key'],
                region_name=self.config['wasabi']['region']
            )
            
            bucket = self.config['wasabi']['input_bucket']
            response = s3_client.list_objects_v2(Bucket=bucket, MaxKeys=1)
            
            print(f"Successfully connected to Wasabi bucket: {bucket}")
            
            if 'Contents' in response:
                print(f"Found {len(response['Contents'])} files in bucket")
            else:
                print("Bucket is empty")
                
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect to Wasabi: {e}")
            print(f"Wasabi connection failed: {e}")
            return False

if __name__ == "__main__":
    # Direct execution for testing
    import argparse
    
    parser = argparse.ArgumentParser(description="Watch Wasabi bucket for new transcript files")
    parser.add_argument('--config', '-c', default='config/config.json', help='Config file path')
    parser.add_argument('--poll-interval', '-p', type=int, help='Polling interval in seconds')
    parser.add_argument('--max-concurrent', type=int, help='Maximum concurrent file processing')
    parser.add_argument('--test', action='store_true', help='Test connection only')
    
    args = parser.parse_args()
    
    logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
    
    try:
        cmd = WasabiWatchCommand(args.config)
        
        if args.test:
            success = cmd.test_connection()
            sys.exit(0 if success else 1)
        else:
            # Override config if provided
            if args.poll_interval:
                cmd.set_poll_interval(args.poll_interval)
            if args.max_concurrent:
                cmd.set_max_concurrent(args.max_concurrent)
                
            sys.exit(cmd.watch())
            
    except Exception as e:
        logger.error(f"Command failed: {e}")
        sys.exit(1)