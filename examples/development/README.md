# Правило и пример расходятся. Нужно ли менять код?

`development@0.1.1` ведёт документацию и код в одном проекте, но разделяет обсуждение и поставку. В `cards` поставка требует ревью. В `manual` работу начали с руководства: обсуждение заменено местной процедурой. Поставка остаётся доступна по отдельному поручению. Сравните два `instance.yaml` с [общими правилами](extension/extension.yaml).

## Запуск в отдельной копии

Нужен FlowKit 0.5.0 с `core@0.3.8`. Из каталога этого README скопируйте две рабочие папки. `seed` — готовые архивные редакции для восстановления демонстрационной истории. В рабочем Markdown нет системной шапки. Пример не меняет действующие проекты.

```bash
demo="$(mktemp -d)"
cp -R cards manual "$demo/"
flowkit init "$demo/workspace"
fk() { flowkit --workspace "$demo/workspace" "$@"; }
fk install extension
fk register "$demo/cards"
fk register "$demo/manual"
fk material restore cards --archive "$PWD/seed" --map-revision 3
fk material restore manual --archive "$PWD/seed" --map-revision 1
fk session open cards --context
fk processes cards discuss
fk processes manual
```

Сохраните ключ открытой сессии в переменной `SESSION`. В обоих проектах можно начать с документации или с кода без смены настроек. Для передачи шага другому исполнителю достаточно `fk skill brief cards clarify-rule`. Исполнитель читает `fk skill instructions cards clarify-rule`. Вход не загружает все процедуры.

## Сначала найти расхождение

Запрос: «Уточни, можно ли сохранять черновик карточки без ссылки на книгу. После решения обнови только контракт и пример. Код не трогай».

```bash
fk material find cards 'ссылк' --session "$SESSION"
fk material impact cards docs/card.md --session "$SESSION"
```

В `docs/card.md` контракт `@2` требует ссылку при любом сохранении. В `examples/draft.md` сценарий `@1` показывает успешное сохранение без ссылки и опирается на контракт `@1`. Проблема в разных правилах для одного случая, а не в возрасте ссылки. Предложите владельцу решение: «Разрешить сохранить черновик без ссылки, но требовать её при публикации?» До решения не правьте файлы.

## После подтверждения изменить две заметки

```bash
fk material open cards docs/card.md --session "$SESSION"
# Если нет внешних правок, отредактируйте $demo/cards/docs/card.md.
fk material save cards docs/card.md --session "$SESSION"
fk material open cards examples/draft.md --session "$SESSION"
# Обновите $demo/cards/examples/draft.md и подготовьте связи примера.
fk material save cards examples/draft.md --metadata-file "$demo/links.yaml" --session "$SESSION"
```

В контракте зафиксируйте оба условия. В примере покажите успешное сохранение черновика и отказ при попытке его опубликовать. В `links.yaml` передайте список связей примера с точной целью из первого `save`. Для неизменённого исходного набора после правки контракта он выглядит так:

```yaml
relations:
  - relation: core.illustrates@0.3.0
    target: {kind: note, id: 39bfb34d-07b6-4b79-a128-49fa2aacd1de, version: 3}
```

Если `open` показывает чужую правку, остановитесь, покажите разницу и уточните, что с ней делать. В обычном случае `save` сам ведёт версию и карту. `material impact` помогает проверить новую цель связи. В работе `talk` сохраните точные ссылки и проверенные случаи. Это проверка документов, а не приложения. Для изменения кода потребуется отдельное поручение по `deliver`.
