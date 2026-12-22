---
id: e7c4b4e7-523e-51fb-8504-67862b837684
version: 8
type: code-process.scenario@0.7.4
relations:
- relation: core.part_of@0.3.0
  target:
    kind: note
    id: b54eec44-6c40-5163-8d58-24014a75b154
    version: 5
- relation: core.illustrates@0.3.0
  target:
    kind: note
    id: 6298fecc-aa68-5a49-9ea4-848c513a4eb1
    version: 2
- relation: core.illustrates@0.3.0
  target:
    kind: note
    id: fe5ddef0-6480-59c1-b034-5648938efc81
    version: 2
- relation: core.illustrates@0.3.0
  target:
    kind: note
    id: 1fef378a-52db-5628-ad88-cec35554adf4
    version: 2
---

# Как оркестратор beta передаёт узкую проверку третьему агенту?

**Запрос.** «Пусть один исполнитель ведёт независимую проверку, а другой только сравнит прочитанное с ожидаемым. Покажи, какое правило сравнения дошло до последнего».

Основной агент alpha ведёт `blue-1`. Он записал `BLUE`, создал `blue-check` и передал работу проверяющему по [сценарию дочерней проверки](02-child-check.md). В данном варианте проверяющий beta разделяет чтение и сравнение. Его `$C` явно связан с `$S`, `blue-check` находится в `executing` revision 3. Слот и план, которые должны измениться при возврате, принадлежат `beta-local`. Формы входа и проверки результата определены в [рабочих YAML beta](../../packages/mocks/beta-work.md). `compare` определён в [реестре beta](../../packages/mocks/beta-skills.md), путь в него открывает [подключение alpha](../../packages/mocks/alpha-skills.md).

```text
Основной агент записи              S  · проект alpha, work blue-1
  Проверяющий-оркестратор         C  · проект alpha, исполнитель beta-local, work blue-check
    Исполнитель сравнения         G  · проект alpha, исполнитель beta-local, часть compare
```

Сессии и реальное распределение обязанностей задают агенты. Таблица из дерева use сама не создаёт этих трёх участников. Если проверяющий выполнит compare в собственной среде, тот же инспектируемый путь будет разрешаться как прежде, а сессии `$G` в журнале не возникнет.

## Передача ограниченного назначения

```bash
flowkit work show beta-local blue-check --state verify-blue --session "$C"
flowkit skill children alpha create-marker.marker.inspect.check --session "$C"
flowkit skill describe alpha create-marker.marker.inspect.check.compare --session "$C"
```

По `children` ожидается один непосредственный ребёнок compare. По `describe` проверяющий узнаёт `expected`, `actual`, выход `matches` и режим `SINGLE`. Теперь он читает файл своим инструментом. В проверочном случае содержимое строго равно `BLUE`. Внешнему исполнителю он передаёт наблюдаемые данные `{expected: BLUE, actual: BLUE}`, рабочий ID `blue-check`, полный путь применения и родительские ключи. Идентификатор вызова describe обозначен `$C_CALL`. Назначение содержит уже прочитанное значение: последнее звено отвечает именно за сравнение. Общее указание «посмотри результаты у родителя» не даёт ему входных данных.

```bash
flowkit session open alpha --parent "$C" --parent-call "$C_CALL" --skill create-marker.marker.inspect.check.compare
flowkit skill instructions alpha create-marker.marker.inspect.check.compare --session "$G"
flowkit instructions pkg:core@0.2.0 'extension.yaml#/context/views/ontology' --session "$G"
flowkit instructions pkg:core@0.2.0 'extension.yaml#/context/views/ontology' --session "$G"
```

Первый вызов нового исполнителя уже доставляет базу исходного проекта и полную инструкцию выбранного применения. Следующий вызов заново запрашивает полный текст без `--pointer`. В каждом из этих ответов исполнитель получает применимые общие инструкции core и пространства, project baseline alpha и правила выбранного владельца. Предметная часть `task` содержит метаданные compare, header его непосредственного фактического родителя `create-marker.marker.inspect.check`, контракт сравнения, правило `SINGLE` и тело compare. Project baseline alpha и локальный стиль `beta-local` приходят в `base`. Полный SKILL.md marker, `MODE-CREATE` из другого header и dashboard работ alpha отсутствуют. Имена более ранних вхождений в адресе и списке источников сохраняются. Они сами не включают авторские инструкции всех предков.

Третий и четвёртый запросы показывают одну и ту же полную онтологию core: `core.note` и шесть определений отношений. Предыдущий lookup не превращает повтор в квитанцию «уже выдано». Оба чтения записаны отдельно с прежней предметной revision. Команда не добавляет предметные определения beta, если они не включены выбранным адресом.

Исполнитель буквального сравнения возвращает оркестратору `matches: true` средствами своей среды. В этой ветви compare выполняет отдельное задание из среды агента без дополнительной доменной work. Оркестратор использует обычное завершение с `{path, actual, matches}`; составное завершение с отчётом проверяет [сценарий восстановления](07-recovery.md). В журнале диагностики нет переданного через харнесс сообщения, пока его данные не использованы в явной команде. Оркестратор записывает в beta фактический `{path, actual, matches}` вызовом `work finish beta-local blue-check --state verify-blue --revision 3 --plan-revision 2 --result-file requests/blue-audit-result.yaml --session "$C"`. Затем основной агент принимает проверенный результат в alpha. Пользователю сообщается проверенное значение и соответствующие номера работ.

**Приёмка.** Дерево `S→C→G` следует связывающим ключам. Во фрагментах full виден ровно ближайший родительский header, сохранено различие `$project.id=alpha` и `$instance.id=beta-local`, повторные запросы онтологии не меняют work. Значимый отказ: передать при открытии `$G` `--parent "$C"`, но call от сессии `$S`. Регистрация по противоречивой паре отклоняется. Ранний возврат `matches` при фактическом `BLUE\n` также недопустим по побайтовому контракту.

## Повторное чтение в подключённом исследовании

В тестовой вики у кодового проекта есть подключение к библиотеке исследований. Родитель объявил формат результата и стиль читательского указателя в договоре этого подключения. Исполнитель прототипа может запросить те же правила после входа, указав полный путь.

```bash
flowkit skill instructions demo-reading-index discuss.investigate.prototype
flowkit skill instructions demo-reading-index discuss.investigate.prototype --pointer /task
flowkit skill brief demo-reading-index discuss.investigate.prototype
```

Команды запускаются из корня вики. В первом ответе исполнитель находит требование вернуть одну точную ссылку отчёта, правило поставить вывод перед опытом и процедуру прототипа. Второй ответ содержит адресуемую часть `task`, третий — краткий контракт. Для проверки конкретных формулировок доступны файлы проекта `project/research-output.md` и `project/research-style.md`. [Карта фактического прогона](../../../../../flowkit-wiki/reports/reading-index/session.md)
