"""
Services module for Multichannel AI Content Agent

This module contains service classes for external integrations including
Pinecone vector database operations.
"""

from .pinecone_client import PineconeClient

# Import the upsert manager (from your existing pinecone_upsert.py file)
try:
    from .pinecone_upsert import PineconeUpsertManager
    __all__ = [
        'PineconeClient',
        'PineconeUpsertManager'
    ]
except ImportError:
    __all__ = [
        'PineconeClient'
    ]

__version__ = '1.0.0'