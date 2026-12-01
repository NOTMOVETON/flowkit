# Итог сессии · макет

```text
Сессия 756856a24ecd439890542dfc5b4263d5 (alpha)
├── flowkit --format yaml session open alpha --context
├── flowkit --format yaml roadmap next alpha release --session 756856a24ecd439890542dfc5b4263d5
├── flowkit --format yaml skill instructions alpha create-marker.marker --session 756856a24ecd439890542dfc5b4263d5
├── flowkit --format yaml skill instructions alpha create-marker.marker.prepare --pointer /task --session 756856a24ecd439890542dfc5b4263d5
├── flowkit --format yaml work create alpha --workflow create-marker --skill create-marker --input-file blue.yaml --state mark-blue --revision 1 --id blue-1 --plan release --item blue --plan-revision 1 --session 756856a24ecd439890542dfc5b4263d5
├── flowkit --format yaml work show alpha blue-1 --state mark-blue --session 756856a24ecd439890542dfc5b4263d5
├── flowkit --format yaml work instructions alpha blue-1 --state mark-blue --session 756856a24ecd439890542dfc5b4263d5
├── flowkit --format yaml work begin alpha blue-1 --state mark-blue --revision 2 --plan-revision 2 --session 756856a24ecd439890542dfc5b4263d5
├── flowkit --format yaml skill brief alpha create-marker.marker.inspect.check --session 756856a24ecd439890542dfc5b4263d5
│   └── flowkit --format yaml work create beta-local --workflow verify-marker --project alpha --skill create-marker.marker.inspect.check --input-file blue-audit.yaml --state verify-blue --revision 1 --id blue-audit-1 --plan checks --item blue --plan-revision 1 --session 756856a24ecd439890542dfc5b4263d5
│       └── Сессия 6f8f72f97d84422681fe9e734a8c12a4 (alpha)
│           ├── flowkit --format yaml session open alpha --parent 756856a24ecd439890542dfc5b4263d5
│           ├── flowkit --format yaml work show beta-local blue-audit-1 --session 6f8f72f97d84422681fe9e734a8c12a4
│           ├── flowkit --format yaml work instructions beta-local blue-audit-1 --state verify-blue --session 6f8f72f97d84422681fe9e734a8c12a4
│           ├── flowkit --format yaml work begin beta-local blue-audit-1 --state verify-blue --revision 2 --plan-revision 2 --session 6f8f72f97d84422681fe9e734a8c12a4
│           ├── flowkit --format yaml skill brief alpha create-marker.marker.inspect.check.compare --session 6f8f72f97d84422681fe9e734a8c12a4
│           │   ├── Сессия 002b07b6b72340d59e65e79de0bdaf40 (alpha)
│           │   │   ├── flowkit --format yaml session open alpha --parent 6f8f72f97d84422681fe9e734a8c12a4
│           │   │   ├── flowkit --format yaml work show beta-local blue-audit-1 --session 002b07b6b72340d59e65e79de0bdaf40
│           │   │   └── flowkit --format yaml skill instructions alpha create-marker.marker.inspect.check.compare --session 002b07b6b72340d59e65e79de0bdaf40
│           │   └── flowkit --format yaml work finish beta-local blue-audit-1 --state verify-blue --revision 3 --plan-revision 2 --result-file blue-audit-live-result.yaml --publish-file blue-audit-live-publication.yaml --request-id blue-audit-1-finish-live --session 6f8f72f97d84422681fe9e734a8c12a4
│           ├── flowkit --format yaml placement context beta-local --role reports --type core.note@0.2.0 --session 6f8f72f97d84422681fe9e734a8c12a4
│           ├── flowkit --format yaml placement context beta-local --role audits --type mock-beta.audit@0.2.0 --session 6f8f72f97d84422681fe9e734a8c12a4
│           └── flowkit --format yaml read beta-local c204126f-7115-4189-b2c0-584bb8eb7f9e@1 --session 6f8f72f97d84422681fe9e734a8c12a4
├── flowkit --format yaml read beta-local c204126f-7115-4189-b2c0-584bb8eb7f9e@1 --session 756856a24ecd439890542dfc5b4263d5
│   └── flowkit --format yaml work finish alpha blue-1 --state mark-blue --revision 3 --plan-revision 2 --result-file accepted.yaml --session 756856a24ecd439890542dfc5b4263d5
├── flowkit --format yaml work show alpha blue-1 --state mark-blue --session 756856a24ecd439890542dfc5b4263d5
└── flowkit --format yaml roadmap next alpha release --session 756856a24ecd439890542dfc5b4263d5
```

Связь `--parent-call` показана вложенностью.
