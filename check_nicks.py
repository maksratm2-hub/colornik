#!/usr/bin/env python3
"""
Ищет свободные чёрные ники через Telegram. Ответ точный: спрашивает сам Telegram.

Установка:  pip install telethon
Ключи:      https://my.telegram.org -> API development tools (api_id и api_hash)

  python check_nicks.py                 сам подбирает ники на 6-7 букв, стоп на 5 свободных
  python check_nicks.py --find 10       искать, пока не найдёт 10
  python check_nicks.py --len 6-8       другая длина
  python check_nicks.py --word wolf     только от своего слова
  python check_nicks.py nicks.txt       проверить готовый список

Свободные пишет в free.txt. Проверенное помнит в results.csv, поэтому скрипт
можно остановить (Ctrl+C) и запустить снова. Файл *.session никому не отправляй.
"""
import argparse
import asyncio
import csv
import hashlib
import os
import random
import re
import sys

from telethon import TelegramClient, errors, functions

PAUSE = (4, 8)          # секунд между запросами
MAX_FLOOD_WAIT = 900    # если Telegram просит ждать дольше, останавливаемся
RESULTS, FREE = "results.csv", "free.txt"
LABELS = {"free": "свободен", "taken": "занят", "fragment": "продаётся на Fragment", "invalid": "нельзя поставить"}


BLACK = 6
WORDS = """wolf fox raven night noir onyx void ghost blade storm frost smoke ash ember lynx tiger cobra viper venom razor
steel iron gold silver black dark shadow dusk dawn moon luna star nova cosmo orbit comet lava magma flame blaze fire ice
snow rain wind wave ocean sand stone rock ruby opal pearl amber coal ink grave skull bone blood soul mind dream demon angel
saint monk king queen lord duke baron crown sword lance arrow hawk eagle crow owl bear lion panda shark whale coin cash bank
vault chip code byte pixel cyber robot turbo diesel motor rally drift racer punk rebel rogue bandit outlaw joker magic witch
spell oracle sage velvet satin silk leather cigar whisky vodka cognac mint honey mango lemon cherry olive volk tigr grom
burya groza veter zver kogot dym pepel zola ugol polnoch tuman led iskra molot klyk vedma koldun kosmos zvezda""".split()
ENDS = """a o i y x z ix ex ox ax yx or ar on en in um us is ia io eo ka ko ki va vo vi ra ro ri na no ni za zo zi la lo li
ta to da do ma mo sa so ey ay oy et it ot ek ik ok el al ol il os as es ey iq uq ux uz iz oz az ez vex nix rix lux nox""".split()


def is_black(nick):
    return int.from_bytes(hashlib.sha256(nick.encode()).digest()[:4], "little") % 20 == BLACK


def generate(words, low, high):
    """Чёрные ники от реальных слов: сначала слово с окончанием, потом замены букв."""
    first, second = set(), set()
    for w in words:
        stems = {w, re.sub(r"[aeiouy]$", "", w)}
        for stem in stems:
            first.update(stem + e for e in ENDS)
        for old, new in (("c", "k"), ("i", "y"), ("s", "z"), ("o", "u"), ("e", "a"), ("ck", "q"), ("f", "ph"), ("u", "oo")):
            if old in w:
                changed = w.replace(old, new, 1)
                second.update([changed] + [changed + e for e in ENDS])
        second.update(p + w for p in ("al", "el", "un", "ze", "vo", "ka", "no", "ex", "ur", "ov"))

    def good(n):
        return (low <= len(n) <= high and re.fullmatch(r"[a-z][a-z0-9_]{3,30}[a-z0-9]", n) and is_black(n)
                and not re.search(r"(.)\1\1|[aeiou]{3}|[^aeiouy]{4}", n))

    result = []
    for group in (first, second - first):
        group = [n for n in group if good(n)]
        random.shuffle(group)
        result += group
    return result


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
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file", nargs="?", help="список ников; без него скрипт подбирает сам")
    p.add_argument("--find", type=int, help="остановиться, когда найдено столько свободных")
    p.add_argument("--len", default="6-7", metavar="6-7", help="длина ника")
    p.add_argument("--word", nargs="+", help="подбирать только от этих слов")
    a = p.parse_args()

    done = load_done()
    if a.file:
        nicks, goal = load_nicks(a.file), a.find
    else:
        low, _, high = a.len.partition("-")
        nicks = generate([w.lower() for w in a.word] if a.word else WORDS, int(low), int(high or low))
        goal = a.find or 5
    todo, found = [n for n in nicks if n not in done], 0
    print(f"Ников: {len(nicks)}, осталось проверить: {len(todo)}" + (f", ищу свободных: {goal}" if goal else ""))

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
                                return save_free()
                            print(f"Пауза {e.seconds} с по просьбе Telegram")
                            await asyncio.sleep(e.seconds + 2)
                    writer.writerow([nick, status])
                    fh.flush()
                    print(f"[{i}/{len(todo)}] @{nick}: {LABELS[status]}")
                    found += status == "free"
                    if goal and found >= goal:
                        break
                    if i < len(todo):
                        await asyncio.sleep(random.uniform(*PAUSE))
    save_free()


def save_free():
    free = [n for n, status in load_done().items() if status == "free"]
    with open(FREE, "w", encoding="utf-8") as fh:
        fh.writelines(n + "\n" for n in free)
    print(f"Всего свободных: {len(free)}, список в {FREE}")
    for n in free:
        print("  @" + n)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nОстановлено, прогресс сохранён")
