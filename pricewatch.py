#!/usr/bin/env python3
"""Следит за ценами в магазинах и пишет в Telegram, когда цена изменилась.

Цена берётся из разметки, которую магазины сами делают для поисковиков (JSON-LD, microdata,
Open Graph). Если её нет, можно указать регулярное выражение для конкретной страницы.
"""
from __future__ import annotations

import argparse
import gzip
import html
import json
import os
import re
import sqlite3
import sys
import time
import tomllib
import urllib.error
import urllib.request
import zlib
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from pathlib import Path

SIGNS = {"KZT": "₸", "RUB": "₽", "USD": "$", "EUR": "€", "RUR": "₽"}
AGENT = "Mozilla/5.0 (compatible; pricewatch/1.0)"


class PriceError(Exception):
    pass


@dataclass
class Item:
    name: str
    url: str
    below: Decimal | None = None
    pattern: str | None = None
    currency: str = ""


@dataclass
class Offer:
    price: Decimal
    currency: str = ""
    available: bool = True


def number(text) -> Decimal | None:
    """«1 299 990 ₸», «1,299.50», «1.299,50», 499 → Decimal"""
    if isinstance(text, bool) or text is None:
        return None
    if isinstance(text, (int, float)):
        text = str(text)
    m = re.search(r"\d[\d\s\u00a0\u202f.,'’]*", str(text))
    if not m:
        return None
    s = re.sub(r"[\s\u00a0\u202f'’]", "", m[0]).strip(".,")
    comma, dot = s.rfind(","), s.rfind(".")
    if comma >= 0 and dot >= 0:
        # дробную часть отделяет тот знак, что правее
        s = s.replace("," if dot > comma else ".", "").replace(",", ".")
    elif comma >= 0 or dot >= 0:
        sign = "," if comma >= 0 else "."
        parts = s.split(sign)
        thousands = len(parts) > 2 or (len(parts[1]) == 3 and parts[0] != "0")
        s = "".join(parts) if thousands else ".".join(parts)
    try:
        value = Decimal(s)
    except InvalidOperation:
        return None
    return value if value > 0 else None


def exact(value) -> Decimal | None:
    """В разметке schema.org дробь всегда через точку: 1299.000 это 1299, а не миллион."""
    text = str(value).strip()
    if re.fullmatch(r"\d+(\.\d+)?", text):
        return Decimal(text) or None
    return number(value)


class Markup(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.json, self.meta, self.props = [], {}, {}
        self._script, self._prop = None, None

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if tag == "script" and "ld+json" in a.get("type", ""):
            self._script = []
        if tag == "meta" and (key := a.get("property") or a.get("name")):
            self.meta.setdefault(key.lower(), a.get("content", ""))
        if prop := a.get("itemprop"):
            if value := a.get("content") or a.get("href"):
                self.props.setdefault(prop, value)
            elif prop in ("price", "lowPrice", "priceCurrency"):
                self._prop = prop

    def handle_endtag(self, tag):
        if tag == "script" and self._script is not None:
            self.json.append("".join(self._script))
            self._script = None

    def handle_data(self, data):
        if self._script is not None:
            self._script.append(data)
        elif self._prop and data.strip():
            self.props.setdefault(self._prop, data.strip())
            self._prop = None


def offers_in(node):
    """Все предложения из JSON-LD. Разделы «похожие товары» не просматриваются."""
    if isinstance(node, list):
        for x in node:
            yield from offers_in(x)
    elif isinstance(node, dict):
        kinds = node.get("@type")
        kinds = kinds if isinstance(kinds, list) else [kinds]
        if {"Offer", "AggregateOffer"} & set(map(str, kinds)):
            yield node
        for key in ("@graph", "mainEntity", "offers", "hasVariant"):
            if key in node:
                child = node[key]
                for x in child if isinstance(child, list) else [child]:
                    if key == "offers" and isinstance(x, dict) and "@type" not in x:
                        x = x | {"@type": "Offer"}
                    yield from offers_in(x)


def extract(page: str, pattern: str | None = None) -> Offer:
    if pattern:
        m = re.search(pattern, page, re.S)
        value = number(html.unescape(m[1] if m.groups() else m[0])) if m else None
        if value is None:
            raise PriceError("выражение pattern не нашло цену: возможно, страница изменилась")
        return Offer(value)
    markup = Markup()
    markup.feed(page)
    found = []
    for text in markup.json:
        try:
            data = json.loads(text, strict=False)
        except ValueError:
            continue
        for o in offers_in(data):
            spec = o.get("priceSpecification") or {}
            spec = spec[0] if isinstance(spec, list) and spec else spec
            spec = spec if isinstance(spec, dict) else {}
            value = next((v for v in (exact(x) for x in (o.get("price"), o.get("lowPrice"), spec.get("price")) if x not in (None, "")) if v), None)
            if value:
                found.append(Offer(value, str(o.get("priceCurrency") or spec.get("priceCurrency") or ""), not re.search(r"OutOfStock|SoldOut|Discontinued", str(o.get("availability", "")))))
    if found:
        # если вариантов несколько, важна самая низкая цена из тех, что есть в наличии
        return min(found, key=lambda o: (not o.available, o.price))
    p, m = markup.props, markup.meta
    if value := exact(p.get("price") or p.get("lowPrice") or ""):
        return Offer(value, p.get("priceCurrency", ""), "OutOfStock" not in p.get("availability", ""))
    for prefix in ("product:price", "og:price"):
        if value := exact(m.get(f"{prefix}:amount", "")):
            return Offer(value, m.get(f"{prefix}:currency", ""), "out" not in m.get("product:availability", "").lower())
    raise PriceError("на странице нет разметки с ценой. Укажите pattern в настройках")


def download(url: str, timeout: float = 20, tries: int = 3) -> str:
    for attempt in range(tries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "text/html", "Accept-Language": "ru,en;q=0.7", "Accept-Encoding": "gzip, deflate"})
            with urllib.request.urlopen(request, timeout=timeout) as r:
                body, coding = r.read(8 << 20), r.headers.get("Content-Encoding", "")
                if coding == "gzip":
                    body = gzip.decompress(body)
                elif coding == "deflate":
                    body = zlib.decompress(body, -zlib.MAX_WBITS if body[0] & 0x0F != 8 else zlib.MAX_WBITS)
                return body.decode(r.headers.get_content_charset() or "utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429:
                raise PriceError({403: "магазин не пускает программы (403)", 404: "страницы больше нет (404)"}.get(e.code, f"магазин ответил {e.code}")) from None
            problem = f"магазин ответил {e.code}"
        except (OSError, EOFError, zlib.error) as e:
            problem = f"нет связи: {getattr(e, 'reason', e)}"
        if attempt < tries - 1:
            time.sleep(2 * 2**attempt)
    raise PriceError(problem)


def read_config(path: Path) -> list[Item]:
    try:
        raw = tomllib.loads(path.read_text(encoding="utf-8")).get("item", [])
    except FileNotFoundError:
        raise PriceError(f"Нет файла {path}. Возьмите за основу prices.example.toml") from None
    except tomllib.TOMLDecodeError as e:
        raise PriceError(f"Ошибка в {path.name}: {e}") from None
    items = []
    for n, x in enumerate(raw, 1):
        if not x.get("name") or not str(x.get("url", "")).startswith(("http://", "https://")):
            raise PriceError(f"Товар {n}: нужны name и url, который начинается с https://")
        try:
            re.compile(x.get("pattern", ""))
        except re.error as e:
            raise PriceError(f"{x['name']}: ошибка в pattern: {e}") from None
        items.append(Item(x["name"], x["url"], Decimal(str(x["below"])) if "below" in x else None, x.get("pattern"), x.get("currency", "")))
    if not items:
        raise PriceError("В настройках нет ни одного [[item]]")
    if len({i.url for i in items}) < len(items):
        raise PriceError("Один адрес указан дважды")
    return items


def connect(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(path)
    db.executescript("""CREATE TABLE IF NOT EXISTS prices(url TEXT, at TEXT, price TEXT, currency TEXT, available INTEGER);
        CREATE INDEX IF NOT EXISTS prices_url ON prices(url, at);
        CREATE TABLE IF NOT EXISTS outbox(id INTEGER PRIMARY KEY, text TEXT);
        CREATE TABLE IF NOT EXISTS failures(url TEXT PRIMARY KEY, count INTEGER);""")
    return db


def last(db, url) -> Offer | None:
    row = db.execute("SELECT price, currency, available FROM prices WHERE url = ? ORDER BY rowid DESC LIMIT 1", (url,)).fetchone()
    return Offer(Decimal(row[0]), row[1], bool(row[2])) if row else None


def money(value: Decimal, currency: str = "") -> str:
    text = f"{value:,.2f}".removesuffix(".00").replace(",", "\u00a0").replace(".", ",")
    return f"{text}\u00a0{SIGNS.get(currency.upper(), currency)}".rstrip("\u00a0")


def message(item: Item, old: Offer | None, new: Offer) -> str | None:
    """Текст уведомления или None, если говорить не о чем."""
    now, goal = money(new.price, new.currency), item.below is not None and new.available and new.price <= item.below
    if old is None:
        return f"{item.name}: уже {now}, это не выше вашей цели {money(item.below, new.currency)}\n{item.url}" if goal else None
    lines = []
    if new.available != old.available:
        lines.append("снова в наличии" if new.available else "нет в наличии")
    if new.price != old.price and old.currency == new.currency:
        share = (new.price - old.price) / old.price * 100
        lines.append(f"{'подешевел' if share < 0 else 'подорожал'} на {abs(share):.0f}%: {money(old.price, old.currency)} → {now}" if abs(share) >= 1 else f"цена {money(old.price, old.currency)} → {now}")
    if goal and lines and (old.price > item.below or not old.available):
        lines.append(f"цель достигнута: не выше {money(item.below, new.currency)}")
    return f"{item.name}: {'. '.join(lines)}\n{item.url}" if lines else None


def send(text: str) -> bool:
    token, chat = os.environ.get("PRICE_TG_TOKEN"), os.environ.get("PRICE_TG_CHAT")
    if not (token and chat):
        return True
    request = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", json.dumps({"chat_id": chat, "text": text}).encode(), {"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(request, timeout=15).close()
        return True
    except urllib.error.HTTPError as e:
        print({401: "Telegram не принял токен", 403: "Бот не может написать в этот чат: сначала напишите боту сами", 400: "Telegram не нашёл чат: проверьте PRICE_TG_CHAT"}.get(e.code, f"Telegram ответил {e.code}"), file=sys.stderr)
    except OSError as e:
        print(f"Telegram недоступен: {type(e).__name__}", file=sys.stderr)
    return False


def check(items: list[Item], db: sqlite3.Connection, delay: float = 2, fetch=download, deliver=send) -> int:
    failed = 0
    for n, item in enumerate(items):
        if n:
            time.sleep(delay)
        try:
            new = extract(fetch(item.url), item.pattern)
        except PriceError as e:
            failed += 1
            db.execute("INSERT INTO failures VALUES(?, 1) ON CONFLICT(url) DO UPDATE SET count = count + 1", (item.url,))
            count = db.execute("SELECT count FROM failures WHERE url = ?", (item.url,)).fetchone()[0]
            # один сбой бывает у всех, а три подряд значат, что за товаром никто не следит
            if count == 3:
                db.execute("INSERT INTO outbox(text) VALUES(?)", (f"{item.name}: третий раз подряд не удаётся узнать цену, {e}\n{item.url}",))
            db.commit()
            print(f"{item.name}: {e}", file=sys.stderr)
            continue
        new.currency = item.currency or new.currency
        old = last(db, item.url)
        text = message(item, old, new)
        db.execute("DELETE FROM failures WHERE url = ?", (item.url,))
        db.execute("INSERT INTO prices VALUES(?, ?, ?, ?, ?)", (item.url, datetime.now(timezone.utc).isoformat(timespec="seconds"), str(new.price), new.currency, new.available))
        if text:
            db.execute("INSERT INTO outbox(text) VALUES(?)", (text,))
        db.commit()
        print(text.split("\n")[0] if text else f"{item.name}: {money(new.price, new.currency)}{'' if new.available else ', нет в наличии'}{', без изменений' if old else ''}")
    # неотправленное остаётся в очереди до следующего запуска
    for id_, text in db.execute("SELECT id, text FROM outbox ORDER BY id").fetchall():
        if not deliver(text):
            break
        db.execute("DELETE FROM outbox WHERE id = ?", (id_,))
        db.commit()
    return failed


CSS = "*{box-sizing:border-box}:root{color-scheme:light dark}body{margin:0;font:16px/1.5 system-ui,sans-serif;background:#fff;color:#1a1420}header{background:#5b1a8c;color:#fff;padding:36px 24px}header h1,header p{max-width:912px;margin:auto}main{max-width:960px;margin:auto}h1{font-size:clamp(32px,6vw,52px);letter-spacing:-.03em;line-height:1.05}main{padding:0 24px 60px}section{padding:30px 0;border-bottom:1px solid #dcd5e2;display:grid;gap:18px 32px}h2{font-size:21px;margin:0 0 4px;line-height:1.25}a{color:inherit;text-underline-offset:3px}.p{font-size:38px;font-weight:700;letter-spacing:-.03em;line-height:1.1}.low{color:#08734a}.m{color:#645a6d;margin:4px 0 0}svg{width:100%;height:120px;overflow:visible}text{font-size:13px;fill:currentColor}@media(min-width:720px){section{grid-template-columns:300px 1fr;align-items:center}}@media(prefers-color-scheme:dark){body{background:#17131b;color:#f0eaf4}section{border-color:#3b3342}.m{color:#b0a5ba}.low{color:#62d9a4}}"


def chart(points: list[tuple[datetime, Decimal]], currency: str) -> str:
    if len(points) < 2:
        return '<p class="m">График появится после второй проверки</p>'
    w, h = 600, 120
    t0, t1 = points[0][0].timestamp(), points[-1][0].timestamp()
    lo, hi = min(p for _, p in points), max(p for _, p in points)
    x = lambda t: (t.timestamp() - t0) / ((t1 - t0) or 1) * w
    y = lambda p: h - 24 - float((p - lo) / ((hi - lo) or 1)) * (h - 48) if hi > lo else h / 2
    # цена держится до следующей проверки, поэтому линия идёт ступенями
    path = f"M0 {y(points[0][1]):.1f}" + "".join(f"H{x(t):.1f}V{y(p):.1f}" for t, p in points[1:])
    return f'<svg viewBox="0 0 {w} {h}" preserveAspectRatio="none" role="img" aria-label="От {money(lo, currency)} до {money(hi, currency)}"><path d="{path}" fill="none" stroke="#a03de0" stroke-width="3" vector-effect="non-scaling-stroke"/></svg><p class="m">{points[0][0]:%d.%m.%Y} — {points[-1][0]:%d.%m.%Y}. Ниже всего {money(lo, currency)}, выше всего {money(hi, currency)}</p>'


def report(items: list[Item], db: sqlite3.Connection) -> str:
    out = []
    for i in items:
        rows = [(datetime.fromisoformat(a).astimezone(), Decimal(p), c, v) for a, p, c, v in db.execute("SELECT at, price, currency, available FROM prices WHERE url = ? ORDER BY rowid", (i.url,))]
        title = f'<h2><a href="{html.escape(i.url)}" rel="noreferrer">{html.escape(i.name)}</a></h2>'
        if not rows:
            out.append(f'<section><div>{title}<p class="m">Цены пока нет</p></div></section>')
            continue
        _, price, cur, available = rows[-1]
        low = len({r[1] for r in rows}) > 1 and price == min(r[1] for r in rows)
        facts = [t for t in ("ниже, чем когда-либо" if low else "", f"цель {money(i.below, cur)}" if i.below else "", "" if available else "нет в наличии") if t]
        out.append(f'<section><div>{title}<div class="p{" low" if low else ""}">{money(price, cur)}</div><p class="m">{", ".join(facts)}</p></div><div>{chart([(r[0], r[1]) for r in rows], cur)}</div></section>')
    return f'<!DOCTYPE html><html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Цены</title><style>{CSS}</style><header><h1>Цены</h1><p>Обновлено {datetime.now():%d.%m.%Y в %H:%M}</p></header><main>{"".join(out)}</main></html>'


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="pricewatch", description="Следит за ценами и пишет в Telegram об изменениях.")
    p.add_argument("-c", "--config", type=Path, default=Path("prices.toml"), help="список товаров (prices.toml)")
    p.add_argument("--db", type=Path, default=Path("prices.db"), help="история цен (prices.db)")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("check", help="проверить цены")
    sub.add_parser("report", help="страница с графиками").add_argument("output", type=Path, nargs="?", default=Path("prices.html"))
    t = sub.add_parser("test", help="узнать, видна ли цена на странице")
    t.add_argument("url")
    t.add_argument("--pattern", help="регулярное выражение, цена в первых скобках")
    a = p.parse_args(argv)
    try:
        if a.command == "test":
            o = extract(download(a.url), a.pattern)
            print(money(o.price, o.currency) + ("" if o.available else ", нет в наличии"))
            return 0
        items = read_config(a.config)
        with closing(connect(a.db)) as db:
            if a.command == "check":
                return 1 if check(items, db) else 0
            a.output.write_text(report(items, db), encoding="utf-8")
            print(f"Готово: {a.output}")
            return 0
    except PriceError as e:
        print(f"Ошибка: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")  # старая консоль Windows знает не все знаки
    sys.exit(main())
