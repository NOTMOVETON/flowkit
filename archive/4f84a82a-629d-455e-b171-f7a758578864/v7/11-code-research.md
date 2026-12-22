---
id: 4f84a82a-629d-455e-b171-f7a758578864
version: 7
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
    id: ea101248-c35d-5f51-9a69-4a3642641252
    version: 3
---

# Что получает кодовый агент при подключении research к своему проекту?

**Запрос.** «В том же `my-project` проверь на двух локальных JSON входах, что делает CLI с полем `command`. Сохрани наблюдение и верни точную ссылку отчёта в кодовом проекте, чтобы использовать его в обсуждении архитектуры».

Выполнено в workspace [предыдущего прогона](10-code-discussion.md). `my-project` остаётся корневым экземпляром `code-process@0.2.0`, обсуждение `json-validation` было `proposed`. Для повтора нужен локальный `flowkit-wiki` как источник пакета research и конфигурации библиотеки. В workspace этого примера регистрируются только кодовый проект и исследовательская библиотека; общий корень wiki здесь отсутствует.

## Подключение и видимая разница

Из workspace сохраните зарегистрированный digest кодового экземпляра из ответа его исходной регистрации. В `WIKI` укажите абсолютный путь к локальному checkout `flowkit-wiki`.

```bash
flowkit install "$WIKI/extensions/research"
(cd "$WIKI/instances" && tar --exclude=.agents -cf - research-library) | tar xf -
sed -i '/^parent:/d' research-library/instance.yaml
flowkit register research-library
```

Слейте следующие узлы с существующими `resources` и `context` в `my-project/instance.yaml`:

```yaml
connections:
  research: research-library
dependencies:
- research@0.2.0
resources:
  roles:
    research_reports:
      directory: knowledge/reports
      types: {'research.report@0.2.0': {}}
context:
  views:
    research-handoff:
      assembly: [input, output, style]
      input: {file: project/research-input.md}
      output: {file: project/research-output.md}
      style: {file: project/research-style.md}
```

В `research-input.md` укажите «Используйте только command.py и два локальных JSON входа. Сравните результат при наличии и отсутствии command». В `research-output.md` укажите «Верните точную ссылку отчёта research.report@0.2.0 для роли research_reports». В `research-style.md` укажите «Сначала результат команд, затем ограничение модели».

```bash
flowkit register my-project --expected-config "$DIGEST"
flowkit --format yaml session open my-project --context >research-session.yaml
S=$(sed -n 's/^  session: //p' research-session.yaml)
flowkit skill children my-project discuss --session "$S"
flowkit skill brief my-project discuss.investigate --session "$S"
flowkit skill instructions my-project discuss.investigate --session "$S"
flowkit skill instructions my-project discuss.investigate.prototype --session "$S"
```

К прежним `scenarios` и `architecture` добавилось `discuss.investigate`. Путь разрешается через `pkg:code-process@0.2.0/process.yaml#/skills/discuss/use/investigate` → `connection:research/investigate` → `research-library` → `research@0.2.0`. `brief` сначала просит вопрос, границы источников, критерий и место отчёта, а затем буквально выдаёт три локальных файла `research-handoff` в порядке вход, выход, стиль. `full` начинает с core, цели и стиля `my-project` и метода исследовательского владельца. За ними идут заголовок `investigate`, действующий brief и процедура `skills/investigate/SKILL.md` из research. `prototype` приводит тот же базовый контекст, затем свой контракт опыта с буквальными входами, областью и критерием, правило возврата отдельного наблюдения и тело `skills/prototype/SKILL.md`.

## Одна сессия сохраняет исследование и опыт

Вход `inquiry.yaml`:

```yaml
question: Как ведёт себя CLI при наличии и отсутствии поля command?
scope: Локальные command.py, sample.json и missing.json
criterion: Сравнить stdout или тип исключения двух запусков
sources: [my-project/command.py, sample.json, missing.json]
destination: {instance: my-project, role: research_reports, type: 'research.report@0.2.0'}
```

Для `trial.yaml` возьмите те же `question`, `scope`, `criterion`, `sources`, а вместо `destination` укажите `inputs: {first: sample.json, second: missing.json}`.

```bash
flowkit work create research-library --workflow inquiry --project my-project \
  --skill discuss.investigate --new-state inquiry --id json-inquiry --input-file inquiry.yaml --session "$S"
flowkit work create research-library --workflow trial --project my-project \
  --skill discuss.investigate.prototype --new-state trial --id json-trial --input-file trial.yaml --session "$S"
flowkit work show research-library json-inquiry --session "$S"
flowkit work show research-library json-trial --session "$S"
flowkit work instructions research-library json-inquiry --session "$S"
flowkit work instructions research-library json-trial --session "$S"
flowkit work begin research-library json-inquiry --revision 1 --session "$S"
flowkit work begin research-library json-trial --revision 1 --session "$S"
python my-project/command.py sample.json
if python my-project/command.py missing.json; then exit 1; fi
```

Обе работы созданы `ready` в новых слотах на ревизии 1. В `work show` видны фактические входы, в `work instructions` — закреплённые пути и указанный выше порядок фрагментов. `begin` вернул `gathering` для исследования и `running` для опыта на ревизии 2. У запуска с `sample.json` stdout равен `status`, запуск с `missing.json` завершился `KeyError: 'command'`.

## Из наблюдения получается ссылка, доступная кодовому агенту

```bash
flowkit placement context research-library --role observations --type research.observation@0.2.0 --session "$S"
flowkit --format yaml work finish research-library json-trial --revision 2 \
  --result-file trial-result.yaml --publish-file publish-observation.yaml --session "$S"
flowkit work advance research-library json-inquiry synthesize --revision 2 --input-file evidence.yaml --session "$S"
flowkit placement context my-project --role research_reports --type research.report@0.2.0 --session "$S"
flowkit --format yaml place my-project research-report.md --to knowledge/reports/json-cli.md \
  --role research_reports --type research.report@0.2.0 --map-revision "$REPORT_MAP_REV" --session "$S"
flowkit work finish research-library json-inquiry --revision 3 --result-file report-result.yaml --session "$S"
flowkit read my-project "$REPORT@1" --session "$S"
flowkit graph my-project "$REPORT@1" --direction outgoing --session "$S"
```

`trial-result.yaml` содержит `actual: Первый запуск печатает status, второй завершается с KeyError для command.`, `limitations: [Два локальных входа]`, `method` с двумя командами Python. Файл `observation.md` содержит `attributes: {origin: model}` и `relations: []` во front matter, один вопрос и фактический вывод. В `publish-observation.yaml` укажите абсолютный `draft`, `to: materials/observations/json-cli.md`, `role: observations`, `type: research.observation@0.2.0`, `expected_map_revision` из первого `placement context`, `result_field: observation`. Ответ возвращает `observed`, ревизию 3 и точную ссылку наблюдения. В прогоне это `495b7335-fac5-4dfd-bb4d-643ff020229b@1`.

В `evidence.yaml` укажите `limitations: [Два локальных входа]` и `observations: [{kind: note, id: ID_наблюдения, version: 1}]`. Черновик `research-report.md` с тем же выводом и границей опыта содержит `attributes: {evidence_origin: model}` и `relations` с `core.based_on@0.2.0` на наблюдение. `REPORT_MAP_REV` берётся из второго `placement context`, `REPORT` — из результата `place`. В `report-result.yaml` укажите `answer` с фактическим выводом, `limitations: [Два локальных входа]` и `report: {kind: note, id: ID_отчёта, version: 1}`.

Итог `json-inquiry · reported · revision 4`. Кодовый проект прочитал `2832276b-ad27-4b87-9b58-b23cb87df3ff@1`. Граф вернул точную связь отчёта `my-project` с наблюдением `research-library`, обе редакции `@1`. Прогон записан в сессии `7959c270114b41e5bde7222ed54d941a`. Ссылка пригодна как точное основание дальнейшего обсуждения. Архитектурное предложение `json-validation` в этом прогоне осталось `proposed`. [Вариант с общей wiki и тремя проектами](05-wiki-projects.md).

[Конфигурация исследовательской библиотеки](../../../../../flowkit-wiki/instances/research-library/instance.yaml) · [Современный пример подключения](https://github.com/NOTMOVETON/flowkit/blob/d3edb03/examples/architecture/README.md).

## Как воспроизвести прогон

Из корня FlowKit выполните `uv run --offline --locked python tests/replay_code_research.py`. Нужны локальные пакеты `code-process@0.2.0` и `research@0.2.0`. Программа создаёт отдельный workspace, воспроизводит оба последовательных сценария и печатает каталог с исходными входами, журналом `commands.log` и полным отчётом подключённого исследования `research-report.trace.md`. [Программа воспроизведения](../../../../tests/replay_code_research.py)
