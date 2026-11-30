# Отчёт о покрытии ЛР2

```powershell
# 1. Очистить предыдущие результаты
coverage erase

# 2. Запустить тесты, исключив служебные management commands
coverage run --branch --source=service --omit="*/migrations/*,*/tests/*,*/apps.py,*/admin.py,*/management/commands/*" manage.py test L2.tests
if ($LASTEXITCODE -ne 0) { throw "Тесты завершились с ошибкой. Отчёты не сформированы." }

# 3. Вывести покрытие в консоль
coverage report -m --fail-under=70
if ($LASTEXITCODE -ne 0) { throw "Покрытие ниже требуемых 70%." }

# 4. Создать HTML-отчёт
New-Item -ItemType Directory -Force "L2/reports" | Out-Null
coverage html -d L2/reports/coverage_html
if ($LASTEXITCODE -ne 0) { throw "Ошибка создания HTML-отчёта." }

# 5. Создать XML-отчёт
coverage xml -o L2/reports/coverage.xml
if ($LASTEXITCODE -ne 0) { throw "Ошибка создания XML-отчёта." }

Write-Host "Готово! Отчёты покрытия созданы."
```