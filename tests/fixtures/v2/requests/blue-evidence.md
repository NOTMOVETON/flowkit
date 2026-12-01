---
type: mock-alpha.evidence@0.2.0                     # Выбирает предметную схему свидетельства.
attributes:                                        # Содержит типизированные сведения результата.
  path: /tmp/flowkit-fixture-blue.txt                # Совпадает с сохранённым work.result.
  actual: BLUE                                     # Фиксирует принятые байты.
  verified: true                                   # Сохраняет факт проверки.
relations:                                         # Описывает точные ссылки и их семантику.
  - relation: mock-alpha.checked_by@0.2.0            # Ссылается на принятую проверку.
    target: {kind: note, id: AUDIT_ID, version: 1}  # Закрепляет реальную редакцию из связанного экземпляра.
---
# Подтверждение записи BLUE

Работа `blue-1` записала BLUE по пути `/tmp/flowkit-fixture-blue.txt`. Прикреплённая редакция независимой проверки подтверждает совпадение.
