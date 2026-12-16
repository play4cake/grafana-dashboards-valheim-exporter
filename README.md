<p align="center"><img src="docs/banner.png" alt="valheim-exporter" width="100%"></p>

<p align="center"><a href="#english">🇬🇧 English</a> · <a href="#russian">🇷🇺 Русский</a></p>

<p align="center">
  <img src="https://img.shields.io/badge/Grafana-dashboard-F46800?logo=grafana&logoColor=white" alt="Grafana">
  <img src="https://img.shields.io/badge/Prometheus-exporter-E6522C?logo=prometheus&logoColor=white" alt="Prometheus">
  <img src="https://img.shields.io/badge/Valheim-crossplay-2fa37a?logo=steam&logoColor=white" alt="Valheim">
  <img src="https://img.shields.io/badge/LinuxGSM-log-4b5563?logo=linux&logoColor=white" alt="LinuxGSM">
  <img src="https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white" alt="Docker">
  <img src="https://img.shields.io/badge/Podman-ready-892CA0?logo=podman&logoColor=white" alt="Podman">
  <img src="https://img.shields.io/badge/license-MIT-lightgrey" alt="MIT">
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
| [🔒 Safety](#en-safety) | [🔒 Безопасность](#ru-safety) |
| [❓ Problems](#en-problems) | [❓ Если что-то не так](#ru-problems) |
| [📄 License](#en-license) | [📄 Лицензия](#ru-license) |

<a id="english"></a>

# 🛡️ grafana-dashboards-valheim-exporter

You turned on crossplay, and monitoring stopped seeing your **Valheim** server? With crossplay the server does not answer Steam queries, so the usual exporters show nothing. This one reads the console log instead.

There are two parts: a small exporter for Prometheus and a ready Grafana dashboard in English and Russian. No mods, nothing is installed into the server.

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

The main metrics have the same names as in a2s-exporter (`a2s_server_up`, `a2s_server_players`), so alerts for your other game servers work here too.

<a id="en-demo"></a>
## 👀 Try the demo

Grafana with a week of invented data. You need only Docker:

```sh
git clone https://github.com/play4cake/grafana-dashboards-valheim-exporter.git
cd grafana-dashboards-valheim-exporter
docker compose -f demo/compose.yaml up -d --build
```

Open <http://localhost:3000>. Is the port busy? Put `DEMO_PORT=3001` before the command. Remove everything: `docker compose -f demo/compose.yaml down -v`.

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
nano .env                          # path to the log folder
docker compose up -d --build
curl -s http://127.0.0.1:27001/metrics | grep a2s_server
```

`a2s_server_up 1` means the server is alive. The server writes to the log every 10 minutes, so after the first start it can take a moment.

> 🕰️ Valheim writes local time to the log. If the server does not use UTC, set its time zone in `TZ`, for example `TZ=Europe/Berlin`.

<details>
<summary>🦭 Podman</summary>

The steps are at the top of [valheim-exporter.container](deploy/quadlet/valheim-exporter.container).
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

Ready alerts are in [alerts.yml](deploy/prometheus/alerts.yml): the server is down, the world is not saved, the log is not readable.

<a id="en-dashboard"></a>
## 📊 3. Import the dashboard

Grafana → **Dashboards** → **New** → **Import** → upload [valheim-exporter-en.json](dashboards/valheim-exporter-en.json). Then choose your Prometheus and a server at the top.

<a id="en-safety"></a>
## 🔒 Safety

- **The metrics have nicknames, the server name and the join code.** The port is open only on `127.0.0.1`. Don't open it to the internet, and think twice before you make the dashboard public.
- The exporter only reads the log. It works as `nobody`, without any rights, and the folder is mounted read-only.
- Passwords, Steam IDs and IP addresses don't get into the metrics.

<a id="en-problems"></a>
## ❓ Problems

- 🕰️ **OFFLINE, but people play. Or ONLINE long after a crash.** Check `TZ`: with a wrong time zone the lines look too old or too new.
- ⏳ **The server crashed, but it is still ONLINE.** After a normal stop the status changes at once. After a crash it takes up to 15 minutes, because the server writes to the log every 10 minutes. You can change it with `--stale`.
- 📄 **OFFLINE from the start and the container is unhealthy.** The exporter can't read the log, the reason is in `docker logs valheim-exporter`. The log must be readable for everyone, and you must mount the folder, not the file.
- 📭 **The list of servers is empty.** The target in Prometheus has no `server` label.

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

Здесь две части: небольшой экспортер для Prometheus и готовый дашборд Grafana на русском и английском. Без модов, на сервер ничего ставить не надо.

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

Основные метрики называются так же, как в a2s-exporter (`a2s_server_up`, `a2s_server_players`), поэтому алерты для других игровых серверов подойдут и сюда.

<a id="ru-demo"></a>
## 👀 Посмотреть демо

Grafana с неделей выдуманных данных. Нужен только Docker:

```sh
git clone https://github.com/play4cake/grafana-dashboards-valheim-exporter.git
cd grafana-dashboards-valheim-exporter
docker compose -f demo/compose.yaml up -d --build
```

Откройте <http://localhost:3000>, русский дашборд лежит в разделе **Dashboards**. Порт занят? Поставьте перед командой `DEMO_PORT=3001`. Удалить всё: `docker compose -f demo/compose.yaml down -v`.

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
nano .env                          # путь к папке с логом
docker compose up -d --build
curl -s http://127.0.0.1:27001/metrics | grep a2s_server
```

`a2s_server_up 1` значит, что сервер жив. Сервер пишет в лог раз в 10 минут, поэтому после первого запуска иногда надо немного подождать.

> 🕰️ Valheim пишет в лог местное время. Если сервер живёт не по UTC, укажите его часовой пояс в `TZ`, например `TZ=Europe/Moscow`.

<details>
<summary>🦭 Podman</summary>

Шаги описаны в начале файла [valheim-exporter.container](deploy/quadlet/valheim-exporter.container).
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

Prometheus в Docker? Тогда `127.0.0.1` для него — это он сам. Подключите экспортер к его сети и укажите цель `valheim-exporter:27001`. Для этого создайте `compose.override.yaml` и впишите имя своей сети вместо `monitoring`:

```yaml
services:
  valheim-exporter:
    networks: [monitoring]
networks:
  monitoring:
    external: true
```

Готовые алерты лежат в [alerts.yml](deploy/prometheus/alerts.yml): сервер упал, мир не сохраняется, лог не читается.

<a id="ru-dashboard"></a>
## 📊 3. Импортировать дашборд

Grafana → **Dashboards** → **New** → **Import** → загрузите [valheim-exporter-ru.json](dashboards/valheim-exporter-ru.json). Потом выберите вверху свой Prometheus и сервер.

<a id="ru-safety"></a>
## 🔒 Безопасность

- **В метриках есть ники, имя сервера и код подключения.** Порт открыт только на `127.0.0.1`. Не открывайте его в интернет и хорошо подумайте, прежде чем делать дашборд публичным.
- Экспортер только читает лог. Он работает от `nobody`, без каких-либо прав, папка подключена без права записи.
- Пароли, Steam ID и IP-адреса в метрики не попадают.

<a id="ru-problems"></a>
## ❓ Если что-то не так

- 🕰️ **OFFLINE, а люди играют. Или ONLINE ещё долго после падения.** Проверьте `TZ`: с неверным часовым поясом строки кажутся слишком старыми или слишком новыми.
- ⏳ **Сервер упал, а статус ONLINE.** После обычной остановки статус меняется сразу. После падения — до 15 минут, потому что сервер пишет в лог раз в 10 минут. Меняется ключом `--stale`.
- 📄 **OFFLINE с самого начала, контейнер unhealthy.** Экспортер не может прочитать лог, причина видна в `docker logs valheim-exporter`. Лог должен быть открыт на чтение всем, а подключать надо папку, а не файл.
- 📭 **Список серверов пуст.** У цели в Prometheus нет метки `server`.

Проверено с кроссплеем на LinuxGSM, Prometheus 3.17 и Grafana 13.2.

Нашли ошибку? Создайте [issue](https://github.com/play4cake/grafana-dashboards-valheim-exporter/issues), но уберите из лога ники, коды подключения и IP-адреса.

<a id="ru-license"></a>
## 📄 Лицензия

[MIT](LICENSE). Проект не связан с Iron Gate, Coffee Stain и Grafana Labs.

<p align="right"><a href="#contents">⬆️ Содержание</a></p>
