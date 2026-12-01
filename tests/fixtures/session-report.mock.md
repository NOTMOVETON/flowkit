# Итог сессии · макет

```text
Основной агент · alpha
├── flowkit session open alpha --context → сессия S
├── flowkit work show alpha blue-1 --session S
├── flowkit skill brief alpha create-marker.marker.inspect.check --session S → вызов A
│   └── Подагент проверки
│       ├── flowkit session open alpha --parent S --parent-call A → сессия B
│       ├── flowkit work instructions beta-local blue-audit-1 --session B
│       ├── flowkit skill brief alpha create-marker.marker.inspect.check.compare --session B → вызов B1
│       │   └── Подагент чтения
│       │       ├── flowkit session open alpha --parent B --parent-call B1 → сессия C
│       │       ├── flowkit work show beta-local blue-audit-1 --session C
│       │       └── flowkit skill instructions alpha create-marker.marker.inspect.check.compare --session C
│       └── flowkit work show beta-local blue-audit-1 --session B
└── flowkit roadmap next alpha release --session S
```
