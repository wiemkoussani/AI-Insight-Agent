#!/usr/bin/env python3
"""
Quality Control Module for Multichannel AI Agent
Handles brand validation, duplicate detection, and content quality assessment
"""

from .brand_checker import BrandChecker
from .duplicate_checker import DuplicateChecker

__version__ = "1.0.0"
__author__ = "TLP4 Advisory"

__all__ = [
    "BrandChecker",
    "DuplicateChecker"
]

# Module configuration
DEFAULT_QUALITY_CONFIG = {
    "brand_validation": {
        "min_similarity_score": 0.7,
        "embedding_model": "Qwen/Qwen3-Embedding-8B"
    },
    "duplicate_detection": {
        "similarity_threshold": 0.85,
        "time_window_days": 30,
        "embedding_model": "Qwen/Qwen3-Embedding-8B"
    },
    "pinecone": {
        "brand_index_name": "brand-embeddings",
        "content_index_name": "content-embeddings"
    }
}

def create_quality_checker(config=None):
    """Factory function to create quality checkers with default config"""
    if config is None:
        config = DEFAULT_QUALITY_CONFIG
    
    return {
        'brand_checker': BrandChecker(config),
        'duplicate_checker': DuplicateChecker(config)
    }