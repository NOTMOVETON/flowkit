# Итог сессии · макет

```text
Сессия 756856a24ecd439890542dfc5b4263d5 (alpha)
├── 88469b70ce8e4c429f49d7d5c0ca68be · /home/dmitriy/.local/bin/flowkit --format yaml session open alpha --context
├── c1929b4ced4a4432871cd03715c03188 · /home/dmitriy/.local/bin/flowkit --format yaml roadmap next alpha release --session 756856a24ecd439890542dfc5b4263d5
├── 9658f244d7094a23a4934e63f5f2e7d1 · /home/dmitriy/.local/bin/flowkit --format yaml skill instructions alpha create-marker.marker --session 756856a24ecd439890542dfc5b4263d5
├── 41c739fe9ca44c88ba7728dbb20e888a · /home/dmitriy/.local/bin/flowkit --format yaml skill instructions alpha create-marker.marker.prepare --pointer /task --session 756856a24ecd439890542dfc5b4263d5
├── 25e1832462e740b2b6bcd94d619730a9 · /home/dmitriy/.local/bin/flowkit --format yaml work create alpha --workflow create-marker --skill create-marker --input-file blue.yaml --state mark-blue --revision 1 --id blue-1 --plan release --item blue --plan-revision 1 --session 756856a24ecd439890542dfc5b4263d5
├── d7f5271d84c44c10a6ec9d8287ac1058 · /home/dmitriy/.local/bin/flowkit --format yaml work show alpha blue-1 --state mark-blue --session 756856a24ecd439890542dfc5b4263d5
├── a025769167fc4b9f87ac749ea358c449 · /home/dmitriy/.local/bin/flowkit --format yaml work instructions alpha blue-1 --state mark-blue --session 756856a24ecd439890542dfc5b4263d5
├── 4a6d076866844179a855d755be5329bb · /home/dmitriy/.local/bin/flowkit --format yaml work begin alpha blue-1 --state mark-blue --revision 2 --plan-revision 2 --session 756856a24ecd439890542dfc5b4263d5
├── b2df349faa3d41439fdd28471f07d119 · /home/dmitriy/.local/bin/flowkit --format yaml skill brief alpha create-marker.marker.inspect.check --session 756856a24ecd439890542dfc5b4263d5
│   └── c0251f4c4dcf4cb595e82e200ac61cef · /home/dmitriy/.local/bin/flowkit --format yaml work create beta-local --workflow verify-marker --project alpha --skill create-marker.marker.inspect.check --input-file blue-audit.yaml --state verify-blue --revision 1 --id blue-audit-1 --plan checks --item blue --plan-revision 1 --parent-call b2df349faa3d41439fdd28471f07d119 --session 756856a24ecd439890542dfc5b4263d5
│       └── Сессия 6f8f72f97d84422681fe9e734a8c12a4 (alpha)
│           ├── bfcf55f35c324f27abe69425f5008b31 · /home/dmitriy/.local/bin/flowkit --format yaml session open alpha --parent 756856a24ecd439890542dfc5b4263d5 --parent-call c0251f4c4dcf4cb595e82e200ac61cef
│           ├── 9b35999010ee48cc91c1ad2f3e97a53d · /home/dmitriy/.local/bin/flowkit --format yaml work show beta-local blue-audit-1 --session 6f8f72f97d84422681fe9e734a8c12a4
│           ├── 99a5950ae49a4b778804f1dc9c381009 · /home/dmitriy/.local/bin/flowkit --format yaml work instructions beta-local blue-audit-1 --state verify-blue --session 6f8f72f97d84422681fe9e734a8c12a4
│           ├── eec328b7fd29426a9ed3d538048e9553 · /home/dmitriy/.local/bin/flowkit --format yaml work begin beta-local blue-audit-1 --state verify-blue --revision 2 --plan-revision 2 --session 6f8f72f97d84422681fe9e734a8c12a4
│           ├── c678d396f9984272a2020f49b33a7471 · /home/dmitriy/.local/bin/flowkit --format yaml skill brief alpha create-marker.marker.inspect.check.compare --session 6f8f72f97d84422681fe9e734a8c12a4
│           │   ├── Сессия 002b07b6b72340d59e65e79de0bdaf40 (alpha)
│           │   │   ├── 82ebcb0df8b9413ba9374a37a4def9bc · /home/dmitriy/.local/bin/flowkit --format yaml session open alpha --parent 6f8f72f97d84422681fe9e734a8c12a4 --parent-call c678d396f9984272a2020f49b33a7471
│           │   │   ├── f56cee3b026a42c1a1139a49b8fb3247 · /home/dmitriy/.local/bin/flowkit --format yaml work show beta-local blue-audit-1 --session 002b07b6b72340d59e65e79de0bdaf40
│           │   │   └── c5595eac1fcf4423a3dffd8a81c4a666 · /home/dmitriy/.local/bin/flowkit --format yaml skill instructions alpha create-marker.marker.inspect.check.compare --session 002b07b6b72340d59e65e79de0bdaf40
│           │   └── 8f1443bd8ab64a3ebb476e332fef3bcb · /home/dmitriy/.local/bin/flowkit --format yaml work finish beta-local blue-audit-1 --state verify-blue --revision 3 --plan-revision 2 --result-file blue-audit-live-result.yaml --publish-file blue-audit-live-publication.yaml --request-id blue-audit-1-finish-live --parent-call c678d396f9984272a2020f49b33a7471 --session 6f8f72f97d84422681fe9e734a8c12a4
│           ├── 3296f8e528274cfbacc95b26ca86e9b9 · /home/dmitriy/.local/bin/flowkit --format yaml placement context beta-local --role reports --type core.note@0.2.0 --session 6f8f72f97d84422681fe9e734a8c12a4
│           ├── 25c0fb2cedfe44309229d00bdf50562c · /home/dmitriy/.local/bin/flowkit --format yaml placement context beta-local --role audits --type mock-beta.audit@0.2.0 --session 6f8f72f97d84422681fe9e734a8c12a4
│           └── 82d7e70b17624e729f4f14cb46dbf709 · /home/dmitriy/.local/bin/flowkit --format yaml read beta-local c204126f-7115-4189-b2c0-584bb8eb7f9e@1 --session 6f8f72f97d84422681fe9e734a8c12a4
├── 6416c090b16f4bad9a68780b52ad4212 · /home/dmitriy/.local/bin/flowkit --format yaml read beta-local c204126f-7115-4189-b2c0-584bb8eb7f9e@1 --session 756856a24ecd439890542dfc5b4263d5
│   └── ebedb678e00c44239ca4a163a4d3d7dc · /home/dmitriy/.local/bin/flowkit --format yaml work finish alpha blue-1 --state mark-blue --revision 3 --plan-revision 2 --result-file accepted.yaml --parent-call 6416c090b16f4bad9a68780b52ad4212 --session 756856a24ecd439890542dfc5b4263d5
├── 98a598a5069b4c768d341de1863c4653 · /home/dmitriy/.local/bin/flowkit --format yaml work show alpha blue-1 --state mark-blue --session 756856a24ecd439890542dfc5b4263d5
└── abe758e018a942168436d51a9995bc32 · /home/dmitriy/.local/bin/flowkit --format yaml roadmap next alpha release --session 756856a24ecd439890542dfc5b4263d5
```
