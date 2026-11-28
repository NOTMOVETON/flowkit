# Сценарий 1. Чистый кодовый проект

Один кодовый проект. Codex запущен в его корне. Подключений к другим предметным расширениям нет.

1. **Структура файлов кодового расширения — на ревью.**
2. Смысл и границы скиллов — не начато.
3. Экземпляр и рабочие файлы проекта — не начато.
4. Стартовые инструкции Codex — не начато.
5. Команды FlowKit, их входы и ответы на конкретной задаче — не начато.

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
