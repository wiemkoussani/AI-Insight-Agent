"""
Test suite for Multichannel AI Content Agent
"""

# Import all test modules
from . import test_cli
from . import test_core
from . import test_generators
from . import test_processors
from . import test_quality
from . import test_services

__all__ = [
    'test_cli',
    'test_core', 
    'test_generators',
    'test_processors',
    'test_quality',
    'test_services'
]

__version__ = '1.0.0'