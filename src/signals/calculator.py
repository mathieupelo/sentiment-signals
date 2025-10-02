"""
Signal calculator for the signals repository.

Calculates signals for multiple tickers and dates, and writes results to signal_forge.signal_raw.
This is a simplified version that only handles signal computation and database writes.
"""

import logging
from datetime import date, datetime, timedelta
from typing import List, Dict, Optional, Tuple, Any, Union
import pandas as pd
import numpy as np

from .base import SignalBase
from .registry import signal_registry
from database import SignalDatabaseManager, SignalRaw

logger = logging.getLogger(__name__)


class SignalCalculator:
    """
    Calculates investment signals for multiple tickers and dates.
    
    This class orchestrates the calculation of various investment signals across multiple 
    tickers and time periods. All signals are calculated without requiring price data.
    
    The calculator supports:
    - Batch calculation of signals across multiple tickers and dates
    - Database storage of calculated signals to signal_forge.signal_raw
    - Signal combination and scoring methods
    - Missing signal detection and calculation
    
    Attributes:
        database_manager: Instance for database operations
        registry: Signal registry containing available signal implementations
    """
    
    def __init__(self, database_manager: Optional[SignalDatabaseManager] = None):
        """
        Initialize signal calculator.
        
        Args:
            database_manager: Database manager instance (optional)
        """
        self.database_manager = database_manager or SignalDatabaseManager()
        self.registry = signal_registry
    
    def calculate_signals(self, tickers: List[str], signals: List[str], 
                         start_date: date, end_date: date,
                         store_in_db: bool = True) -> pd.DataFrame:
        """
        Calculate signals for multiple tickers over a date range.
        
        Args:
            tickers: List of stock ticker symbols
            signals: List of signal IDs to calculate
            start_date: Start date for calculation
            end_date: End date for calculation
            store_in_db: Whether to store results in database
            
        Returns:
            DataFrame with signal scores
        """
        # Validate inputs
        if not tickers:
            logger.error("No tickers provided")
            return pd.DataFrame()
        
        if not signals:
            logger.error("No signals provided")
            return pd.DataFrame()
        
        if start_date > end_date:
            logger.error("Start date must be before end date")
            return pd.DataFrame()
        
        logger.info(f"Calculating signals for {len(tickers)} tickers, {len(signals)} signals from {start_date} to {end_date}")
        
        # Generate all dates in the range (not just trading days)
        all_dates = []
        current_date = start_date
        while current_date <= end_date:
            all_dates.append(current_date)
            current_date += timedelta(days=1)
        
        logger.info(f"Found {len(all_dates)} dates in range")
        
        # Calculate all signals (no price data required)
        all_signals = self._calculate_all_signals(tickers, signals, all_dates)
        
        # Convert to DataFrame and store
        return self._process_and_store_signals(all_signals, store_in_db)
    
    def _calculate_all_signals(self, tickers: List[str], signals: List[str], 
                               all_dates: List[date]) -> List[SignalRaw]:
        """Calculate all signals for all tickers and dates."""
        all_signals = []
        
        for ticker in tickers:
            logger.info(f"Processing ticker: {ticker}")
            
            for signal_id in signals:
                logger.info(f"  Calculating signal: {signal_id}")
                
                # Get signal instance
                signal = self.registry.get_signal(signal_id)
                if not signal:
                    logger.warning(f"Signal {signal_id} not found, skipping")
                    continue
                
                # Calculate signal for each date
                for target_date in all_dates:
                    try:
                        # Calculate signal value (price_data is None for sentiment signals)
                        signal_value = signal.calculate(None, ticker, target_date)
                        
                        # Replace NaN values with 0 to ensure we have an entry for every date
                        if pd.isna(signal_value):
                            logger.debug(f"No data for {signal_id} on {target_date} for {ticker}, using 0")
                            signal_value = 0.0
                        
                        # Create SignalRaw object
                        signal_raw = SignalRaw(
                            asof_date=target_date,
                            ticker=ticker,
                            signal_name=signal_id,
                            value=float(signal_value),
                            metadata={
                                'calculated_at': datetime.now().isoformat(),
                                'signal_class': signal.__class__.__name__
                            },
                            created_at=datetime.now()
                        )
                        
                        all_signals.append(signal_raw)
                        
                        logger.debug(f"Calculated {signal_id} for {ticker} on {target_date}: {signal_value:.4f}")
                        
                    except Exception as e:
                        logger.error(f"Error calculating {signal_id} for {ticker} on {target_date}: {e}")
                        # Insert 0 value even on error to ensure we have an entry for every date
                        signal_value = 0.0
                        
                        # Create SignalRaw object with 0 value
                        signal_raw = SignalRaw(
                            asof_date=target_date,
                            ticker=ticker,
                            signal_name=signal_id,
                            value=0.0,
                            metadata={
                                'calculated_at': datetime.now().isoformat(),
                                'signal_class': signal.__class__.__name__,
                                'error': str(e)
                            },
                            created_at=datetime.now()
                        )
                        
                        all_signals.append(signal_raw)
                        logger.debug(f"Inserted 0 value for {signal_id} on {target_date} for {ticker} due to error")
        
        logger.info(f"Calculated {len(all_signals)} total signal values")
        return all_signals
    
    def _process_and_store_signals(self, signals: List[SignalRaw], store_in_db: bool) -> pd.DataFrame:
        """Process signals and optionally store in database."""
        if not signals:
            logger.warning("No signals to process")
            return pd.DataFrame()
        
        # Convert to DataFrame
        df = pd.DataFrame([{
            'asof_date': s.asof_date,
            'ticker': s.ticker,
            'signal_name': s.signal_name,
            'value': s.value,
            'metadata': s.metadata,
            'created_at': s.created_at
        } for s in signals])
        
        # Store in database if requested
        if store_in_db:
            try:
                if not self.database_manager.is_connected():
                    if not self.database_manager.connect():
                        logger.error("Failed to connect to database")
                        return df
                
                # Ensure signal_raw table exists
                if not self.database_manager.create_signal_raw_table():
                    logger.error("Failed to create signal_raw table")
                    return df
                
                stored_count = self.database_manager.store_signals_raw(signals)
                logger.info(f"Stored {stored_count} signals in signal_forge.signal_raw")
                
            except Exception as e:
                logger.error(f"Error storing signals in database: {e}")
        
        return df
    
    def calculate_single_signal(self, ticker: str, signal_id: str, target_date: date) -> Optional[float]:
        """
        Calculate a single signal for a specific ticker and date.
        
        Args:
            ticker: Stock ticker symbol
            signal_id: Signal identifier
            target_date: Date to calculate signal for
            
        Returns:
            Signal value or None if calculation failed
        """
        signal = self.registry.get_signal(signal_id)
        if not signal:
            logger.error(f"Signal {signal_id} not found")
            return None
        
        try:
            value = signal.calculate(None, ticker, target_date)
            return float(value) if not pd.isna(value) else None
        except Exception as e:
            logger.error(f"Error calculating {signal_id} for {ticker} on {target_date}: {e}")
            return None