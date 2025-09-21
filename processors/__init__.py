#!/usr/bin/env python3
"""
Processors Module for Multichannel AI Agent
Handles transcript processing, summarization, and content generation workflows
"""

from .summarizer import TranscriptSummarizer
from .transcript_processor import AsyncTranscriptProcessor, TranscriptProcessor

__version__ = "1.0.0"
__author__ = "TLP4 Advisory"

__all__ = [
    "TranscriptSummarizer",
    "AsyncTranscriptProcessor",
    "TranscriptProcessor"  # Backward compatibility alias
]

# Convenience functions
def create_summarizer(config):
    """Factory function to create transcript summarizer"""
    return TranscriptSummarizer(config)

def create_async_processor(config):
    """Factory function to create async transcript processor"""
    return AsyncTranscriptProcessor(config)

def create_processor(config, use_async=True):
    """Factory function to create processor (async by default)"""
    if use_async:
        return AsyncTranscriptProcessor(config)
    else:
        # For backward compatibility if sync version exists
        return AsyncTranscriptProcessor(config)  # Uses sync wrapper methods