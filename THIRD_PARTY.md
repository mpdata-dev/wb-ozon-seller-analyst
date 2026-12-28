# Чужая работа внутри

| Что | Откуда | Коммит | Что взяли |
|---|---|---|---|
| Страница-отчёт, `skills/seller-analyst/scripts/page.py` | [TrackIQ Sales Movers](https://github.com/TrackIQ-HQ/trackiq-amazon-sales-movers), `assets/report-template.html` | `8351f82` | Что показывать: товары с частями потери и причиной, показатели, раздел «Как считали». Вид страницы наш |
| Расчёт падения | [TrackIQ Sales Movers](https://github.com/TrackIQ-HQ/trackiq-amazon-sales-movers), `assets/method.md` и `assets/decompose.py` | `8351f82` | Метод последовательной замены, пороги 0,6 и 0,4, порядок товаров по деньгам. Множителей на Wildberries три, а не четыре: он отдаёт только штуки, без числа заказов. На Ozon два, штуки и цена: переходов без Premium Plus нет |
| Порядок разбора | [Nova](https://github.com/nova-data-analytics/nova-amazon-mcp), `skills/why-amazon-sales-dropped/SKILL.md` | `9ccfa91` | Нумерованные шаги с точным вызовом на каждом, в конце одна проверка и одно действие |
| Порядок проверки причин и правила совета | [Rocketcart](https://github.com/nospicyplease/amazon-ppc-advanced-skills), навык `amazon-ads-performance-drop-diagnosis` | `c965138` | Порядок: сколько потеряно, где, был ли товар, с какого дня, потом реклама. Причина по тому, какой показатель сломался. Совет только при выполненном условии. Срочное дело первым. Проверка через 3 и 7 дней. Перенесено на данные Wildberries и Ozon своими словами |
| Доступ к кабинету | [marketplaces-mcp-ru](https://github.com/ilyautov/marketplaces-mcp-ru) 0.10.0 | `a963de5` | Скачивается при первом запуске. В `tests/tools` лежат описания его инструментов для проверок: `wildberries.json`, `ozon.json`, `ozon-ads.json` |

У всех четырёх лицензия MIT:

```
Copyright (c) 2026 TrackIQ Inc
Copyright (c) 2026 Nova Analytics
Copyright (c) 2026 nospicyplease and contributors
Copyright (c) 2026 Ilya Utov

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Шрифт и фото

- Шрифт [Roboto Flex](https://github.com/googlefonts/roboto-flex), SIL Open Font License 1.1, Copyright 2017 The Roboto Flex Project Authors. Вшит в `skills/seller-analyst/assets/report.css` и в готовые страницы, набор букв сокращён. Лицензия: [ROBOTO-FLEX-OFL.txt](skills/seller-analyst/assets/ROBOTO-FLEX-OFL.txt).
- Учебные фото нарисованы нейросетью, чужих снимков в примерах нет: [SOURCES.md](examples/input/photos/SOURCES.md).
