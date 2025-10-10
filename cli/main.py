# cli/main.py
#!/usr/bin/env python3
"""
Main CLI entry point for Multichannel AI Content Agent
Provides command-line interface for all agent operations
"""

import argparse
import sys
import os
import json
import logging
from pathlib import Path
from typing import Dict, Any
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from commands.process import ProcessCommand
    from commands.wasabi_watch import WasabiWatchCommand
    from core.orchestrator import MultichannelAIAgent
except ImportError as e:
    print(f"Import error: {e}")
    print("Make sure you're running from the project root directory")
    sys.exit(1)


def setup_logging(log_level: str = "INFO", log_file: str = None, suppress_output: bool = False):
    """Set up logging configuration"""
    if suppress_output:
        # Suppress all logging output
        logging.basicConfig(level=logging.CRITICAL, handlers=[logging.NullHandler()])
        return
    
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    
    handlers = [logging.StreamHandler(sys.stdout)]
    
    if log_file:
        # Create logs directory if it doesn't exist
        Path(log_file).parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_file, encoding='utf-8'))
    
    logging.basicConfig(
        level=getattr(logging, log_level.upper()),
        format=log_format,
        handlers=handlers,
        force=True  # Override any existing logging config
    )
    
    # Suppress noisy loggers
    logging.getLogger('boto3').setLevel(logging.WARNING)
    logging.getLogger('botocore').setLevel(logging.WARNING)
    logging.getLogger('urllib3').setLevel(logging.WARNING)

def check_config_exists(config_path: str) -> bool:
    """Check if configuration file exists"""
    if not os.path.exists(config_path):
        print(f"Configuration file not found: {config_path}")
        print("Please create a config.json file or specify a different path with --config")
        return False
    return True

def validate_config(config_path: str) -> bool:
    """Validate configuration file"""
    try:
        with open(config_path, 'r') as f:
            config = json.load(f)
        
        # Check for required sections
        required_sections = ['wasabi', 'database', 'groq']
        missing_sections = [s for s in required_sections if s not in config]

        if missing_sections:
           print(f"Missing configuration sections: {', '.join(missing_sections)}")
           return False

# Validate database configuration
        database_config = config.get('database', {})
        if database_config.get('type') != 'sqlite':
           print("Database type must be 'sqlite'")
           return False

# Check environment variables
        required_env_vars = [
    'WASABI_ACCESS_KEY', 'WASABI_SECRET_KEY',
    'GROQ_API_KEY'
]
        
        missing_vars = [var for var in required_env_vars if not os.getenv(var)]
        
        if missing_vars:
            print(f"Missing environment variables: {', '.join(missing_vars)}")
            print("Please set these in your .env file or environment")
            return False

        # Validate database path
        db_path = database_config.get('path') or os.getenv('DATABASE_PATH')
        if not db_path:
            print("Database path must be specified in config or DATABASE_PATH environment variable")
            return False
        
        # Ensure database directory exists
        db_dir = os.path.dirname(db_path)
        if db_dir:
            Path(db_dir).mkdir(parents=True, exist_ok=True)
            print(f"Using SQLite database: {db_path}")
            
        print("Configuration valid")
        return True
        
    except json.JSONDecodeError as e:
        print(f"Invalid JSON in config file: {e}")
        return False
    except Exception as e:
        print(f"Config validation error: {e}")
        return False

def create_parser():
    """Create command line argument parser"""
    parser = argparse.ArgumentParser(
        description="Multichannel AI Content Agent - Transform transcripts into social media content",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s run                    # Start continuous monitoring
  %(prog)s process -f transcript.txt  # Process single file
  %(prog)s watch                  # Watch Wasabi bucket for new files
  %(prog)s test                   # Test all system components
  %(prog)s status                 # Get system status
        """
    )
    
    # Main command
    parser.add_argument(
        'command',
        choices=['run', 'process', 'watch', 'test', 'status', 'init'],
        help='Command to execute'
    )
    
    # Global options
    parser.add_argument(
       '--config', '-c',
       default='config/config.json',
       help='Configuration file path (default: config/config.json)'
)
    
    parser.add_argument(
        '--log-level', '-l',
        default='INFO',
        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
        help='Logging level (default: INFO)'
    )
    
    parser.add_argument(
        '--log-file',
        help='Log file path (default: logs to console only)'
    )
    
    # Command-specific options
    parser.add_argument(
        '--file', '-f',
        help='Transcript file path in Wasabi bucket (for process command)'
    )
    
    parser.add_argument(
        '--job-id', '-j',
        help='Specific job ID to process (for process command)'
    )
    
    parser.add_argument(
        '--async-mode', '-a',
        action='store_true',
        help='Use async processing (for process command)'
    )
    
    parser.add_argument(
        '--poll-interval', '-p',
        type=int,
        help='Polling interval in seconds (for watch command)'
    )
    
    parser.add_argument(
        '--max-concurrent',
        type=int,
        help='Maximum concurrent file processing (for watch command)'
    )
    
    parser.add_argument(
        '--platforms',
        help='Comma-separated list of platforms to generate content for (e.g., youtube,twitter,telegram,short_article,long_article)'
    )
    
    parser.add_argument(
        '--json',
        action='store_true',
        help='Output results as JSON (for programmatic use)'
    )
    
    return parser

def main():
    """Main CLI entry point"""
    parser = create_parser()
    args = parser.parse_args()
    
    # Set up logging - suppress if JSON output requested
    setup_logging(args.log_level, args.log_file, suppress_output=args.json)
    logger = logging.getLogger(__name__)
    
    # Handle init command (doesn't require config)
    if args.command == 'init':
        from core.orchestrator import MultichannelAIAgent
        try:
            agent = MultichannelAIAgent(args.config)
            print("Default configuration created successfully")
            print(f"Please edit {args.config} and set your environment variables")
            return 0
        except SystemExit:
            # Expected when config doesn't exist and gets created
            return 0
        except Exception as e:
            print(f"Failed to create configuration: {e}")
            return 1
    
    # Check configuration for all other commands
    if not check_config_exists(args.config):
        print(f"Tip: Run '{sys.argv[0]} init' to create a default configuration")
        return 1
        
    if not validate_config(args.config):
        return 1
    
    # Execute command
    try:
        if args.command == 'run':
            return run_continuous(args)
        elif args.command == 'process':
            return process_single(args)
        elif args.command == 'watch':
            return watch_bucket(args)
        elif args.command == 'test':
            return test_components(args)
        elif args.command == 'status':
            return get_status(args)
        else:
            parser.print_help()
            return 1
            
    except KeyboardInterrupt:
        logger.info("Operation cancelled by user")
        return 0
    except Exception as e:
        logger.error(f"Command failed: {e}")
        return 1

def run_continuous(args) -> int:
    """Run the agent in continuous monitoring mode"""
    from core.orchestrator import MultichannelAIAgent
    
    logger = logging.getLogger(__name__)
    logger.info("Starting Multichannel AI Content Agent in continuous mode")
    
    try:
        agent = MultichannelAIAgent(args.config)
        success = agent.run_continuous()
        return 0 if success else 1
    except Exception as e:
        logger.error(f"Failed to run continuous mode: {e}")
        return 1

def process_single(args) -> int:
    """Process a single file"""
    logger = logging.getLogger(__name__)
    
    if not args.file and not args.job_id:
        logger.error("Either --file or --job-id is required for process command")
        return 1
    
    try:
        cmd = ProcessCommand(args.config, json_mode=args.json)
        
        if args.file:
            if not args.json:
                logger.info(f"Processing file: {args.file}")
            platforms = args.platforms.split(',') if args.platforms else None
            success = cmd.process_file(args.file, async_mode=args.async_mode, platforms=platforms)
        else:
            if not args.json:
                logger.info(f"Processing job: {args.job_id}")
            platforms = args.platforms.split(',') if args.platforms else None
            success = cmd.process_job(args.job_id, async_mode=args.async_mode, platforms=platforms)
        
        # If JSON output requested, return structured data
        if args.json:
            if success:
                # Get the job details for JSON output
                job_id = getattr(cmd, 'last_job_id', None)
                if job_id:
                    result = {
                        "success": True,
                        "jobId": job_id,
                        "fileName": args.file or "unknown",
                        "filePath": args.file or "unknown",
                        "message": "Processing completed successfully"
                    }
                else:
                    result = {
                        "success": True,
                        "message": "Processing completed successfully"
                    }
            else:
                result = {
                    "success": False,
                    "error": "Processing failed"
                }
            
            print(json.dumps(result))
            return 0 if success else 1
            
        return 0 if success else 1
        
    except Exception as e:
        logger.error(f"Process command failed: {e}")
        if args.json:
            result = {
                "success": False,
                "error": str(e)
            }
            print(json.dumps(result))
        return 1

def watch_bucket(args) -> int:
    """Watch Wasabi bucket for new files"""
    logger = logging.getLogger(__name__)
    logger.info("Starting Wasabi bucket watcher")
    
    try:
        cmd = WasabiWatchCommand(args.config)
        
        # Override config with command line args if provided
        if args.poll_interval:
            cmd.set_poll_interval(args.poll_interval)
        if args.max_concurrent:
            cmd.set_max_concurrent(args.max_concurrent)
            
        return cmd.watch()
        
    except Exception as e:
        logger.error(f"Watch command failed: {e}")
        return 1

def test_components(args) -> int:
    """Test all system components"""
    from core.orchestrator import MultichannelAIAgent
    
    logger = logging.getLogger(__name__)
    logger.info("Testing all system components")
    
    try:
        agent = MultichannelAIAgent(args.config)
        success = agent.test_components()
        
        if success:
            print("All components tested successfully")
        else:
            print("Some component tests failed")
            
        return 0 if success else 1
        
    except Exception as e:
        logger.error(f"Test command failed: {e}")
        return 1

def get_status(args) -> int:
    """Get system status"""
    from core.orchestrator import MultichannelAIAgent
    
    logger = logging.getLogger(__name__)
    
    try:
        agent = MultichannelAIAgent(args.config)
        agent.initialize_components()
        status = agent.get_system_status()
        
        print("=== Multichannel AI Agent Status ===")
        print(json.dumps(status, indent=2, default=str))
        
        return 0
        
    except Exception as e:
        logger.error(f"Status command failed: {e}")
        return 1

if __name__ == "__main__":
    sys.exit(main())