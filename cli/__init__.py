# cli/__init__.py
"""
CLI package for Multichannel AI Content Agent
Provides command-line interface for managing the agent
"""

from .main import main
from .commands.process import ProcessCommand
from .commands.wasabi_watch import WasabiWatchCommand

__all__ = ['main', 'ProcessCommand', 'WasabiWatchCommand']