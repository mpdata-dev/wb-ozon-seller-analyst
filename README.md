<picture>
  <source media="(prefers-reduced-motion: reduce) and (max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/cover-phone-dark.png">
  <source media="(prefers-reduced-motion: reduce) and (max-width: 600px)" srcset="docs/cover-phone-light.png">
  <source media="(prefers-reduced-motion: reduce) and (prefers-color-scheme: dark)" srcset="docs/cover-dark.png">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/cover-light.png">
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/cover-phone-dark.webp">
  <source media="(max-width: 600px)" srcset="docs/cover-phone-light.webp">
  <source media="(prefers-color-scheme: dark)" srcset="docs/cover-dark.webp">
  <img src="docs/cover-light.webp" width="100%" alt="Хватит гадать, почему упали продажи. Плагин для Claude Code находит в кабинете товар, на котором вы потеряли заказы, и говорит, что проверить первым. В примере нить заказов идёт ровно, 16 ноября рвётся и опускается: минус 140 160 рублей за неделю. В корзину кладут 9 раз из 100, было 12. Цифры выдуманы.">
</picture>

# Почему упали продажи на Wildberries и Ozon

```bash
claude plugin install seller-analyst --marketplace mpdata-dev/wb-ozon-seller-analyst
```

<a href="#первый-разбор-за-три-шага"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/button-go-dark.png"><img src="docs/button-go-light.png" height="46" alt="Разобрать свой магазин"></picture></a> <a href="#нет-ключа-посмотрите-на-примере"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/button-demo-dark.png"><img src="docs/button-demo-light.png" height="46" alt="Посмотреть пример"></picture></a>

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/thread-phone-dark.png">
  <source media="(max-width: 600px)" srcset="docs/thread-phone-light.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/thread-dark.png">
  <img src="docs/thread-light.png" width="100%" alt="">
</picture>

## Что вы узнаете

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/get-phone-dark.png">
  <source media="(max-width: 600px)" srcset="docs/get-phone-light.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/get-dark.png">
  <img src="docs/get-light.png" width="100%" alt="С какого дня стало хуже: с 16 ноября, было в среднем 24 штуки в день, стало 15. Сколько вы потеряли: 140 160 рублей. Какой товар просел: плед. Что проверить первым: цену, отзывы с 14 ноября, срок доставки и фото. Цифры выдуманы.">
</picture>

Если неделя обычная, просто прошлая была сильнее, плагин так и скажет.

Суммы посчитаны по заказам, до комиссии и возвратов. Прежде чем менять цену или ставку, сверьте их с кабинетом.

Он сам посмотрит остаток, цену и рекламу и скажет, с чего начать. Выгружать отчёты не нужно.

В конце разбора есть число, к которому товар должен вернуться. Проверьте его через 3 и 7 дней.

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/thread-phone-dark.png">
  <source media="(max-width: 600px)" srcset="docs/thread-phone-light.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/thread-dark.png">
  <img src="docs/thread-light.png" width="100%" alt="">
</picture>

## Плагин ничего не меняет в кабинете

В Claude Code он только читает кабинет. Попытку что-то изменить плагин отклонит. Цены, ставки и карточки остаются как были. [Как плагин защищает от изменений](docs/safety.md)

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/thread-phone-dark.png">
  <source media="(max-width: 600px)" srcset="docs/thread-phone-light.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/thread-dark.png">
  <img src="docs/thread-light.png" width="100%" alt="">
</picture>

## Первый разбор за три шага

Для начала хватит одной площадки. Рекламу Ozon и цены конкурентов можно добавить потом.

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/steps-phone-dark.png">
  <source media="(max-width: 600px)" srcset="docs/steps-phone-light.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/steps-dark.png">
  <img src="docs/steps-light.png" width="100%" alt="Поставьте плагин, подключите кабинет с доступом только на чтение, спросите, почему упали продажи.">
</picture>

1. **Поставьте плагин:** вставьте команду сверху в терминал. Понадобятся [Claude Code](https://code.claude.com/docs/en/setup) 2.1.295 или новее, [git](https://git-scm.com/downloads) и [uv](https://docs.astral.sh/uv/getting-started/installation/).
2. **Подключите кабинет:** [Wildberries или Ozon](#где-взять-токен-или-ключ).
3. **Спросите:** «Почему упали продажи?»

### Нет ключа? Посмотрите на примере

Разберите учебный магазин: там продажи уже упали. Ключи для него не нужны. Напишите в Claude Code:

```text
Покажи разбор учебного магазина
```

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/answer-phone-dark.png">
  <source media="(max-width: 600px)" srcset="docs/answer-phone-light.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/answer-dark.png">
  <img src="docs/answer-light.png" width="100%" alt="Начало ответа на вопрос «Почему упали продажи?»: плед 150×200 стали реже класть в корзину и заказывать, хотя заходят на него почти так же часто. Потеря 140 160 рублей. Возможная причина: четыре из пяти похожих пледов сейчас дешевле, уверенность низкая. Цифры выдуманы.">
</picture>

Весь разбор: [Wildberries](examples/razbor.md), [Ozon](examples/razbor-ozon.md).

### Где взять токен или ключ

| Площадка | Откройте | Выберите |
|---|---|---|
| Wildberries | [Интеграции по API](https://seller.wildberries.ru/api-integrations) » Создать токен » Для интеграции вручную | Тип «Персональный», доступ «Только чтение», категории «Аналитика», «Цены и скидки», «Продвижение» |
| Ozon | [Настройки » Seller API](https://seller.ozon.ru/app/settings/api-keys) » Сгенерировать ключ | Роль «Admin read only», цель «для личного пользования». Скопируйте и Client ID: он стоит над списком ключей |

### Вставьте токен или ключ

Кабинет покажет токен или ключ один раз, скопируйте его сразу. Потом наберите в Claude Code эту команду и вставьте всё в поля:

```text
/plugin configure seller-analyst@wb-ozon-seller-analyst
```

Начните новый разговор и спросите: «Почему упали продажи?» Токен Wildberries работает 180 дней, ключ Ozon 3 месяца, потом понадобится новый.

[Не хотите давать ключ?](docs/no-key.md)

### Что можно добавить потом

| Что | Как |
|---|---|
| Реклама Ozon | На странице ключей Ozon откройте «Performance API», нажмите на сервисный аккаунт и добавьте ключ |
| Цены конкурентов | Наберите `/mcp`, выберите `mpdata` и войдите в браузере. Данные даёт наш сервис [mpdata](https://mpdata.dev/?utm_source=github&utm_medium=readme&utm_content=wb-ozon-seller-analyst). Бесплатно 1 000 кредитов в месяц, карта не нужна. Со второго разбора видно, кто из конкурентов сменил цену |
| Отчёт, который можно переслать | После разбора напишите «сделай отчёт». Если вы вошли в mpdata, в нём будут фото: 1 кредит за товар, не больше 8 |

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/page-phone-dark.png">
  <source media="(max-width: 600px)" srcset="docs/page-phone-light.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/page-dark.png">
  <img src="docs/page-light.png" width="100%" alt="Начало настоящей страницы-отчёта из учебного магазина. Заголовок: с 16 ноября плед 150×200 стали реже заказывать. Нить заказов рвётся: было 367 920 рублей, стало 227 760, потеря 140 160. Цифры выдуманы.">
</picture>

Готовый отчёт: [Wildberries](examples/otchet.html), [Ozon](examples/otchet-ozon.html). Скачайте и откройте в браузере.

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/thread-phone-dark.png">
  <source media="(max-width: 600px)" srcset="docs/thread-phone-light.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/thread-dark.png">
  <img src="docs/thread-light.png" width="100%" alt="">
</picture>

## Из-за чего могли упасть заказы

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/checks-phone-dark.png">
  <source media="(max-width: 600px)" srcset="docs/checks-phone-light.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/checks-dark.png">
  <img src="docs/checks-light.png" width="100%" alt="В примере вычеркнуты: товар кончился, цена выросла, реклама встала, карточку реже открывают, чаще отменяют заказ. Остались: реже кладут в корзину, 9 раз из 100 вместо 12, и конкуренты дешевле, четыре из пяти похожих пледов.">
</picture>

На Wildberries плагин проверяет весь список. На Ozon он смотрит остаток, цену и конкурентов, а с отдельным ключом и рекламу.

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/thread-phone-dark.png">
  <source media="(max-width: 600px)" srcset="docs/thread-phone-light.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/thread-dark.png">
  <img src="docs/thread-light.png" width="100%" alt="">
</picture>

## Что уходит с вашего компьютера

| Куда | Что |
|---|---|
| Claude | Названия товаров и цифры из кабинета. Токен и ключи он не видит |
| Wildberries и Ozon | Запросы с вашими ключами. Их отправляет открытая программа [marketplaces-mcp-ru](docs/safety.md), её автор Илья Утов |
| mpdata | Поисковый запрос и артикулы |

Если случайно прислали токен в чат, отзовите его в кабинете и выпустите новый.

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/thread-phone-dark.png">
  <source media="(max-width: 600px)" srcset="docs/thread-phone-light.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/thread-dark.png">
  <img src="docs/thread-light.png" width="100%" alt="">
</picture>

## Сколько это стоит

Сам плагин бесплатный. За Claude Code вы платите Anthropic: по подписке или по цене API.

1 000 бесплатных кредитов mpdata в месяц хватает примерно на 160 сравнений с конкурентами на Ozon. Без кредитов плагин разбирает магазин по данным кабинета. Нужно больше сравнений, есть [тарифы](https://mpdata.dev/pricing?utm_source=github&utm_medium=readme&utm_content=wb-ozon-seller-analyst).

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/end-phone-dark.png">
  <source media="(max-width: 600px)" srcset="docs/end-phone-light.png">
  <source media="(prefers-color-scheme: dark)" srcset="docs/end-dark.png">
  <img src="docs/end-light.png" width="100%" alt="Спросите, почему упали продажи">
</picture>

<a href="#первый-разбор-за-три-шага"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/button-go-dark.png"><img src="docs/button-go-light.png" height="46" alt="Разобрать свой магазин"></picture></a>

Чтобы сводка сама приходила в Telegram каждое утро, возьмите [утреннего аналитика](https://github.com/mpdata-dev/ozon-wildberries-ai-employees).

[Напишите нам](https://github.com/mpdata-dev/wb-ozon-seller-analyst/issues), если нашли ошибку или чего-то не хватило. Токен и ключи не присылайте.

[Поставить в Codex](docs/codex.md) · [Удалить](docs/remove.md) · [MIT](LICENSE) · [Чей код мы взяли](THIRD_PARTY.md)
