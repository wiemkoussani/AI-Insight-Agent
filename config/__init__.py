#!/usr/bin/env python3
"""
Configuration Management Module for Multichannel AI Agent
Handles loading, validation, and access to application configuration
Updated to use SQLite instead of Supabase
"""

import os
import json
import logging
from typing import Dict, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)

class ConfigManager:
    def __init__(self, config_path: Optional[str] = None):
        """Initialize configuration manager"""
        self.config_path = config_path or self._find_config_file()
        self.config = self._load_config()
        self._validate_config()
        
    def _find_config_file(self) -> str:
        """Find config.json file in common locations"""
        possible_paths = [
            "config/config.json",
            "config.json",
            os.path.join(os.path.dirname(__file__), "config.json"),
            os.path.join(os.path.dirname(os.path.dirname(__file__)), "config.json")
        ]
        
        for path in possible_paths:
            if os.path.exists(path):
                logger.info(f"Found config file at: {path}")
                return path
                
        logger.warning("No config.json found, will use defaults")
        return "config.json"  # Default path for creation
        
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from file or create default"""
        try:
            if os.path.exists(self.config_path):
                with open(self.config_path, 'r') as f:
                    config = json.load(f)
                logger.info(f"Loaded configuration from {self.config_path}")
                return config
            else:
                logger.warning(f"Config file {self.config_path} not found, using defaults")
                return self._get_default_config()
                
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in config file: {e}")
            logger.info("Using default configuration")
            return self._get_default_config()
        except Exception as e:
            logger.error(f"Failed to load config: {e}")
            return self._get_default_config()
            
    def _get_default_config(self) -> Dict[str, Any]:
        """Return default configuration"""
        return {
            "wasabi": {
                "endpoint": "https://s3.wasabisys.com",
                "region": "us-east-1",
                "access_key": "",
                "secret_key": "",
                "input_bucket": "input-transcripts",
                "output_bucket": "output-content"
            },
            "groq": {
                "api_key": "YOUR_GROQ_API_KEY",
                "models": {
                    "summarization": "qwen/qwen3-32b",
                    "youtube": "qwen/qwen3-32b",
                    "twitter": "qwen/qwen3-32b",
                    "telegram": "qwen/qwen3-32b"
                },
                "fallback_models": {
                    "summarization": [
                        "llama-3.3-70b-versatile",
                        "openai/gpt-oss-120b"
                    ],
                    "youtube": [
                        "llama-3.3-70b-versatile",
                        "openai/gpt-oss-20b"
                    ],
                    "twitter": [
                        "llama-3.3-70b-versatile",
                        "openai/gpt-oss-20b"
                    ],
                    "telegram": [
                        "llama-3.3-70b-versatile",
                        "qwen/qwen3-32b"
                    ]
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
            "pinecone": {
                "brand_index_name": "brand-embeddings",
                "content_index_name": "content-embeddings"
            },
            "brand_validation": {
                "min_similarity_score": 0.7,
                "embedding_model": "Qwen/Qwen3-Embedding-8B"
            },
            "duplicate_detection": {
                "similarity_threshold": 0.85,
                "time_window_days": 30,
                "embedding_model": "Qwen/Qwen3-Embedding-8B"
            },
            "poll_interval": 30,
            "huggingface": {},
            # SQLite configuration instead of Supabase
            "database": {
                "type": "sqlite",
                "path": "data/content.db",
                "backup_path": "data/backups/",
                "auto_backup": True,
                "backup_interval_hours": 24
            }
        }
        
    def _validate_config(self):
        """Validate configuration and merge with environment variables"""
        try:
            # Merge environment variables where appropriate
            self._merge_env_vars()
            
            # Validate required sections
            required_sections = ['groq', 'pinecone', 'brand_validation', 'duplicate_detection', 'database']
            for section in required_sections:
                if section not in self.config:
                    logger.warning(f"Missing required config section: {section}")
                    
            # Validate API key configurations
            self._validate_api_keys()
            
            # Validate database configuration
            self._validate_database_config()
            
            logger.info("Configuration validation completed")
            
        except Exception as e:
            logger.error(f"Configuration validation failed: {e}")
            
    def _merge_env_vars(self):
        """Merge environment variables into configuration"""
        # Groq API key
        groq_api_key = os.environ.get('GROQ_API_KEY')
        if groq_api_key:
            if 'groq' not in self.config:
                self.config['groq'] = {}
            self.config['groq']['api_key'] = groq_api_key
            
        # Wasabi credentials
        wasabi_config = self.config.get('wasabi', {})
        wasabi_updates = {
            'endpoint': os.environ.get('WASABI_ENDPOINT', wasabi_config.get('endpoint')),
            'region': os.environ.get('WASABI_REGION', wasabi_config.get('region')),
            'access_key': os.environ.get('WASABI_ACCESS_KEY', wasabi_config.get('access_key')),
            'secret_key': os.environ.get('WASABI_SECRET_KEY', wasabi_config.get('secret_key')),
            'input_bucket': os.environ.get('WASABI_INPUT_BUCKET', wasabi_config.get('input_bucket')),
            'output_bucket': os.environ.get('WASABI_OUTPUT_BUCKET', wasabi_config.get('output_bucket'))
        }
        self.config['wasabi'].update({k: v for k, v in wasabi_updates.items() if v})
        
        # Database path from environment (optional)
        db_path = os.environ.get('DATABASE_PATH')
        if db_path:
            if 'database' not in self.config:
                self.config['database'] = {}
            self.config['database']['path'] = db_path
            
        # Pinecone API key (used by quality checkers)
        pinecone_key = os.environ.get('PINECONE_API_KEY')
        if pinecone_key:
            # This is used by the quality checkers directly from env
            pass
            
        # Hugging Face API key
        hf_key = os.environ.get('HUGGINGFACE_API_KEY')
        if hf_key:
            # This is used by the quality checkers directly from env
            pass
            
    def _validate_api_keys(self):
        """Validate that API keys are configured"""
        # Check Groq
        groq_key = self.config.get('groq', {}).get('api_key')
        if not groq_key or groq_key == "YOUR_GROQ_API_KEY":
            logger.warning("Groq API key not configured - set GROQ_API_KEY environment variable")
            
        # Check Wasabi
        wasabi_config = self.config.get('wasabi', {})
        if not wasabi_config.get('access_key') or not wasabi_config.get('secret_key'):
            logger.warning("Wasabi credentials not configured - set WASABI_ACCESS_KEY and WASABI_SECRET_KEY")
            
        # Check environment variables for quality checkers
        if not os.environ.get('PINECONE_API_KEY'):
            logger.warning("Pinecone API key not found - set PINECONE_API_KEY for quality checkers")
            
        if not os.environ.get('HUGGINGFACE_API_KEY'):
            logger.warning("Hugging Face API key not found - set HUGGINGFACE_API_KEY for embeddings")
            
    def _validate_database_config(self):
        """Validate SQLite database configuration"""
        db_config = self.config.get('database', {})
        
        # Ensure database directory exists
        db_path = db_config.get('path', 'data/content.db')
        db_dir = os.path.dirname(db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
            
        # Ensure backup directory exists if auto_backup is enabled
        if db_config.get('auto_backup', True):
            backup_path = db_config.get('backup_path', 'data/backups/')
            os.makedirs(backup_path, exist_ok=True)
            
        logger.info(f"Database configured at: {db_path}")
            
    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value using dot notation (e.g., 'groq.models.youtube')"""
        try:
            keys = key.split('.')
            value = self.config
            
            for k in keys:
                if isinstance(value, dict) and k in value:
                    value = value[k]
                else:
                    return default
                    
            return value
            
        except Exception as e:
            logger.error(f"Failed to get config key '{key}': {e}")
            return default
            
    def set(self, key: str, value: Any) -> bool:
        """Set configuration value using dot notation"""
        try:
            keys = key.split('.')
            config_ref = self.config
            
            # Navigate to the parent of the target key
            for k in keys[:-1]:
                if k not in config_ref:
                    config_ref[k] = {}
                config_ref = config_ref[k]
                
            # Set the value
            config_ref[keys[-1]] = value
            logger.info(f"Updated config key '{key}' = {value}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to set config key '{key}': {e}")
            return False
            
    def save(self, path: Optional[str] = None) -> bool:
        """Save current configuration to file"""
        try:
            save_path = path or self.config_path
            
            # Ensure directory exists
            os.makedirs(os.path.dirname(save_path), exist_ok=True)
            
            with open(save_path, 'w') as f:
                json.dump(self.config, f, indent=2)
                
            logger.info(f"Configuration saved to {save_path}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to save config: {e}")
            return False
            
    def get_groq_config(self) -> Dict[str, Any]:
        """Get Groq-specific configuration"""
        return self.config.get('groq', {})
        
    def get_wasabi_config(self) -> Dict[str, Any]:
        """Get Wasabi-specific configuration"""
        return self.config.get('wasabi', {})
        
    def get_platform_config(self, platform: str) -> Dict[str, Any]:
        """Get platform-specific content generation config"""
        return self.config.get('content_generation', {}).get(platform, {})
        
    def get_quality_config(self) -> Dict[str, Any]:
        """Get quality control configuration for brand and duplicate checkers"""
        return {
            'pinecone': self.config.get('pinecone', {}),
            'brand_validation': self.config.get('brand_validation', {}),
            'duplicate_detection': self.config.get('duplicate_detection', {}),
            'database': self.config.get('database', {})
        }
        
    def get_database_config(self) -> Dict[str, Any]:
        """Get SQLite database configuration"""
        return self.config.get('database', {})
        
    def get_processing_config(self) -> Dict[str, Any]:
        """Get processing configuration"""
        return self.config.get('processing', {})
        
    def reload(self) -> bool:
        """Reload configuration from file"""
        try:
            self.config = self._load_config()
            self._validate_config()
            logger.info("Configuration reloaded successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to reload config: {e}")
            return False
            
    def __str__(self) -> str:
        """String representation of configuration"""
        return json.dumps(self.config, indent=2)
        
    def __getitem__(self, key: str) -> Any:
        """Allow dict-like access to config"""
        return self.get(key)
        
    def __setitem__(self, key: str, value: Any):
        """Allow dict-like setting of config"""
        self.set(key, value)


# Global configuration instance
_config_manager = None

def get_config(config_path: Optional[str] = None) -> ConfigManager:
    """Get global configuration manager instance"""
    global _config_manager
    if _config_manager is None:
        _config_manager = ConfigManager(config_path)
    return _config_manager

def load_config(config_path: Optional[str] = None) -> Dict[str, Any]:
    """Load configuration as dictionary"""
    config_manager = get_config(config_path)
    return config_manager.config

def get_config_value(key: str, default: Any = None) -> Any:
    """Get a configuration value using dot notation"""
    config_manager = get_config()
    return config_manager.get(key, default)

# Convenience functions for common config sections
def get_groq_config() -> Dict[str, Any]:
    """Get Groq configuration"""
    return get_config().get_groq_config()

def get_wasabi_config() -> Dict[str, Any]:
    """Get Wasabi configuration"""
    return get_config().get_wasabi_config()

def get_platform_config(platform: str) -> Dict[str, Any]:
    """Get platform-specific configuration"""
    return get_config().get_platform_config(platform)

def get_quality_config() -> Dict[str, Any]:
    """Get quality control configuration"""
    return get_config().get_quality_config()

def get_database_config() -> Dict[str, Any]:
    """Get SQLite database configuration"""
    return get_config().get_database_config()

def get_processing_config() -> Dict[str, Any]:
    """Get processing configuration"""
    return get_config().get_processing_config()


# Module exports
__version__ = "1.0.0"
__author__ = "TLP4 Advisory"

__all__ = [
    "ConfigManager",
    "get_config",
    "load_config", 
    "get_config_value",
    "get_groq_config",
    "get_wasabi_config",
    "get_platform_config",
    "get_quality_config",
    "get_database_config",
    "get_processing_config"
]