"""
Real-time data ingestion from Binance WebSocket streams.
"""
import websocket
import json
import threading
import time
import logging
from typing import Callable, List, Optional

logger = logging.getLogger(__name__)


class BinanceWebSocketClient:
    """WebSocket client for Binance tick stream."""
    
    def __init__(self, symbols: List[str], callback: Callable, base_url: str = "wss://stream.binance.com:9443/ws"):
        self.symbols = symbols
        self.callback = callback
        self.base_url = base_url
        self.ws = None
        self.running = False
        self.thread = None
    
    def _on_message(self, ws, message):
        """Handle incoming WebSocket messages."""
        try:
            data = json.loads(message)
            # Binance trade stream returns data directly or wrapped
            tick = data.get('data', data)
            
            timestamp = tick.get('E', int(time.time() * 1000))  # Event time
            symbol = tick.get('s', '')
            price = float(tick.get('p', 0))
            quantity = float(tick.get('q', 0))
            
            if symbol and price > 0:
                self.callback({
                    'timestamp': timestamp,
                    'symbol': symbol,
                    'price': price,
                    'quantity': quantity
                })
        except (json.JSONDecodeError, KeyError, ValueError, TypeError) as e:
            logger.error(f"Error processing message: {e}, message: {message[:100] if message else 'None'}")
    
    def _on_error(self, ws, error):
        """Handle WebSocket errors."""
        logger.error(f"WebSocket error: {error}")
    
    def _on_close(self, ws, close_status_code, close_msg):
        """Handle WebSocket close."""
        logger.info(f"WebSocket connection closed: {close_status_code}, {close_msg}")
        # Note: Reconnection handled by start() being called again if needed
    
    def _on_open(self, ws):
        """Handle WebSocket open."""
        logger.info("WebSocket connection opened")
    
    def _run_websocket(self):
        """Run WebSocket in a separate thread."""
        # Create stream name format: btcusdt@trade, ethusdt@trade, etc.
        # For multiple streams, use combined stream endpoint
        if len(self.symbols) == 1:
            stream_name = f"{self.symbols[0].lower()}@trade"
            url = f"{self.base_url}/{stream_name}"
        else:
            # Use combined streams endpoint for multiple symbols
            streams = [f"{symbol.lower()}@trade" for symbol in self.symbols]
            stream_names = "/".join(streams)
            # Use /stream endpoint for multiple streams
            url = f"wss://stream.binance.com:9443/stream?streams={stream_names}"
        
        self.ws = websocket.WebSocketApp(
            url,
            on_message=self._on_message,
            on_error=self._on_error,
            on_close=self._on_close,
            on_open=self._on_open
        )
        
        self.running = True
        self.ws.run_forever()
    
    def start(self):
        """Start the WebSocket connection."""
        if not self.running:
            self.thread = threading.Thread(target=self._run_websocket, daemon=True)
            self.thread.start()
    
    def stop(self):
        """Stop the WebSocket connection."""
        self.running = False
        if self.ws:
            self.ws.close()


class DataIngestionService:
    """Service to manage data ingestion from Binance."""
    
    def __init__(self, storage, symbols: List[str]):
        self.storage = storage
        self.symbols = symbols
        self.ws_client = None
        self.running = False
    
    def _on_tick(self, tick_data: dict):
        """Callback for handling incoming tick data."""
        self.storage.insert_tick(
            timestamp=tick_data['timestamp'],
            symbol=tick_data['symbol'],
            price=tick_data['price'],
            quantity=tick_data['quantity']
        )
    
    def start(self):
        """Start ingesting data."""
        if not self.running:
            self.ws_client = BinanceWebSocketClient(
                symbols=self.symbols,
                callback=self._on_tick
            )
            self.ws_client.start()
            self.running = True
            logger.info(f"Data ingestion started for symbols: {self.symbols}")
    
    def stop(self):
        """Stop ingesting data."""
        if self.ws_client:
            self.ws_client.stop()
        self.running = False
        logger.info("Data ingestion stopped")
    
    def add_symbol(self, symbol: str):
        """Add a new symbol to the ingestion list."""
        if symbol not in self.symbols:
            self.symbols.append(symbol)
            # Restart with new symbol list
            if self.running:
                self.stop()
                time.sleep(1)
                self.start()

