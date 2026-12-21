# Эпизод 83 — проверка маршрута заноса дивана

Docker Compose, Python и Shapely, PostgreSQL, n8n и Telegram на своем VPS без подписки на сервис расчета. Пример проверяет непрерывное движение жесткого прямоугольника по измеренному горизонтальному плану, сохраняет результат в базе и формирует SVG-чертеж с вердиктом.

**Учебный шаблон:** 21 локальный тест геометрии и Telegram-заглушки, n8n validator 0 ошибок / 0 предупреждений. Docker, PostgreSQL и реальный Telegram на VPS требуют собственного прогона.

```bash
python3 init_env.py
docker compose up -d --build
python3 demo_client.py
python3 demo_client.py --search --output route_search.svg
```

См. [QUICKSTART.md](QUICKSTART.md), [Инструкция.txt](Инструкция.txt) и [sample_plan.json](sample_plan.json). Нужны фактические размеры и зазор. Модель плоская, поиск ограничен; если проход не удалось подтвердить, требуется уточнение или иной маршрут. Высота, лестницы и наклон мебели проверяются отдельно.

Публичный адрес после публикации: https://github.com/Kavilucky/ep83-sofa-route-blueprint-2d

Храните .env и личные планы локально. Резервные копии по правилу 3-2-1. VPS оплачивается отдельно.

Канал @ByteAutomate_AI. Вопросы и внедрение под ключ: @konstantin_100.
[VPS Timeweb Cloud](https://timeweb.cloud/r/nf413716) (партнёрская ссылка: автор получает вознаграждение; условия проверяйте при заказе).
