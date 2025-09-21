"""
Core module for Multichannel AI Content Agent

This module contains the main orchestration and file watching components
that coordinate the entire content generation pipeline.
"""

from .orchestrator import MultichannelAIAgent
from .wasabi_watcher import FileWatcher

__all__ = [
    'MultichannelAIAgent',
    'FileWatcher'
]

__version__ = '1.0.0'