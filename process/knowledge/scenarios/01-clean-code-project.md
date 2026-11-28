# Сценарий 1. Чистый кодовый проект

Один проект. Codex запущен в его корне. Подключений к сторонним расширениям нет.

1. **Структура файлов кодового расширения — на ревью.**
2. Экземпляр и рабочие файлы проекта — не начато.
3. Стартовые инструкции Codex — не начато.
4. Команды FlowKit, их входы и ответы — не начато.

## 1. Структура файлов кодового расширения

За основу взята структура `code-process@0.1.4`. В фигурных скобках перечислены отдельные файлы.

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
│   ├── code-next/SKILL.md
│   ├── code-onboard/SKILL.md
│   ├── code-roadmap/SKILL.md
│   ├── code-discuss/SKILL.md
│   ├── code-architecture/SKILL.md
│   ├── code-prepare/SKILL.md
│   ├── code-execute/SKILL.md
│   └── code-review/SKILL.md
├── templates/{slice,plan,result}.md
├── instance/
│   ├── instance.yaml
│   ├── project.md
│   ├── state.yaml
│   ├── map.yaml
│   └── roadmaps/{discussions,implementation}.yaml
└── docs/{onboarding,process}.md
```

[Исходный пакет](../../../../flowkit-code/extension/) · [Общая структура расширения](../system/concepts/Расширение.md)
