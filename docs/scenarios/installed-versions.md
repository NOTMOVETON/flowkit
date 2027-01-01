# Сколько версий расширения может стоять рядом и как удалить лишнюю?

В проекте у расширения одна версия, записанная в `flowkit.yaml`, а на машине рядом могут лежать несколько. Установленная версия никогда не меняется. `flowkit uninstall` убирает её для всех проектов этой машины, но в самих проектах ничего не стирает.

Пример: в проекте `~/wiki` экземпляр `robotics.reading` работает на расширении `reading-list` 1.0.0, установленном из папки.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
flowkit install ~/flowkit/examples/extensions/reading-list
flowkit connect reading-list robotics/reading --description "Что прочитать по робототехнике"
-->

## Одна версия на проект

Одно расширение можно подключить ко многим папкам, и все они работают на одной версии. Установка более новой версии не переключает ни один проект: для этого есть [обновление](upgrade-extension.md). Две версии одного расширения могут стоять рядом ради двух проектов.

Установить другие файлы под тем же номером версии нельзя:

<!-- run: fails -->
```sh
cp -r ~/flowkit/examples/extensions/reading-list ~/reading-list
sed -i 's/^description: .*/description: Another text/' ~/reading-list/extension.yaml
flowkit install ~/reading-list
```

<!-- output -->
```
error:
  code: version_conflict
  message: reading-list@1.0.0 is already installed with other content. Publish a new version or uninstall it first.
...
```

Дайте изменённому расширению новый номер. Повторная установка тех же самых файлов отвечает `status: unchanged` и чинит повреждённую копию.

## Удаление

`uninstall` не спрашивает, какие проекты пользуются версией:

<!-- run -->
```sh
flowkit uninstall reading-list
flowkit status
```

<!-- output -->
```
Remove this extension for all your projects; those that use it will report it as missing:
  extension: reading-list@1.0.0
  source: /home/you/flowkit/examples/extensions/reading-list

Type yes to go on: yes
extension: reading-list@1.0.0
installed: false
...
broken:
- address: robotics.reading
  path: robotics/reading
  extension: reading-list
  reason:
    code: extension_not_installed
    message: 'reading-list@1.0.0 is not installed on this machine. A person can run: flowkit sync'
...
```

В папке ничего не тронуто: заметки, карта, состояние и местные правила на месте. Отключён только этот экземпляр, а `robotics` работает дальше. Экземпляр вернётся, если снова установить эту версию или выполнить `flowkit sync`: он берёт записанный источник. Когда установлено несколько версий, назовите одну: `flowkit uninstall reading-list@1.0.0`.

Чтобы убрать из проекта сам экземпляр, [отключите его](disconnect-instance.md).
