
# models.py
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Dict

@dataclass
class Host:
    name: str
    profile: str = 'medio'  # critico|alto|medio|bajo
    is_up: Optional[bool] = None
    last_rtt_ms: Optional[float] = None
    last_change: Optional[datetime] = None
    consecutive_failures: int = 0
    consecutive_successes: int = 0
    interval_override: Optional[int] = None
    threshold_override: Optional[int] = None

    def update_state(self, success: bool, rtt_ms: Optional[float], now: datetime) -> bool:
        previous = self.is_up
        self.is_up = success
        self.last_rtt_ms = rtt_ms
        if success:
            self.consecutive_successes += 1
            self.consecutive_failures = 0
        else:
            self.consecutive_failures += 1
            self.consecutive_successes = 0
        changed = (previous is not None) and (previous != self.is_up)
        if changed:
            self.last_change = now
        elif self.last_change is None:
            self.last_change = now
        return changed

    def effective_interval(self, profiles: Dict[str, Dict]) -> int:
        if isinstance(self.interval_override, int) and self.interval_override >= 1:
            return int(self.interval_override)
        return int(profiles.get(self.profile, profiles.get('medio', {'interval_sec':5}))['interval_sec'])

    def effective_threshold(self, profiles: Dict[str, Dict]) -> int:
        if isinstance(self.threshold_override, int) and self.threshold_override >= 1:
            return int(self.threshold_override)
        return int(profiles.get(self.profile, profiles.get('medio', {'failure_threshold':2}))['failure_threshold'])
