<a id="top"></a>

<p align="center">
  <a href="https://rnsnwk-afk.github.io/price-watch/"><picture><source media="(max-width: 576px) and (prefers-color-scheme: light)" srcset="docs/look/compact-light.svg"><source media="(max-width: 576px)" srcset="docs/look/compact.svg"><source media="(prefers-color-scheme: light)" srcset="docs/look/cover-light.svg"><img src="docs/look/cover.svg" alt="Слежение за ценами. Уведомления в Telegram" width="100%"></picture></a>
</p>

<p align="center">
  <a href="#start"><img src="docs/look/open.svg" alt="Установка" height="42"></a> &nbsp;
  <a href="#usage"><img src="docs/look/start.svg" alt="Примеры" height="42"></a> &nbsp;
  <a href="#more"><img src="docs/look/all.svg" alt="Другие скрипты" height="42"></a>
</p>

<p align="center">
  <strong>Проверяет цены в магазинах и пишет в Telegram, когда товар подешевел, подорожал или снова появился.</strong>
</p>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/price-watch/actions/workflows/tests.yml"><img src="https://github.com/rnsnwk-afk/price-watch/actions/workflows/tests.yml/badge.svg" alt="Тесты"></a>
  <img src="https://img.shields.io/badge/Python-3776AB?logo=python&amp;logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Telegram-1687be?logo=telegram&amp;logoColor=white" alt="Telegram">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-lightgrey" alt="MIT"></a>
</p>

<p align="center">
  <picture><source media="(prefers-color-scheme: light)" srcset="docs/look/flow-light.svg"><img src="docs/look/flow.svg" alt="Добавь товар · Укажи цену · Получи сигнал" width="100%"></picture>
</p>

<a id="demo"></a>

<p align="center">
  <img width="100%" src="docs/screen.webp" alt="Страница с ценами трёх товаров и графиками">
</p>

## <a><img src="docs/look/star.svg" width="34" alt="" align="absmiddle"></a>&nbsp; Что умеет

- **Находит цену сама** в разметке, которую магазины делают для поисковиков. Если её нет, место с ценой можно указать.
- **Желаемая цена.** Напишет, когда товар станет не дороже.
- **Наличие:** сообщит, что товар закончился или вернулся.
- **История** хранится на вашем компьютере, графики собираются в одну страницу.
- **Сообщения не теряются.** Если Telegram не ответил, уведомление уйдёт в следующий раз.
- **Три сбоя подряд** по одному товару тоже придут сообщением.

<a id="start"></a>

## <a><img src="docs/look/terminal.svg" width="34" alt="" align="absmiddle"></a>&nbsp; Установка

<p align="center">
  <picture><source media="(prefers-color-scheme: light)" srcset="docs/look/terminal-light.svg"><img src="docs/look/terminal.svg" alt="Как склонировать репозиторий" width="100%"></picture>
</p>

Нужен Python 3.12 или новее, сторонние библиотеки не требуются.

```bash
git clone https://github.com/rnsnwk-afk/price-watch
cd price-watch
```

<a id="usage"></a>

## <a><img src="docs/look/keys.svg" width="34" alt="" align="absmiddle"></a>&nbsp; Как пользоваться

Сначала проверьте, видна ли цена:

```bash
python pricewatch.py test https://example.com/tovar
```

Потом скопируйте `prices.example.toml` в `prices.toml`, впишите товары и запускайте:

```bash
python pricewatch.py check
python pricewatch.py report      # страница prices.html
```

Дважды в день, строка для `crontab -e`:

```
0 9,18 * * * cd /путь/price-watch && python3 pricewatch.py check
```

### Уведомления в Telegram

Создайте бота у [@BotFather](https://t.me/BotFather), напишите ему любое сообщение и задайте две переменные окружения:

```bash
export PRICE_TG_TOKEN="токен бота"
export PRICE_TG_CHAT="ваш id"
```

Токен не хранится в настройках и не попадает в сообщения об ошибках.

Некоторые магазины не пускают программы и отвечают 403. Обходить такую защиту программа не пытается. Правила сайта стоит прочитать заранее.

## <a><img src="docs/look/check.svg" width="34" alt="" align="absmiddle"></a>&nbsp; Тесты

```bash
python -m unittest discover -s tests
```

Лицензия MIT.

<p align="center">
  <img src="docs/look/line.svg" alt="" width="100%">
</p>

<details>

<summary><strong>Статистика проекта</strong></summary>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/price-watch/commits/main"><img src="https://img.shields.io/github/last-commit/rnsnwk-afk/price-watch?style=flat&amp;color=e4953a" alt="Последний коммит"></a>
  <a href="https://github.com/rnsnwk-afk/price-watch/stargazers"><img src="https://img.shields.io/github/stars/rnsnwk-afk/price-watch?style=flat&amp;color=e4953a" alt="Звёзды"></a>
  <a href="https://github.com/rnsnwk-afk/price-watch/forks"><img src="https://img.shields.io/github/forks/rnsnwk-afk/price-watch?style=flat&amp;color=e4953a" alt="Форки"></a>
  <a href="https://github.com/rnsnwk-afk/price-watch/issues"><img src="https://img.shields.io/github/issues/rnsnwk-afk/price-watch?style=flat&amp;color=e4953a" alt="Открытые задачи"></a>
  <a href="https://github.com/rnsnwk-afk/price-watch/"><img src="https://img.shields.io/github/repo-size/rnsnwk-afk/price-watch?style=flat&amp;color=e4953a" alt="Размер репозитория"></a>
</p>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/price-watch/graphs/contributors"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/chart-light.svg"><img src="docs/showcase/chart.svg" alt="Языки и коммиты проекта" width="100%"></picture></a>
</p>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/price-watch/commits/main/"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/events-light.svg"><img src="docs/showcase/events.svg" alt="Коммиты за 30 дней" width="100%"></picture></a>
</p>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/price-watch/commits/main/"><picture><source media="(prefers-color-scheme: light)" srcset="docs/showcase/grid-light.svg"><img src="docs/showcase/grid.svg" alt="Календарь коммитов" width="100%"></picture></a>
</p>

<p align="center">
  <sub>Графики на 23.12.2026 · <a href="docs/showcase/">Галерея оформления</a></sub>
</p>

</details>

<a id="more"></a>

<h3 align="center">Другие скрипты</h3>

<p align="center">
  <a href="https://github.com/rnsnwk-afk/bank-report"><img src="docs/look/tile-bank-report.svg" alt="Отчёт по выписке" width="114"></a>
  <a href="https://github.com/rnsnwk-afk/table-cleaner"><img src="docs/look/tile-table-cleaner.svg" alt="Чистые таблицы" width="114"></a>
  <a href="https://github.com/rnsnwk-afk/photo-batch"><img src="docs/look/tile-photo-batch.svg" alt="Фото пачкой" width="114"></a>
  <a href="https://github.com/rnsnwk-afk/invoice-maker"><img src="docs/look/tile-invoice-maker.svg" alt="Счета и акты" width="114"></a>
  <a href="https://github.com/rnsnwk-afk/backup-keeper"><img src="docs/look/tile-backup-keeper.svg" alt="Резервные копии" width="114"></a>
  <a href="https://github.com/rnsnwk-afk/site-checker"><img src="docs/look/tile-site-checker.svg" alt="Проверка сайта" width="114"></a>
  <a href="https://github.com/rnsnwk-afk/file-tidy"><img src="docs/look/tile-file-tidy.svg" alt="Порядок в папке" width="114"></a>
</p>

<p align="center">
  <a href="https://rnsnwk-afk.github.io/price-watch/">Страница проекта</a> &nbsp;·&nbsp; <a href="https://rnsnwk-afk.github.io/rnsnwk-afk/?category=scripts#catalog">Скрипты</a> &nbsp;·&nbsp; <a href="https://github.com/rnsnwk-afk/price-watch/discussions">Обсуждения</a> &nbsp;·&nbsp; <a href="https://github.com/rnsnwk-afk/price-watch/releases/tag/showcase-2026.12">Скачать оформление</a>
</p>

<p align="center">
  <a href="https://github.com/rnsnwk-afk">Все проекты</a> · <a href="https://github.com/rnsnwk-afk/price-watch/issues">Сообщить об ошибке</a> · <a href="LICENSE">MIT</a>
</p>

<p align="center">
  <a href="#top"><picture><source media="(prefers-color-scheme: light)" srcset="docs/look/footer-light.svg"><img src="docs/look/footer.svg" alt="Наверх" width="100%"></picture></a>
</p>
