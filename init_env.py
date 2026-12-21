#!/usr/bin/env python3
"""Создаем только локальный .env. Существующий файл не меняем."""
import secrets
import os
from pathlib import Path

path=Path(__file__).with_name(".env")
if path.exists():
    raise SystemExit(".env уже существует; используйте его.")
with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
    f.write("POSTGRES_PASSWORD="+secrets.token_hex(24)+"\n")
    f.write("ROUTE_API_TOKEN="+secrets.token_hex(32)+"\n")
    f.write("TELEGRAM_BOT_TOKEN=\nTELEGRAM_CHAT_ID=\n")
print(".env создан. Заполните Telegram только при необходимости.")
