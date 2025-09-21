#!/usr/bin/env python3
"""
Content Generators Package
Provides specialized generators for different social media platforms and content types
"""

from .youtube_generator import YouTubeGenerator
from .twitter_generator import TwitterGenerator  
from .telegram_generator import TelegramGenerator
from .short_article_generator import ShortArticleGenerator
from .long_article_generator import LongArticleGenerator

__all__ = [
    'YouTubeGenerator',
    'TwitterGenerator', 
    'TelegramGenerator',
    'ShortArticleGenerator',
    'LongArticleGenerator'
]

# Version info
__version__ = '1.0.0'
__author__ = 'Multichannel AI Agent Team'
__description__ = 'Content generators for various social media platforms and article formats'