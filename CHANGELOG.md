# Changelog · История изменений

## Unreleased

## 1.1.1 — 2026-12-31

- **Fixed:** the exporter stops at once on `docker stop` or `podman stop`; before, the container waited 10 seconds and was killed · **Исправлено:** экспортер сразу завершается по `docker stop` и `podman stop`; раньше контейнер ждал 10 секунд, и его убивали.
- README: a diagram, a terminal, alert rules, screenshots of the world save and mods, one row of badges; no code changes · README: схема, терминал, правила алертов, снимки сейва мира и модов, один ряд бейджей; код не менялся.
- The base image is Python 3.15 (it was 3.13) · Базовый образ - Python 3.15 (был 3.13).
- `SECURITY.md`: how to report a vulnerability. Dependabot keeps the GitHub Actions and the base image up to date · `SECURITY.md`: как сообщить об уязвимости. Dependabot обновляет GitHub Actions и базовый образ.
- README: the English and Russian parts have the same content, no comments inside code blocks · README: английская и русская части одинаковы по содержанию, в блоках кода нет комментариев.
- Comments in the code are in English and Russian · Комментарии в коде на английском и русском.

## 1.1.0 — 2026-12-24

### 🇬🇧 English

- **Fixed:** some console lines start with a color code (`ESC[37m`). Such lines were skipped, so "Game server connected" was lost and `valheim_steam_connected` stayed 0 while the server was connected to Steam.
- **New, optional:** `--worlds` reads the last finished world save (`_main.N.db2`): the day of the world, defeated bosses, global keys, the size of the save (`valheim_world_day`, `valheim_world_boss_defeated`, `valheim_world_bosses_defeated`, `valheim_world_global_key`, `valheim_world_save_bytes`, ...).
- **New, optional:** `--bepinex` for modded servers: loaded plugins, errors and exceptions in `LogOutput.log`, the start time of BepInEx, installed Thunderstore packages (`valheim_mods_*`, `valheim_mod_*`), and the lines of the Dedicated Simulation mod: server FPS, frame time, full send queues by player (`valheim_ds_*`).
- **New:** with `--bepinex` the exporter asks thunderstore.io every 6 hours for new versions of the installed packages (`valheim_mod_update_available`). Nothing is updated. Thunderstore sees the IP address of the server, the full list of installed packages and the version of the exporter. `CHECK_UPDATES=0` turns it off.
- Only lines of the Dedicated Simulation mod itself are read (`[Info   :Sarkastic.gg Dedicated Simulation] ...`), so chat in the log can't invent lag. At most 100 players and 64 characters of a nickname, old lines leave the memory after 15 minutes; 50 sources of errors, the rest are `other`.
- The examples hide `BepInEx/config` from the exporter with `tmpfs`: configs of mods can have passwords.
- **New:** `valheim_exporter_info{version}`.
- Dashboards: the day of the world, bosses and the size of the save in the **World** row; a folded **Mods (BepInEx)** row.
- Alerts: `ValheimModsNotLoaded`, `ValheimModUpdateAvailable`.
- The demo has a world save, two invented mods and Dedicated Simulation lines.

Without `--worlds` and `--bepinex` the exporter works and shows the same as 1.0.0, plus the fix above.

### 🇷🇺 Русский

- **Исправлено:** часть строк консоли начинается с цветового кода (`ESC[37m`). Такие строки пропускались: терялась «Game server connected», и `valheim_steam_connected` оставался 0 при живой связи со Steam.
- **Новое, по желанию:** `--worlds` читает последний законченный сейв мира (`_main.N.db2`): день мира, побеждённые боссы, глобальные ключи, размер сейва.
- **Новое, по желанию:** `--bepinex` для серверов с модами: загруженные плагины, ошибки и исключения в `LogOutput.log`, время старта BepInEx, установленные пакеты Thunderstore, строки мода Dedicated Simulation: FPS сервера, время кадра, забитые очереди отправки по игрокам.
- **Новое:** с `--bepinex` экспортер раз в 6 часов спрашивает thunderstore.io о новых версиях установленных пакетов. Сам ничего не обновляет. Thunderstore видит IP-адрес сервера, полный список установленных пакетов и версию экспортера. `CHECK_UPDATES=0` выключает проверку.
- Читаются только строки самого мода Dedicated Simulation (`[Info   :Sarkastic.gg Dedicated Simulation] ...`), поэтому чат в логе не может выдумать лаги. Не больше 100 игроков и 64 знаков ника, старые строки уходят из памяти через 15 минут; 50 источников ошибок, остальные — `other`.
- Примеры прячут от экспортера `BepInEx/config` через `tmpfs`: в конфигах модов бывают пароли.
- **Новое:** `valheim_exporter_info{version}`.
- Дашборды: день мира, боссы и размер сейва в ряду **Мир**; свёрнутый ряд **Моды (BepInEx)**.
- Алерты: `ValheimModsNotLoaded`, `ValheimModUpdateAvailable`.
- В демо есть сейв мира, два выдуманных мода и строки Dedicated Simulation.

Без `--worlds` и `--bepinex` экспортер показывает то же, что 1.0.0, плюс исправление выше.

## 1.0.0 — 2026-12-16

The first release · Первый выпуск.
