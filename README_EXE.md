# Bot Manager - Управление Telegram ботом

## Создание EXE приложений

### 1. Консольная версия (admin.py)

**Сборка:**
```bash
python -m PyInstaller --onefile --name BotManager admin.py
```

**Использование:**
```bash
BotManager.exe start                 # запустить бота
BotManager.exe stop                  # остановить бота
BotManager.exe send "текст"          # разослать текст всем пользователям
BotManager.exe send_photo PATH [txt] # разослать фото с подписью
BotManager.exe send_file PATH [txt]  # разослать файл/документ с подписью
```

### 2. GUI версия (bot_manager_gui.py)

**Сборка:**
```bash
python -m PyInstaller --onefile --name BotManagerGUI --windowed bot_manager_gui.py
```

**Возможности GUI:**
- ✅ Запуск/остановка бота одной кнопкой
- ✅ Проверка статуса бота в реальном времени
- ✅ Рассылка текстовых сообщений
- ✅ Рассылка фото с подписями
- ✅ Рассылка файлов/документов
- ✅ Лог всех операций
- ✅ Удобный интерфейс

### 3. Автоматическая сборка

**Для консольной версии:**
```bash
build_exe.bat
```

**Для GUI версии:**
```bash
build_gui_exe.bat
```

## Требования

- Python 3.7+
- PyInstaller: `pip install pyinstaller`
- Токен бота в переменной окружения `BOT_TOKEN` или в `dia.py`

## Файлы

- `admin.py` - консольная версия управления
- `bot_manager_gui.py` - GUI версия управления
- `dia.py` - основной бот
- `users.json` - список пользователей (создается автоматически)
- `bot.pid` - PID файл процесса бота

## Примечания

- EXE файлы будут в папке `dist/`
- GUI версия не показывает консольное окно (--windowed)
- Консольная версия показывает вывод в командной строке
- Обе версии работают с одним и тем же ботом

