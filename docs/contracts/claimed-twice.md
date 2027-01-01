# Что делать, если один файл записан в двух картах?

Файл принадлежит самому внутреннему подключённому экземпляру вокруг него. Но другая карта может всё ещё называть его, например после того, как git слил ветку, где эта папка ещё не была экземпляром. То же случается, когда файл записан только во внешней карте. FlowKit сам не выбирает между записями: он показывает `claimed_twice` с командой, которая соединит их. Эту запись показывают [`problems`](problems.md) и `check` у каждого затронутого экземпляра.

```mermaid
flowchart LR
    m1["map.yaml внешнего:<br/>запись о файле"] --> f["Файл"]
    m2["map.yaml внутреннего:<br/>владелец файла"] --> f
    m1 -. "register --moved-from" .-> m2
```

<!-- setup
mkdir ~/wiki && cd ~/wiki && git init -q
flowkit init --description "Личная вики"
flowkit connect core robotics --description "Робототехника"
mkdir -p robotics/черновики
echo "Сначала замеры." > robotics/черновики/план.md
flowkit register robotics черновики/план.md
-->
<!-- run -->
```sh
cp robotics/map.yaml ~/before.yaml
flowkit connect core robotics/черновики --name drafts
cp ~/before.yaml robotics/map.yaml
flowkit problems robotics.drafts
```

<!-- output -->
```
  claimed_twice:
  - path: robotics/черновики/план.md
    belongs_to: robotics.drafts
    claimed_by:
    - robotics:план
    - robotics.drafts:план
    resolve:
    - register robotics.drafts план.md --moved-from robotics:план
```

`path` указан относительно проекта. В `resolve` — по команде на каждую карту, где файла быть не должно. Команда соединяет две записи: заметка сохраняет имя, данное ей владельцем файла, ссылки обеих и более позднюю редакцию, и все ссылки на другое имя следуют за ней. Заодно файл регистрируется, так что правка в нём даёт следующую редакцию.

<!-- run -->
```sh
flowkit register robotics.drafts план.md --moved-from robotics:план
flowkit problems robotics.drafts
```

<!-- output -->
```
instance: robotics.drafts
crossed:
- from: robotics:план
  to: robotics.drafts:план
  path: robotics/черновики/план.md
...
```

Если оба экземпляра хранят старую редакцию с одним номером и разными текстами, команда отказывает с `version_conflict` и ничего не меняет. Уберите в одном из них ссылки, закрепляющие эту редакцию (это удалит его копию), и повторите.
