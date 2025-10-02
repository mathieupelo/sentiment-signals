"""
Database models and operations for signal_forge integration.
"""

from .manager import SignalDatabaseManager
from .models import SignalRaw, DataFrameConverter

# For backward compatibility, also export as DatabaseManager
DatabaseManager = SignalDatabaseManager

__all__ = ['SignalDatabaseManager', 'DatabaseManager', 'SignalRaw', 'DataFrameConverter']