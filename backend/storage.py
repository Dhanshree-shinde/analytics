"""
Data storage layer using SQLite for tick data storage and resampling.
"""
import sqlite3
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
import threading
import logging

logger = logging.getLogger(__name__)


class DataStorage:
    """Thread-safe SQLite storage for tick data and resampled OHLCV data."""
    
    def __init__(self, db_path: str = "tick_data.db"):
        self.db_path = db_path
        self.lock = threading.Lock()
        self._initialize_db()
    
    def _initialize_db(self):
        """Initialize database tables."""
        with sqlite3.connect(self.db_path, check_same_thread=False) as conn:
            cursor = conn.cursor()
            # Tick data table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS ticks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp REAL NOT NULL,
                    symbol TEXT NOT NULL,
                    price REAL NOT NULL,
                    quantity REAL NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            # OHLCV aggregated data
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS ohlcv (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp REAL NOT NULL,
                    symbol TEXT NOT NULL,
                    timeframe TEXT NOT NULL,
                    open REAL NOT NULL,
                    high REAL NOT NULL,
                    low REAL NOT NULL,
                    close REAL NOT NULL,
                    volume REAL NOT NULL,
                    UNIQUE(timestamp, symbol, timeframe)
                )
            """)
            # Indexes for faster queries
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_ticks_symbol_timestamp 
                ON ticks(symbol, timestamp)
            """)
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_ohlcv_symbol_timeframe_timestamp 
                ON ohlcv(symbol, timeframe, timestamp)
            """)
            conn.commit()
    
    def insert_tick(self, timestamp: float, symbol: str, price: float, quantity: float):
        """Insert a single tick into the database."""
        try:
            with self.lock:
                with sqlite3.connect(self.db_path, check_same_thread=False) as conn:
                    conn.execute(
                        "INSERT INTO ticks (timestamp, symbol, price, quantity) VALUES (?, ?, ?, ?)",
                        (timestamp, symbol, price, quantity)
                    )
                    conn.commit()
        except Exception as e:
            logger.error(f"Error inserting tick: {e}")
    
    def get_ticks(self, symbol: str, start_time: Optional[float] = None, 
                  end_time: Optional[float] = None, limit: Optional[int] = None) -> pd.DataFrame:
        """Retrieve tick data for a symbol."""
        query = "SELECT timestamp, symbol, price, quantity FROM ticks WHERE symbol = ?"
        params = [symbol]
        
        if start_time:
            query += " AND timestamp >= ?"
            params.append(start_time)
        if end_time:
            query += " AND timestamp <= ?"
            params.append(end_time)
        
        query += " ORDER BY timestamp DESC"
        if limit:
            query += f" LIMIT {limit}"
        
        with self.lock:
            with sqlite3.connect(self.db_path, check_same_thread=False) as conn:
                df = pd.read_sql_query(query, conn, params=params)
                if not df.empty:
                    df = df.sort_values('timestamp')
                return df
    
    def get_latest_ticks(self, symbol: str, count: int = 1000) -> pd.DataFrame:
        """Get latest N ticks for a symbol."""
        query = """
            SELECT timestamp, symbol, price, quantity 
            FROM ticks 
            WHERE symbol = ? 
            ORDER BY timestamp DESC 
            LIMIT ?
        """
        with self.lock:
            with sqlite3.connect(self.db_path, check_same_thread=False) as conn:
                df = pd.read_sql_query(query, conn, params=(symbol, count))
                if not df.empty:
                    df = df.sort_values('timestamp')
                return df
    
    def resample_and_store(self, symbol: str, timeframe: str = '1m'):
        """Resample tick data and store OHLCV aggregates."""
        # Get recent ticks for the symbol
        end_time = datetime.now().timestamp() * 1000
        start_time = end_time - (24 * 60 * 60 * 1000)  # Last 24 hours
        
        ticks = self.get_ticks(symbol, start_time=start_time, end_time=end_time)
        if ticks.empty:
            return
        
        ticks['datetime'] = pd.to_datetime(ticks['timestamp'], unit='ms')
        ticks = ticks.set_index('datetime')
        
        # Resample based on timeframe
        timeframe_map = {
            '1s': '1S',
            '1m': '1T',
            '5m': '5T'
        }
        
        freq = timeframe_map.get(timeframe, '1T')
        
        # Resample (already filtered by symbol)
        resampled = ticks.resample(freq).agg({
            'price': ['first', 'max', 'min', 'last'],
            'quantity': 'sum'
        })
        
        if resampled.empty:
            return
        
        resampled.columns = ['open', 'high', 'low', 'close', 'volume']
        resampled = resampled.reset_index()
        resampled['symbol'] = symbol
        ohlcv = resampled
        ohlcv['timestamp'] = ohlcv['datetime'].astype('int64') // 10**6
        
        # Store in database
        with self.lock:
            with sqlite3.connect(self.db_path, check_same_thread=False) as conn:
                for _, row in ohlcv.iterrows():
                    conn.execute("""
                        INSERT OR REPLACE INTO ohlcv 
                        (timestamp, symbol, timeframe, open, high, low, close, volume)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        row['timestamp'], symbol, timeframe,
                        row['open'], row['high'], row['low'], row['close'], row['volume']
                    ))
                conn.commit()
    
    def get_ohlcv(self, symbol: str, timeframe: str = '1m', 
                  start_time: Optional[float] = None, 
                  end_time: Optional[float] = None) -> pd.DataFrame:
        """Get OHLCV data for a symbol and timeframe."""
        query = """
            SELECT timestamp, open, high, low, close, volume
            FROM ohlcv
            WHERE symbol = ? AND timeframe = ?
        """
        params = [symbol, timeframe]
        
        if start_time:
            query += " AND timestamp >= ?"
            params.append(start_time)
        if end_time:
            query += " AND timestamp <= ?"
            params.append(end_time)
        
        query += " ORDER BY timestamp ASC"
        
        with self.lock:
            with sqlite3.connect(self.db_path, check_same_thread=False) as conn:
                df = pd.read_sql_query(query, conn, params=params)
                if not df.empty:
                    df['datetime'] = pd.to_datetime(df['timestamp'], unit='ms')
                return df
    
    def get_symbols(self) -> List[str]:
        """Get list of unique symbols in the database."""
        with self.lock:
            with sqlite3.connect(self.db_path, check_same_thread=False) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT DISTINCT symbol FROM ticks")
                return [row[0] for row in cursor.fetchall()]
    
    def cleanup_old_data(self, days: int = 7):
        """Remove data older than specified days."""
        cutoff_time = (datetime.now() - timedelta(days=days)).timestamp() * 1000
        with self.lock:
            with sqlite3.connect(self.db_path, check_same_thread=False) as conn:
                conn.execute("DELETE FROM ticks WHERE timestamp < ?", (cutoff_time,))
                conn.execute("DELETE FROM ohlcv WHERE timestamp < ?", (cutoff_time,))
                conn.commit()

