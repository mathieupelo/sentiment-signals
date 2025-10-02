"""
Database manager for signal computation.

Handles database operations for writing raw signal scores to signal_forge.signal_raw.
This is a simplified version that only handles signal_forge database operations.
"""

import os
import json
import logging
from datetime import date, datetime
from typing import List, Dict, Any, Optional
import pandas as pd
import mysql.connector
from mysql.connector import Error
from dotenv import load_dotenv

from .models import SignalRaw, DataFrameConverter

# Load environment variables
load_dotenv()

logger = logging.getLogger(__name__)


class SignalDatabaseManager:
    """
    Database manager for signal computation operations.
    
    This class handles database operations for writing raw signal scores
    to the signal_forge.signal_raw table. It only supports write operations
    to signal_forge database and read operations from copper database.
    """
    
    def __init__(self, host: Optional[str] = None, port: Optional[int] = None, 
                 user: Optional[str] = None, password: Optional[str] = None, 
                 database: Optional[str] = None):
        """Initialize database manager with connection parameters."""
        self.host = host or os.getenv('DB_HOST', '127.0.0.1')
        self.port = port or int(os.getenv('DB_PORT', '3306'))
        self.user = user or os.getenv('DB_USER', 'root')
        self.password = password or os.getenv('DB_PASSWORD', '')
        self.database = database or os.getenv('DB_NAME', 'signal_forge')
        self._connection = None
    
    def connect(self) -> bool:
        """Establish connection to the signal_forge database."""
        try:
            self._connection = mysql.connector.connect(
                host=self.host,
                port=self.port,
                user=self.user,
                password=self.password,
                database=self.database,
                autocommit=True
            )
            if self._connection.is_connected():
                logger.info(f"Connected to signal_forge database: {self.database}")
                return True
        except Error as e:
            logger.error(f"Error connecting to signal_forge database: {e}")
            return False
        return False
    
    def disconnect(self):
        """Close database connection."""
        if self._connection and self._connection.is_connected():
            self._connection.close()
            logger.info("Signal_forge database connection closed")
    
    def is_connected(self) -> bool:
        """Check if database connection is active."""
        return self._connection and self._connection.is_connected()
    
    def ensure_connection(self):
        """Ensure database connection is active, reconnect if necessary."""
        if not self.is_connected():
            self.connect()
    
    def execute_query(self, query: str, params: Optional[tuple] = None) -> pd.DataFrame:
        """Execute a SELECT query and return results as DataFrame."""
        self.ensure_connection()
        try:
            cursor = self._connection.cursor(dictionary=True)
            cursor.execute(query, params)
            results = cursor.fetchall()
            cursor.close()
            
            if not results:
                return pd.DataFrame()
            
            return pd.DataFrame(results)
        except Exception as e:
            logger.error(f"Database error in execute_query: {e}")
            return pd.DataFrame()
    
    def execute_insert(self, query: str, params: Optional[tuple] = None) -> int:
        """Execute an INSERT query and return number of affected rows."""
        self.ensure_connection()
        try:
            cursor = self._connection.cursor()
            cursor.execute(query, params)
            affected_rows = cursor.rowcount
            cursor.close()
            return affected_rows
        except Exception as e:
            logger.error(f"Database error in execute_insert: {e}")
            return 0
    
    def execute_many(self, query: str, params_list: List[tuple]) -> int:
        """Execute a query with multiple parameter sets."""
        self.ensure_connection()
        try:
            cursor = self._connection.cursor()
            cursor.executemany(query, params_list)
            affected_rows = cursor.rowcount
            cursor.close()
            return affected_rows
        except Exception as e:
            logger.error(f"Database error in execute_many: {e}")
            return 0
    
    # Signal Raw Operations
    
    def store_signals_raw(self, signals: List[SignalRaw]) -> int:
        """Store raw signals in the signal_forge.signal_raw table."""
        if not signals:
            return 0
        
        query = """
        INSERT INTO signal_raw (asof_date, ticker, signal_name, value, metadata, created_at)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE 
            value = VALUES(value),
            metadata = VALUES(metadata),
            created_at = VALUES(created_at)
        """
        
        params_list = []
        for signal in signals:
            metadata_json = None
            if signal.metadata:
                metadata_json = json.dumps(signal.metadata)
            
            params_list.append((
                signal.asof_date,
                signal.ticker,
                signal.signal_name,
                signal.value,
                metadata_json,
                signal.created_at or datetime.now()
            ))
        
        return self.execute_many(query, params_list)
    
    def get_signals_raw(self, tickers: Optional[List[str]] = None,
                       signal_names: Optional[List[str]] = None,
                       start_date: Optional[date] = None,
                       end_date: Optional[date] = None) -> pd.DataFrame:
        """
        Get raw signals from signal_forge.signal_raw table.
        
        This method is provided for testing purposes only.
        In production, alpha-crucible should read from this table.
        """
        query = "SELECT * FROM signal_raw WHERE 1=1"
        params = []
        
        if tickers:
            placeholders = ','.join(['%s'] * len(tickers))
            query += f" AND ticker IN ({placeholders})"
            params.extend(tickers)
        
        if signal_names:
            placeholders = ','.join(['%s'] * len(signal_names))
            query += f" AND signal_name IN ({placeholders})"
            params.extend(signal_names)
        
        if start_date:
            query += " AND asof_date >= %s"
            params.append(start_date)
        
        if end_date:
            query += " AND asof_date <= %s"
            params.append(end_date)
        
        query += " ORDER BY asof_date DESC, ticker, signal_name"
        
        return self.execute_query(query, tuple(params) if params else None)
    
    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.disconnect()
    
    # Universe and ticker management methods (for backward compatibility)
    
    def get_universe_tickers(self, universe_id: int) -> pd.DataFrame:
        """
        Get tickers for a specific universe.
        
        Args:
            universe_id: Universe ID
            
        Returns:
            DataFrame with ticker information
        """
        query = """
        SELECT id, universe_id, ticker, added_at
        FROM universe_tickers
        WHERE universe_id = %s
        ORDER BY ticker
        """
        return self.execute_query(query, (universe_id,))
    
    def get_universe_by_name(self, universe_name: str) -> Optional[Dict[str, Any]]:
        """
        Get universe by name.
        
        Args:
            universe_name: Name of the universe
            
        Returns:
            Dictionary with universe information or None if not found
        """
        query = "SELECT * FROM universes WHERE name = %s"
        result = self.execute_query(query, (universe_name,))
        if not result.empty:
            return result.iloc[0].to_dict()
        return None
    
    def get_all_universes(self) -> pd.DataFrame:
        """
        Get all available universes.
        
        Returns:
            DataFrame with universe information
        """
        query = "SELECT * FROM universes ORDER BY name"
        return self.execute_query(query)
    
    def create_signal_raw_table(self) -> bool:
        """
        Create the signal_raw table if it doesn't exist.
        
        Returns:
            True if table was created or already exists, False on error
        """
        query = """
        CREATE TABLE IF NOT EXISTS signal_raw (
            id INT AUTO_INCREMENT PRIMARY KEY,
            asof_date DATE NOT NULL,
            ticker VARCHAR(20) NOT NULL,
            signal_name VARCHAR(100) NOT NULL,
            value DECIMAL(20, 10) NOT NULL,
            metadata JSON,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            
            UNIQUE KEY unique_signal (asof_date, ticker, signal_name),
            INDEX idx_asof_date (asof_date),
            INDEX idx_ticker (ticker),
            INDEX idx_signal_name (signal_name),
            INDEX idx_ticker_date (ticker, asof_date)
        )
        """
        try:
            self.ensure_connection()
            cursor = self._connection.cursor()
            cursor.execute(query)
            cursor.close()
            logger.info("Created signal_raw table")
            return True
        except Exception as e:
            logger.error(f"Error creating signal_raw table: {e}")
            return False
