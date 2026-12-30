#!/usr/bin/env python3
"""
Точная проверка ников через Telegram: свободен, занят или продаётся на Fragment.

Установка:  pip install telethon
Ключи:      https://my.telegram.org -> API development tools
Запуск:     python check_nicks.py nicks.txt

nicks.txt это список ников, по одному на строку (на сайте кнопка «Скопировать все»).
Свободные сохраняются в free.txt. Уже проверенные помнит results.csv, поэтому
скрипт можно остановить и запустить снова. Файл сессии *.session никому не отправляй.
"""
import asyncio
import csv
import os
import random
import re
import sys

from telethon import TelegramClient, errors, functions

PAUSE = (4, 8)          # секунд между запросами
MAX_FLOOD_WAIT = 900    # если Telegram просит ждать дольше, останавливаемся
RESULTS, FREE = "results.csv", "free.txt"
LABELS = {"free": "свободен", "taken": "занят", "fragment": "продаётся на Fragment", "invalid": "нельзя поставить"}


def load_nicks(path):
    with open(path, encoding="utf-8-sig") as fh:
        words = re.split(r"[\s,;]+", fh.read())
    nicks = [w.strip().lstrip("@").lower() for w in words]
    return [n for n in dict.fromkeys(nicks) if re.fullmatch(r"[a-z][a-z0-9_]{3,30}[a-z0-9]", n)]


def load_done():
    if not os.path.exists(RESULTS):
        return {}
    with open(RESULTS, encoding="utf-8", newline="") as fh:
        return {row[0]: row[1] for row in csv.reader(fh) if len(row) == 2}


async def check(client, nick):
    try:
        ok = await client(functions.account.CheckUsernameRequest(nick))
        return "free" if ok else "taken"
    except errors.UsernameOccupiedError:
        return "taken"
    except errors.UsernameInvalidError:
        return "invalid"
    except errors.FloodWaitError:
        raise
    except errors.RPCError as e:
        if "USERNAME_PURCHASE_AVAILABLE" in str(e) or "PurchaseAvailable" in type(e).__name__:
            return "fragment"
        raise


async def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    nicks, done = load_nicks(sys.argv[1]), load_done()
    todo = [n for n in nicks if n not in done]
    print(f"Ников: {len(nicks)}, осталось проверить: {len(todo)}")

    if todo:
        api_id = int(os.getenv("TG_API_ID") or input("api_id: "))
        api_hash = os.getenv("TG_API_HASH") or input("api_hash: ")
        async with TelegramClient("nick_checker", api_id, api_hash, flood_sleep_threshold=0) as client:
            with open(RESULTS, "a", encoding="utf-8", newline="") as fh:
                writer = csv.writer(fh)
                for i, nick in enumerate(todo, 1):
                    while True:
                        try:
                            status = await check(client, nick)
                            break
                        except errors.FloodWaitError as e:
                            if e.seconds > MAX_FLOOD_WAIT:
                                print(f"Telegram просит подождать {e.seconds // 60} мин. Запусти позже, прогресс сохранён.")
                                return save_free(nicks)
                            print(f"Пауза {e.seconds} с по просьбе Telegram")
                            await asyncio.sleep(e.seconds + 2)
                    writer.writerow([nick, status])
                    fh.flush()
                    print(f"[{i}/{len(todo)}] @{nick}: {LABELS[status]}")
                    if i < len(todo):
                        await asyncio.sleep(random.uniform(*PAUSE))
    save_free(nicks)


def save_free(nicks):
    done = load_done()
    free = [n for n in nicks if done.get(n) == "free"]
    with open(FREE, "w", encoding="utf-8") as fh:
        fh.writelines(n + "\n" for n in free)
    print(f"Свободных: {len(free)}, список в {FREE}")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nОстановлено, прогресс сохранён")
