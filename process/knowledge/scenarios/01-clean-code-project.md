# Сценарий 1. Чистый кодовый проект

Один кодовый проект. Codex запущен в его корне. Подключений к другим предметным расширениям нет.

Разбираем поведение FlowKit: какие источники он получает, как собирает применимый контекст и каким ответом передаёт его агенту.

1. **Структура файлов кодового расширения — на ревью.**
2. Экземпляр и объявление источников контекста — не начато.
3. Правила выбора и сборки контекста, порядок инструкций — не начато.
4. Команды, их входы, формат выдачи и уточнение подробностей — не начато.
5. Заполнение конфигурации расширения — не начато; в конце разбора.

Следующую секцию начинаем после одобрения текущей пользователем.

## 1. Структура файлов кодового расширения

Предложение на ревью. Названия скиллов рабочие.

Общая структура: [Расширение](../system/concepts/Расширение.md).

```text
extension/
├── extension.yaml
├── process.yaml
├── ontology.yaml
├── layout.yaml
├── instructions/
│   ├── project.md
│   ├── materials.md
│   ├── types/{idea,concept,architecture,scenario,contract}.md
│   └── placement/{discussions,slices,implementation_review}.md
├── skills/
│   ├── initialize/SKILL.md
│   ├── discuss/SKILL.md
│   ├── architecture/SKILL.md
│   ├── scenarios/SKILL.md
│   ├── roadmap/SKILL.md
│   ├── prepare-slice/SKILL.md
│   ├── execute/SKILL.md
│   └── review/SKILL.md
├── templates/{slice,plan,result}.md
├── instance/
│   ├── instance.yaml
│   ├── project.md
│   ├── state.yaml
│   ├── map.yaml
│   └── roadmaps/{discussions,implementation}.yaml
└── docs/{onboarding,process}.md
```
