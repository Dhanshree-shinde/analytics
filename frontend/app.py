"""
Streamlit frontend for real-time trading analytics dashboard.
"""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import sys
import os
import time
import threading
from datetime import datetime, timedelta

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.storage import DataStorage
from backend.data_ingestion import DataIngestionService
from backend.analytics import AnalyticsEngine
from backend.alerting import AlertManager, Alert

# Page config
st.set_page_config(
    page_title="Trading Analytics Dashboard",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize session state
if 'storage' not in st.session_state:
    st.session_state.storage = DataStorage()
if 'ingestion_service' not in st.session_state:
    st.session_state.ingestion_service = None
if 'alert_manager' not in st.session_state:
    st.session_state.alert_manager = AlertManager()
if 'symbols' not in st.session_state:
    st.session_state.symbols = ['BTCUSDT', 'ETHUSDT']
if 'running' not in st.session_state:
    st.session_state.running = False

# Analytics engine
analytics = AnalyticsEngine()
storage = st.session_state.storage
alert_manager = st.session_state.alert_manager

# Sidebar controls
st.sidebar.title("📊 Trading Analytics Dashboard")
st.sidebar.markdown("---")

# Symbol selection
st.sidebar.subheader("Symbol Selection")
symbol_input = st.sidebar.text_input("Add Symbol (e.g., BTCUSDT)", value="")
if st.sidebar.button("Add Symbol") and symbol_input:
    symbol_input = symbol_input.upper().strip()
    if symbol_input not in st.session_state.symbols:
        st.session_state.symbols.append(symbol_input)
        if st.session_state.ingestion_service:
            st.session_state.ingestion_service.add_symbol(symbol_input)
        st.sidebar.success(f"Added {symbol_input}")
        st.rerun()

selected_symbols = st.sidebar.multiselect(
    "Select Symbols",
    options=st.session_state.symbols,
    default=st.session_state.symbols[:2] if len(st.session_state.symbols) >= 2 else st.session_state.symbols
)

if st.sidebar.button("Remove Selected"):
    for sym in selected_symbols:
        if sym in st.session_state.symbols:
            st.session_state.symbols.remove(sym)
    st.rerun()

# Start/Stop ingestion
st.sidebar.markdown("---")
st.sidebar.subheader("Data Ingestion")
if not st.session_state.running:
    if st.sidebar.button("▶️ Start Data Ingestion", type="primary"):
        if not st.session_state.ingestion_service:
            st.session_state.ingestion_service = DataIngestionService(
                storage=storage,
                symbols=st.session_state.symbols
            )
        st.session_state.ingestion_service.start()
        st.session_state.running = True
        st.sidebar.success("Data ingestion started")
        st.rerun()
else:
    if st.sidebar.button("⏸️ Stop Data Ingestion"):
        if st.session_state.ingestion_service:
            st.session_state.ingestion_service.stop()
        st.session_state.running = False
        st.sidebar.info("Data ingestion stopped")
        st.rerun()

# Timeframe selection
st.sidebar.markdown("---")
st.sidebar.subheader("Timeframe")
timeframe = st.sidebar.selectbox("Select Timeframe", ["1s", "1m", "5m"], index=1)

# Analytics parameters
st.sidebar.markdown("---")
st.sidebar.subheader("Analytics Parameters")
rolling_window = st.sidebar.slider("Rolling Window", 10, 300, 60)
regression_type = st.sidebar.selectbox("Regression Type", ["OLS", "Huber", "Theil-Sen"], index=0)

# Auto-refresh
auto_refresh = st.sidebar.checkbox("Auto-refresh (5s)", value=True)
refresh_interval = 5 if auto_refresh else 0

# Main content
st.title("📈 Real-Time Trading Analytics Dashboard")
st.markdown("---")

if not selected_symbols:
    st.warning("Please select at least one symbol from the sidebar.")
    st.stop()

# Get latest data
tabs = st.tabs(["Price Charts", "Spread Analysis", "Correlation", "Statistics", "Alerts", "Data Export"])

# Tab 1: Price Charts
with tabs[0]:
    st.header("Price Charts & Volume")
    
    if len(selected_symbols) > 0:
        for symbol in selected_symbols:
            with st.expander(f"📊 {symbol}", expanded=True):
                col1, col2 = st.columns([3, 1])
                
                with col1:
                    # Get latest ticks
                    ticks = storage.get_latest_ticks(symbol, count=5000)
                    if not ticks.empty:
                        # Get OHLCV data
                        ohlcv = storage.get_ohlcv(symbol, timeframe=timeframe)
                        if ohlcv.empty:
                            # Resample from ticks
                            storage.resample_and_store(symbol, timeframe)
                            ohlcv = storage.get_ohlcv(symbol, timeframe=timeframe)
                        
                        if not ohlcv.empty:
                            # Price chart
                            fig = make_subplots(
                                rows=2, cols=1,
                                shared_xaxes=True,
                                vertical_spacing=0.05,
                                subplot_titles=(f"{symbol} Price", "Volume"),
                                row_heights=[0.7, 0.3]
                            )
                            
                            # Candlestick
                            fig.add_trace(
                                go.Candlestick(
                                    x=ohlcv['datetime'],
                                    open=ohlcv['open'],
                                    high=ohlcv['high'],
                                    low=ohlcv['low'],
                                    close=ohlcv['close'],
                                    name="Price"
                                ),
                                row=1, col=1
                            )
                            
                            # Volume
                            colors = ['red' if ohlcv['close'].iloc[i] < ohlcv['open'].iloc[i] 
                                     else 'green' for i in range(len(ohlcv))]
                            fig.add_trace(
                                go.Bar(
                                    x=ohlcv['datetime'],
                                    y=ohlcv['volume'],
                                    name="Volume",
                                    marker_color=colors
                                ),
                                row=2, col=1
                            )
                            
                            fig.update_layout(
                                height=600,
                                xaxis_rangeslider_visible=False,
                                showlegend=False
                            )
                            
                            st.plotly_chart(fig, use_container_width=True)
                        
                        # Latest price stats
                        if not ticks.empty:
                            stats = analytics.compute_price_stats(ticks)
                            with col2:
                                st.metric("Latest Price", f"${ticks['price'].iloc[-1]:.2f}")
                                st.metric("Mean", f"${stats.get('mean', 0):.2f}")
                                st.metric("Std Dev", f"${stats.get('std', 0):.2f}")
                                st.metric("Min", f"${stats.get('min', 0):.2f}")
                                st.metric("Max", f"${stats.get('max', 0):.2f}")
                    else:
                        st.info(f"Waiting for data for {symbol}...")

# Tab 2: Spread Analysis
with tabs[1]:
    st.header("Spread Analysis & Z-Score")
    
    if len(selected_symbols) >= 2:
        symbol1 = st.selectbox("Symbol 1", selected_symbols, key="spread_sym1")
        symbol2 = st.selectbox("Symbol 2", selected_symbols, key="spread_sym2", 
                               index=1 if len(selected_symbols) > 1 else 0)
        
        if symbol1 != symbol2:
            # Get data
            ticks1 = storage.get_latest_ticks(symbol1, count=2000)
            ticks2 = storage.get_latest_ticks(symbol2, count=2000)
            
            if not ticks1.empty and not ticks2.empty:
                # Resample to common timeframe
                ticks1['datetime'] = pd.to_datetime(ticks1['timestamp'], unit='ms')
                ticks2['datetime'] = pd.to_datetime(ticks2['timestamp'], unit='ms')
                
                # Compute hedge ratio
                if regression_type == "OLS":
                    hedge_result = analytics.compute_ols_hedge_ratio(
                        ticks1.set_index('datetime')['price'],
                        ticks2.set_index('datetime')['price']
                    )
                elif regression_type == "Huber":
                    hedge_result = analytics.compute_robust_hedge_ratio(
                        ticks1.set_index('datetime')['price'],
                        ticks2.set_index('datetime')['price'],
                        method='huber'
                    )
                else:  # Theil-Sen
                    hedge_result = analytics.compute_robust_hedge_ratio(
                        ticks1.set_index('datetime')['price'],
                        ticks2.set_index('datetime')['price'],
                        method='theilsen'
                    )
                
                hedge_ratio = hedge_result['hedge_ratio']
                
                # Align series
                df1 = ticks1.set_index('datetime')['price'].resample('1S').last().ffill()
                df2 = ticks2.set_index('datetime')['price'].resample('1S').last().ffill()
                aligned = pd.DataFrame({'s1': df1, 's2': df2}).dropna()
                
                if not aligned.empty:
                    # Compute spread
                    spread = analytics.compute_spread(
                        aligned['s1'], aligned['s2'], hedge_ratio
                    )
                    
                    # Compute z-score
                    zscore = analytics.compute_zscore(spread, window=rolling_window)
                    
                    # Plot
                    fig = make_subplots(
                        rows=3, cols=1,
                        shared_xaxes=True,
                        subplot_titles=("Spread", "Z-Score", "Prices"),
                        vertical_spacing=0.05
                    )
                    
                    # Spread
                    fig.add_trace(
                        go.Scatter(
                            x=spread.index,
                            y=spread.values,
                            name="Spread",
                            line=dict(color='blue')
                        ),
                        row=1, col=1
                    )
                    
                    # Z-score with thresholds
                    fig.add_trace(
                        go.Scatter(
                            x=zscore.index,
                            y=zscore.values,
                            name="Z-Score",
                            line=dict(color='orange')
                        ),
                        row=2, col=1
                    )
                    fig.add_hline(y=2, line_dash="dash", line_color="red", row=2)
                    fig.add_hline(y=-2, line_dash="dash", line_color="red", row=2)
                    fig.add_hline(y=0, line_dash="dot", line_color="gray", row=2)
                    
                    # Prices
                    fig.add_trace(
                        go.Scatter(
                            x=aligned.index,
                            y=aligned['s1'].values,
                            name=symbol1,
                            line=dict(color='green')
                        ),
                        row=3, col=1
                    )
                    fig.add_trace(
                        go.Scatter(
                            x=aligned.index,
                            y=aligned['s2'].values,
                            name=symbol2,
                            line=dict(color='purple')
                        ),
                        row=3, col=1
                    )
                    
                    fig.update_layout(height=800, showlegend=True)
                    st.plotly_chart(fig, use_container_width=True)
                    
                    # Stats
                    col1, col2, col3, col4 = st.columns(4)
                    with col1:
                        st.metric("Hedge Ratio", f"{hedge_ratio:.4f}")
                    with col2:
                        st.metric("R²", f"{hedge_result.get('r_squared', 0):.4f}")
                    with col3:
                        if not zscore.empty:
                            st.metric("Current Z-Score", f"{zscore.iloc[-1]:.2f}")
                    with col4:
                        if not spread.empty:
                            st.metric("Spread Mean", f"{spread.mean():.4f}")
                    
                    # Evaluate alerts for this pair
                    if not zscore.empty and not spread.empty:
                        current_zscore = zscore.iloc[-1]
                        current_spread = spread.iloc[-1]
                        current_price1 = aligned['s1'].iloc[-1]
                        
                        # Evaluate alerts
                        metric_values = {
                            'z_score': current_zscore,
                            'spread': current_spread,
                            'price': current_price1
                        }
                        triggered = alert_manager.evaluate_all(metric_values, symbol1)
                        if triggered:
                            st.warning(f"⚠️ {len(triggered)} alert(s) triggered!")
                            for alert in triggered:
                                st.info(f"**{alert['name']}**: {alert.get('value', 'N/A')} {alert['condition']} {alert['threshold']}")
                    
                    # ADF Test
                    if st.button("Run ADF Test"):
                        adf_result = analytics.compute_adf_test(spread)
                        st.subheader("ADF Test Results")
                        col1, col2 = st.columns(2)
                        with col1:
                            st.write(f"**ADF Statistic:** {adf_result['adf_statistic']:.4f}")
                            st.write(f"**p-value:** {adf_result['pvalue']:.4f}")
                            st.write(f"**Stationary:** {'Yes' if adf_result['is_stationary'] else 'No'}")
                        with col2:
                            st.write("**Critical Values:**")
                            for level, value in adf_result['critical_values'].items():
                                st.write(f"{level}: {value:.4f}")
            else:
                st.info("Waiting for data for both symbols...")
        else:
            st.warning("Please select two different symbols.")
    else:
        st.warning("Please select at least two symbols for spread analysis.")

# Tab 3: Correlation
with tabs[2]:
    st.header("Correlation Analysis")
    
    if len(selected_symbols) >= 2:
        # Correlation matrix
        st.subheader("Rolling Correlation")
        
        symbol1_corr = st.selectbox("Symbol 1", selected_symbols, key="corr_sym1")
        symbol2_corr = st.selectbox("Symbol 2", selected_symbols, key="corr_sym2",
                                    index=1 if len(selected_symbols) > 1 else 0)
        
        if symbol1_corr != symbol2_corr:
            ticks1 = storage.get_latest_ticks(symbol1_corr, count=2000)
            ticks2 = storage.get_latest_ticks(symbol2_corr, count=2000)
            
            if not ticks1.empty and not ticks2.empty:
                ticks1['datetime'] = pd.to_datetime(ticks1['timestamp'], unit='ms')
                ticks2['datetime'] = pd.to_datetime(ticks2['timestamp'], unit='ms')
                
                df1 = ticks1.set_index('datetime')['price'].resample('1S').last().ffill()
                df2 = ticks2.set_index('datetime')['price'].resample('1S').last().ffill()
                aligned = pd.DataFrame({'s1': df1, 's2': df2}).dropna()
                
                if not aligned.empty:
                    # Rolling correlation
                    rolling_corr = analytics.compute_rolling_correlation(
                        aligned['s1'], aligned['s2'], window=rolling_window
                    )
                    
                    fig = go.Figure()
                    fig.add_trace(go.Scatter(
                        x=rolling_corr.index,
                        y=rolling_corr.values,
                        name="Rolling Correlation",
                        line=dict(color='blue')
                    ))
                    fig.update_layout(
                        title=f"Rolling Correlation ({rolling_window} periods)",
                        xaxis_title="Time",
                        yaxis_title="Correlation",
                        height=400
                    )
                    st.plotly_chart(fig, use_container_width=True)
                    
                    # Current correlation
                    current_corr = aligned['s1'].corr(aligned['s2'])
                    st.metric("Current Correlation", f"{current_corr:.4f}")
        
        # Correlation heatmap for all selected symbols
        if len(selected_symbols) > 2:
            st.subheader("Correlation Matrix (All Symbols)")
            
            # Get latest prices for all symbols
            prices_dict = {}
            for sym in selected_symbols:
                ticks = storage.get_latest_ticks(sym, count=500)
                if not ticks.empty:
                    prices_dict[sym] = ticks.set_index(
                        pd.to_datetime(ticks['timestamp'], unit='ms')
                    )['price'].resample('1S').last().ffill()
            
            if len(prices_dict) > 1:
                # Create correlation matrix
                prices_df = pd.DataFrame(prices_dict).dropna()
                if not prices_df.empty:
                    corr_matrix = prices_df.corr()
                    
                    fig = px.imshow(
                        corr_matrix,
                        labels=dict(x="Symbol", y="Symbol", color="Correlation"),
                        x=corr_matrix.columns,
                        y=corr_matrix.columns,
                        color_continuous_scale="RdBu",
                        aspect="auto"
                    )
                    fig.update_layout(height=500)
                    st.plotly_chart(fig, use_container_width=True)
    else:
        st.warning("Please select at least two symbols for correlation analysis.")

# Tab 4: Statistics
with tabs[3]:
    st.header("Statistics Table")
    
    selected_stat_symbol = st.selectbox("Select Symbol", selected_symbols, key="stat_sym")
    stat_timeframe = st.selectbox("Timeframe", ["1m", "5m"], key="stat_tf", index=0)
    
    # Get data and compute minute-wise stats
    ticks = storage.get_latest_ticks(selected_stat_symbol, count=10000)
    if not ticks.empty:
        # Resample
        storage.resample_and_store(selected_stat_symbol, stat_timeframe)
        ohlcv = storage.get_ohlcv(selected_stat_symbol, timeframe=stat_timeframe)
        
        if not ohlcv.empty:
            # Compute additional stats
            stats_df = analytics.compute_minute_wise_stats(ohlcv, timeframe=stat_timeframe)
            
            if not stats_df.empty:
                # Display table
                display_cols = ['datetime', 'open', 'high', 'low', 'close', 'volume', 
                              'mean_price', 'std_price', 'returns', 'volatility']
                display_df = stats_df[display_cols].copy()
                display_df.columns = ['Time', 'Open', 'High', 'Low', 'Close', 'Volume',
                                     'Mean Price', 'Std Price', 'Returns', 'Volatility']
                display_df = display_df.round(4)
                
                st.dataframe(display_df, use_container_width=True, height=400)
                
                # Download button
                csv = stats_df.to_csv(index=False)
                st.download_button(
                    label="📥 Download Statistics CSV",
                    data=csv,
                    file_name=f"{selected_stat_symbol}_{stat_timeframe}_stats_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                    mime="text/csv"
                )
            else:
                st.info("Computing statistics...")
        else:
            st.info("Waiting for data...")
    else:
        st.info("Waiting for data...")

# Tab 5: Alerts
with tabs[4]:
    st.header("Alert Management")
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.subheader("Active Alerts")
        alerts = alert_manager.get_alerts()
        if alerts:
            alert_df = pd.DataFrame(alerts)
            st.dataframe(alert_df, use_container_width=True)
        else:
            st.info("No alerts configured.")
    
    with col2:
        st.subheader("Create Alert")
        
        alert_name = st.text_input("Alert Name", key="alert_name")
        alert_symbol = st.selectbox("Symbol (optional)", [None] + selected_symbols, key="alert_sym")
        alert_metric = st.selectbox("Metric", ["z_score", "spread", "price"], key="alert_metric")
        alert_condition = st.selectbox("Condition", [">", "<", ">=", "<="], key="alert_cond")
        alert_threshold = st.number_input("Threshold", key="alert_thresh")
        
        if st.button("Add Alert"):
            if alert_name:
                alert_id = f"{alert_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
                alert = Alert(
                    alert_id=alert_id,
                    name=alert_name,
                    condition=alert_condition,
                    threshold=alert_threshold,
                    symbol=alert_symbol
                )
                alert_manager.add_alert(alert)
                st.success(f"Alert '{alert_name}' added!")
                st.rerun()
    
    # Alert history
    st.subheader("Alert History")
    history = alert_manager.get_alert_history(limit=50)
    if history:
        history_df = pd.DataFrame(history)
        st.dataframe(history_df, use_container_width=True)
    else:
        st.info("No alerts triggered yet.")

# Tab 6: Data Export
with tabs[5]:
    st.header("Data Export")
    
    export_symbol = st.selectbox("Select Symbol", selected_symbols, key="export_sym")
    export_timeframe = st.selectbox("Timeframe", ["1s", "1m", "5m"], key="export_tf")
    
    if st.button("Export Data"):
        if export_timeframe == "1s":
            data = storage.get_latest_ticks(export_symbol, count=100000)
            filename = f"{export_symbol}_ticks_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        else:
            storage.resample_and_store(export_symbol, export_timeframe)
            data = storage.get_ohlcv(export_symbol, timeframe=export_timeframe)
            filename = f"{export_symbol}_{export_timeframe}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        
        if not data.empty:
            csv = data.to_csv(index=False)
            st.download_button(
                label="📥 Download CSV",
                data=csv,
                file_name=filename,
                mime="text/csv"
            )
        else:
            st.warning("No data available for export.")
    
    # Upload OHLCV data
    st.subheader("Upload OHLCV Data")
    uploaded_file = st.file_uploader("Choose a CSV file", type="csv")
    if uploaded_file is not None:
        try:
            df = pd.read_csv(uploaded_file)
            st.write("Preview:")
            st.dataframe(df.head())
            
            # Expected columns: timestamp, symbol, open, high, low, close, volume
            required_cols = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
            if all(col in df.columns for col in required_cols):
                upload_symbol = st.selectbox("Symbol for upload", selected_symbols, key="upload_sym")
                upload_timeframe = st.selectbox("Timeframe", ["1m", "5m"], key="upload_tf")
                
                if st.button("Upload Data"):
                    # Store uploaded data
                    with storage.lock:
                        import sqlite3
                        conn = sqlite3.connect(storage.db_path, check_same_thread=False)
                        for _, row in df.iterrows():
                            conn.execute("""
                                INSERT OR REPLACE INTO ohlcv 
                                (timestamp, symbol, timeframe, open, high, low, close, volume)
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                            """, (
                                row['timestamp'], upload_symbol, upload_timeframe,
                                row['open'], row['high'], row['low'], row['close'], row['volume']
                            ))
                        conn.commit()
                        conn.close()
                    st.success(f"Data uploaded successfully for {upload_symbol}!")
            else:
                st.error(f"CSV must contain columns: {', '.join(required_cols)}")
        except Exception as e:
            st.error(f"Error reading file: {e}")

# Auto-refresh
if auto_refresh and refresh_interval > 0:
    time.sleep(refresh_interval)
    st.rerun()

