"""
Alerting system for custom alerts based on analytics.
"""
import logging
from typing import Dict, List, Callable, Optional
from datetime import datetime
import threading

logger = logging.getLogger(__name__)


class Alert:
    """Represents a single alert rule."""
    
    def __init__(self, alert_id: str, name: str, condition: str, threshold: float, 
                 symbol: Optional[str] = None, enabled: bool = True):
        self.alert_id = alert_id
        self.name = name
        self.condition = condition  # '>', '<', '>=', '<=', '==', '!='
        self.threshold = threshold
        self.symbol = symbol
        self.enabled = enabled
        self.last_triggered = None
        self.trigger_count = 0
    
    def evaluate(self, value: float, symbol: Optional[str] = None) -> bool:
        """Evaluate if alert should trigger."""
        if not self.enabled:
            return False
        
        if self.symbol and symbol and self.symbol != symbol:
            return False
        
        if self.condition == '>':
            triggered = value > self.threshold
        elif self.condition == '<':
            triggered = value < self.threshold
        elif self.condition == '>=':
            triggered = value >= self.threshold
        elif self.condition == '<=':
            triggered = value <= self.threshold
        elif self.condition == '==':
            triggered = abs(value - self.threshold) < 1e-6
        elif self.condition == '!=':
            triggered = abs(value - self.threshold) >= 1e-6
        else:
            return False
        
        if triggered:
            self.last_triggered = datetime.now()
            self.trigger_count += 1
        
        return triggered
    
    def to_dict(self) -> Dict:
        """Convert alert to dictionary."""
        return {
            'alert_id': self.alert_id,
            'name': self.name,
            'condition': self.condition,
            'threshold': self.threshold,
            'symbol': self.symbol,
            'enabled': self.enabled,
            'last_triggered': self.last_triggered.isoformat() if self.last_triggered else None,
            'trigger_count': self.trigger_count
        }


class AlertManager:
    """Manager for alert rules and notifications."""
    
    def __init__(self, callback: Optional[Callable] = None):
        self.alerts: Dict[str, Alert] = {}
        self.callback = callback
        self.lock = threading.Lock()
        self.alert_history: List[Dict] = []
    
    def add_alert(self, alert: Alert):
        """Add an alert rule."""
        with self.lock:
            self.alerts[alert.alert_id] = alert
    
    def remove_alert(self, alert_id: str):
        """Remove an alert rule."""
        with self.lock:
            if alert_id in self.alerts:
                del self.alerts[alert_id]
    
    def update_alert(self, alert_id: str, **kwargs):
        """Update alert properties."""
        with self.lock:
            if alert_id in self.alerts:
                alert = self.alerts[alert_id]
                for key, value in kwargs.items():
                    if hasattr(alert, key):
                        setattr(alert, key, value)
    
    def evaluate_alert(self, alert_id: str, value: float, symbol: Optional[str] = None) -> bool:
        """Evaluate a specific alert."""
        with self.lock:
            if alert_id not in self.alerts:
                return False
            
            alert = self.alerts[alert_id]
            triggered = alert.evaluate(value, symbol)
            
            if triggered:
                alert_data = {
                    'timestamp': datetime.now().isoformat(),
                    'alert_id': alert_id,
                    'alert_name': alert.name,
                    'value': value,
                    'threshold': alert.threshold,
                    'symbol': symbol
                }
                self.alert_history.append(alert_data)
                
                # Keep only last 1000 alerts
                if len(self.alert_history) > 1000:
                    self.alert_history = self.alert_history[-1000:]
                
                if self.callback:
                    try:
                        self.callback(alert_data)
                    except Exception as e:
                        logger.error(f"Error in alert callback: {e}")
            
            return triggered
    
    def evaluate_all(self, metric_values: Dict[str, float], symbol: Optional[str] = None):
        """Evaluate all alerts for given metric values."""
        triggered_alerts = []
        
        with self.lock:
            for alert_id, alert in self.alerts.items():
                # Map alert name to metric name (simple matching)
                alert_name_lower = alert.name.lower().replace(' ', '_').replace('-', '_')
                
                # Try direct match first
                metric_key = None
                if alert_name_lower in metric_values:
                    metric_key = alert_name_lower
                else:
                    # Try partial match with known metrics
                    for key in metric_values.keys():
                        if key in alert_name_lower or alert_name_lower in key:
                            metric_key = key
                            break
                
                if metric_key and metric_key in metric_values:
                    value = metric_values[metric_key]
                    if alert.evaluate(value, symbol):
                        alert_dict = alert.to_dict()
                        alert_dict['value'] = value
                        triggered_alerts.append(alert_dict)
        
        return triggered_alerts
    
    def get_alerts(self) -> List[Dict]:
        """Get all alerts as list of dictionaries."""
        with self.lock:
            return [alert.to_dict() for alert in self.alerts.values()]
    
    def get_alert_history(self, limit: int = 100) -> List[Dict]:
        """Get recent alert history."""
        with self.lock:
            return self.alert_history[-limit:]

