# Матрица трассируемости требований и тестирования

| Требование | Приоритет | Тест-кейсы | Автотест L2 | ЛР4/ЛР5 работа | Статус / замечание |
|---|---|---|---|---|---|
| FR-01 | High | TC-01 | `test_public_pages_return_success` | UI home | Связано |
| FR-02 | High | TC-02 | `test_public_pages_return_success` | UI services | Связано |
| FR-03 | Medium | TC-03 | Нет отдельного фильтр-теста | — | Требуется добавить отдельный автотест |
| FR-04 | Medium | TC-04 | Нет отдельного фильтр-теста | — | Требуется добавить отдельный автотест |
| FR-05 | High | TC-05 | Нет успешного теста view signup | UI signup form | Частично покрыто; добавить POST UI/интеграционный тест |
| FR-06 | High | TC-06, TC-07 | `test_forms.py` | UI signup | Связано |
| FR-07 | High | TC-08 | Нет отдельного теста входа/выхода | Postman login | Частично покрыто |
| FR-08 | High | TC-09 | `test_dashboard_requires_login` | Postman session | Связано |
| FR-09 | High | TC-10, TC-19 | `test_client_sees_own_order`, `test_master_order_list_shows_only_assigned_orders` | API IDOR / role scope | Фильтрация для клиента и мастера проверяется регрессионно; выполнение ожидается |
| FR-10 | High | TC-11 | `test_client_can_create_order`, `test_order_creation_rejects_posted_foreign_car`, `test_order_rejects_car_owned_by_another_client` | IDOR/security | Серверная проверка чужого автомобиля добавлена; выполнение ожидается |
| FR-11 | High | TC-12 | `test_order_form_rejects_past_date`, model test | — | Связано |
| FR-12 | High | TC-13, TC-14 | Промокодовые тесты формы и модели | — | Связано |
| FR-13 | High | TC-15 | `test_client_can_delete_own_order`, `test_client_cannot_delete_another_clients_order` | — | Связано |
| FR-14 | Medium | TC-16 | `test_order_edit_is_disabled_by_current_implementation` | — | Связано |
| FR-15 | High | TC-17, TC-18 | `test_master_can_change_order_status`, `test_client_cannot_change_order_status`, `test_completed_order_cannot_return_to_new_status` | Scenario | Граф переходов реализован; сценарный прогон ожидается |
| FR-16 | High | TC-19, TC-20 | `test_master_schedule_requires_master`, `test_master_order_list_shows_only_assigned_orders`, `test_master_cannot_change_unassigned_order` | UI manual | Фильтрация расписания/списка и запрет чужого статуса имеют автотесты; выполнение ожидается |
| FR-17 | Medium | TC-21 | `test_authenticated_user_can_add_review` | — | Связано |
| FR-18 | High | TC-22 | owner/other-user review tests | IDOR | Связано |
| FR-19 | Medium | TC-02, TC-01 | `test_public_pages_return_success` | Browser matrix | Частично; отдельные страницы в smoke наборе |
| FR-20 | Medium | TC-23 | `test_private_orders_api_does_not_expose_other_clients_orders`, `test_plain_authenticated_user_cannot_access_private_orders_api` | Postman | Фильтрация по роли добавлена; Postman и L2 ещё не запускались |
| FR-21 | Low | TC-24 | mocked external API tests | Postman not applicable | Связано |
| FR-22 | Low | TC-25 | timezone tests | — | Связано |
| NFR-01…NFR-03 | High | TC-09, TC-10, TC-11, TC-18, TC-22, TC-23 | access/validation tests | Security | Ограничения доступа и валидация реализованы; регрессионный прогон ожидается |
| NFR-04…NFR-05 | Medium | TC-24 | mocked external API | Logging review | Связано частично |
| NFR-06 | Medium | — | Не тестировалось с PostgreSQL | DB setup | Нет теста на отдельном PostgreSQL |
| NFR-07 | Medium | TC-01 | — | UI/browser | Требует фактического браузерного прогона |
| NFR-08 | Medium | — | — | Locust | Ожидает нагрузочного прогона |

## Метрики на дату подготовки

- Функциональные требования FR: 22.
- Требования FR с тест-кейсами: 22/22 = 100% на уровне документации (наличие ссылки на кейс; не означает успешное выполнение).
- Прямые тест-кейсы для FR-03 и FR-04 есть, но отдельные автоматизированные тесты отсутствуют.
- Автоматизированное выполнение: не подтверждено; тестовый набор подготовлен, но Django не удалось установить в среде подготовки.
- Требования без тестов в документации: NFR-06 и NFR-08 (NFR-06 требует отдельного PostgreSQL-прогона, NFR-08 — Locust).
- Тесты без связи с требованиями: в наборе L2 дополнительных тестов без связи не выявлено; helper/model checks поддерживают FR-06, FR-11, FR-12, FR-15, FR-18, FR-22.
- Ранее наибольший риск был у FR-09/FR-20 (DEF-01), FR-10 (DEF-02), FR-15 (DEF-03). Эти дефекты исправлены в коде текущей версии, но их закрытие тестированием подтверждается только после локальных прогонов.
