# Блогикум

Учебный Django-проект с публикациями, профилями пользователей, комментариями,
загрузкой изображений, пагинацией и отложенными публикациями.

## Запуск

Из корневой директории проекта:

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cd blogicum
python manage.py migrate
python manage.py loaddata ../db.json
python manage.py runserver
```

Для запуска тестов из корневой директории проекта выполните:

```bash
pytest
```

Письма сохраняются в `blogicum/sent_emails/`, а пользовательские изображения
загружаются в `blogicum/media/`.
