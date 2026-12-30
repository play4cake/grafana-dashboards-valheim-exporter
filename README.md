<p align="center"><img src="docs/banner.png" alt="valheim-exporter" width="100%"></p>

<p align="center"><a href="#english">🇬🇧 English</a> · <a href="#russian">🇷🇺 Русский</a></p>

<p align="center">
  <a href="https://github.com/play4cake/grafana-dashboards-valheim-exporter/releases"><img src="https://img.shields.io/github/v/tag/play4cake/grafana-dashboards-valheim-exporter?label=release&amp;style=flat-square&amp;color=7cc4ff&amp;labelColor=231b4a" alt="Release"></a>
  <a href="https://github.com/play4cake/grafana-dashboards-valheim-exporter/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/play4cake/grafana-dashboards-valheim-exporter/ci.yml?branch=main&amp;label=CI&amp;style=flat-square&amp;labelColor=231b4a" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/play4cake/grafana-dashboards-valheim-exporter?style=flat-square&amp;color=a99be0&amp;labelColor=231b4a" alt="License: MIT"></a>
  <img src="docs/badges/grafana.svg" alt="Grafana dashboard">
  <img src="docs/badges/prometheus.svg" alt="Prometheus exporter">
  <img src="docs/badges/valheim.svg" alt="Valheim servers with crossplay">
  <img src="docs/badges/container-image.svg" alt="Docker and Podman">
  <img src="docs/badges/python.svg" alt="Python 3.9+, standard library only">
</p>

<a id="contents"></a>

## 📖 Contents · Содержание

| 🇬🇧 English | 🇷🇺 Русский |
| --- | --- |
| [🛡️ valheim-exporter](#english) | [🛡️ valheim-exporter](#russian) |
| [✨ What it shows](#en-what-it-shows) | [✨ Что показывает](#ru-what-it-shows) |
| [👀 Try the demo](#en-demo) | [👀 Посмотреть демо](#ru-demo) |
| [📦 What you need](#en-what-you-need) | [📦 Что нужно](#ru-what-you-need) |
| [🚀 1. Start the exporter](#en-exporter) | [🚀 1. Запустить экспортер](#ru-exporter) |
| [🔥 2. Add it to Prometheus](#en-prometheus) | [🔥 2. Добавить в Prometheus](#ru-prometheus) |
| [📊 3. Import the dashboard](#en-dashboard) | [📊 3. Импортировать дашборд](#ru-dashboard) |
| [🧩 Optional: the world save and mods](#en-optional) | [🧩 Дополнительно: сейв мира и моды](#ru-optional) |
| [🔒 Safety](#en-safety) | [🔒 Безопасность](#ru-safety) |
| [❓ Problems](#en-problems) | [❓ Если что-то не так](#ru-problems) |
| [📄 License](#en-license) | [📄 Лицензия](#ru-license) |

<a id="english"></a>

# 🛡️ grafana-dashboards-valheim-exporter

You turned on crossplay, and monitoring stopped seeing your **Valheim** server? With crossplay the server does not answer Steam queries, so the usual exporters show nothing. This one reads the console log instead.

There are two parts: a small exporter for Prometheus and a ready Grafana dashboard in English and Russian. No mods, nothing is installed into the server. If you want more, it can also read the world save and, on a modded server, the BepInEx log.

<p align="center"><img src="docs/dashboard-en.png" alt="Valheim server dashboard" width="100%"></p>

<details>
<summary>🌍 More: players now, last visits, the world</summary>
<p align="center"><img src="docs/dashboard-world-en.png" alt="Players and the world on the dashboard" width="100%"></p>
</details>

> The server and the players on the pictures are invented, it is the [demo](#en-demo) from this repo.

<a id="en-what-it-shows"></a>
## ✨ What it shows

- 🟢 is the server alive, and is it connected to Steam
- 👥 who is in the game now, who was there and when
- 🔑 the current join code, it changes after a restart
- 💾 when the world was saved, how long it took, when the last backup was made
- 🌍 how the world grows (ZDOs)
- 🗓️ the day of the world, defeated bosses and the size of the save, [if you want](#en-optional)
- 🧩 on a modded server: loaded BepInEx plugins, errors, new versions on Thunderstore, server FPS and lag from the Dedicated Simulation mod, [if you want](#en-optional)

The main metrics have the same names as in a2s-exporter (`a2s_server_up`, `a2s_server_players`), so alerts for your other game servers work here too.

<p align="center"><img src="docs/how-it-works.png" alt="How it works: the console log, the optional world save and BepInEx folder, the exporter, Prometheus, the Grafana dashboard, alert rules" width="100%"></p>

<details>
<summary>📜 Which log line becomes which panel</summary>
<p align="center"><img src="docs/log-to-metrics.png" alt="Eight lines of the console log, the metric made from each one and the panel on the dashboard" width="100%"></p>
</details>

<a id="en-demo"></a>
## 👀 Try the demo

Grafana with a week of invented data. You need only Docker:

```sh
git clone https://github.com/play4cake/grafana-dashboards-valheim-exporter.git
cd grafana-dashboards-valheim-exporter
docker compose -f demo/compose.yaml up -d --build
```

Open <http://localhost:3000>. The English dashboard opens first, the Russian one is under **Dashboards**. Is the port busy? Put `DEMO_PORT=3001` before the command. Remove everything: `docker compose -f demo/compose.yaml down -v`.

<a id="en-what-you-need"></a>
## 📦 What you need

- Prometheus and Grafana that already work
- Docker or Podman on the host with the game server, or just Python 3.9+
- the console log of the server in a file. [LinuxGSM](https://linuxgsm.com) writes it to `log/console/vhserver-console.log`

No server yet? Here is one: [lgsm-valheim-dedicated-playfab-crossplay-vanila](https://github.com/play4cake/lgsm-valheim-dedicated-playfab-crossplay-vanila). Its log is in `data/log/console`.

<a id="en-exporter"></a>
## 🚀 1. Start the exporter

```sh
cp .env.example .env
nano .env
docker compose up -d --build
curl -s http://127.0.0.1:27001/metrics | grep a2s_server
```

In `.env` set `LOG_DIR`, the path to the log folder.

`a2s_server_up 1` means the server is alive. The server writes to the log every 10 minutes, so after the first start it can take a moment.

<p align="center"><img src="docs/terminal-exporter.svg" alt="Animated terminal: start with docker compose, the log of the exporter, the metrics of the server and players, healthy" width="90%"><br><sub>Example data from the demo. A still frame: <a href="docs/terminal-exporter.png">terminal-exporter.png</a></sub></p>

> 🕰️ Valheim writes local time to the log. If the server does not use UTC, set its time zone in `TZ`, for example `TZ=Europe/Berlin`.

<details>
<summary>🦭 Podman (Quadlet)</summary>

The steps are at the top of [valheim-exporter.container](deploy/quadlet/valheim-exporter.container).
</details>

<details>
<summary>🦭 Podman compose</summary>

The same `compose.yaml`. `podman compose` runs docker-compose or podman-compose, whichever is installed. With docker-compose, start the Podman socket first:

```sh
systemctl enable --now podman.socket
```

With rootless Podman use this command instead:

```sh
systemctl --user enable --now podman.socket
```

Then build and start. The image is built by `podman build`, so the build does not depend on the provider:

```sh
cp .env.example .env
nano .env
podman build -t valheim-exporter .
podman compose up -d
```

On a host with SELinux (Fedora, RHEL, Rocky) add `security_opt: ["label=disable"]` to the service in `compose.override.yaml`, or the exporter can't read the log folder of the game container.
</details>

<details>
<summary>🐳 Docker without compose</summary>

```sh
docker build -t valheim-exporter .
docker run -d --name valheim-exporter --restart unless-stopped \
  --read-only --cap-drop ALL --security-opt no-new-privileges \
  -e TZ=UTC -e CHECK_UPDATES=21600 \
  -v /opt/valheim/data/log/console:/logs:ro \
  -p 127.0.0.1:27001:27001 \
  --health-cmd "wget -qO- http://127.0.0.1:27001/metrics | grep -q '^valheim_exporter_log_readable 1'" \
  --health-interval 30s --health-timeout 5s --health-retries 3 --health-start-period 15s \
  --log-opt max-size=2m --log-opt max-file=3 \
  valheim-exporter --log /logs/vhserver-console.log
docker inspect -f '{{.State.Health.Status}}' valheim-exporter
```

The last command prints `healthy` when the exporter can read the log.
</details>

<details>
<summary>🦭 Podman without Quadlet</summary>

```sh
podman build -t localhost/valheim-exporter .
podman run -d --name valheim-exporter --restart unless-stopped \
  --read-only --cap-drop ALL --security-opt no-new-privileges --security-opt label=disable \
  -e TZ=UTC -e CHECK_UPDATES=21600 \
  -v /opt/valheim/data/log/console:/logs:ro \
  -p 127.0.0.1:27001:27001 \
  --health-cmd "wget -qO- http://127.0.0.1:27001/metrics | grep -q '^valheim_exporter_log_readable 1'" \
  --health-interval 30s --health-timeout 5s --health-retries 3 --health-start-period 15s \
  localhost/valheim-exporter --log /logs/vhserver-console.log
podman healthcheck run valheim-exporter && echo healthy
```

`--restart` does not survive a reboot of the host by itself: use Quadlet for that, or enable `podman-restart.service`.
</details>

<details>
<summary>🐍 Without containers</summary>

One file, no packages to install:

```sh
python3 valheim-exporter.py --listen 127.0.0.1 --log /home/vhserver/log/console/vhserver-console.log
```
</details>

<a id="en-prometheus"></a>
## 🔥 2. Add it to Prometheus

Copy the job from [scrape.yml](deploy/prometheus/scrape.yml) to `prometheus.yml` and reload Prometheus. Keep the `server` label: it is the name in the list on the dashboard.

Is Prometheus in Docker? Then `127.0.0.1` is the Prometheus container itself. Connect the exporter to its network and use `valheim-exporter:27001` as the target. Put this in `compose.override.yaml`, with the name of your network instead of `monitoring`:

```yaml
services:
  valheim-exporter:
    networks: [monitoring]
networks:
  monitoring:
    external: true
```

Ready alerts are in [alerts.yml](deploy/prometheus/alerts.yml): the server is down, the world is not saved, the log is not readable. For a modded server also: the mods did not load, a mod has a new version.

<p align="center"><img src="docs/alert-rules.png" alt="Table of six alert rules: name, when it fires, how long it waits, severity" width="95%"></p>

<a id="en-dashboard"></a>
## 📊 3. Import the dashboard

Grafana → **Dashboards** → **New** → **Import** → upload [valheim-exporter-en.json](dashboards/valheim-exporter-en.json). Then choose your Prometheus and a server at the top.

<a id="en-optional"></a>
## 🧩 Optional: the world save and mods

Both are off until you give the exporter the folder. The folders are read-only, nothing in them is changed.

- `--worlds` is the `worlds_local` folder. The exporter reads only the last finished save (`_main.N.db2`) and shows the day of the world, the defeated bosses and the size of the save. A vanilla server is enough.
- `--bepinex` is the `BepInEx` folder of a modded server. From `LogOutput.log`: which plugins loaded, errors and exceptions, when BepInEx started. Packages are found in `plugins/<Author>-<Package>/manifest.json`, the way r2modman installs them. If the server has the [Dedicated Simulation](https://thunderstore.io/c/valheim/p/Sarkastic_gg/Dedicated_Simulation/) mod, its lines give server FPS, frame time and full send queues by player.

With LinuxGSM in Docker, put this in `compose.override.yaml` (next to the network from step 2, if you have it):

```yaml
services:
  valheim-exporter:
    command: ["--log", "/logs/vhserver-console.log", "--worlds", "/worlds", "--bepinex", "/bepinex"]
    volumes:
      - /opt/valheim/data/.config/unity3d/IronGate/Valheim/worlds_local:/worlds:ro
      - /opt/valheim/data/serverfiles/BepInEx:/bepinex:ro
    tmpfs:
      - /bepinex/config
```

The `tmpfs` line hides the configs of the mods from the exporter. Keep only the lines you need. With Podman, the same lines are in [valheim-exporter.container](deploy/quadlet/valheim-exporter.container). The panels are in the **World** row and in the folded **Mods (BepInEx)** row.

<p align="center"><img src="docs/dashboard-save-en.png" alt="Dashboard: seven bosses with their status, day of the world, size of the save" width="100%"><br><sub>World row with <code>--worlds</code> (demo, invented data)</sub></p>

<details>
<summary>🧩 The Mods (BepInEx) row</summary>
<p align="center"><img src="docs/dashboard-mods-en.png" alt="Dashboard: loaded plugins, packages, server FPS, frame time, full send queue by player, errors in the log" width="100%"><br><sub>Row opened, with <code>--bepinex</code>. The demo has two invented mods and does not ask Thunderstore</sub></p>
</details>

> 🔑 The exporter needs only `LogOutput.log` and `plugins/*/manifest.json`, but the folder has `config/` too, and configs of mods can have passwords and Discord webhooks. The `tmpfs` line puts an empty folder over it, so the exporter can't read them. Mount the folder, not `LogOutput.log` alone: BepInEx makes a new file on every start, and a mounted file would stay the old one.

> 🧩 With `--bepinex` the exporter asks thunderstore.io every 6 hours if the installed packages have new versions. It only tells you, nothing is updated. Thunderstore sees the IP address of the server, the full list of installed packages (author and name) and the version of the exporter. Change the interval with `CHECK_UPDATES` in `.env` (seconds), `0` turns it off.

<a id="en-safety"></a>
## 🔒 Safety

- **The metrics have nicknames, the server name and the join code.** The port is open only on `127.0.0.1`. Don't open it to the internet, and think twice before you make the dashboard public.
- The exporter only reads the log. It works as `nobody`, without any rights, and the folder is mounted read-only.
- Passwords, Steam IDs and IP addresses don't get into the metrics.
- The exporter goes to the internet only with `--bepinex`: a request to thunderstore.io for each installed package, every 6 hours. Thunderstore sees the IP address of the server, the full list of installed packages (author and name) and the version of the exporter in the User-Agent. `CHECK_UPDATES=0` turns it off.
- With `--bepinex`, hide `BepInEx/config` from the exporter (the `tmpfs` line in the [example](#en-optional)): configs of mods can have passwords.

<a id="en-problems"></a>
## ❓ Problems

- 🕰️ **OFFLINE, but people play. Or ONLINE long after a crash.** Check `TZ`: with a wrong time zone the lines look too old or too new.
- ⏳ **The server crashed, but it is still ONLINE.** After a normal stop the status changes at once. After a crash it takes up to 15 minutes, because the server writes to the log every 10 minutes. You can change it with `--stale`.
- 📄 **OFFLINE from the start and the container is unhealthy.** The exporter can't read the log, the reason is in `docker logs valheim-exporter`. The log must be readable for everyone, and you must mount the folder, not the file.
- 📭 **The list of servers is empty.** The target in Prometheus has no `server` label.
- 🗓️ **"needs --worlds" on the World row.** The exporter has no `--worlds`, or the folder is empty. The day and bosses appear after the next save of the world, it comes every 30 minutes.

Tested with crossplay on LinuxGSM, Prometheus 3.17 and Grafana 13.2.

Found a bug? Open an [issue](https://github.com/play4cake/grafana-dashboards-valheim-exporter/issues), but remove nicknames, join codes and IP addresses from the log.

<a id="en-license"></a>
## 📄 License

[MIT](LICENSE). Not affiliated with Iron Gate, Coffee Stain or Grafana Labs.

<p align="right"><a href="#contents">⬆️ Contents</a></p>

---

<a id="russian"></a>

# 🛡️ grafana-dashboards-valheim-exporter

Включили кроссплей, и мониторинг перестал видеть ваш сервер **Valheim**? С кроссплеем сервер не отвечает на запросы Steam, поэтому обычные экспортеры ничего не показывают. Этот читает консольный лог.

Здесь две части: небольшой экспортер для Prometheus и готовый дашборд Grafana на русском и английском. Без модов, на сервер ничего ставить не надо. Если хочется больше, он читает ещё сейв мира, а на сервере с модами и лог BepInEx.

<p align="center"><img src="docs/dashboard-ru.png" alt="Дашборд сервера Valheim" width="100%"></p>

<details>
<summary>🌍 Ещё: кто сейчас в игре, последние заходы, мир</summary>
<p align="center"><img src="docs/dashboard-world-ru.png" alt="Игроки и мир на дашборде" width="100%"></p>
</details>

> Сервер и игроки на картинках выдуманы, это [демо](#ru-demo) из этого репозитория.

<a id="ru-what-it-shows"></a>
## ✨ Что показывает

- 🟢 жив ли сервер и есть ли связь со Steam
- 👥 кто сейчас в игре, кто и когда заходил
- 🔑 текущий код подключения, он меняется после перезапуска
- 💾 когда сохранялся мир, сколько это заняло, когда была последняя автокопия
- 🌍 как растёт мир (ZDO)
- 🗓️ день мира, побеждённые боссы и размер сейва, [если захотите](#ru-optional)
- 🧩 на сервере с модами: какие плагины BepInEx загрузились, ошибки, новые версии на Thunderstore, FPS сервера и лаги от мода Dedicated Simulation, [если захотите](#ru-optional)

Основные метрики называются так же, как в a2s-exporter (`a2s_server_up`, `a2s_server_players`), поэтому алерты для других игровых серверов подойдут и сюда.

<p align="center"><img src="docs/how-it-works.png" alt="Как работает: консольный лог, необязательные сейв мира и папка BepInEx, экспортер, Prometheus, дашборд Grafana, правила алертов" width="100%"><br><sub>Схема (подписи на английском)</sub></p>

<details>
<summary>📜 Какая строка лога попадает на какую панель</summary>
<p align="center"><img src="docs/log-to-metrics.png" alt="Восемь строк консольного лога, метрика из каждой и панель на дашборде" width="100%"></p>
</details>

<a id="ru-demo"></a>
## 👀 Посмотреть демо

Grafana с неделей выдуманных данных. Нужен только Docker:

```sh
git clone https://github.com/play4cake/grafana-dashboards-valheim-exporter.git
cd grafana-dashboards-valheim-exporter
docker compose -f demo/compose.yaml up -d --build
```

Откройте <http://localhost:3000>. Сначала откроется английский дашборд, русский лежит в разделе **Dashboards**. Порт занят? Поставьте перед командой `DEMO_PORT=3001`. Удалить всё: `docker compose -f demo/compose.yaml down -v`.

<a id="ru-what-you-need"></a>
## 📦 Что нужно

- уже работающие Prometheus и Grafana
- Docker или Podman на хосте с игровым сервером, или просто Python 3.9+
- консольный лог сервера в файле. [LinuxGSM](https://linuxgsm.com) пишет его в `log/console/vhserver-console.log`

Сервера ещё нет? Вот готовый: [lgsm-valheim-dedicated-playfab-crossplay-vanila](https://github.com/play4cake/lgsm-valheim-dedicated-playfab-crossplay-vanila). Его лог лежит в `data/log/console`.

<a id="ru-exporter"></a>
## 🚀 1. Запустить экспортер

```sh
cp .env.example .env
nano .env
docker compose up -d --build
curl -s http://127.0.0.1:27001/metrics | grep a2s_server
```

В `.env` укажите `LOG_DIR`, путь к папке с логом.

`a2s_server_up 1` значит, что сервер жив. Сервер пишет в лог раз в 10 минут, поэтому после первого запуска иногда надо немного подождать.

<p align="center"><img src="docs/terminal-exporter.svg" alt="Анимированный терминал: запуск через docker compose, лог экспортера, метрики сервера и игроков, healthy" width="90%"><br><sub>Данные из демо, вымышленные. Статичный кадр: <a href="docs/terminal-exporter.png">terminal-exporter.png</a></sub></p>

> 🕰️ Valheim пишет в лог местное время. Если сервер живёт не по UTC, укажите его часовой пояс в `TZ`, например `TZ=Europe/Berlin`.

<details>
<summary>🦭 Podman (Quadlet)</summary>

Шаги описаны в начале файла [valheim-exporter.container](deploy/quadlet/valheim-exporter.container).
</details>

<details>
<summary>🦭 Podman compose</summary>

Тот же `compose.yaml`. `podman compose` запускает docker-compose или podman-compose, смотря что установлено. Для docker-compose сначала включите сокет Podman:

```sh
systemctl enable --now podman.socket
```

Если Podman запущен без root, вместо этого нужна такая команда:

```sh
systemctl --user enable --now podman.socket
```

Потом соберите и запустите. Образ собирает `podman build`, поэтому сборка не зависит от провайдера:

```sh
cp .env.example .env
nano .env
podman build -t valheim-exporter .
podman compose up -d
```

На хосте с SELinux (Fedora, RHEL, Rocky) добавьте сервису `security_opt: ["label=disable"]` в `compose.override.yaml`, иначе экспортер не прочитает папку с логом контейнера игры.
</details>

<details>
<summary>🐳 Docker без compose</summary>

```sh
docker build -t valheim-exporter .
docker run -d --name valheim-exporter --restart unless-stopped \
  --read-only --cap-drop ALL --security-opt no-new-privileges \
  -e TZ=UTC -e CHECK_UPDATES=21600 \
  -v /opt/valheim/data/log/console:/logs:ro \
  -p 127.0.0.1:27001:27001 \
  --health-cmd "wget -qO- http://127.0.0.1:27001/metrics | grep -q '^valheim_exporter_log_readable 1'" \
  --health-interval 30s --health-timeout 5s --health-retries 3 --health-start-period 15s \
  --log-opt max-size=2m --log-opt max-file=3 \
  valheim-exporter --log /logs/vhserver-console.log
docker inspect -f '{{.State.Health.Status}}' valheim-exporter
```

Последняя команда печатает `healthy`, когда экспортер может прочитать лог.
</details>

<details>
<summary>🦭 Podman без Quadlet</summary>

```sh
podman build -t localhost/valheim-exporter .
podman run -d --name valheim-exporter --restart unless-stopped \
  --read-only --cap-drop ALL --security-opt no-new-privileges --security-opt label=disable \
  -e TZ=UTC -e CHECK_UPDATES=21600 \
  -v /opt/valheim/data/log/console:/logs:ro \
  -p 127.0.0.1:27001:27001 \
  --health-cmd "wget -qO- http://127.0.0.1:27001/metrics | grep -q '^valheim_exporter_log_readable 1'" \
  --health-interval 30s --health-timeout 5s --health-retries 3 --health-start-period 15s \
  localhost/valheim-exporter --log /logs/vhserver-console.log
podman healthcheck run valheim-exporter && echo healthy
```

Сам по себе `--restart` перезагрузку хоста не переживает: для этого есть Quadlet или служба `podman-restart.service`.
</details>

<details>
<summary>🐍 Без контейнеров</summary>

Один файл, пакеты ставить не нужно:

```sh
python3 valheim-exporter.py --listen 127.0.0.1 --log /home/vhserver/log/console/vhserver-console.log
```
</details>

<a id="ru-prometheus"></a>
## 🔥 2. Добавить в Prometheus

Скопируйте задание из [scrape.yml](deploy/prometheus/scrape.yml) в `prometheus.yml` и перечитайте конфиг Prometheus. Метку `server` оставьте: это имя в списке на дашборде.

Prometheus в Docker? Тогда `127.0.0.1` для него означает сам контейнер Prometheus. Подключите экспортер к его сети и укажите цель `valheim-exporter:27001`. Для этого создайте `compose.override.yaml` и впишите имя своей сети вместо `monitoring`:

```yaml
services:
  valheim-exporter:
    networks: [monitoring]
networks:
  monitoring:
    external: true
```

Готовые алерты лежат в [alerts.yml](deploy/prometheus/alerts.yml): сервер упал, мир не сохраняется, лог не читается. Для сервера с модами ещё: моды не загрузились, у мода вышла новая версия.

<p align="center"><img src="docs/alert-rules.png" alt="Таблица шести правил: имя, когда срабатывает, сколько ждёт, важность" width="95%"></p>

<a id="ru-dashboard"></a>
## 📊 3. Импортировать дашборд

Grafana → **Dashboards** → **New** → **Import** → загрузите [valheim-exporter-ru.json](dashboards/valheim-exporter-ru.json). Потом выберите вверху свой Prometheus и сервер.

<a id="ru-optional"></a>
## 🧩 Дополнительно: сейв мира и моды

Обе части выключены, пока вы не дадите экспортеру папку. Папки подключаются только на чтение, в них ничего не меняется.

- `--worlds` указывает на папку `worlds_local`. Экспортер читает только последний законченный сейв (`_main.N.db2`) и показывает день мира, побеждённых боссов и размер сейва. Подойдёт и ванильный сервер.
- `--bepinex` указывает на папку `BepInEx` сервера с модами. Из `LogOutput.log`: какие плагины загрузились, ошибки и исключения, когда стартовал BepInEx. Пакеты ищутся в `plugins/<Автор>-<Пакет>/manifest.json`, так их ставит r2modman. Если на сервере стоит мод [Dedicated Simulation](https://thunderstore.io/c/valheim/p/Sarkastic_gg/Dedicated_Simulation/), по его строкам видно FPS сервера, время кадра и забитые очереди отправки по игрокам.

Для LinuxGSM в Docker впишите это в `compose.override.yaml` (рядом с сетью из шага 2, если она есть):

```yaml
services:
  valheim-exporter:
    command: ["--log", "/logs/vhserver-console.log", "--worlds", "/worlds", "--bepinex", "/bepinex"]
    volumes:
      - /opt/valheim/data/.config/unity3d/IronGate/Valheim/worlds_local:/worlds:ro
      - /opt/valheim/data/serverfiles/BepInEx:/bepinex:ro
    tmpfs:
      - /bepinex/config
```

Строка `tmpfs` прячет конфиги модов от экспортера. Оставьте только нужные строки. Для Podman те же строки есть в [valheim-exporter.container](deploy/quadlet/valheim-exporter.container). Панели находятся в ряду **Мир** и в свёрнутом ряду **Моды (BepInEx)**.

<p align="center"><img src="docs/dashboard-save-ru.png" alt="Дашборд: семь боссов и их статус, день мира, размер сейва" width="100%"><br><sub>Ряд «Мир» с <code>--worlds</code> (демо, данные вымышленные)</sub></p>

<details>
<summary>🧩 Ряд «Моды (BepInEx)»</summary>
<p align="center"><img src="docs/dashboard-mods-ru.png" alt="Дашборд: загруженные плагины, пакеты, FPS сервера, время кадра, забитая очередь отправки по игрокам, ошибки в логе" width="100%"><br><sub>Ряд развёрнут, с <code>--bepinex</code>. В демо два выдуманных мода, Thunderstore оно не спрашивает</sub></p>
</details>

> 🔑 Экспортеру нужны только `LogOutput.log` и `plugins/*/manifest.json`, но в папке есть и `config/`, а в конфигах модов бывают пароли и Discord-вебхуки. Строка `tmpfs` кладёт поверх неё пустую папку, и экспортер их не видит. Подключайте папку, а не один `LogOutput.log`: BepInEx при каждом старте создаёт новый файл, а подключённый файл так и останется старым.

> 🧩 С `--bepinex` экспортер раз в 6 часов спрашивает thunderstore.io, нет ли у установленных пакетов новых версий. Он только сообщает, сам ничего не обновляет. Thunderstore при этом видит IP-адрес сервера, полный список установленных пакетов (автор и имя) и версию экспортера. Интервал меняется в `.env` переменной `CHECK_UPDATES` (секунды), `0` выключает проверку.

<a id="ru-safety"></a>
## 🔒 Безопасность

- **В метриках есть ники, имя сервера и код подключения.** Порт открыт только на `127.0.0.1`. Не открывайте его в интернет и хорошо подумайте, прежде чем делать дашборд публичным.
- Экспортер только читает лог. Он работает от `nobody`, без каких-либо прав, папка подключена без права записи.
- Пароли, Steam ID и IP-адреса в метрики не попадают.
- В интернет экспортер ходит только с `--bepinex`: раз в 6 часов запрос на thunderstore.io по каждому установленному пакету. Thunderstore видит IP-адрес сервера, полный список установленных пакетов (автор и имя) и версию экспортера в User-Agent. `CHECK_UPDATES=0` это выключает.
- С `--bepinex` спрячьте от экспортера `BepInEx/config` (строка `tmpfs` в [примере](#ru-optional)): в конфигах модов бывают пароли.

<a id="ru-problems"></a>
## ❓ Если что-то не так

- 🕰️ **OFFLINE, а люди играют. Или ONLINE ещё долго после падения.** Проверьте `TZ`: с неверным часовым поясом строки кажутся слишком старыми или слишком новыми.
- ⏳ **Сервер упал, а статус ONLINE.** После обычной остановки статус меняется сразу. После падения на это уходит до 15 минут, потому что сервер пишет в лог раз в 10 минут. Меняется ключом `--stale`.
- 📄 **OFFLINE с самого начала, контейнер unhealthy.** Экспортер не может прочитать лог, причина видна в `docker logs valheim-exporter`. Лог должен быть открыт на чтение всем, а подключать надо папку, а не файл.
- 📭 **Список серверов пуст.** У цели в Prometheus нет метки `server`.
- 🗓️ **«нужен --worlds» в ряду «Мир».** У экспортера нет `--worlds` или папка пуста. День и боссы появятся после следующего сохранения мира, оно бывает раз в 30 минут.

Проверено с кроссплеем на LinuxGSM, Prometheus 3.17 и Grafana 13.2.

Нашли ошибку? Создайте [issue](https://github.com/play4cake/grafana-dashboards-valheim-exporter/issues), но уберите из лога ники, коды подключения и IP-адреса.

<a id="ru-license"></a>
## 📄 Лицензия

[MIT](LICENSE). Проект не связан с Iron Gate, Coffee Stain и Grafana Labs.

<p align="right"><a href="#contents">⬆️ Содержание</a></p>
