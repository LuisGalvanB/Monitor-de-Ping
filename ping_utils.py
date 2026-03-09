
# ping_utils.py (oculta la consola de ping.exe en Windows)
import os
import platform
import re
import subprocess
import time
import ipaddress
from typing import Optional, Tuple

HOSTNAME_LABEL_RE = re.compile(r"^(?=.{1,253}$)(?!-)[A-Za-z0-9-]{1,63}(?<!-)(\.(?!-)[A-Za-z0-9-]{1,63}(?<!-))*$")

def is_valid_ip(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False

def is_valid_hostname(host: str) -> bool:
    return bool(HOSTNAME_LABEL_RE.match(host))

def sanitize_host(host: str) -> str:
    if not host or not isinstance(host, str):
        raise ValueError('Host inválido (vacío).')
    h = host.strip()
    if ' ' in h or '\t' in h or '\n' in h or '\r' in h:
        raise ValueError('Host inválido: contiene espacios o caracteres de control.')
    if is_valid_ip(h) or is_valid_hostname(h):
        return h
    raise ValueError('Host inválido: no es IP ni hostname válido.')

def _build_ping_command(host: str, timeout_ms: int) -> list:
    system = platform.system().lower()
    if system == 'windows':
        return ['ping', '-n', '1', '-w', str(timeout_ms), host]
    else:
        timeout_s = max(1, int(round(timeout_ms / 1000)))
        return ['ping', '-c', '1', '-W', str(timeout_s), host]

def _parse_rtt_ms(output: str) -> Optional[float]:
    patterns = [
        r'time[=<]\s*([0-9]+(?:[.,][0-9]+)?)\s*ms',
        r'tiempo[=<]\s*([0-9]+(?:[.,][0-9]+)?)\s*ms',
        r'temps[=<]\s*([0-9]+(?:[.,][0-9]+)?)\s*ms',
    ]
    for pat in patterns:
        m = re.search(pat, output, flags=re.IGNORECASE)
        if m:
            val = m.group(1).replace(',', '.')
            try:
                return float(val)
            except ValueError:
                pass
    return None

def ping_once(host: str, timeout_ms: int = 1000) -> Tuple[bool, Optional[float], Optional[str]]:
    try:
        host = sanitize_host(host)
    except ValueError as e:
        return False, None, str(e)

    cmd = _build_ping_command(host, timeout_ms)
    t0 = time.monotonic()

    run_kwargs = dict(capture_output=True, text=True)
    if os.name == 'nt':
        run_kwargs['creationflags'] = subprocess.CREATE_NO_WINDOW
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        run_kwargs['startupinfo'] = si

    try:
        cp = subprocess.run(cmd, **run_kwargs)
    except Exception as e:
        return False, None, f'Error ejecutando ping: {e}'

    elapsed_ms = (time.monotonic() - t0) * 1000.0
    success = cp.returncode == 0
    stdout = cp.stdout or ''
    stderr = cp.stderr or ''
    rtt_ms = _parse_rtt_ms(stdout)
    if rtt_ms is None and success:
        rtt_ms = round(elapsed_ms, 2)
    if not success:
        msg = 'Timeout/Host inalcanzable'
        if stderr.strip():
            msg = stderr.strip()
        return False, None, msg
    return True, (round(rtt_ms, 2) if rtt_ms is not None else None), None
