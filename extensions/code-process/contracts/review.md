# Поручение на ревью

Передайте конкретный снимок; не просите проверить «последнюю версию». Для `review` и `implement.review` обязательны `task`, `plan`, `checkout`, `implementation-result`. Ниже передача отдельному проверяющему (ID, путь и ревизия условные).

```yaml
assignment:
  skill: implement.review
  inputs:
    basis: {material: {instance: cards, ref: 'CONTRACT_ID@2'}}
    scope: {text: 'Проверить сохранение черновика и отказ публикации без ISBN; не менять импорт.'}
    authority: {text: 'Разрешено воспроизвести проверки в тестовой копии. Правка снимка и развёртывание запрещены.'}
    task: {material: {instance: cards, ref: 'TASK_ID@1'}}
    plan: {material: {instance: cards, ref: 'PLAN_ID@1'}}
    checkout: {text: '/test/cards-review, воспроизвести DEFECT_COMMIT из результата реализации.'}
    implementation-result: {material: {instance: cards, ref: 'IMPLEMENTATION_RESULT_ID@1'}}
  result: 'Результат ревью этого снимка: собственные наблюдения, воспроизводимые отклонения и ограничения по критериям.'
  return: 'Вернуть точную редакцию результата ревью координатору; не принимать результат за владельца.'
```

Сохраните `code-process.review-result@0.7.1` в роли `review-results` (`work/review-results`). Пример результата: «`REVIEW_RESULT_ID@1` для `IMPLEMENTATION_RESULT_ID@1`: на `DEFECT_COMMIT` карточка без ISBN сохранилась черновиком, но нажатие кнопки публикации изменило её статус на опубликованный. Критерий публикации нарушен. Вернуть в исполнение, затем проверить исправленную редакцию». Если снимок не удалось воспроизвести, назовите конкретное препятствие координатору; не утверждайте, что критерии соблюдены.
