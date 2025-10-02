"""
Database models for signal computation and signal_forge integration.

This module defines the data structures used for writing raw signal scores
to the signal_forge.signal_raw table.
"""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Dict, List, Optional, Any
import pandas as pd
import json


@dataclass
class SignalRaw:
    """Represents raw signal data for a specific ticker and date."""
    asof_date: date
    ticker: str
    signal_name: str
    value: float
    metadata: Optional[Dict[str, Any]] = None
    created_at: Optional[datetime] = None


class DataFrameConverter:
    """Utility class to convert between DataFrames and model objects."""
    
    @staticmethod
    def signals_raw_to_dataframe(signals: List[SignalRaw]) -> pd.DataFrame:
        """Convert list of SignalRaw objects to DataFrame."""
        data = []
        for signal in signals:
            data.append({
                'asof_date': signal.asof_date,
                'ticker': signal.ticker,
                'signal_name': signal.signal_name,
                'value': signal.value,
                'metadata': json.dumps(signal.metadata) if signal.metadata else None,
                'created_at': signal.created_at
            })
        return pd.DataFrame(data)
    
    @staticmethod
    def dataframe_to_signals_raw(df: pd.DataFrame) -> List[SignalRaw]:
        """Convert DataFrame to list of SignalRaw objects."""
        signals = []
        for _, row in df.iterrows():
            metadata = None
            if row.get('metadata'):
                try:
                    metadata = json.loads(row['metadata'])
                except (json.JSONDecodeError, TypeError):
                    metadata = None
            
            signals.append(SignalRaw(
                asof_date=row['asof_date'],
                ticker=row['ticker'],
                signal_name=row['signal_name'],
                value=row['value'],
                metadata=metadata,
                created_at=row.get('created_at')
            ))
        return signals
