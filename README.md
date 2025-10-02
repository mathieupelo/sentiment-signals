# Signals Repository

This repository handles signal computation and writes raw signal scores to `signal_forge.signal_raw`. It reads from the `copper` database (raw sources) and writes to the `signal_forge` database.

## Purpose

The signals repository is responsible for:
- **Signal Computation**: Calculate investment signals from alternative data sources
- **Data Ingestion**: Fetch and process YouTube comments and other raw data
- **Database Integration**: Write computed signals to `signal_forge.signal_raw` table
- **Idempotent Operations**: Safe to run multiple times without duplicates

## Architecture

### Input Sources
- **Copper Database**: Raw YouTube comments and other alternative data
- **YouTube API**: Real-time comment fetching (when needed)
- **Trailer Mapping**: Game trailer URLs and metadata

### Output
- **Signal Forge Database**: Raw signal scores written to `signal_forge.signal_raw`

### Key Components

1. **Signal Calculators** (`src/signals/`): Core signal computation logic
2. **Data Services** (`src/services/`): YouTube API and copper database operations
3. **Database Manager** (`src/database/`): Signal_forge database integration
4. **Scripts** (`scripts/`): Batch processing and setup utilities

## Setup

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure Environment**:
   ```bash
   cp .env.example .env
   # Edit .env with your database credentials
   ```

3. **Setup Databases**:
   ```bash
   # Setup copper schema for raw data
   python scripts/setup_database_signal_schema.py
   
   # Ensure signal_forge.signal_raw table exists
   # (This should be handled by alpha-crucible setup)
   ```

## Usage

### Calculate Signals for Date Range

```python
from src.signals import SignalCalculator
from datetime import date, timedelta

# Initialize calculator
calculator = SignalCalculator()

# Calculate signals for a date range
end_date = date.today()
start_date = end_date - timedelta(days=30)

signals_df = calculator.calculate_signals(
    tickers=['TTWO', 'EA', 'MSFT'],
    signals=['SENTIMENT_YT'],
    start_date=start_date,
    end_date=end_date,
    store_in_db=True
)
```

### Calculate Single Signal

```python
# Calculate a single signal
value = calculator.calculate_single_signal(
    ticker='TTWO',
    signal_id='SENTIMENT_YT',
    target_date=date.today()
)
```

### Batch Processing

```bash
# Run batch signal calculation
python scripts/calculate_signals.py

# Insert YouTube comments into copper database
python scripts/insert_copper.py
```

## Environment Variables

### Required
- `DB_HOST`: Database host (default: 127.0.0.1)
- `DB_PORT`: Database port (default: 3306)
- `DB_USER`: Database username
- `DB_PASSWORD`: Database password
- `DB_NAME`: Signal_forge database name (default: signal_forge)

### Optional
- `YOUTUBE_API_KEY`: YouTube Data API key for comment fetching

## Database Schema

### Copper Schema (Input)
- `copper.youtube_comments`: Raw YouTube comments with metadata

### Signal Forge Schema (Output)
- `signal_forge.signal_raw`: Computed signal scores
  - `asof_date`: Date of calculation
  - `ticker`: Stock ticker symbol
  - `signal_name`: Signal identifier
  - `value`: Signal score
  - `metadata`: Additional signal metadata
  - `created_at`: Timestamp

## Available Signals

- **SENTIMENT_YT**: YouTube comment sentiment analysis
- **SENTIMENT**: General sentiment analysis (placeholder)

## Integration with Alpha-Crucible

This repository writes to `signal_forge.signal_raw` which is read by the alpha-crucible repository for:
- Portfolio optimization
- Backtesting
- Performance analysis

The integration is **one-way**: signals repo writes, alpha-crucible reads.

## Error Handling

- **Database Connection**: Automatic reconnection on failure
- **API Rate Limits**: Graceful handling of YouTube API quotas
- **Missing Data**: Skip calculations when data unavailable
- **Idempotent Operations**: Safe to re-run without duplicates

## Development

### Adding New Signals

1. Create signal class in `src/signals/`
2. Implement `SignalBase` interface
3. Register in `src/signals/registry.py`
4. Add tests

### Testing

```bash
# Run signal calculation tests
python scripts/sentiment_yt_once.py

# Test copper database integration
python scripts/test_copper_implementation.py
```

## Notes

- This repository **only** handles signal computation
- It **does not** perform portfolio optimization or backtesting
- All computed signals are written to `signal_forge.signal_raw`
- The alpha-crucible repository reads from this table for further processing
