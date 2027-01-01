# Как перейти с рабочей папки расширения на установленную версию и обратно?

Отключите все экземпляры расширения, установите его (или возьмите папку) и подключите снова: папки экземпляров сохраняют заметки и состояние. Проект пользуется расширением только одним способом за раз: из одной папки или как одной установленной версией.

Пример: расширение `minimal` подключено из папки `naming`, а `signature` — из `sigs`.

<!-- setup
mkdir ~/wiki && cd ~/wiki
flowkit init --description "Личная вики"
cp -r ~/flowkit/examples/extensions/minimal naming
flowkit connect ./naming names
cp -r ~/flowkit/examples/extensions/signature sigs
flowkit connect ./sigs signed
-->

<!-- run -->
```sh
flowkit disconnect signed
flowkit disconnect names
flowkit install ./naming
flowkit connect minimal names
cat flowkit.yaml
```

<!-- output -->
```
...
reconnected: true
...
format: 2
description: Личная вики
extensions:
  minimal:
    version: 1.0.0
    source: naming
    digest: <digest>
instances:
  - names
```

Подключение, которое смешало бы два способа, отклоняется:

<!-- run: fails -->
```sh
flowkit connect ./naming other
```

<!-- output -->
```
error:
  code: extension_mismatch
  message: The project already uses minimal@1.0.0. All instances of an extension share one version.
...
```

Когда экземпляров много, проще поправить запись расширения в [`flowkit.yaml`](../contracts/flowkit-yaml-extensions.md): заменить `version`, `source` и `digest` на `path: naming` или наоборот. `flowkit upgrade` этого не делает: у рабочей папки нет постоянной версии, и он отказывает с `invalid_request`.

Проект, который называет папку, несёт эту строку в git. На другой машине папка должна быть на месте, а если в ней есть код или она вне проекта, разрешить её надо заново: [перенос на другую машину](open-project-elsewhere.md).

Про сам рабочий режим — [как попробовать расширение из папки](try-extension-folder.md).
