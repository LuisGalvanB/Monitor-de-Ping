
# ui_tk.py
import tkinter as tk
from tkinter import ttk, simpledialog, messagebox
from datetime import datetime
from queue import Queue, Empty
from typing import Dict, List

from models import Host
from monitor import Monitor
from ping_utils import sanitize_host

class HostDialog(simpledialog.Dialog):
    def __init__(self, parent, profiles: List[str], initial: Dict = None):
        self._profiles = profiles
        self._initial = initial or {}
        super().__init__(parent, title='Host')

    def body(self, master):
        ttk.Label(master, text='IP/Host:').grid(row=0, column=0, padx=6, pady=6, sticky='e')
        self.entry = ttk.Entry(master, width=40)
        self.entry.grid(row=0, column=1, padx=6, pady=6)

        ttk.Label(master, text='Perfil:').grid(row=1, column=0, padx=6, pady=6, sticky='e')
        self.profile_var = tk.StringVar(value=self._initial.get('profile', 'medio'))
        self.combo = ttk.Combobox(master, textvariable=self.profile_var, values=self._profiles, state='readonly', width=20)
        self.combo.grid(row=1, column=1, padx=6, pady=6, sticky='w')

        if self._initial.get('name'):
            self.entry.insert(0, self._initial['name'])
        return self.entry

    def validate(self):
        try:
            name = sanitize_host(self.entry.get())
            prof = self.profile_var.get().strip().lower()
            if not prof:
                prof = 'medio'
            self.result = {'name': name, 'profile': prof}
            return True
        except Exception as e:
            messagebox.showerror('Host inválido', str(e), parent=self)
            return False

class App(tk.Tk):
    def __init__(self, config_manager, logger):
        super().__init__()
        self.title('Monitor de Ping (Tk)')
        self.geometry('1200x560')
        self.resizable(True, True)

        self.config_manager = config_manager
        self.logger = logger

        self.event_queue: Queue = Queue()
        self.monitor: Monitor | None = None

        self.hosts: Dict[str, Host] = {}
        self.semaforo_widgets: Dict[str, tuple[tk.Canvas, int, ttk.Label]] = {}
        self.available_profiles: Dict[str, Dict] = {}

        self._build_ui()
        self._load_from_config()
        self._poll_queue()

    def _build_ui(self):
        frm_top = ttk.Frame(self)
        frm_top.pack(fill='x', padx=8, pady=6)

        self.var_sound = tk.BooleanVar(value=True)
        self.var_popup = tk.BooleanVar(value=True)
        self.var_filelog = tk.BooleanVar(value=True)
        ttk.Checkbutton(frm_top, text='Sonido', variable=self.var_sound).pack(side='left', padx=6)
        ttk.Checkbutton(frm_top, text='Popup', variable=self.var_popup).pack(side='left', padx=6)
        ttk.Checkbutton(frm_top, text='Log a archivo', variable=self.var_filelog).pack(side='left', padx=6)

        self.var_email_enabled = tk.BooleanVar(value=False)
        self.var_webhook_enabled = tk.BooleanVar(value=False)
        ttk.Checkbutton(frm_top, text='Email', variable=self.var_email_enabled).pack(side='left', padx=6)
        ttk.Checkbutton(frm_top, text='Webhook', variable=self.var_webhook_enabled).pack(side='left', padx=6)

        ttk.Label(frm_top, text='Webhook URL:').pack(side='left', padx=(12, 2))
        self.var_webhook_url = tk.StringVar(value='')
        ttk.Entry(frm_top, textvariable=self.var_webhook_url, width=40).pack(side='left')

        btn_start = ttk.Button(frm_top, text='Iniciar', command=self._start_monitor)
        btn_start.pack(side='right', padx=4)
        btn_stop = ttk.Button(frm_top, text='Detener', command=self._stop_monitor)
        btn_stop.pack(side='right', padx=4)
        btn_save = ttk.Button(frm_top, text='Guardar Config', command=self._save_to_config)
        btn_save.pack(side='right', padx=4)

        frm_main = ttk.Frame(self)
        frm_main.pack(fill='both', expand=True, padx=8, pady=4)

        frm_left = ttk.Frame(frm_main)
        frm_left.pack(side='left', fill='both', expand=True)

        cols = ('host', 'perfil', 'estado', 'rtt', 'ultimo_cambio', 'fallos', 'semaforo')
        self.tree = ttk.Treeview(frm_left, columns=cols, show='headings', height=16)
        for col, text in [
            ('host','Host'), ('perfil','Perfil'), ('estado','Estado'), ('rtt','RTT (ms)'),
            ('ultimo_cambio','Último cambio'), ('fallos','Fallos cons.'), ('semaforo','Semáforo')
        ]:
            self.tree.heading(col, text=text)
        self.tree.column('host', width=260)
        self.tree.column('perfil', width=90, anchor='center')
        self.tree.column('estado', width=80, anchor='center')
        self.tree.column('rtt', width=90, anchor='e')
        self.tree.column('ultimo_cambio', width=180, anchor='center')
        self.tree.column('fallos', width=100, anchor='center')
        self.tree.column('semaforo', width=90, anchor='center')
        self.tree.pack(fill='both', expand=True)

        frm_bottom = ttk.Frame(frm_left)
        frm_bottom.pack(fill='x', pady=6)
        ttk.Button(frm_bottom, text='Añadir', command=self._add_host).pack(side='left')
        ttk.Button(frm_bottom, text='Editar', command=self._edit_host).pack(side='left', padx=4)
        ttk.Button(frm_bottom, text='Eliminar', command=self._delete_host).pack(side='left')

        self.tree.tag_configure('up', background='#dff0d8')
        self.tree.tag_configure('down', background='#f2dede')
        self.tree.tag_configure('unknown', background='#eeeeee')
        self.tree.tag_configure('warning', background='#fcf8e3')

        frm_right = ttk.LabelFrame(frm_main, text='Semáforos por host')
        frm_right.pack(side='left', fill='y', padx=8)
        self.frm_semaforos = ttk.Frame(frm_right)
        self.frm_semaforos.pack(fill='y', padx=6, pady=6)

    def _load_from_config(self):
        cfg = self.config_manager.data
        self.available_profiles = cfg.get('profiles', {})
        notif = cfg.get('notifications', {})
        self.var_email_enabled.set(bool(notif.get('email_enabled', False)))
        self.var_webhook_enabled.set(bool(notif.get('webhook_enabled', False)))
        wh_url = (notif.get('webhook', {}) or {}).get('url', '')
        self.var_webhook_url.set(wh_url)

        self.hosts.clear()
        self.tree.delete(*self.tree.get_children())
        for w in self.frm_semaforos.winfo_children():
            w.destroy()
        self.semaforo_widgets.clear()

        for h in cfg.get('hosts', []):
            host = Host(name=h['name'], profile=h.get('profile','medio'),
                        interval_override=h.get('interval_override'),
                        threshold_override=h.get('threshold_override'))
            self.hosts[host.name] = host
            self.tree.insert('', 'end', iid=host.name,
                             values=(host.name, host.profile, 'Desconocido', '-', '-', 0, '⚪'), tags=('unknown',))
            self._add_semaforo_widget(host.name)

    def _add_semaforo_widget(self, host: str):
        row = ttk.Frame(self.frm_semaforos)
        row.pack(fill='x', pady=2)
        canvas = tk.Canvas(row, width=20, height=20, highlightthickness=0)
        canvas.pack(side='left')
        oval_id = canvas.create_oval(3, 3, 17, 17, fill='#bbbbbb', outline='#888888')
        lbl = ttk.Label(row, text=host, width=30)
        lbl.pack(side='left', padx=6)
        self.semaforo_widgets[host] = (canvas, oval_id, lbl)

    def _set_semaforo_color(self, host: str, color_hex: str):
        w = self.semaforo_widgets.get(host)
        if not w:
            return
        canvas, oval_id, _ = w
        try:
            canvas.itemconfig(oval_id, fill=color_hex)
        except Exception:
            pass

    def _add_host(self):
        prof_list = list(self.available_profiles.keys()) or ['critico','alto','medio','bajo']
        dlg = HostDialog(self, profiles=prof_list)
        if dlg.result:
            name = dlg.result['name']
            profile = dlg.result['profile']
            if name in self.hosts:
                messagebox.showinfo('Duplicado', 'Ese host ya está en la lista.', parent=self)
                return
            h = Host(name=name, profile=profile)
            self.hosts[name] = h
            self.tree.insert('', 'end', iid=name,
                             values=(name, profile, 'Desconocido', '-', '-', 0, '⚪'), tags=('unknown',))
            self._add_semaforo_widget(name)

    def _edit_host(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo('Selecciona', 'Elige un host a editar.', parent=self)
            return
        old = sel[0]
        prof_list = list(self.available_profiles.keys()) or ['critico','alto','medio','bajo']
        initial = {'name': old, 'profile': self.hosts[old].profile}
        dlg = HostDialog(self, profiles=prof_list, initial=initial)
        if getattr(dlg, 'result', None):
            new = dlg.result['name']
            new_profile = dlg.result['profile']
            if new != old and new in self.hosts:
                messagebox.showerror('Duplicado', 'Ese host ya existe.', parent=self)
                return
            host_obj = self.hosts.pop(old)
            host_obj.name = new
            host_obj.profile = new_profile
            self.hosts[new] = host_obj
            vals = self.tree.item(old, 'values')
            self.tree.insert('', 'end', iid=new,
                             values=(new, new_profile, *vals[2:]), tags=self.tree.item(old, 'tags'))
            self.tree.delete(old)
            wid = self.semaforo_widgets.pop(old, None)
            if wid:
                canvas, oval_id, lbl = wid
                lbl.config(text=new)
                self.semaforo_widgets[new] = (canvas, oval_id, lbl)

    def _delete_host(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo('Selecciona', 'Elige un host a eliminar.', parent=self)
            return
        h = sel[0]
        if messagebox.askyesno('Confirmar', f'Eliminar {h}?', parent=self):
            self.hosts.pop(h, None)
            self.tree.delete(h)
            wid = self.semaforo_widgets.pop(h, None)
            if wid:
                canvas, oval_id, lbl = wid
                parent_row = canvas.master
                parent_row.destroy()

    def _start_monitor(self):
        if self.monitor:
            self.monitor.stop()
        alerts_cfg = {
            'sound': self.var_sound.get(),
            'popup': self.var_popup.get(),
            'file_log': self.var_filelog.get()
        }
        cfg = self.config_manager.data
        notif = cfg.get('notifications', {})
        notify_cfg = {
            'email_enabled': bool(self.var_email_enabled.get()),
            'email': notif.get('email', {}),
            'webhook_enabled': bool(self.var_webhook_enabled.get()),
            'webhook_url': self.var_webhook_url.get().strip()
        }
        self.monitor = Monitor(
            hosts=list(self.hosts.values()),
            profiles=self.available_profiles,
            event_queue=self.event_queue,
            alerts_cfg=alerts_cfg,
            logger=self.logger,
            notify_cfg=notify_cfg
        )
        self.monitor.start()

    def _stop_monitor(self):
        if self.monitor:
            self.monitor.stop()
            self.monitor = None

    def _save_to_config(self):
        cfg = self.config_manager.data
        cfg['alert'] = {
            'sound': self.var_sound.get(),
            'popup': self.var_popup.get(),
            'file_log': self.var_filelog.get(),
        }
        notif = cfg.setdefault('notifications', {})
        notif['email_enabled'] = bool(self.var_email_enabled.get())
        notif['webhook_enabled'] = bool(self.var_webhook_enabled.get())
        wh = notif.setdefault('webhook', {})
        wh['url'] = self.var_webhook_url.get().strip()
        cfg['hosts'] = [
            {'name': h.name, 'profile': h.profile,
             'interval_override': h.interval_override,
             'threshold_override': h.threshold_override}
            for h in self.hosts.values()
        ]
        try:
            self.config_manager.save()
            messagebox.showinfo('Guardado', 'Configuración guardada.', parent=self)
        except Exception as e:
            messagebox.showerror('Error', f'No se pudo guardar: {e}', parent=self)

    def _poll_queue(self):
        try:
            while True:
                msg = self.event_queue.get_nowait()
                if msg.get('type') == 'update':
                    self._apply_update(msg)
        except Empty:
            pass
        self.after(200, self._poll_queue)

    def _apply_update(self, msg: Dict):
        name = msg['host']
        is_up = msg['is_up']
        rtt = msg['rtt_ms']
        last_change: datetime | None = msg['last_change']
        fallos = int(msg['consecutive_failures'])
        profile = msg.get('profile', 'medio')
        threshold = int(msg.get('threshold', 1))

        estado = 'Activo' if is_up else ('Caído' if is_up is False else 'Desconocido')
        rtt_txt = f'{rtt:.2f}' if (rtt is not None and is_up) else '-'
        ts_txt = last_change.strftime('%Y-%m-%d %H:%M:%S') if last_change else '-'

        if is_up is True:
            tag, sem_color, sem_text = 'up', '#28a745', '🟢'
        elif is_up is False:
            if fallos >= threshold:
                tag, sem_color, sem_text = 'down', '#d9534f', '🔴'
            else:
                tag, sem_color, sem_text = 'warning', '#f0ad4e', '🟡'
        else:
            tag, sem_color, sem_text = 'unknown', '#bbbbbb', '⚪'

        if self.tree.exists(name):
            self.tree.item(name, values=(name, profile, estado, rtt_txt, ts_txt, fallos, sem_text), tags=(tag,))
        else:
            self.tree.insert('', 'end', iid=name,
                             values=(name, profile, estado, rtt_txt, ts_txt, fallos, sem_text), tags=(tag,))
        self._set_semaforo_color(name, sem_color)
