import os
import sys
import json
import time
import subprocess
import re
import mimetypes
from urllib import request, parse

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
USERS_FILE = os.path.join(BASE_DIR, 'users.json')
PID_FILE = os.path.join(BASE_DIR, 'bot.pid')
DIA_FILE = os.path.join(BASE_DIR, 'dia.py')


def read_file_text(path: str) -> str:
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception:
        return ''


def get_bot_token() -> str:
    # 1) из переменной окружения
    token = os.environ.get('BOT_TOKEN')
    if token:
        return token.strip()
    # 2) попытаться извлечь из dia.py (строка .token("..."))
    text = read_file_text(DIA_FILE)
    m = re.search(r"ApplicationBuilder\(\)\.token\(\"([0-9A-Za-z:_-]+)\"\)", text)
    if m:
        return m.group(1)
    raise RuntimeError('Не удалось определить токен бота. Установите переменную окружения BOT_TOKEN или укажите токен в dia.py')


def load_users() -> list:
    if not os.path.exists(USERS_FILE):
        return []
    try:
        with open(USERS_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            if isinstance(data, list):
                return [int(x) for x in data]
    except Exception:
        pass
    return []


def is_process_running(pid: int) -> bool:
    try:
        # Проверка через tasklist на Windows
        out = subprocess.check_output(["tasklist", "/FI", f"PID eq {pid}"], shell=True).decode('cp866', errors='ignore')
        return str(pid) in out
    except Exception:
        return False


def start_bot() -> None:
    if os.path.exists(PID_FILE):
        try:
            with open(PID_FILE, 'r', encoding='utf-8') as f:
                pid = int(f.read().strip())
            if is_process_running(pid):
                print(f"Бот уже запущен (PID {pid}).")
                return
        except Exception:
            pass

    creationflags = 0
    if os.name == 'nt':
        CREATE_NO_WINDOW = 0x08000000
        DETACHED_PROCESS = 0x00000008
        CREATE_NEW_PROCESS_GROUP = 0x00000200
        creationflags = CREATE_NO_WINDOW | DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP

    proc = subprocess.Popen(
        [sys.executable, os.path.join(BASE_DIR, 'dia.py')],
        cwd=BASE_DIR,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        creationflags=creationflags,
        close_fds=True
    )

    # Немного подождать, чтобы процесс успел стартовать
    time.sleep(1)

    with open(PID_FILE, 'w', encoding='utf-8') as f:
        f.write(str(proc.pid))
    print(f"Бот запущен. PID: {proc.pid}")


def stop_bot() -> None:
    if not os.path.exists(PID_FILE):
        print('PID файл не найден. Возможно, бот не запущен.')
        return
    try:
        with open(PID_FILE, 'r', encoding='utf-8') as f:
            pid = int(f.read().strip())
    except Exception:
        print('Не удалось прочитать PID. Удаляю PID файл.')
        try:
            os.remove(PID_FILE)
        except Exception:
            pass
        return

    try:
        # Аккуратная остановка через taskkill
        subprocess.call(["taskkill", "/PID", str(pid), "/T", "/F"], shell=True)
    except Exception:
        pass

    if os.path.exists(PID_FILE):
        try:
            os.remove(PID_FILE)
        except Exception:
            pass
    print('Бот остановлен.')


def broadcast(text: str) -> None:
    token = get_bot_token()
    users = load_users()
    if not users:
        print('Список пользователей пуст. Файл users.json отсутствует или пуст.')
        return
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    sent = 0
    for uid in users:
        try:
            data = parse.urlencode({
                'chat_id': str(uid),
                'text': text
            }).encode('utf-8')
            req = request.Request(url, data=data)
            with request.urlopen(req, timeout=15) as resp:
                if resp.status == 200:
                    sent += 1
        except Exception as e:
            # Пользователь мог заблокировать бота — продолжаем
            pass
    print(f"Рассылка завершена. Доставлено: {sent} из {len(users)}")


def _http_post_multipart(url: str, fields: dict, files: dict) -> int:
    # files: { field_name: (filename, bytes, content_type) }
    boundary = '----WebKitFormBoundary%012x' % int(time.time())
    lines = []
    crlf = '\r\n'
    # fields
    for name, value in fields.items():
        lines.append(f'--{boundary}')
        lines.append(f'Content-Disposition: form-data; name="{name}"')
        lines.append('')
        lines.append(str(value))
    # files
    for name, (filename, content, content_type) in files.items():
        lines.append(f'--{boundary}')
        lines.append(
            f'Content-Disposition: form-data; name="{name}"; filename="{filename}"')
        lines.append(f'Content-Type: {content_type}')
        lines.append('')
        # бинарные данные добавим отдельно
        body_head = (crlf.join(lines) + crlf).encode('utf-8')
        lines = []
        body_tail = (crlf + f'--{boundary}--' + crlf).encode('utf-8')
        data = body_head + content + body_tail
        req = request.Request(url, data=data, method='POST')
        req.add_header('Content-Type', f'multipart/form-data; boundary={boundary}')
        with request.urlopen(req, timeout=30) as resp:
            return resp.status
    # если файлов нет
    body = (crlf.join(lines) + crlf + f'--{boundary}--' + crlf).encode('utf-8')
    req = request.Request(url, data=body, method='POST')
    req.add_header('Content-Type', f'multipart/form-data; boundary={boundary}')
    with request.urlopen(req, timeout=30) as resp:
        return resp.status


def _prepare_file(path: str) -> tuple:
    if not os.path.exists(path):
        raise FileNotFoundError(f'Файл не найден: {path}')
    filename = os.path.basename(path)
    ctype, _ = mimetypes.guess_type(filename)
    if not ctype:
        ctype = 'application/octet-stream'
    with open(path, 'rb') as f:
        content = f.read()
    return filename, content, ctype


def broadcast_photo(path: str, caption: str = '') -> None:
    token = get_bot_token()
    users = load_users()
    if not users:
        print('Список пользователей пуст. Файл users.json отсутствует или пуст.')
        return
    url = f"https://api.telegram.org/bot{token}/sendPhoto"
    filename, content, ctype = _prepare_file(path)
    sent = 0
    for uid in users:
        try:
            status = _http_post_multipart(
                url,
                fields={'chat_id': str(uid), 'caption': caption},
                files={'photo': (filename, content, ctype)}
            )
            if status == 200:
                sent += 1
        except Exception:
            pass
    print(f"Рассылка фото завершена. Доставлено: {sent} из {len(users)}")


def broadcast_file(path: str, caption: str = '') -> None:
    token = get_bot_token()
    users = load_users()
    if not users:
        print('Список пользователей пуст. Файл users.json отсутствует или пуст.')
        return
    url = f"https://api.telegram.org/bot{token}/sendDocument"
    filename, content, ctype = _prepare_file(path)
    sent = 0
    for uid in users:
        try:
            status = _http_post_multipart(
                url,
                fields={'chat_id': str(uid), 'caption': caption},
                files={'document': (filename, content, ctype)}
            )
            if status == 200:
                sent += 1
        except Exception:
            pass
    print(f"Рассылка файла завершена. Доставлено: {sent} из {len(users)}")


def usage() -> None:
    print('Команды:')
    print('  python admin.py start                 - запустить бота')
    print('  python admin.py stop                  - остановить бота')
    print('  python admin.py send "текст"          - разослать текст всем пользователям')
    print('  python admin.py send_photo PATH [txt] - разослать фото с подписью')
    print('  python admin.py send_file PATH [txt]  - разослать файл/документ с подписью')
    print('Примечание: токен берется из переменной окружения BOT_TOKEN или из dia.py')


def main():
    if len(sys.argv) < 2:
        usage()
        return
    cmd = sys.argv[1]
    if cmd == 'start':
        start_bot()
    elif cmd == 'stop':
        stop_bot()
    elif cmd == 'send':
        text = ' '.join(sys.argv[2:]).strip()
        if not text:
            print('Укажите текст: python admin.py send "текст"')
            return
        broadcast(text)
    elif cmd == 'send_photo':
        if len(sys.argv) < 3:
            print('Укажите путь к файлу: python admin.py send_photo PATH [подпись]')
            return
        path = sys.argv[2]
        caption = ' '.join(sys.argv[3:]).strip()
        broadcast_photo(path, caption)
    elif cmd == 'send_file':
        if len(sys.argv) < 3:
            print('Укажите путь к файлу: python admin.py send_file PATH [подпись]')
            return
        path = sys.argv[2]
        caption = ' '.join(sys.argv[3:]).strip()
        broadcast_file(path, caption)
    else:
        usage()


if __name__ == '__main__':
    main()


