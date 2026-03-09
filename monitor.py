
# monitor.py
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from queue import Queue
from typing import Dict, List, Optional

from models import Host
from ping_utils import ping_once
from alerts import play_sound, append_event_json, dispatch_notifications

class Monitor:
    def __init__(self, hosts: List[Host], profiles: Dict[str, Dict],
                 event_queue: Queue, alerts_cfg: Dict[str, bool], logger,
                 notify_cfg: Optional[Dict] = None) -> None:
        self.profiles = profiles
        self.hosts_map: Dict[str, Host] = {h.name: h for h in hosts}
        self.queue = event_queue
        self.alerts_cfg = alerts_cfg
        self.logger = logger
        self.notify_cfg = notify_cfg or {
            'email_enabled': False, 'email': {},
            'webhook_enabled': False, 'webhook_url': ''
        }
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._next_due: Dict[str, float] = {}

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        now = time.time()
        self._next_due = {name: now for name in self.hosts_map}
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=2.0)

    def set_hosts(self, hosts: List[Host]):
        self.hosts_map = {h.name: h for h in hosts}
        now = time.time()
        self._next_due = {name: now for name in self.hosts_map}

    def _run_loop(self):
        TICK = 0.2
        while not self._stop_event.is_set():
            now = time.time()
            due = [self.hosts_map[n] for n, t in list(self._next_due.items()) if now >= t and n in self.hosts_map]
            if due:
                with ThreadPoolExecutor(max_workers=min(32, max(1, len(due)))) as ex:
                    futures = {ex.submit(self._ping_and_update, h): h for h in due}
                    for _ in as_completed(futures):
                        pass
            self._stop_event.wait(timeout=TICK)

    def _ping_and_update(self, host: Host):
        interval = max(1, host.effective_interval(self.profiles))
        timeout_ms = 1000 * min(5, interval)
        now_dt = datetime.now()
        success, rtt_ms, err = ping_once(host.name, timeout_ms=timeout_ms)
        prev_state = host.is_up
        changed = host.update_state(success, rtt_ms, now_dt)

        threshold = max(1, host.effective_threshold(self.profiles))
        fired_alert = False
        if success:
            if prev_state is False and changed:
                self.logger.info(f"[UP] {host.name} RTT={host.last_rtt_ms} ms (perfil={host.profile})")
                append_event_json(host.name, 'up', host.last_rtt_ms)
                dispatch_notifications('up', host.name, host.last_rtt_ms, self.notify_cfg)
        else:
            if host.consecutive_failures >= threshold:
                if (prev_state is True) or (prev_state is None) or (host.consecutive_failures == threshold):
                    fired_alert = True
                    self.logger.warning(f"[DOWN] {host.name} perfil={host.profile} fallos={host.consecutive_failures} err={err}")
                    append_event_json(host.name, 'down', None)
                    if self.alerts_cfg.get('sound', True):
                        play_sound()
                    dispatch_notifications('down', host.name, None, self.notify_cfg)

        self._next_due[host.name] = time.time() + interval

        self.queue.put({
            'type': 'update',
            'host': host.name,
            'is_up': host.is_up,
            'rtt_ms': host.last_rtt_ms,
            'last_change': host.last_change,
            'consecutive_failures': host.consecutive_failures,
            'profile': host.profile,
            'threshold': threshold,
            'fired_alert': fired_alert
        })
