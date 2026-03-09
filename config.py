
# config.py
import json
import os
from typing import Dict, Any, List
from ping_utils import sanitize_host

DEFAULT_CONFIG: Dict[str, Any] = {
    'alert': {'sound': True, 'popup': True, 'file_log': True},
    'profiles': {
        'critico': {'interval_sec': 5, 'failure_threshold': 1},
        'alto':    {'interval_sec': 10, 'failure_threshold': 2},
        'medio':   {'interval_sec': 20, 'failure_threshold': 3},
        'bajo':    {'interval_sec': 60, 'failure_threshold': 5}
    },
    'hosts': [],
    'notifications': {
        'email_enabled': False,
        'webhook_enabled': False,
        'email': {
            'smtp_server': '',
            'smtp_port': 587,
            'use_tls': True,
            'from': '',
            'to': [],
            'env_user_var': 'SMTP_USER',
            'env_pass_var': 'SMTP_PASS'
        },
        'webhook': {'url': ''}
    }
}

class ConfigManager:
    def __init__(self, path: str = 'config.json') -> None:
        self.path = path
        self.data: Dict[str, Any] = DEFAULT_CONFIG.copy()

    def load(self) -> None:
        if not os.path.exists(self.path):
            self.data = DEFAULT_CONFIG.copy()
            self._inject_env_defaults(self.data)
            return
        try:
            with open(self.path, 'r', encoding='utf-8') as f:
                raw = json.load(f)
            cfg = self._validate(raw)
            self._inject_env_defaults(cfg)
            self.data = cfg
        except Exception:
            self.data = DEFAULT_CONFIG.copy()
            self._inject_env_defaults(self.data)

    def save(self) -> None:
        tmp_path = self.path + '.tmp'
        with open(tmp_path, 'w', encoding='utf-8') as f:
            json.dump(self.data, f, indent=2, ensure_ascii=False)
        os.replace(tmp_path, self.path)

    def _validate(self, raw: Dict[str, Any]) -> Dict[str, Any]:
        cfg = DEFAULT_CONFIG.copy()
        # alert
        al = raw.get('alert', {})
        if isinstance(al, dict):
            cfg['alert']['sound'] = bool(al.get('sound', cfg['alert']['sound']))
            cfg['alert']['popup'] = bool(al.get('popup', cfg['alert']['popup']))
            cfg['alert']['file_log'] = bool(al.get('file_log', cfg['alert']['file_log']))
        # profiles
        pf = raw.get('profiles', {})
        if isinstance(pf, dict):
            res = {}
            for k, v in pf.items():
                try:
                    k2 = str(k).strip().lower()
                    iv = int(v.get('interval_sec', DEFAULT_CONFIG['profiles']['medio']['interval_sec']))
                    ft = int(v.get('failure_threshold', DEFAULT_CONFIG['profiles']['medio']['failure_threshold']))
                    if iv < 1: iv = 1
                    if ft < 1: ft = 1
                    res[k2] = {'interval_sec': iv, 'failure_threshold': ft}
                except Exception:
                    pass
            if res:
                cfg['profiles'].update(res)
        # hosts
        hosts_raw = raw.get('hosts', [])
        hosts: List[Dict[str, Any]] = []
        if isinstance(hosts_raw, list):
            for h in hosts_raw:
                try:
                    if isinstance(h, str):
                        hosts.append({'name': sanitize_host(h), 'profile': 'medio'})
                    elif isinstance(h, dict):
                        name = sanitize_host(str(h.get('name', '')))
                        profile = str(h.get('profile', 'medio')).strip().lower()
                        if profile not in cfg['profiles']:
                            profile = 'medio'
                        interval_override = h.get('interval_override')
                        threshold_override = h.get('threshold_override')
                        if isinstance(interval_override, int) and interval_override < 1:
                            interval_override = None
                        if isinstance(threshold_override, int) and threshold_override < 1:
                            threshold_override = None
                        hosts.append({
                            'name': name,
                            'profile': profile,
                            'interval_override': interval_override,
                            'threshold_override': threshold_override
                        })
                except Exception:
                    pass
        cfg['hosts'] = hosts
        # notifications
        notif = raw.get('notifications', {})
        if isinstance(notif, dict):
            cfg['notifications']['email_enabled'] = bool(notif.get('email_enabled', False))
            cfg['notifications']['webhook_enabled'] = bool(notif.get('webhook_enabled', False))
            em = notif.get('email', {})
            if isinstance(em, dict):
                cfg['notifications']['email']['smtp_server'] = str(em.get('smtp_server', ''))
                try:
                    cfg['notifications']['email']['smtp_port'] = int(em.get('smtp_port', 587))
                except Exception:
                    cfg['notifications']['email']['smtp_port'] = 587
                cfg['notifications']['email']['use_tls'] = bool(em.get('use_tls', True))
                cfg['notifications']['email']['from'] = str(em.get('from', ''))
                to_raw = em.get('to', [])
                if isinstance(to_raw, list):
                    cfg['notifications']['email']['to'] = [str(x).strip() for x in to_raw if str(x).strip()]
                cfg['notifications']['email']['env_user_var'] = str(em.get('env_user_var', 'SMTP_USER'))
                cfg['notifications']['email']['env_pass_var'] = str(em.get('env_pass_var', 'SMTP_PASS'))
            wh = notif.get('webhook', {})
            if isinstance(wh, dict):
                cfg['notifications']['webhook']['url'] = str(wh.get('url', ''))
        return cfg

    def _inject_env_defaults(self, cfg: Dict[str, Any]) -> None:
        env_webhook = os.getenv('WEBHOOK_URL', '').strip()
        if env_webhook:
            cfg.setdefault('notifications', {}).setdefault('webhook', {})
            cfg['notifications']['webhook']['url'] = cfg['notifications']['webhook'].get('url') or env_webhook
