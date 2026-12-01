# FlowKit

FlowKit — локальная CLI для нескольких проектов и параллельных агентских процессов на одном компьютере. Через неё агент получает назначение, инструкции, контракты, материалы и состояние проекта. Агентская среда выполняет внешнюю работу и управляет исполнителями.

Начните с [карты продукта](process/knowledge/system/concepts/FlowKit.md). Она связывает понятия, смысловые и технические контракты, архитектуру, пакеты, исследования и сквозные сценарии. [Статус реализации](docs/implementation-status.md) показывает, какие возможности подтверждены действующей программой и какие описаны для следующей поставки.

| Задача | Точка входа |
|---|---|
| Понять, что получает агент и как выбирает следующий шаг | [Ответы агенту](process/knowledge/system/contracts/Agent%20responses.md) |
| Разобраться в пакете, сессии, работе, выборе навыка или версии материала | [Карта понятий](process/knowledge/concepts/index.md) |
| Сверить точное правило конфигурации целевой модели | [Технические контракты](process/knowledge/contracts/technical/00-index.md) |
| Выбрать предметный процесс | [Core, wiki, research и code-process](process/knowledge/packages/index.md) |
| Проверить происхождение решения и направление связи | [Исследования](process/knowledge/research/index.md) и [версионная карта](process/map.yaml) |

## Installation

FlowKit requires Python 3.10 or later. The walkthroughs use Bash on Linux. Start from a local clone of the repository.

```bash
git clone https://github.com/NOTMOVETON/flowkit.git
cd flowkit
```

Run the setup commands from the root of your local checkout. With uv, run `uv sync` and invoke the CLI with `uv run flowkit`. To run the commands below without a prefix, activate the environment in Bash.

```bash
uv sync
source .venv/bin/activate
flowkit --help
```

To install with pip in a virtual environment, run the following commands.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
flowkit --help
```

To make the CLI available from any directory, install it as a standalone tool from the checkout root.

```bash
uv tool install .
uv tool update-shell
```

Open a new shell after updating `PATH`. The walkthrough commands use files from your checkout, so run them from its root.

## Действующая версия

Из корня checkout после установки можно выполнить короткую локальную проверку прежней модели в отдельной временной рабочей области.

```bash
demo="$(mktemp -d)"
flowkit init "$demo"
fk() { flowkit --workspace "$demo" "$@"; }
fk install examples/prototyping/extension
fk create prototyping@0.1.1 retry-demo "$demo/retry-demo"
fk context retry-demo
```

Контекст показывает навыки и состояние нового экземпляра. [Пример Portal](examples/README.md) проводит через более длинную цепочку, включая делегирование и публикацию результата. Для установленной версии используйте [справочник CLI](docs/cli.md), [справочник расширений](docs/extension.md) и [форматы рабочих областей](docs/workspace.md). Целевые команды для нового устройства описаны в [отдельном справочнике](docs/reference/commands.md).

## Development

From the repository root, run the tests in the locked environment and build the packages.

```bash
uv sync --locked
uv run pytest -q
uv build
```

The tests use temporary workspaces. The `dist/` directory contains an installable wheel and a source archive with documentation, examples, and tests.
