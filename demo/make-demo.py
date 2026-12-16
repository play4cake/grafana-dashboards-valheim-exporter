#!/usr/bin/env python3
"""Invents a week of a Valheim server: a console log for the exporter and history for Prometheus.

All names, ids and codes are made up. Usage: make-demo.py OUTPUT_DIR
"""
import importlib.util
import pathlib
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
restart = now - int(2.6 * 86400)        # the server was restarted once, the log starts again
lines = []                              # (time, text)


def say(t, text):
    lines.append((int(t), text))


visits = []                             # (start, end or None, nickname, uid)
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
    if i % 3 == 2:                      # a save every 30 minutes
        number += 1
        say(t + 30, f"World save (5/5) done. Total time [{int(310 + i * 0.12 + rnd.gauss(0, 25))}ms]")
        say(t + 30, f"World saved => Save number {number}")
    if i % 72 == 71:
        say(t + 31, "World auto backup saved")
lines.sort(key=lambda x: x[0])


def stamped(t, text):
    return time.strftime("%m/%d/%Y %H:%M:%S", time.localtime(t)) + ": " + text


OUT.mkdir(parents=True, exist_ok=True)
with open(OUT / "vhserver-console.log", "w", encoding="utf-8") as f:
    f.writelines(stamped(t, text) + "\n" for t, text in lines if t > restart + 60)

# history: ask the exporter what it would show at every step
real_time = time.time
state, history, position = vx.State(10), {}, 0
for moment in range(begin, now, STEP):
    time.time = lambda: moment
    while position < len(lines) and lines[position][0] <= moment:
        state.feed(stamped(*lines[position]))
        position += 1
        if lines[position - 1][1] == "Net scene destroyed":
            state.reset_session()
            state.resets += 1
    for line in state.render(900, "/nothing").splitlines():
        if not line.startswith(("#", "valheim_exporter_log_readable")):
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
