import tkinter as tk
from tkinter import ttk, messagebox, filedialog, scrolledtext
import threading
import subprocess
import os
import sys
import json
import time
import re
import mimetypes
from urllib import request, parse

# Загрузка .env для MANAGER_API_*
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

class BotManagerGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Bot Manager - Управление Telegram ботом")
        self.root.geometry("640x580")
        
        # Переменные
        self.bot_running = False
        self.pid_file = "bot.pid"
        self.users_file = "users.json"
        self.dia_file = "dia.py"
        self.api_base = os.getenv("MANAGER_API_URL", "http://127.0.0.1:8765")
        self.api_key = os.getenv("MANAGER_API_KEY", "")
        
        self.setup_ui()
        self.check_bot_status()
    
    def setup_ui(self):
        # Главный фрейм
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Заголовок
        title_label = ttk.Label(main_frame, text="🤖 Bot Manager", font=("Arial", 16, "bold"))
        title_label.grid(row=0, column=0, columnspan=2, pady=(0, 20))
        
        # Статус бота
        status_frame = ttk.LabelFrame(main_frame, text="Статус бота", padding="10")
        status_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        self.status_label = ttk.Label(status_frame, text="Проверяем...", font=("Arial", 12))
        self.status_label.grid(row=0, column=0, padx=(0, 10))
        
        self.status_api_label = ttk.Label(status_frame, text="", font=("Arial", 10))
        self.status_api_label.grid(row=1, column=0, columnspan=2, sticky=tk.W, pady=(5, 0))
        
        self.refresh_btn = ttk.Button(status_frame, text="Обновить", command=self.check_bot_status)
        self.refresh_btn.grid(row=0, column=1)
        
        # Управление ботом
        control_frame = ttk.LabelFrame(main_frame, text="Управление", padding="10")
        control_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        self.start_btn = ttk.Button(control_frame, text="▶️ Запустить бота", command=self.start_bot)
        self.start_btn.grid(row=0, column=0, padx=(0, 10))
        
        self.stop_btn = ttk.Button(control_frame, text="⏹️ Остановить бота", command=self.stop_bot)
        self.stop_btn.grid(row=0, column=1)
        
        self.bot_on_btn = ttk.Button(control_frame, text="🟢 Вкл. для пользователей", command=self.api_bot_on)
        self.bot_on_btn.grid(row=1, column=0, padx=(0, 10), pady=(5, 0))
        
        self.bot_off_btn = ttk.Button(control_frame, text="🔴 Выкл. для пользователей", command=self.api_bot_off)
        self.bot_off_btn.grid(row=1, column=1, pady=(5, 0))
        
        self.stats_btn = ttk.Button(control_frame, text="📊 Статистика", command=self.show_stats)
        self.stats_btn.grid(row=2, column=0, columnspan=2, pady=(5, 0))
        
        # Рассылка
        broadcast_frame = ttk.LabelFrame(main_frame, text="Рассылка", padding="10")
        broadcast_frame.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        # Текст рассылки
        ttk.Label(broadcast_frame, text="Текст сообщения:").grid(row=0, column=0, sticky=tk.W)
        self.message_text = scrolledtext.ScrolledText(broadcast_frame, height=3, width=50)
        self.message_text.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(5, 10))
        
        # Кнопки рассылки
        self.send_text_btn = ttk.Button(broadcast_frame, text="📤 Отправить текст", command=self.send_text)
        self.send_text_btn.grid(row=2, column=0, padx=(0, 10))
        
        self.send_photo_btn = ttk.Button(broadcast_frame, text="📷 Отправить фото", command=self.send_photo)
        self.send_photo_btn.grid(row=2, column=1, padx=(0, 10))
        
        self.send_file_btn = ttk.Button(broadcast_frame, text="📄 Отправить файл", command=self.send_file)
        self.send_file_btn.grid(row=2, column=2)
        
        # Лог
        log_frame = ttk.LabelFrame(main_frame, text="Лог операций", padding="10")
        log_frame.grid(row=4, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=8, width=70)
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Настройка растягивания
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(4, weight=1)
        broadcast_frame.columnconfigure(0, weight=1)
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
    
    def log(self, message):
        """Добавить сообщение в лог"""
        timestamp = time.strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)
        self.root.update()
    
    def get_bot_token(self):
        """Получить токен бота"""
        # Из переменной окружения
        token = os.environ.get('BOT_TOKEN')
        if token:
            return token.strip()
        
        # Из dia.py
        try:
            with open(self.dia_file, 'r', encoding='utf-8') as f:
                text = f.read()
            m = re.search(r"ApplicationBuilder\(\)\.token\(\"([0-9A-Za-z:_-]+)\"\)", text)
            if m:
                return m.group(1)
        except:
            pass
        
        raise Exception('Не удалось определить токен бота. Установите переменную окружения BOT_TOKEN или укажите токен в dia.py')
    
    def load_users(self):
        """Загрузить список пользователей"""
        if not os.path.exists(self.users_file):
            return []
        try:
            with open(self.users_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if isinstance(data, list):
                    return [int(x) for x in data]
        except:
            pass
        return []
    
    def is_process_running(self, pid):
        """Проверить, запущен ли процесс"""
        try:
            out = subprocess.check_output(["tasklist", "/FI", f"PID eq {pid}"], shell=True).decode('cp866', errors='ignore')
            return str(pid) in out
        except:
            return False
    
    def _api_request(self, path, method="GET", data=None):
        """Вызов API управления ботом. Возвращает (success, data_or_error)."""
        url = f"{self.api_base.rstrip('/')}{path}"
        if self.api_key:
            url += "&" if "?" in url else "?"
            url += "api_key=" + parse.quote(self.api_key)
        try:
            req = request.Request(url, method=method)
            if data is not None:
                req.add_header("Content-Type", "application/json")
                req.data = json.dumps(data).encode("utf-8")
            if self.api_key:
                req.add_header("X-API-Key", self.api_key)
            with request.urlopen(req, timeout=5) as resp:
                return True, json.loads(resp.read().decode("utf-8"))
        except Exception as e:
            return False, str(e)

    def check_bot_status(self):
        """Проверить статус бота"""
        if os.path.exists(self.pid_file):
            try:
                with open(self.pid_file, 'r', encoding='utf-8') as f:
                    pid = int(f.read().strip())
                if self.is_process_running(pid):
                    self.status_label.config(text="🟢 Бот запущен", foreground="green")
                    self.bot_running = True
                    self.start_btn.config(state="disabled")
                    self.stop_btn.config(state="normal")
                    self._refresh_api_status()
                    return
            except Exception:
                pass
        
        self.status_label.config(text="🔴 Бот остановлен", foreground="red")
        self.status_api_label.config(text="")
        self.bot_running = False
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")

    def _refresh_api_status(self):
        """Обновить статус из API (для пользователей вкл/выкл)."""
        def do():
            ok, data = self._api_request("/api/status")
            if ok and isinstance(data, dict):
                on = data.get("bot_online", False)
                self.root.after(0, lambda: self.status_api_label.config(
                    text="Для пользователей: " + ("🟢 Включен" if on else "🔴 Выключен")
                ))
            else:
                self.root.after(0, lambda: self.status_api_label.config(text="API недоступен (бот только запущен)"))
        threading.Thread(target=do, daemon=True).start()

    def api_bot_on(self):
        """Включить бота для пользователей через API."""
        def do():
            ok, data = self._api_request("/api/bot_on", method="POST")
            if ok:
                self.root.after(0, lambda: (self.log("Бот включен для пользователей."), self._refresh_api_status()))
            else:
                self.root.after(0, lambda: (self.log(f"Ошибка API: {data}"), messagebox.showerror("Ошибка", str(data))))
        threading.Thread(target=do, daemon=True).start()

    def api_bot_off(self):
        """Выключить бота для пользователей через API."""
        def do():
            ok, data = self._api_request("/api/bot_off", method="POST", data={"reason": "Управление с ПК"})
            if ok:
                self.root.after(0, lambda: (self.log("Бот выключен для пользователей."), self._refresh_api_status()))
            else:
                self.root.after(0, lambda: (self.log(f"Ошибка API: {data}"), messagebox.showerror("Ошибка", str(data))))
        threading.Thread(target=do, daemon=True).start()

    def show_stats(self):
        """Показать статистику из API в отдельном окне."""
        def do():
            ok, data = self._api_request("/api/stats")
            if not ok:
                self.root.after(0, lambda: messagebox.showerror("Ошибка", f"Не удалось получить статистику: {data}"))
                return
            session = data.get("session", "Нет данных")
            daily = data.get("daily", "Нет данных")
            text = "=== СЕССИЯ ===\n\n" + session + "\n\n=== ЗА СУТКИ ===\n\n" + daily
            self.root.after(0, lambda: self._show_stats_window(text))
        threading.Thread(target=do, daemon=True).start()

    def _show_stats_window(self, text):
        win = tk.Toplevel(self.root)
        win.title("Статистика бота")
        win.geometry("500x400")
        t = scrolledtext.ScrolledText(win, wrap=tk.WORD, font=("Consolas", 10))
        t.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        t.insert(tk.END, text)
        t.config(state=tk.DISABLED)
    
    def start_bot(self):
        """Запустить бота"""
        def start_thread():
            try:
                self.log("Запуск бота...")
                
                creationflags = 0
                if os.name == 'nt':
                    CREATE_NO_WINDOW = 0x08000000
                    DETACHED_PROCESS = 0x00000008
                    CREATE_NEW_PROCESS_GROUP = 0x00000200
                    creationflags = CREATE_NO_WINDOW | DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
                
                proc = subprocess.Popen(
                    [sys.executable, self.dia_file],
                    cwd=os.getcwd(),
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    stdin=subprocess.DEVNULL,
                    creationflags=creationflags,
                    close_fds=True
                )
                
                time.sleep(1)
                
                with open(self.pid_file, 'w', encoding='utf-8') as f:
                    f.write(str(proc.pid))
                
                self.log(f"Бот запущен. PID: {proc.pid}")
                self.check_bot_status()
                
            except Exception as e:
                self.log(f"Ошибка запуска бота: {e}")
                messagebox.showerror("Ошибка", f"Не удалось запустить бота: {e}")
        
        threading.Thread(target=start_thread, daemon=True).start()
    
    def stop_bot(self):
        """Остановить бота"""
        def stop_thread():
            try:
                self.log("Остановка бота...")
                
                if not os.path.exists(self.pid_file):
                    self.log("PID файл не найден")
                    return
                
                with open(self.pid_file, 'r', encoding='utf-8') as f:
                    pid = int(f.read().strip())
                
                subprocess.call(["taskkill", "/PID", str(pid), "/T", "/F"], shell=True)
                
                if os.path.exists(self.pid_file):
                    os.remove(self.pid_file)
                
                self.log("Бот остановлен")
                self.check_bot_status()
                
            except Exception as e:
                self.log(f"Ошибка остановки бота: {e}")
                messagebox.showerror("Ошибка", f"Не удалось остановить бота: {e}")
        
        threading.Thread(target=stop_thread, daemon=True).start()
    
    def send_text(self):
        """Отправить текстовое сообщение"""
        text = self.message_text.get("1.0", tk.END).strip()
        if not text:
            messagebox.showwarning("Предупреждение", "Введите текст сообщения")
            return
        
        def send_thread():
            try:
                self.log("Отправка текстового сообщения...")
                self.broadcast_message(text)
            except Exception as e:
                self.log(f"Ошибка отправки: {e}")
                messagebox.showerror("Ошибка", f"Не удалось отправить сообщение: {e}")
        
        threading.Thread(target=send_thread, daemon=True).start()
    
    def send_photo(self):
        """Отправить фото"""
        file_path = filedialog.askopenfilename(
            title="Выберите фото",
            filetypes=[("Изображения", "*.jpg *.jpeg *.png *.gif *.bmp"), ("Все файлы", "*.*")]
        )
        if not file_path:
            return
        
        caption = self.message_text.get("1.0", tk.END).strip()
        
        def send_thread():
            try:
                self.log(f"Отправка фото: {os.path.basename(file_path)}")
                self.broadcast_photo(file_path, caption)
            except Exception as e:
                self.log(f"Ошибка отправки фото: {e}")
                messagebox.showerror("Ошибка", f"Не удалось отправить фото: {e}")
        
        threading.Thread(target=send_thread, daemon=True).start()
    
    def send_file(self):
        """Отправить файл"""
        file_path = filedialog.askopenfilename(
            title="Выберите файл",
            filetypes=[("Все файлы", "*.*")]
        )
        if not file_path:
            return
        
        caption = self.message_text.get("1.0", tk.END).strip()
        
        def send_thread():
            try:
                self.log(f"Отправка файла: {os.path.basename(file_path)}")
                self.broadcast_file(file_path, caption)
            except Exception as e:
                self.log(f"Ошибка отправки файла: {e}")
                messagebox.showerror("Ошибка", f"Не удалось отправить файл: {e}")
        
        threading.Thread(target=send_thread, daemon=True).start()
    
    def broadcast_message(self, text):
        """Рассылка текстового сообщения"""
        token = self.get_bot_token()
        users = self.load_users()
        if not users:
            self.log("Список пользователей пуст")
            return
        
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        sent = 0
        for uid in users:
            try:
                data = parse.urlencode({'chat_id': str(uid), 'text': text}).encode('utf-8')
                req = request.Request(url, data=data)
                with request.urlopen(req, timeout=15) as resp:
                    if resp.status == 200:
                        sent += 1
            except:
                pass
        
        self.log(f"Рассылка завершена. Доставлено: {sent} из {len(users)}")
    
    def broadcast_photo(self, path, caption=""):
        """Рассылка фото"""
        token = self.get_bot_token()
        users = self.load_users()
        if not users:
            self.log("Список пользователей пуст")
            return
        
        filename, content, ctype = self.prepare_file(path)
        url = f"https://api.telegram.org/bot{token}/sendPhoto"
        sent = 0
        
        for uid in users:
            try:
                status = self.http_post_multipart(
                    url,
                    {'chat_id': str(uid), 'caption': caption},
                    {'photo': (filename, content, ctype)}
                )
                if status == 200:
                    sent += 1
            except:
                pass
        
        self.log(f"Рассылка фото завершена. Доставлено: {sent} из {len(users)}")
    
    def broadcast_file(self, path, caption=""):
        """Рассылка файла"""
        token = self.get_bot_token()
        users = self.load_users()
        if not users:
            self.log("Список пользователей пуст")
            return
        
        filename, content, ctype = self.prepare_file(path)
        url = f"https://api.telegram.org/bot{token}/sendDocument"
        sent = 0
        
        for uid in users:
            try:
                status = self.http_post_multipart(
                    url,
                    {'chat_id': str(uid), 'caption': caption},
                    {'document': (filename, content, ctype)}
                )
                if status == 200:
                    sent += 1
            except:
                pass
        
        self.log(f"Рассылка файла завершена. Доставлено: {sent} из {len(users)}")
    
    def prepare_file(self, path):
        """Подготовить файл для отправки"""
        if not os.path.exists(path):
            raise FileNotFoundError(f'Файл не найден: {path}')
        
        filename = os.path.basename(path)
        ctype, _ = mimetypes.guess_type(filename)
        if not ctype:
            ctype = 'application/octet-stream'
        
        with open(path, 'rb') as f:
            content = f.read()
        
        return filename, content, ctype
    
    def http_post_multipart(self, url, fields, files):
        """HTTP POST с multipart данными"""
        boundary = '----WebKitFormBoundary%012x' % int(time.time())
        lines = []
        crlf = '\r\n'
        
        # Поля
        for name, value in fields.items():
            lines.append(f'--{boundary}')
            lines.append(f'Content-Disposition: form-data; name="{name}"')
            lines.append('')
            lines.append(str(value))
        
        # Файлы
        for name, (filename, content, content_type) in files.items():
            lines.append(f'--{boundary}')
            lines.append(f'Content-Disposition: form-data; name="{name}"; filename="{filename}"')
            lines.append(f'Content-Type: {content_type}')
            lines.append('')
            
            body_head = (crlf.join(lines) + crlf).encode('utf-8')
            lines = []
            body_tail = (crlf + f'--{boundary}--' + crlf).encode('utf-8')
            data = body_head + content + body_tail
            
            req = request.Request(url, data=data, method='POST')
            req.add_header('Content-Type', f'multipart/form-data; boundary={boundary}')
            
            with request.urlopen(req, timeout=30) as resp:
                return resp.status

def main():
    root = tk.Tk()
    app = BotManagerGUI(root)
    root.mainloop()

if __name__ == "__main__":
    main()

