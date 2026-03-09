# alerts.py
import json
import os
import sys
import threading
from datetime import datetime
from typing import Optional, Dict, Any

try:
    import winsound
except ImportError:
    winsound = None


def play_sound():
    try:
        if winsound:
            winsound.MessageBeep(winsound.MB_ICONHAND)
        else:
            # Carácter de campana en consola
            sys.stdout.write('\a')
            sys.stdout.flush()
    except Exception:
        pass


def popup_alert(root, title: str, message: str):
    try:
        from tkinter import messagebox
        messagebox.showwarning(title, message, parent=root)
    except Exception:
        pass


def append_event_json(
    host: str,
    event_type: str,
    rtt_ms: Optional[float],
    path: str = 'logs/events.jsonl',
):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    payload = {
        'timestamp': datetime.now().isoformat(timespec='seconds'),
        'host': host,
        'event': event_type,
        'rtt_ms': rtt_ms,
    }
    try:
        with open(path, 'a', encoding='utf-8') as f:
            f.write(json.dumps(payload, ensure_ascii=False) + '\n')
    except Exception:
        pass


# Notificaciones externas

def _send_email_notification(subject: str, body: str, settings: Dict[str, Any]) -> None:
    import smtplib
    from email.message import EmailMessage
    try:
        user = os.getenv(settings.get('env_user_var', 'SMTP_USER'), '')
        pwd = os.getenv(settings.get('env_pass_var', 'SMTP_PASS'), '')
        if not user or not pwd:
            return
        server = settings.get('smtp_server') or ''
        port = int(settings.get('smtp_port', 587))
        from_addr = settings.get('from') or user
        to_list = settings.get('to') or []
        if not server or not to_list:
            return

        msg = EmailMessage()
        msg['From'] = from_addr
        msg['To'] = ', '.join(to_list)
        msg['Subject'] = subject
        msg.set_content(body)

        with smtplib.SMTP(server, port, timeout=10) as s:
            if settings.get('use_tls', True):
                s.starttls()
            s.login(user, pwd)
            s.send_message(msg)
    except Exception:
        pass


def _send_webhook_notification(url: str, payload: Dict[str, Any]) -> None:
    try:
        import urllib.request
        data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(
            url,
            data=data,
            headers={'Content-Type': 'application/json'},
        )
        with urllib.request.urlopen(req, timeout=6) as _:
            pass
    except Exception:
        pass


def _run_async(target, *args, **kwargs):
    th = threading.Thread(target=target, args=args, kwargs=kwargs, daemon=True)
    th.start()


def dispatch_notifications(
    event: str,
    host: str,
    rtt_ms: Optional[float],
    notify_cfg: Dict[str, Any],
) -> None:
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    if event == 'down':
        subj = f'[ALERTA] Host caído: {host}'
        body = f'[{timestamp}] El host {host} no responde a ping.'
        payload = {'event': 'down', 'timestamp': timestamp, 'host': host}
    else:
        subj = f'[RECUPERACIÓN] Host activo: {host}'
        rtt_txt = f'{rtt_ms:.2f} ms' if isinstance(rtt_ms, (int, float)) else 'N/D'
        body = f'[{timestamp}] El host {host} ha vuelto a responder. RTT: {rtt_txt}'
        payload = {
            'event': 'up',
            'timestamp': timestamp,
            'host': host,
            'rtt_ms': rtt_ms,
        }

    if notify_cfg.get('email_enabled'):
        settings = notify_cfg.get('email', {})
        _run_async(_send_email_notification, subj, body, settings)

    if notify_cfg.get('webhook_enabled'):
        url = notify_cfg.get('webhook_url') or os.getenv('WEBHOOK_URL', '')
        if url:
            _run_async(_send_webhook_notification, url, payload)

