# Trading Analytics Dashboard

A real-time trading analytics application that ingests live tick data from Binance WebSocket streams, processes and stores it, computes quantitative analytics, and presents results through an interactive dashboard.

## Features

### Core Functionality
- **Real-time Data Ingestion**: WebSocket connection to Binance for live tick data
- **Data Storage**: SQLite database for tick data and resampled OHLCV aggregates
- **Timeframe Sampling**: Support for 1s, 1m, and 5m timeframes
- **Interactive Visualizations**: Price charts, spread analysis, correlation plots, and statistics

### Analytics
- **Price Statistics**: Mean, std, min, max, median, returns, volatility, skewness, kurtosis
- **Hedge Ratio Estimation**: OLS regression, Robust regression (Huber, Theil-Sen), and Kalman Filter
- **Spread Analysis**: Spread computation with configurable hedge ratios
- **Z-Score**: Rolling z-score computation for mean-reversion strategies
- **ADF Test**: Augmented Dickey-Fuller test for stationarity
- **Rolling Correlation**: Dynamic correlation analysis between pairs
- **Minute-wise Statistics**: Time-series statistics table with download capability

### Advanced Features
- **Alerting System**: Custom alerts based on metrics (z-score, spread, price thresholds)
- **Data Export**: CSV export for processed data and analytics outputs
- **OHLCV Upload**: Upload historical OHLCV data (works without dummy data)
- **Multi-symbol Support**: Analyze multiple symbols simultaneously
- **Real-time Updates**: Near real-time dashboard updates (configurable refresh rate)

## Architecture

The application follows a modular architecture:

```
├── backend/
│   ├── data_ingestion.py    # WebSocket client and ingestion service
│   ├── storage.py            # SQLite database layer
│   ├── analytics.py          # Analytics computation engine
│   └── alerting.py           # Alert management system
├── frontend/
│   └── app.py                # Streamlit dashboard application
├── utils/                    # Utility functions
├── run.py                    # Single entry point
└── requirements.txt          # Python dependencies
```

### Component Description

1. **Data Ingestion Layer**: Handles WebSocket connections to Binance, receives tick data, and forwards to storage
2. **Storage Layer**: Thread-safe SQLite database for storing ticks and resampled OHLCV data
3. **Analytics Engine**: Stateless analytics computations (OLS, spread, z-score, ADF, correlation, etc.)
4. **Alert Manager**: Rule-based alerting system with evaluation and notification
5. **Frontend**: Streamlit-based interactive dashboard with multiple tabs for different views

### Design Decisions

- **SQLite**: Chosen for simplicity, zero-configuration, and file-based storage suitable for local development
- **Streamlit**: Python-based framework that allows rapid development of interactive dashboards with native Plotly integration
- **Modular Architecture**: Components are loosely coupled through interfaces, making it easy to swap implementations (e.g., different storage backends, data sources)
- **Thread-safe Storage**: SQLite operations are protected with locks to handle concurrent WebSocket writes and frontend reads

## Setup

### Prerequisites
- Python 3.8 or higher
- pip package manager

### Installation

1. Clone or download this repository

2. Install dependencies:
```bash
pip install -r requirements.txt
```

### Running the Application

**Single Command Execution:**
```bash
python run.py
```

Alternatively, you can run Streamlit directly:
```bash
streamlit run frontend/app.py
```

The dashboard will open in your default web browser at `http://localhost:8501`

## Usage Guide

### Starting Data Ingestion

1. Open the sidebar
2. Add symbols (e.g., BTCUSDT, ETHUSDT) or use defaults
3. Click "▶️ Start Data Ingestion" to begin receiving live data
4. Data will start accumulating in the database

### Viewing Analytics

- **Price Charts Tab**: View candlestick charts and volume for selected symbols
- **Spread Analysis Tab**: Analyze spread between two symbols, view z-score, and run ADF tests
- **Correlation Tab**: View rolling correlation and correlation matrix heatmap
- **Statistics Tab**: View minute-wise statistics table with export capability
- **Alerts Tab**: Create and manage custom alerts based on metrics
- **Data Export Tab**: Download processed data or upload OHLCV data

### Creating Alerts

1. Go to the "Alerts" tab
2. Fill in alert details:
   - Alert Name
   - Symbol (optional, for symbol-specific alerts)
   - Metric (z_score, spread, price)
   - Condition (>, <, >=, <=)
   - Threshold value
3. Click "Add Alert"
4. Alerts will trigger when conditions are met

### Exporting Data

1. Go to "Data Export" tab
2. Select symbol and timeframe
3. Click "Export Data"
4. Download the generated CSV file

### Uploading OHLCV Data

1. Prepare a CSV file with columns: `timestamp`, `open`, `high`, `low`, `close`, `volume`
2. Go to "Data Export" tab
3. Upload the file
4. Select symbol and timeframe
5. Click "Upload Data"

## Methodology

### Data Sampling

- Tick data is stored as received from WebSocket
- OHLCV resampling is performed on-demand and cached in database
- Supported timeframes: 1s, 1m, 5m
- Resampling uses pandas resample with forward-fill for alignment

### Analytics Computation

- **Hedge Ratio**: OLS regression of price1 = β * price2 (without intercept for simplicity)
- **Spread**: Computed as price1 - hedge_ratio * price2
- **Z-Score**: Rolling z-score with configurable window (default 60)
- **ADF Test**: Uses statsmodels implementation with automatic lag selection (AIC)
- **Correlation**: Rolling correlation using pandas rolling window

### Real-time Updates

- Frontend supports auto-refresh (default: 5 seconds)
- Tick-based analytics update in near real-time
- Timeframe-based charts update when new resampled data is available
- Z-score updates live as new ticks arrive

## File Structure

```
gemscap/
├── backend/
│   ├── __init__.py
│   ├── data_ingestion.py    # WebSocket ingestion
│   ├── storage.py            # Database layer
│   ├── analytics.py          # Analytics computations
│   └── alerting.py           # Alert system
├── frontend/
│   └── app.py                # Streamlit dashboard
├── utils/
│   └── __init__.py
├── run.py                    # Entry point
├── requirements.txt          # Dependencies
├── README.md                 # This file
├── ARCHITECTURE.md           # Architecture documentation
└── CHATGPT_USAGE.md          # AI usage transparency
```

## Extensibility

The architecture is designed for easy extension:

### Adding New Analytics
1. Add computation method to `AnalyticsEngine` class in `backend/analytics.py`
2. Add visualization in appropriate tab in `frontend/app.py`

### Adding New Data Sources
1. Implement data ingestion class similar to `BinanceWebSocketClient`
2. Update `DataIngestionService` to support multiple sources
3. Frontend remains unchanged due to storage abstraction

### Changing Storage Backend
1. Implement storage interface matching `DataStorage` methods
2. Swap implementation in frontend initialization
3. No changes needed in other components

## Limitations & Future Enhancements

### Current Limitations
- SQLite may not scale for very high-frequency data (consider PostgreSQL/Redis for production)
- WebSocket reconnection logic is basic (could add exponential backoff)
- Alert evaluation runs synchronously (could be async for better performance)

### Potential Enhancements
- Backtesting engine for mean-reversion strategies
- Additional robust regression methods
- Cross-correlation heatmaps across multiple symbols
- Liquidity filters and volume-weighted metrics
- REST API for programmatic access
- Historical data backfill from Binance API
- Multi-timeframe simultaneous analysis

## Troubleshooting

### WebSocket Connection Issues
- Check internet connection
- Verify symbol names are correct (must match Binance format: BTCUSDT, ETHUSDT, etc.)
- Check Binance API status

### No Data Showing
- Ensure data ingestion is started
- Wait a few seconds for data to accumulate
- Check database file exists (`tick_data.db`)

### Performance Issues
- Reduce number of symbols being monitored
- Increase refresh interval
- Limit historical data query size

## License

This project is created for evaluation purposes.

## ChatGPT Usage Transparency

See `CHATGPT_USAGE.md` for details on AI-assisted development.

## Architecture Diagram

See `architecture.drawio` (Draw.io source) and `architecture.png` (exported image) for visual architecture representation.

#   a n a l y t i c s  
 