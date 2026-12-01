# Устройство `flowkit-dev`

[README](../README.md) ведёт к опубликованным концепциям, контрактам и архитектуре. [Карта экземпляра](map.yaml) указывает текущие файлы, их роли и точные редакции. Историческая копия каждой сохранённой редакции находится в `archive/ID/vN/` в корне workspace.

Рабочий слот обсуждения находится в `process/work/states/discussion.yaml`, слот поставки — в `process/work/states/slice.yaml`. Списки тем `talk` и этапов реализации `ship` находятся в `process/roadmaps/`. Задания, планы, кандидаты и оценки размещаются в отдельных предметных ролях под `process/work/`.

```bash
flowkit work list flowkit-dev
flowkit roadmap next flowkit-dev talk
flowkit roadmap next flowkit-dev ship
```

[Восстановление экземпляра из Git](history/README.md) описывает установку пакетов и сохранённого индекса.
