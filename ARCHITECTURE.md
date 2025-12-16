# Architecture Documentation

## System Architecture Overview

The Trading Analytics Dashboard follows a modular, layered architecture designed for extensibility and maintainability.

## Component Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                        DATA SOURCE                               │
│              Binance WebSocket Trade Stream                      │
└────────────────────────┬────────────────────────────────────────┘
                         │ Real-time Tick Data
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                   DATA INGESTION LAYER                           │
│  ┌─────────────────────────┐                                    │
│  │ BinanceWebSocketClient  │                                    │
│  │ - WebSocket connection  │                                    │
│  │ - Message parsing       │                                    │
│  │ - Reconnection logic    │                                    │
│  └────────────┬────────────┘                                    │
│               │                                                  │
│  ┌────────────▼────────────┐                                    │
│  │ DataIngestionService    │                                    │
│  │ - Symbol management     │                                    │
│  │ - Tick callback handler │                                    │
│  └─────────────────────────┘                                    │
└────────────────────────┬────────────────────────────────────────┘
                         │ Store Ticks
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                      STORAGE LAYER                               │
│                    DataStorage (SQLite)                          │
│  ┌─────────────────────────────────────────────┐                │
│  │ Tables:                                     │                │
│  │ - ticks (timestamp, symbol, price, qty)    │                │
│  │ - ohlcv (timestamp, symbol, tf, OHLCV)     │                │
│  │                                             │                │
│  │ Features:                                   │                │
│  │ - Thread-safe operations                   │                │
│  │ - Resampling (1s, 1m, 5m)                  │                │
│  │ - Indexed queries                          │                │
│  └─────────────────────────────────────────────┘                │
└────────────┬─────────────────────────────┬──────────────────────┘
             │                             │
             │ Query Data                  │ Query Data
             ▼                             ▼
┌────────────────────────┐    ┌──────────────────────────────────┐
│   ANALYTICS ENGINE     │    │      ALERT MANAGER               │
│   AnalyticsEngine      │    │      AlertManager                │
│                        │    │                                  │
│ - Price Statistics     │    │ - Alert rules                    │
│ - OLS/Huber/Theil-Sen  │    │ - Evaluation engine              │
│ - Spread computation   │    │ - Alert history                  │
│ - Z-Score              │    │                                  │
│ - ADF Test             │    └────────────┬─────────────────────┘
│ - Correlation          │                 │ Alert Events
│ - Kalman Filter        │                 │
└────────────┬───────────┘                 │
             │                             │
             └───────────┬─────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                     FRONTEND (STREAMLIT)                         │
│                                                                  │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │ Price Charts │  │ Spread       │  │ Correlation  │          │
│  │ - Candlestick│  │ Analysis     │  │ - Rolling    │          │
│  │ - Volume     │  │ - Z-Score    │  │ - Heatmap    │          │
│  └──────────────┘  │ - ADF Test   │  └──────────────┘          │
│                    └──────────────┘                             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐          │
│  │ Statistics   │  │ Alerts       │  │ Data Export  │          │
│  │ Table        │  │ Management   │  │ - CSV Download│         │
│  │ - Minute-wise│  │ - Create     │  │ - Upload     │          │
│  └──────────────┘  │ - History    │  └──────────────┘          │
│                    └──────────────┘                             │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
                   ┌──────────┐
                   │   USER   │
                   └──────────┘
```

## Data Flow

### 1. Data Ingestion Flow
```
Binance WebSocket → BinanceWebSocketClient → DataIngestionService → DataStorage
```

- WebSocket receives trade ticks in real-time
- Client parses JSON messages and extracts (timestamp, symbol, price, quantity)
- Service forwards ticks to storage layer
- Storage inserts into SQLite database

### 2. Analytics Flow
```
DataStorage → AnalyticsEngine → Frontend
```

- Frontend requests data for selected symbols/timeframes
- Storage returns tick or OHLCV data
- Analytics engine computes metrics (spread, z-score, correlation, etc.)
- Results sent to frontend for visualization

### 3. Alert Flow
```
AnalyticsEngine → AlertManager → Frontend → User
```

- Analytics computes metrics (z-score, spread, etc.)
- Alert manager evaluates rules against metrics
- Triggered alerts sent to frontend
- User notified via dashboard

### 4. Export Flow
```
DataStorage → Frontend → CSV File
```

- User requests data export
- Frontend queries storage for selected data
- Data formatted as CSV and downloaded

## Design Principles

### 1. Modularity
- Each component has a single, well-defined responsibility
- Components communicate through clean interfaces
- Easy to test and maintain individually

### 2. Extensibility
- New analytics: Add methods to `AnalyticsEngine`
- New data sources: Implement ingestion interface
- New storage: Implement `DataStorage` interface
- New visualizations: Add tabs to Streamlit app

### 3. Thread Safety
- Storage operations protected with locks
- WebSocket runs in separate thread
- Frontend requests handled by Streamlit's async framework

### 4. Scalability Considerations

**Current (Prototype):**
- SQLite for local file-based storage
- Single WebSocket connection
- Synchronous analytics computation

**Future Scaling:**
- **Storage**: Migrate to PostgreSQL/Redis for distributed storage
- **Ingestion**: Multiple WebSocket connections, connection pooling
- **Analytics**: Async computation, caching, distributed processing
- **Frontend**: API layer (FastAPI) for multiple clients

## Technology Stack

### Backend
- **Python 3.8+**: Core language
- **SQLite**: Database
- **websocket-client**: WebSocket connections
- **pandas/numpy**: Data processing
- **scipy/statsmodels**: Statistical analytics
- **scikit-learn**: Machine learning (Huber regression)

### Frontend
- **Streamlit**: Web framework
- **Plotly**: Interactive visualizations
- **pandas**: Data manipulation in UI

## Key Design Decisions

### Why SQLite?
- Zero configuration required
- File-based, easy to deploy
- Sufficient for prototype/local development
- Can be swapped for PostgreSQL/Redis later with minimal changes

### Why Streamlit?
- Rapid development of interactive dashboards
- Native Python (no separate frontend stack)
- Built-in Plotly integration
- Suitable for data science/quantitative applications

### Why Modular Architecture?
- Easy to test individual components
- Can swap implementations (e.g., different storage backends)
- Clear separation of concerns
- Facilitates future enhancements

## Extension Points

### Adding New Analytics
1. Add static method to `AnalyticsEngine`
2. Add visualization in appropriate Streamlit tab
3. No changes needed to storage or ingestion

### Adding New Data Source
1. Create new ingestion client (similar to `BinanceWebSocketClient`)
2. Update `DataIngestionService` to support multiple sources
3. Frontend remains unchanged

### Changing Storage Backend
1. Implement interface matching `DataStorage` methods
2. Update initialization in frontend
3. Other components unaffected

## Performance Characteristics

- **Data Ingestion**: ~1000-10000 ticks/second per symbol (depends on Binance)
- **Storage Write**: ~1000-5000 inserts/second (SQLite, single thread)
- **Analytics Computation**: 
  - OLS: O(n) where n = data points
  - Rolling metrics: O(n*w) where w = window size
  - ADF test: O(n²) due to regression iterations
- **Frontend Refresh**: 5-second default, configurable

## Error Handling

- WebSocket reconnection on connection loss
- Graceful degradation when data unavailable
- Error logging for debugging
- User-friendly error messages in frontend

## Security Considerations

- Local-only application (no network exposure)
- SQLite file permissions managed by OS
- No authentication required (local prototype)
- For production: Add authentication, input validation, rate limiting

