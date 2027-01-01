# Как вернуться на старую версию расширения?

Командой `flowkit upgrade <id> --to <version>`: она принимает любую установленную версию, в том числе старую. Возврат проверяется так же, как обновление, и старая версия должна суметь прочитать нынешнее состояние. Сразу после обновления проще всего вернуться через git.

Пример: проект обновили с `reading-list` 1.0.0 на 1.1.0, а та добавила в очередь поле `kind`.

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect reading-list reading --description "Что прочитать"
flowkit set reading queue.dds title="DDS" status=waiting
cp -r ~/flowkit/examples/extensions/reading-list ~/reading-list-1.1
sed -i 's/^version: .*/version: 1.1.0/' ~/reading-list-1.1/extension.yaml
printf '  kind: {type: string, enum: [paper, page], description: Where it is published}\n' >> ~/reading-list-1.1/contracts/queue-item.yaml
flowkit install ~/reading-list-1.1
flowkit upgrade reading-list
flowkit set reading queue.dds kind=paper
-->

<!-- run: fails -->
```sh
flowkit upgrade reading-list --to 1.0.0
```

<!-- output -->
```
error:
  code: upgrade_failed
  message: 'The project was not changed. reading cannot move to reading-list@1.0.0: queue.dds: Additional properties are not allowed (''kind'' was unexpected)'
...
```

Возврат — такое же обновление: версия, на которую переходят, должна прочитать состояние, а преобразует его, только если сама несёт такую операцию. 1.0.0 не знает поля `kind`.

Два способа:

- через git восстановить `flowkit.yaml` и папку состояния;
- убрать то, чего старая версия не читает (здесь `flowkit set reading queue.dds kind=` для каждой записи), и повторить команду.

## Что ещё может ответить upgrade

Без `--to` команда берёт самую новую установленную версию и сама назад не возвращается. Если проект уже на ней, ответ — `status: unchanged`. Другие отказы:

| Код ошибки | Что значит | Что делать |
|---|---|---|
| `extension_not_installed` | версии из `--to` нет на этой машине | `flowkit install <source>` |
| `extension_not_declared` | `flowkit.yaml` не называет это расширение | проверить id командой `flowkit extensions` |
| `invalid_request` | проект берёт расширение [из папки](try-extension-folder.md), у которой нет версии | править папку: обновлять нечего |
| `upgrade_failed` с `code_not_approved` | код, который преобразует состояние, не разрешён на этой машине | `flowkit approve <id>@<version>`, затем снова `upgrade` |

Гарантии команды — в [обновлении расширений](../contracts/upgrading-extensions.md), обычный ход — в [переходе на новую версию](upgrade-extension.md).
