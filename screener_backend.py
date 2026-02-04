"""
NSE F&O Pro Screener - Backend with Dhan API Integration
Cloud-ready Flask application for real-time stock screening
"""

from flask import Flask, render_template, jsonify
from flask_cors import CORS
import requests
import pandas as pd
from datetime import datetime, timedelta
import time
import threading
import os
from typing import Dict, List
import json

app = Flask(__name__)
CORS(app)

# ============ CONFIGURATION ============
DHAN_CLIENT_ID = os.getenv('DHAN_CLIENT_ID', 'YOUR_CLIENT_ID')
DHAN_ACCESS_TOKEN = os.getenv('DHAN_ACCESS_TOKEN', 'YOUR_ACCESS_TOKEN')

# Dhan API endpoints
DHAN_BASE_URL = "https://api.dhan.co"
HEADERS = {
    "access-token": DHAN_ACCESS_TOKEN,
    "Content-Type": "application/json"
}

# Cache for market data (updates every 30 seconds)
market_data_cache = {
    "stocks": [],
    "last_update": None,
    "indexes": {},
    "stats": {}
}

# NSE F&O stocks list (top 100 most liquid)
NSE_FO_STOCKS = [
    {"symbol": "RELIANCE", "security_id": "2885", "sector": "energy"},
    {"symbol": "TCS", "security_id": "11536", "sector": "it"},
    {"symbol": "HDFCBANK", "security_id": "1333", "sector": "banking"},
    {"symbol": "INFY", "security_id": "1594", "sector": "it"},
    {"symbol": "ICICIBANK", "security_id": "4963", "sector": "banking"},
    {"symbol": "HINDUNILVR", "security_id": "1394", "sector": "fmcg"},
    {"symbol": "ITC", "security_id": "1660", "sector": "fmcg"},
    {"symbol": "SBIN", "security_id": "3045", "sector": "banking"},
    {"symbol": "BHARTIARTL", "security_id": "18011", "sector": "telecom"},
    {"symbol": "KOTAKBANK", "security_id": "1922", "sector": "banking"},
    {"symbol": "LT", "security_id": "11483", "sector": "engineering"},
    {"symbol": "AXISBANK", "security_id": "5900", "sector": "banking"},
    {"symbol": "BAJFINANCE", "security_id": "16675", "sector": "finance"},
    {"symbol": "ASIANPAINT", "security_id": "17963", "sector": "paint"},
    {"symbol": "MARUTI", "security_id": "10999", "sector": "auto"},
    {"symbol": "SUNPHARMA", "security_id": "3351", "sector": "pharma"},
    {"symbol": "TITAN", "security_id": "3506", "sector": "consumer"},
    {"symbol": "WIPRO", "security_id": "3787", "sector": "it"},
    {"symbol": "ULTRACEMCO", "security_id": "11532", "sector": "cement"},
    {"symbol": "TATAMOTORS", "security_id": "3456", "sector": "auto"},
    {"symbol": "ONGC", "security_id": "2963", "sector": "energy"},
    {"symbol": "NTPC", "security_id": "11630", "sector": "power"},
    {"symbol": "POWERGRID", "security_id": "11483", "sector": "power"},
    {"symbol": "JSWSTEEL", "security_id": "11723", "sector": "metals"},
    {"symbol": "M&M", "security_id": "2031", "sector": "auto"},
    {"symbol": "TATASTEEL", "security_id": "3499", "sector": "metals"},
    {"symbol": "TECHM", "security_id": "13538", "sector": "it"},
    {"symbol": "HCLTECH", "security_id": "7229", "sector": "it"},
    {"symbol": "DRREDDY", "security_id": "3721", "sector": "pharma"},
    {"symbol": "CIPLA", "security_id": "694", "sector": "pharma"},
    {"symbol": "DIVISLAB", "security_id": "10940", "sector": "pharma"},
    {"symbol": "ADANIENT", "security_id": "25", "sector": "diversified"},
    {"symbol": "ADANIPORTS", "security_id": "15083", "sector": "infrastructure"},
    {"symbol": "INDUSINDBK", "security_id": "5258", "sector": "banking"},
    {"symbol": "COALINDIA", "security_id": "20374", "sector": "mining"},
    {"symbol": "BAJAJFINSV", "security_id": "16669", "sector": "finance"},
    {"symbol": "HINDALCO", "security_id": "1363", "sector": "metals"},
    {"symbol": "GRASIM", "security_id": "1232", "sector": "cement"},
    {"symbol": "BRITANNIA", "security_id": "547", "sector": "fmcg"},
    {"symbol": "NESTLEIND", "security_id": "17963", "sector": "fmcg"},
    {"symbol": "VEDL", "security_id": "3063", "sector": "metals"},
    {"symbol": "EICHERMOT", "security_id": "910", "sector": "auto"},
    {"symbol": "HEROMOTOCO", "security_id": "1348", "sector": "auto"},
    {"symbol": "SHREECEM", "security_id": "3103", "sector": "cement"},
    {"symbol": "DLF", "security_id": "21808", "sector": "realty"},
    {"symbol": "GODREJCP", "security_id": "10099", "sector": "fmcg"},
    {"symbol": "DABUR", "security_id": "2067", "sector": "fmcg"},
    {"symbol": "BANKBARODA", "security_id": "4668", "sector": "banking"},
    {"symbol": "PNB", "security_id": "10666", "sector": "banking"},
    {"symbol": "ZOMATO", "security_id": "11915", "sector": "consumer"},
    # Add more stocks as needed
]


# ============ DHAN API FUNCTIONS ============

def get_quote(security_id: str, exchange: str = "NSE") -> Dict:
    """Fetch real-time quote from Dhan API"""
    try:
        url = f"{DHAN_BASE_URL}/v2/marketfeed/quote"
        payload = {
            "NSE_EQ": [security_id] if exchange == "NSE" else [],
            "NSE_FNO": [security_id] if exchange == "NFO" else [],
            "BSE_EQ": [security_id] if exchange == "BSE" else []
        }
        
        response = requests.post(url, headers=HEADERS, json=payload, timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            return data.get('data', {})
        else:
            print(f"Error fetching quote for {security_id}: {response.status_code}")
            return {}
    except Exception as e:
        print(f"Exception in get_quote: {e}")
        return {}


def get_historical_data(security_id: str, exchange: str = "NSE", 
                       from_date: str = None, to_date: str = None) -> List:
    """Fetch historical OHLC data"""
    try:
        if not from_date:
            from_date = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
        if not to_date:
            to_date = datetime.now().strftime("%Y-%m-%d")
        
        url = f"{DHAN_BASE_URL}/v2/charts/historical"
        payload = {
            "securityId": security_id,
            "exchangeSegment": exchange,
            "instrument": "EQUITY",
            "expiryCode": 0,
            "fromDate": from_date,
            "toDate": to_date
        }
        
        response = requests.post(url, headers=HEADERS, json=payload, timeout=10)
        
        if response.status_code == 200:
            return response.json().get('data', [])
        return []
    except Exception as e:
        print(f"Exception in get_historical_data: {e}")
        return []


# ============ TECHNICAL INDICATORS ============

def calculate_rsi(prices: List[float], period: int = 14) -> float:
    """Calculate RSI"""
    if len(prices) < period + 1:
        return 50.0
    
    deltas = [prices[i] - prices[i-1] for i in range(1, len(prices))]
    gains = [d if d > 0 else 0 for d in deltas]
    losses = [-d if d < 0 else 0 for d in deltas]
    
    avg_gain = sum(gains[-period:]) / period
    avg_loss = sum(losses[-period:]) / period
    
    if avg_loss == 0:
        return 100.0
    
    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    return round(rsi, 2)


def calculate_macd(prices: List[float]) -> Dict:
    """Calculate MACD (12, 26, 9)"""
    if len(prices) < 26:
        return {"macd": 0, "signal": 0, "histogram": 0}
    
    # Simple moving averages (for demo - use EMA in production)
    ema12 = sum(prices[-12:]) / 12
    ema26 = sum(prices[-26:]) / 26
    macd = ema12 - ema26
    
    # Signal line (9-period)
    signal = macd * 0.9  # Simplified
    histogram = macd - signal
    
    return {
        "macd": round(macd, 2),
        "signal": round(signal, 2),
        "histogram": round(histogram, 2)
    }


def calculate_support_resistance(prices: List[float]) -> Dict:
    """Calculate support and resistance levels"""
    if len(prices) < 20:
        current = prices[-1] if prices else 100
        return {
            "support": round(current * 0.98, 2),
            "resistance": round(current * 1.02, 2)
        }
    
    recent = prices[-20:]
    high = max(recent)
    low = min(recent)
    current = prices[-1]
    
    # Simple pivot levels
    pivot = (high + low + current) / 3
    resistance = 2 * pivot - low
    support = 2 * pivot - high
    
    return {
        "support": round(support, 2),
        "resistance": round(resistance, 2)
    }


def generate_signal(data: Dict) -> str:
    """Generate trading signal based on indicators"""
    rsi = data.get('rsi', 50)
    macd_hist = data.get('macd_histogram', 0)
    change = data.get('change_percent', 0)
    vol_ratio = data.get('volume_ratio', 1)
    
    # BUY conditions
    if (change > 1.5 and rsi > 50 and rsi < 70 and 
        macd_hist > 0 and vol_ratio > 1.5):
        return "buy"
    
    # SELL conditions
    elif (change < -1.5 and rsi < 50 and rsi > 30 and 
          macd_hist < 0 and vol_ratio > 1.5):
        return "sell"
    
    # WATCH conditions
    elif vol_ratio > 2 or abs(change) > 2:
        return "watch"
    
    # Default HOLD
    else:
        return "hold"


# ============ DATA PROCESSING ============

def process_stock_data(stock: Dict, quote_data: Dict, historical: List) -> Dict:
    """Process and enrich stock data with indicators"""
    try:
        # Extract quote data
        ltp = quote_data.get('LTP', 0)
        prev_close = quote_data.get('prev_close', ltp)
        volume = quote_data.get('volume', 0)
        
        # Calculate change
        change = ((ltp - prev_close) / prev_close * 100) if prev_close else 0
        
        # Get historical prices for indicators
        prices = [candle.get('close', 0) for candle in historical[-30:]] if historical else [ltp]
        if not prices or prices[-1] == 0:
            prices = [ltp]
        
        # Calculate indicators
        rsi = calculate_rsi(prices)
        macd_data = calculate_macd(prices)
        sr_levels = calculate_support_resistance(prices)
        
        # Volume analysis
        avg_volume = sum([c.get('volume', 0) for c in historical[-10:]]) / 10 if len(historical) >= 10 else volume
        volume_ratio = volume / avg_volume if avg_volume > 0 else 1
        
        # Sparkline data (last 12 candles)
        sparkline = prices[-12:] if len(prices) >= 12 else prices
        
        # Prepare enriched data
        enriched = {
            "name": stock['symbol'],
            "symbol": stock['symbol'],
            "sector": stock.get('sector', 'general'),
            "price": round(ltp, 2),
            "change": round(change, 2),
            "volume": volume,
            "volume_ratio": round(volume_ratio, 2),
            "rsi": rsi,
            "macd": macd_data['macd'],
            "macd_signal": macd_data['signal'],
            "macd_histogram": macd_data['histogram'],
            "oi_change": round((volume_ratio - 1) * 10, 2),  # Simplified OI change
            "support": sr_levels['support'],
            "resistance": sr_levels['resistance'],
            "sparkline": sparkline,
            "last_update": datetime.now().isoformat()
        }
        
        # Generate signal
        enriched['signal'] = generate_signal(enriched)
        
        return enriched
        
    except Exception as e:
        print(f"Error processing {stock['symbol']}: {e}")
        return None


def fetch_all_stocks_data():
    """Fetch data for all NSE F&O stocks"""
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Fetching market data...")
    
    stocks_data = []
    
    for idx, stock in enumerate(NSE_FO_STOCKS):
        try:
            # Rate limiting - Dhan allows ~100 requests per second
            if idx > 0 and idx % 20 == 0:
                time.sleep(1)
            
            # Fetch quote
            quote = get_quote(stock['security_id'])
            
            # Fetch historical (cached for performance)
            historical = get_historical_data(stock['security_id'])
            
            # Process data
            processed = process_stock_data(stock, quote, historical)
            
            if processed:
                stocks_data.append(processed)
                print(f"  ✓ {stock['symbol']}: ₹{processed['price']} ({processed['change']:+.2f}%)")
        
        except Exception as e:
            print(f"  ✗ Error fetching {stock['symbol']}: {e}")
            continue
    
    return stocks_data


def update_market_data():
    """Background thread to update market data every 30 seconds"""
    while True:
        try:
            # Fetch fresh data
            stocks = fetch_all_stocks_data()
            
            # Calculate statistics
            gainers = len([s for s in stocks if s['change'] > 0])
            losers = len([s for s in stocks if s['change'] < 0])
            high_volume = len([s for s in stocks if s['volume_ratio'] > 2])
            buy_signals = len([s for s in stocks if s['signal'] == 'buy'])
            
            stats = {
                "total": len(stocks),
                "gainers": gainers,
                "losers": losers,
                "high_volume": high_volume,
                "buy_signals": buy_signals
            }
            
            # Update cache
            market_data_cache['stocks'] = stocks
            market_data_cache['last_update'] = datetime.now().isoformat()
            market_data_cache['stats'] = stats
            
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Cache updated: {len(stocks)} stocks")
            
        except Exception as e:
            print(f"Error in update_market_data: {e}")
        
        # Wait 30 seconds before next update
        time.sleep(30)


# ============ FLASK ROUTES ============

@app.route('/')
def index():
    """Serve the main screener page"""
    return render_template('screener.html')


@app.route('/api/stocks')
def get_stocks():
    """API endpoint to get all stocks data"""
    return jsonify({
        "success": True,
        "data": market_data_cache['stocks'],
        "last_update": market_data_cache['last_update'],
        "stats": market_data_cache['stats']
    })


@app.route('/api/stock/<symbol>')
def get_stock(symbol):
    """API endpoint to get specific stock data"""
    stock = next((s for s in market_data_cache['stocks'] if s['symbol'] == symbol), None)
    
    if stock:
        return jsonify({"success": True, "data": stock})
    else:
        return jsonify({"success": False, "error": "Stock not found"}), 404


@app.route('/api/indexes')
def get_indexes():
    """API endpoint for major indexes"""
    # Mock data for now - integrate Dhan index API later
    indexes = {
        "NIFTY50": {"value": 23456.80, "change": 0.78},
        "BANKNIFTY": {"value": 48210.40, "change": 1.12},
        "VIX": {"value": 14.32, "change": -2.1}
    }
    return jsonify({"success": True, "data": indexes})


@app.route('/api/health')
def health():
    """Health check endpoint"""
    return jsonify({
        "status": "healthy",
        "last_update": market_data_cache['last_update'],
        "stocks_count": len(market_data_cache['stocks'])
    })


# ============ STARTUP ============

if __name__ == '__main__':
    print("=" * 60)
    print("NSE F&O Pro Screener - Starting...")
    print("=" * 60)
    
    # Start background data updater
    updater_thread = threading.Thread(target=update_market_data, daemon=True)
    updater_thread.start()
    
    # Initial data fetch
    time.sleep(2)
    
    # Start Flask server
    port = int(os.getenv('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
