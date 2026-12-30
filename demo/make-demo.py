#!/usr/bin/env python3
"""EN: Invents a week of a Valheim server: a console log for the exporter and history for Prometheus.

   The server has two invented mods and the Dedicated Simulation lines, and the world is saved every 30 minutes,
   so all parts of the dashboards have data. All names, ids and codes are made up. Usage: make-demo.py OUTPUT_DIR
RU: Придумывает неделю сервера Valheim: журнал консоли для экспортёра и историю для Prometheus.

   У сервера два придуманных мода и строки Dedicated Simulation, мир сохраняется каждые 30 минут,
   поэтому данные есть во всех частях дашбордов. Все имена, id и коды придуманы. Запуск: make-demo.py ПАПКА
"""
import gzip
import importlib.util
import json
import pathlib
import struct
import random
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = pathlib.Path(sys.argv[1])
STEP, DAYS = 120, 7
VIKINGS = ["Astrid", "Bjorn", "Freya", "Gunnar", "Ingrid", "Olaf", "Sigrid"]

spec = importlib.util.spec_from_file_location("valheim_exporter", ROOT / "valheim-exporter.py")
vx = importlib.util.module_from_spec(spec)
sys.dont_write_bytecode = True
spec.loader.exec_module(vx)

rnd = random.Random(11)
now = int(time.time())
begin = now - DAYS * 86400
# EN: the server was restarted once, the log starts again
# RU: сервер один раз перезапускали, журнал начинается заново
restart = now - int(2.6 * 86400)
lines = []                              # (time, text) · (время, текст)


def say(t, text):
    lines.append((int(t), text))


visits = []                             # (start, end or None, nickname, uid) · (начало, конец или None, ник, uid)
for number, nick in enumerate(VIKINGS):
    love, free = rnd.uniform(0.4, 0.9), begin
    for day in range(DAYS + 1):
        start = begin + day * 86400 + int(rnd.gauss(0, 2.4 * 3600))
        end = start + int(min(6 * 3600, max(600, rnd.lognormvariate(8.7, 0.7))))
        crosses = start < restart + 600 and end > restart - 600
        if rnd.random() < love and start > free and end < now - 3600 and not crosses:
            visits.append((start, end, nick, rnd.randint(10**8, 10**9)))
            free = end + 900
    if number % 2 == 0:
        visits.append((now - rnd.randint(900, 8000), None, nick, rnd.randint(10**8, 10**9)))

for start, code, number in ((begin, "123456", 1200), (restart + 120, "654321", 1300)):
    say(start, "Valheim version: l-1.0.0 (network version 42)")
    say(start + 1, "Game server connected")
    say(start + 6, f"ZNet.LoadWorld: Midgard (Midgard), save number {number}")
    say(start + 20, f'Session "Vikings and friends" registered with join code {code}')
say(restart, "Sending disconnect msg")
say(restart + 1, "Net scene destroyed")

for start, end, nick, uid in visits:
    say(start - 25, "Player joined server \"Vikings and friends\" that has join code 000000, now 1 player(s)")
    say(start, f"Got character ZDOID from {nick} : {uid}:1")
    if end:
        say(end, "Player connection lost server \"Vikings and friends\" that has join code 000000, now 0 player(s)")
        say(end + 1, f"Destroying abandoned non persistent zdo {uid}:1 owner {uid}")

number = 1200
for i, t in enumerate(range(begin + 600, now, 600)):
    if restart - 60 < t < restart + 200:
        continue
    online = sum(1 for start, end, _, _ in visits if start <= t and (end is None or end > t))
    say(t, f" Connections {online} ZDOS:{int(412000 + i * 21 + 900 * online + rnd.gauss(0, 120))}  sent:0 recv:0")
    if i % 3 == 2:                      # a save every 30 minutes · сохранение каждые 30 минут
        number += 1
        say(t + 30, f"World save (5/5) done. Total time [{int(310 + i * 0.12 + rnd.gauss(0, 25))}ms]")
        say(t + 30, f"World saved => Save number {number}")
    if i % 72 == 71:
        say(t + 31, "World auto backup saved")
lines.sort(key=lambda x: x[0])

# EN: BepInEx: a new log on every start, Dedicated Simulation writes every 5 minutes
# RU: BepInEx: новый журнал при каждом запуске, Dedicated Simulation пишет каждые 5 минут
mod_lines = []                          # (time, text) · (время, текст)
for start in (begin, restart + 120):
    mod_lines += [(start - 30, "[Message:   BepInEx] BepInEx 5.4.2333 - valheim_server"),
                  (start - 29, "[Info   :   BepInEx] Loading [Auto Doors 1.2.0]"),
                  (start - 29, "[Info   :   BepInEx] Loading [Server Tweaks 3.0.1]"),
                  (start - 28, "[Message:   BepInEx] Chainloader startup complete"),
                  (start, "[Info   : Unity Log] DATE: Valheim version: l-1.0.0 (network version 42)")]
mod_lines.append((begin + 3 * 86400, "[Warning:Server Tweaks] Config value out of range, using 10"))
for i, t in enumerate(range(begin + 300, now, 300)):
    if restart - 60 < t < restart + 400:
        continue
    online = [nick for start, end, nick, _ in visits if start <= t and (end is None or end > t)]
    frame = 17 + 2.2 * len(online) + abs(rnd.gauss(0, 1.5))
    mod_lines.append((t, f"[Info   :Sarkastic.gg Dedicated Simulation] Performance over 5 min, {len(online)} player(s): {1000 / frame:.1f} FPS, "
                         f"frame avg {frame:.1f} ms, median {frame - 0.6:.1f}, 95% {frame * 1.3:.1f}, 99% {frame * 1.7:.1f}, "
                         f"worst {frame * 3 + rnd.uniform(0, 60):.1f} ms, {rnd.choice([0, 0, 0, 1, 2])} over 100 ms"))
    for nick in online:
        full = max(0.0, rnd.gauss(0.8, 1.2) + (4 if 18 <= time.localtime(t).tm_hour <= 21 else 0))
        mod_lines.append((t, f"[Info   :Sarkastic.gg Dedicated Simulation] Networking {nick}: send queue full in {full:.1f}% of 3000 send ticks, "
                             f"at most {int(40 + full * 30)} of 512 KB queued"))
mod_lines.sort(key=lambda x: x[0])


def stamped(t, text):
    return time.strftime("%m/%d/%Y %H:%M:%S", time.localtime(t)) + ": " + text


def mod_stamped(t, text):
    return text.replace("DATE", time.strftime("%m/%d/%Y %H:%M:%S", time.localtime(t)))


OUT.mkdir(parents=True, exist_ok=True)
with open(OUT / "vhserver-console.log", "w", encoding="utf-8") as f:
    f.writelines(stamped(t, text) + "\n" for t, text in lines if t > restart + 60)
BEPINEX = OUT / "BepInEx"
for folder, name, version in (("DemoAuthor-AutoDoors", "AutoDoors", "1.2.0"), ("DemoAuthor-ServerTweaks", "ServerTweaks", "3.0.1")):
    (BEPINEX / "plugins" / folder).mkdir(parents=True, exist_ok=True)
    (BEPINEX / "plugins" / folder / "manifest.json").write_text(
        json.dumps({"name": name, "version_number": version, "website_url": "", "description": "Invented for the demo",
                    "dependencies": []}), encoding="utf-8")
with open(BEPINEX / "LogOutput.log", "w", encoding="utf-8") as f:
    f.writelines(mod_stamped(t, text) + "\n" for t, text in mod_lines if t > restart + 60)

# EN: the world folder: the game keeps the last saves, _main.N.ok says that the save N is complete
# RU: папка мира: игра хранит последние сохранения, _main.N.ok означает, что сохранение N завершено
WORLD = OUT / "worlds" / "Midgard"
WORLD.mkdir(parents=True, exist_ok=True)
for i in range(40):
    (WORLD / f"{i % 16:02x}_{i // 16:02x}__1_{i}.chunk").write_bytes(b"\0" * (60000 + 900 * i))
BOSSES = ["defeated_eikthyr", "defeated_gdking", "defeated_bonemass"]


def write_save(number, world_time, keys):
    for old in WORLD.glob("_main.*"):
        old.unlink()
    body = struct.pack("<i", 3) + bytes(12) + struct.pack("<i", 0) + struct.pack("<i", len(keys))
    for k in keys:
        body += bytes([len(k)]) + k.encode()
    # EN: the size grows like a real world
    # RU: размер растёт, как у настоящего мира
    block = gzip.compress(body + bytes(5), mtime=0) + bytes(3000 + 4 * number)
    (WORLD / f"_main.{number}.db2").write_bytes(struct.pack("<idi", 42, world_time, len(block)) + block)
    (WORLD / f"_main.{number}.ok").write_bytes(b"")
    # EN: people build: one chunk grows
    # RU: люди строят: один чанк растёт
    (WORLD / "0f_0f__1_99.chunk").write_bytes(b"\0" * (2000 * (number - 1100)))

# EN: history: ask the exporter what it would show at every step.
#   Tables and info panels show only the last value, it comes from the running exporter: no history for them, it is smaller.
# RU: история: спрашиваем у экспортёра, что он показал бы на каждом шаге.
#   Таблицы и информационные панели показывают только последнее значение, его даёт работающий экспортёр: истории для них нет, так меньше.
NOT_IN_HISTORY = ("valheim_exporter_log_readable", "valheim_exporter_info", "valheim_world_boss_defeated", "valheim_world_global_key",
                  "valheim_world_file_version", "valheim_world_save_parse_errors_total", "valheim_mod_", "valheim_mods_",
                  "valheim_ds_net_send_ticks", "valheim_ds_net_queue_max_kb", "valheim_ds_perf_timestamp_seconds")
real_time = time.time
state, history, position = vx.State(10), {}, 0
mods, mod_position = vx.Mods(str(BEPINEX), 0), 0
mods.readable = 1
save = vx.Save(str(OUT / "worlds"), "Midgard")
world_time, save_number, last_save = 120 * 1800 + 400.0, 0, -1
for moment in range(begin, now, STEP):
    time.time = lambda: moment
    while position < len(lines) and lines[position][0] <= moment:
        state.feed(stamped(*lines[position]))
        position += 1
        if lines[position - 1][1] == "Net scene destroyed":
            state.reset_session()
            state.resets += 1
    while mod_position < len(mod_lines) and mod_lines[mod_position][0] <= moment:
        mods.feed(mod_stamped(*mod_lines[mod_position]))
        mod_position += 1
    if state.online:   # the time of the world goes on only when somebody plays · время мира идёт, только когда кто-то играет
        world_time += STEP
    if state.save_number != last_save and state.save_number:
        last_save = state.save_number
        if moment > begin + 4 * 86400 and "defeated_dragon" not in BOSSES:
            BOSSES.append("defeated_dragon")
        write_save(last_save, world_time, BOSSES + ["activebosses 0"])
        save.poll(force=True)
    for line in (state.render(900, "/nothing") + mods.render() + save.render()).splitlines():
        if not line.startswith(("#",) + NOT_IN_HISTORY) or line.startswith("valheim_mods_log_errors{"):
            series, value = line.rsplit(" ", 1)
            name, _, labels = series.partition("{")
            labels = 'instance="exporter:27001",job="valheim-exporter",server="my-valheim"' + ("," + labels if labels else "}")
            history.setdefault(name, []).append(f"{name}{{{labels} {value} {moment}\n")
time.time = real_time
with open(OUT / "history.om", "w", encoding="utf-8") as f:
    for rows in history.values():
        f.writelines(rows)
    f.write("# EOF\n")
print(f"demo data: {DAYS} days, {sum(len(r) for r in history.values())} samples")
