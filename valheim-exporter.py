#!/usr/bin/env python3
"""EN: valheim-exporter: metrics of a Valheim server for Prometheus, taken from its console log.

   With crossplay on (-crossplay) the server works through PlayFab and does not answer Steam queries (A2S),
   so the usual query exporters show nothing. The console log still has everything:

     Session "<name>" registered with join code N           the server is up, join code
     Session ... is active with N player(s)                 the server is alive
      Connections N ZDOS:N  sent:N recv:N                   every 10 minutes: connections and world objects
     Got character ZDOID from <nick> : <uid>:<n>            the player is in the world (0:0 = died, not a new player)
     Destroying abandoned non persistent zdo ... owner <uid>   the player with this uid left
     Player joined server / Player connection lost          join and leave counters
     World save (5/5) done. Total time [Nms]; => Save number N; World auto backup saved
     Game server connected / disconnected                   link with Steam
     Sending disconnect msg / Net scene destroyed           the server was stopped

   Some lines start with a color code (ESC[37m), it is removed before the line is read.

   The main metrics have the same names as in a2s-exporter (a2s_server_up, a2s_server_players, ...),
   so dashboards and alerts for other game servers work with Valheim too.

   LinuxGSM starts a new log on every start of the server. Then the session starts from zero,
   the counters (_total) keep growing.

   Valheim writes local time without a time zone. Set TZ to the time zone of the game server
   if it is not UTC.

   Optional, both are off by default and only read files:

     --worlds DIR    the worlds_local folder: day of the world, defeated bosses, size of the save.
                     Only the last finished save is read (<world>/_main.N.db2 next to _main.N.ok).
     --bepinex DIR   the BepInEx folder of a modded server: loaded plugins, errors, start time of BepInEx
                     (LogOutput.log), installed Thunderstore packages (plugins/<Author>-<Package>/manifest.json),
                     and the lines of the Dedicated Simulation mod: server FPS, frame time, full send queues.
                     Every --check-updates seconds (env CHECK_UPDATES, default 6 hours, 0 = off) the exporter asks
                     thunderstore.io for the latest version of each installed package. Nothing is updated, it is a signal.

   Run:
     valheim-exporter.py --log /logs/vhserver-console.log
     valheim-exporter.py --log ... --worlds /worlds --bepinex /bepinex
     valheim-exporter.py --log ... --once                   print the metrics and exit (never asks Thunderstore)
RU: valheim-exporter: метрики сервера Valheim для Prometheus из журнала его консоли.

   С кроссплеем (-crossplay) сервер работает через PlayFab и не отвечает на запросы Steam (A2S),
   поэтому обычные экспортёры ничего не показывают. В журнале консоли всё это есть:

     Session "<name>" registered with join code N           сервер работает, код подключения
     Session ... is active with N player(s)                 сервер жив
      Connections N ZDOS:N  sent:N recv:N                   каждые 10 минут: подключения и объекты мира
     Got character ZDOID from <nick> : <uid>:<n>            игрок в мире (0:0 = умер, а не новый игрок)
     Destroying abandoned non persistent zdo ... owner <uid>   игрок с этим uid вышел
     Player joined server / Player connection lost          счётчики входов и выходов
     World save (5/5) done. Total time [Nms]; => Save number N; World auto backup saved
     Game server connected / disconnected                   связь со Steam
     Sending disconnect msg / Net scene destroyed           сервер остановлен

   Некоторые строки начинаются с кода цвета (ESC[37m), он убирается до разбора строки.

   Основные метрики называются так же, как в a2s-exporter (a2s_server_up, a2s_server_players, ...),
   поэтому дашборды и алерты для других игровых серверов работают и с Valheim.

   LinuxGSM начинает новый журнал при каждом запуске сервера. Тогда сессия считается с нуля,
   а счётчики (_total) продолжают расти.

   Valheim пишет местное время без часового пояса. Задайте в TZ часовой пояс игрового сервера,
   если это не UTC.

   Необязательное, оба пункта по умолчанию выключены и только читают файлы:

     --worlds DIR    папка worlds_local: день мира, побеждённые боссы, размер сохранения.
                     Читается только последнее завершённое сохранение (<world>/_main.N.db2 рядом с _main.N.ok).
     --bepinex DIR   папка BepInEx сервера с модами: загруженные плагины, ошибки, время запуска BepInEx
                     (LogOutput.log), установленные пакеты Thunderstore (plugins/<Author>-<Package>/manifest.json)
                     и строки мода Dedicated Simulation: FPS сервера, время кадра, полные очереди отправки.
                     Каждые --check-updates секунд (env CHECK_UPDATES, по умолчанию 6 часов, 0 = выключено) экспортёр
                     спрашивает у thunderstore.io последнюю версию каждого пакета. Ничего не обновляется, это сигнал.

   Запуск:
     valheim-exporter.py --log /logs/vhserver-console.log
     valheim-exporter.py --log ... --worlds /worlds --bepinex /bepinex
     valheim-exporter.py --log ... --once                   вывести метрики и выйти (Thunderstore не спрашивается)
"""
import argparse, collections, glob, http.server, json, math, os, re, signal, struct, sys, threading, time, urllib.request, zlib
from datetime import datetime

VERSION = "1.1.1"

TS = re.compile(r"^(\d\d)/(\d\d)/(\d{4}) (\d\d):(\d\d):(\d\d): (.*)$")
# EN: color codes: without this "Game server connected" was lost
# RU: коды цвета: без этого терялась строка «Game server connected»
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
R_SESSION_REG = re.compile(r'^Session "(.*)" registered with join code (\d+)')
R_SESSION_ACT = re.compile(r'^Session "(.*)" with join code (\d*) and IP \S+ is active with (\d+) player')
R_CONN = re.compile(r"^\s*Connections (\d+) ZDOS:(\d+)")
R_CHAR = re.compile(r"^Got character ZDOID from (.+) : (-?\d+):\d+")
R_ABANDON = re.compile(r"^Destroying abandoned non persistent zdo \S+ owner (-?\d+)")
R_JOIN = re.compile(r"^Player joined server ")
R_LOST = re.compile(r"^Player connection lost server ")
R_SAVE_DONE = re.compile(r"^World save \(\d+/\d+\) done\. Total time \[(\d+)ms\]")
R_SAVE_NUM = re.compile(r"=> Save number (\d+)")
R_LOADWORLD = re.compile(r"^ZNet\.LoadWorld: (\S+) .*save number (\d+)")
R_BACKUP = re.compile(r"^World auto backup saved")
R_VERSION = re.compile(r"^Valheim version: (\S+)")
R_STEAM_ON = re.compile(r"^Game server connected")
R_STEAM_OFF = re.compile(r"^Game server disconnected")
R_STOP = re.compile(r"^(Sending disconnect msg|Net scene destroyed|ZNet OnDestroy)")


def esc(v):
    return str(v).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def metric(L, name, help_, rows, typ="gauge"):
    # EN: rows: [(labels or "", value)]
    # RU: строки: [(метки или "", значение)]
    L.append(f"# HELP {name} {help_}")
    L.append(f"# TYPE {name} {typ}")
    for lab, v in rows:
        L.append(f"{name}{{{lab}}} {v}" if lab else f"{name} {v}")


class State:
    def __init__(self, max_players):
        self.lock = threading.Lock()
        self.max_players = max_players
        self.joins = 0
        self.leaves = 0
        self.saves = 0
        self.lines = 0
        self.resets = 0
        # EN: nickname -> last time the player entered the world
        # RU: ник -> когда игрок последний раз вошёл в мир
        self.last_seen = {}
        self.reset_session()

    def reset_session(self):
        self.running = False         # the session is registered and not stopped · сессия зарегистрирована и не остановлена
        # EN: time of the last line that shows the server is alive
        # RU: время последней строки, по которой видно, что сервер жив
        self.last_alive = 0.0
        self.server_name = ""
        self.world = ""
        self.version = ""
        self.join_code = ""
        self.connections = 0
        self.zdos = 0
        self.online = {}             # uid -> (nickname, join time) · uid -> (ник, время входа)
        self.save_number = 0
        self.save_ms = 0
        self.save_ts = 0.0
        self.backup_ts = 0.0
        self.steam = 0
        self.start_ts = 0.0
        self.last_line = 0.0

    def alive(self, t):
        self.running = True
        self.last_alive = max(self.last_alive, t)

    def feed(self, line):
        m = TS.match(ANSI.sub("", line).rstrip("\r\n"))
        if not m:
            return
        mo, d, y, hh, mi, ss, msg = m.groups()
        try:
            when = datetime(int(y), int(mo), int(d), int(hh), int(mi), int(ss))
            t = when.timestamp()
            # EN: clocks went back in autumn: this is the second 02:30, not the first
            # RU: осенью часы перевели назад: это второе 02:30, а не первое
            if t < self.last_line:
                t = when.replace(fold=1).timestamp()
            self.last_line = t
        except (ValueError, OverflowError):
            return
        self.lines += 1
        if (x := R_CONN.match(msg)):
            self.connections, self.zdos = int(x.group(1)), int(x.group(2))
            if self.connections == 0:
                self.online.clear()
            self.alive(t)
        elif (x := R_SESSION_ACT.match(msg)):
            self.server_name = x.group(1)
            if x.group(2):
                self.join_code = x.group(2)
            self.alive(t)
        elif (x := R_SESSION_REG.match(msg)):
            self.server_name, self.join_code = x.group(1), x.group(2)
            if not self.start_ts:
                self.start_ts = t
            self.alive(t)
        elif (x := R_CHAR.match(msg)):
            name, uid = x.group(1).strip(), x.group(2)
            if uid == "0":
                return
            prev = self.online.get(uid)
            # EN: respawn: same uid, keep the join time
            # RU: возрождение: тот же uid, время входа остаётся
            self.online[uid] = (name, prev[1] if prev else t)
            self.last_seen[name] = t
            self.alive(t)
        elif (x := R_ABANDON.match(msg)):
            self.online.pop(x.group(1), None)
        elif R_JOIN.match(msg):
            self.joins += 1
            self.alive(t)
        elif R_LOST.match(msg):
            self.leaves += 1
        elif (x := R_SAVE_DONE.match(msg)):
            self.save_ms, self.save_ts = int(x.group(1)), t
            self.saves += 1
            self.alive(t)
        elif (x := R_SAVE_NUM.search(msg)):
            self.save_number = int(x.group(1))
        elif (x := R_LOADWORLD.match(msg)):
            self.world, self.save_number = x.group(1), int(x.group(2))
        elif R_BACKUP.match(msg):
            self.backup_ts = t
        elif (x := R_VERSION.match(msg)):
            self.version = x.group(1)
        elif R_STEAM_ON.match(msg):
            self.steam = 1
        elif R_STEAM_OFF.match(msg):
            self.steam = 0
        elif R_STOP.match(msg):
            self.running = False
            self.online.clear()
            self.connections = 0

    def render(self, stale, log_path):
        now = time.time()
        with self.lock:
            up = 1 if self.running and now - self.last_alive <= stale else 0
            players = len(self.online) if up else 0
            L = []

            def g(name, help_, value, labels=None, typ="gauge"):
                L.append(f"# HELP {name} {help_}")
                L.append(f"# TYPE {name} {typ}")
                if isinstance(value, list):
                    for lab, v in value:
                        L.append(f"{name}{{{lab}}} {v}")
                else:
                    L.append(f"{name}{('{' + labels + '}') if labels else ''} {value}")

            g("a2s_server_up", "1 = the server is alive: fresh lines in the log and no stop", up)
            g("a2s_server_players", "Players in the world now", players)
            g("a2s_server_max_players", "Player slots", self.max_players)
            g("a2s_server_info", "Server name, world and version",
              1, f'server_name="{esc(self.server_name)}",map="{esc(self.world)}",game="Valheim",version="{esc(self.version)}"')
            g("valheim_connections", "Connections, updated every 10 minutes", self.connections if up else 0)
            g("valheim_zdos", "World objects (ZDOs), updated every 10 minutes", self.zdos)
            g("valheim_player_online", "Players online, the value is the join time",
              [(f'player_name="{esc(n)}"', int(t0)) for n, t0 in self.online.values()] if up else [])
            g("valheim_player_last_seen_timestamp_seconds", "Last time the player entered the world",
              [(f'player_name="{esc(n)}"', int(t1)) for n, t1 in sorted(self.last_seen.items())])
            g("valheim_player_joins_total", "Players joined", self.joins, typ="counter")
            g("valheim_player_disconnects_total", "Players left", self.leaves, typ="counter")
            g("valheim_world_saves_total", "World saves", self.saves, typ="counter")
            g("valheim_world_save_number", "Number of the last world save", self.save_number)
            g("valheim_world_save_duration_seconds", "Duration of the last world save", self.save_ms / 1000)
            g("valheim_world_last_save_timestamp_seconds", "Time of the last world save", int(self.save_ts))
            g("valheim_world_last_backup_timestamp_seconds", "Time of the last automatic world backup", int(self.backup_ts))
            g("valheim_steam_connected", "1 = the server is connected to Steam", self.steam if up else 0)
            g("valheim_server_start_timestamp_seconds", "Start of the server, 0 = it is down", int(self.start_ts) if up else 0)
            g("valheim_join_code_info", "Crossplay join code", 1, f'join_code="{esc(self.join_code)}"')
            g("valheim_last_alive_timestamp_seconds", "Last line that shows the server is alive", int(self.last_alive))
            g("valheim_exporter_info", "Version of the exporter", 1, f'version="{VERSION}"')
            g("valheim_exporter_log_lines_total", "Log lines read", self.lines, typ="counter")
            g("valheim_exporter_log_resets_total", "How many times the log started again", self.resets, typ="counter")
            readable = os.access(log_path, os.R_OK)
            g("valheim_exporter_log_readable", "1 = the exporter can read the log", int(readable))
            if readable:
                g("valheim_exporter_log_mtime_seconds", "Last change of the log file", int(os.stat(log_path).st_mtime))
        return "\n".join(L) + "\n"


class Save:
    """EN: --worlds: the last finished save of the world.

       worlds_local/<world>/_main.N.db2 is written next to _main.N.ok when the save N is complete.
       db2: int32 world version, double netTime (seconds), int32 length of a gzip block. In the block: int32 N, N * int32 (zones),
       int32, int32 count of global keys, the keys (.NET strings: 7-bit length, then UTF-8). The rest of the block is not needed.
       The file is opened only when a new save appears.
    RU: --worlds: последнее завершённое сохранение мира.

       worlds_local/<world>/_main.N.db2 пишется рядом с _main.N.ok, когда сохранение N завершено.
       db2: int32 версия мира, double netTime (секунды), int32 длина блока gzip. В блоке: int32 N, N * int32 (зоны),
       int32, int32 число глобальных ключей, ключи (строки .NET: длина по 7 бит, затем UTF-8). Остаток блока не нужен.
       Файл открывается, только когда появляется новое сохранение.
    """
    R_DB = re.compile(r"_main\.(\d+)\.db2$")
    DAY = 1800                                       # seconds of world time in one day · секунд времени мира в одном дне
    # EN: main bosses in the order of the game, key defeated_<id>
    # RU: главные боссы в порядке игры, ключ defeated_<id>
    BOSSES = (("eikthyr", "Eikthyr"), ("gdking", "The Elder"), ("bonemass", "Bonemass"), ("dragon", "Moder"),
              ("goblinking", "Yagluth"), ("queen", "The Queen"), ("fader", "Fader"))

    def __init__(self, base, world="", world_from_log=lambda: ""):
        self.lock = threading.Lock()
        self.base = base
        # EN: folder name; empty = the world from the log, then any
        # RU: имя папки; пусто = мир из журнала, иначе любой
        self.world = world
        self.world_from_log = world_from_log
        self.key = None   # (path, number, mtime) of the last file read · (путь, номер, mtime) последнего прочитанного файла
        self.number = 0
        self.worldver = 0
        self.nettime = 0.0
        self.keys = []
        self.db2_bytes = self.chunk_bytes = self.chunk_files = 0
        self.errors = 0
        self.next_poll = 0.0

    @staticmethod
    def read_str(b, p):
        n, shift = 0, 0
        while True:
            c = b[p]
            p += 1
            n |= (c & 0x7F) << shift
            if c < 0x80:
                break
            shift += 7
            if shift > 28:
                raise ValueError("bad string length")
        if p + n > len(b):
            raise ValueError("string after the end of the block")
        return b[p:p + n].decode("utf-8", "replace"), p + n

    MAX_BLOCK = 64 << 20   # the block is a few MB even in a big world · даже в большом мире блок всего несколько МБ

    @classmethod
    def parse(cls, path):
        with open(path, "rb") as f:
            size = os.fstat(f.fileno()).st_size
            head = f.read(16)
            if len(head) < 16:
                raise ValueError("the file is too short")
            ver, nettime, ln = struct.unpack("<idi", head)
            if not (math.isfinite(nettime) and 0 <= nettime < 1e12):
                # EN: NaN or inf would break every /metrics answer
                # RU: NaN или inf испортили бы каждый ответ /metrics
                raise ValueError(f"bad world time {nettime}")
            if not 0 < ln <= min(size - 16, cls.MAX_BLOCK):
                raise ValueError(f"bad block length {ln}")
            # EN: only the header and the block, not the whole file
            # RU: только заголовок и блок, а не весь файл
            block = f.read(ln)
        data = zlib.decompressobj(16 + zlib.MAX_WBITS).decompress(block, cls.MAX_BLOCK)
        n = struct.unpack_from("<i", data, 0)[0]
        if not 0 <= n <= 1 << 22:
            raise ValueError(f"bad count of zones {n}")
        p = 4 + n * 4 + 4
        kc = struct.unpack_from("<i", data, p)[0]
        p += 4
        if not 0 <= kc <= 1000:
            raise ValueError(f"bad count of global keys {kc}")
        keys = []
        for _ in range(kc):
            k, p = cls.read_str(data, p)
            keys.append(k)
        return ver, nettime, keys, size

    def folder(self):
        name = self.world or self.world_from_log()
        if name and os.path.isdir(os.path.join(self.base, name)):
            return glob.escape(name)
        return "*"

    def poll(self, force=False):
        if not force and time.time() < self.next_poll:
            return
        self.next_poll = time.time() + 30
        best = None
        for f in glob.glob(os.path.join(glob.escape(self.base), self.folder(), "_main.*.db2")):
            m = self.R_DB.search(f)
            if m and os.path.exists(f[:-4] + ".ok") and (best is None or int(m.group(1)) > best[1]):
                best = (f, int(m.group(1)))
        if not best:
            return
        try:
            key = (best[0], best[1], os.stat(best[0]).st_mtime)
        # EN: the game removed the old save right now: try again later
        # RU: игра как раз удалила старое сохранение: попробуем позже
        except OSError:
            return
        if key == self.key:
            return
        try:
            ver, nettime, keys, size = self.parse(best[0])
        except Exception as e:
            with self.lock:
                self.errors += 1
                # EN: don't try this file again, wait for the next save
                # RU: этот файл больше не пробуем, ждём следующего сохранения
                self.key = key
            print(f"save: {os.path.basename(best[0])}: {e!r}", file=sys.stderr, flush=True)
            return
        d = os.path.dirname(best[0])
        cb, cn = 0, 0
        for x in os.listdir(d):
            if x.endswith(".chunk"):
                try:
                    cb += os.path.getsize(os.path.join(d, x))
                    cn += 1
                except OSError:
                    pass
        with self.lock:
            self.key, self.number, self.worldver, self.nettime, self.keys = key, best[1], ver, nettime, sorted(keys)
            self.db2_bytes, self.chunk_bytes, self.chunk_files = size, cb, cn

    def render(self):
        L = []
        with self.lock:
            ok = self.key is not None and self.number > 0
            one = lambda v: [("", v)] if ok else []
            names = {k.split(" ", 1)[0] for k in self.keys}
            metric(L, "valheim_world_day", "Day of the world from the last save (world time / 1800 s)", one(int(self.nettime // self.DAY)))
            metric(L, "valheim_world_time_seconds", "World time from the last save", one(round(self.nettime, 1)))
            metric(L, "valheim_world_file_version", "Version of the world format in the save", one(self.worldver))
            # EN: a key can be "name value", for example "activebosses 0"
            # RU: ключ может быть вида «имя значение», например «activebosses 0»
            metric(L, "valheim_world_global_key", "Global key of the world from the last save (defeated_* = a boss is defeated)",
                   [(f'key="{esc(k.split(" ", 1)[0])}",value="{esc(k.split(" ", 1)[1] if " " in k else "")}"', 1)
                    for k in self.keys] if ok else [])
            metric(L, "valheim_world_boss_defeated", "1 = the boss is defeated in this world",
                   [(f'boss="{b}",order="{i}"', 1 if f"defeated_{k}" in names else 0) for i, (k, b) in enumerate(self.BOSSES, 1)]
                   if ok else [])
            metric(L, "valheim_world_bosses_defeated", f"Main bosses defeated, of {len(self.BOSSES)}",
                   one(sum(1 for k, _ in self.BOSSES if f"defeated_{k}" in names)))
            metric(L, "valheim_world_save_bytes", "Size of the last save: db2 = the world file, chunks = all *.chunk files",
                   [('file="db2"', self.db2_bytes), ('file="chunks"', self.chunk_bytes)] if ok else [])
            metric(L, "valheim_world_chunk_files", "Count of *.chunk files in the world folder", one(self.chunk_files))
            metric(L, "valheim_world_save_file_number", "Number of the last finished save file (_main.N.ok)", one(self.number))
            metric(L, "valheim_world_save_parse_errors_total", "Save files that could not be read", [("", self.errors)], "counter")
        return "\n".join(L) + "\n"


def follow_world(save, interval=30.0):
    problem = None
    while True:
        try:
            save.poll()
            problem = None
        except Exception as e:
            if repr(e) != problem:
                problem = repr(e)
                print(f"worlds: {problem}", file=sys.stderr, flush=True)
        time.sleep(interval)


class Mods:
    """EN: --bepinex: plugins of a modded server, their errors and updates.
    RU: --bepinex: плагины сервера с модами, их ошибки и обновления.
    """
    # EN: first line of every start
    # RU: первая строка каждого запуска
    R_HEAD = re.compile(r"^\[Message:\s*BepInEx\] BepInEx \S+ - valheim_server")
    R_LOADING = re.compile(r"^\[Info\s*:\s*BepInEx\] Loading \[(.+) (\d[^ \]]*)\]")
    R_DONE = re.compile(r"^\[Message:\s*BepInEx\] Chainloader startup complete")
    R_LEVEL = re.compile(r"^\[(Error|Fatal|Warning)\s*:\s*([^\]]+?)\s*\]")
    R_EXC = re.compile(r"\b[A-Za-z.]*Exception\b")
    # EN: lines of the game have a date
    # RU: в строках игры есть дата
    R_DATE = re.compile(r"\] (\d\d)/(\d\d)/(\d{4}) (\d\d):(\d\d):(\d\d): ")
    # EN: the Dedicated Simulation mod writes these every 5 minutes. Only lines of the mod itself, from the start of the line:
    #   another mod could write the chat of the players to this log, and a player must not invent lag or players here.
    # RU: мод Dedicated Simulation пишет их каждые 5 минут. Берутся только строки самого мода, с начала строки:
    #   другой мод может писать в этот журнал чат игроков, а игрок не должен придумывать здесь лаги или игроков.
    DS = r"^\[(?:Info|Message|Warning)\s*:\s*(?:Sarkastic\.gg )?Dedicated Simulation\s*\]\s*"
    R_PERF = re.compile(DS + r"Performance over \d+ min, (\d+) player\(s\): ([\d.]+) FPS, frame avg ([\d.]+) ms, median ([\d.]+), "
                        r"95% ([\d.]+), 99% ([\d.]+), worst ([\d.]+) ms, (\d+) over 100 ms")
    R_NET = re.compile(DS + r"Networking (.+?): send queue full in ([\d.,]+)% of (\d+) send ticks, at most (\d+) of (\d+) KB queued")
    # EN: a Steam or PlayFab id next to the name
    # RU: Steam или PlayFab id рядом с именем
    R_PLATFORM_ID = re.compile(r"\s*[\(\[]?\b(?:Steam|PlayFab|Xbox)?_?\d{8,}\b[\)\]]?\s*", re.I)
    # EN: seconds a Networking line is shown, the mod writes every 5 minutes
    # RU: сколько секунд показывать строку Networking, мод пишет каждые 5 минут
    NET_WINDOW = 900
    MAX_PLAYERS = 100   # players kept from Networking lines · сколько игроков хранить из строк Networking
    MAX_NAME = 64                                    # characters of a nickname in a label · символов ника в метке
    # EN: sources of errors with their own label, the rest are "other"
    # RU: источники ошибок со своей меткой, остальные идут в "other"
    MAX_SOURCES = 50
    PACKAGES_TTL = 60   # seconds the list of packages is kept · сколько секунд хранить список пакетов
    R_NAME = re.compile(r"[A-Za-z0-9_]+")   # Thunderstore names, fullmatch only · имена Thunderstore, только fullmatch
    # EN: Thunderstore versions, fullmatch only
    # RU: версии Thunderstore, только fullmatch
    R_VERSION = re.compile(r"\d{1,9}\.\d{1,9}\.\d{1,9}")
    SKIP = ("BepInExPack_Valheim",)   # the loader, not a plugin · загрузчик, а не плагин

    def __init__(self, base, check_every):
        self.lock = threading.Lock()
        self.base = base
        self.log_path = os.path.join(base, "LogOutput.log")
        self.check_every = check_every
        self.readable = 0
        self.loaded = {}                             # plugin -> version, this start · плагин -> версия, этот запуск
        self.startup_done = 0
        self.start_ts = 0.0
        # EN: (level, source) -> lines, this start
        # RU: (уровень, источник) -> строк, этот запуск
        self.errors = collections.Counter()
        self.errors_total = collections.Counter()
        self.exceptions = 0
        # EN: (players, fps, avg, median, p95, p99, worst, slow frames)
        # RU: (игроки, fps, среднее, медиана, p95, p99, худшее, медленные кадры)
        self.perf = None
        self.perf_ts = 0.0
        # EN: player -> (ratio, ticks, max KB, limit KB, time read)
        # RU: игрок -> (доля, тики, макс. КБ, предел КБ, время чтения)
        self.net = {}
        self.latest = {}   # "author/package" -> (latest version, deprecated) · "автор/пакет" -> (последняя версия, устарел)
        self.check_ts = 0.0
        self.check_errors = 0
        self.lines = 0
        self.sources = set()   # sources of errors that have their own label · источники ошибок, у которых есть своя метка
        self.pkgs, self.pkgs_ts = [], None

    def packages(self):
        # EN: the r2modman / Thunderstore layout: plugins/<Author>-<Package>/manifest.json. Read again once a minute, not on every scrape
        # RU: раскладка r2modman / Thunderstore: plugins/<Author>-<Package>/manifest.json. Перечитывается раз в минуту, а не при каждом опросе
        now = time.time()
        if self.pkgs_ts is not None and 0 <= now - self.pkgs_ts < self.PACKAGES_TTL:
            return self.pkgs
        out = []
        for path in sorted(glob.glob(os.path.join(glob.escape(self.base), "plugins", "*", "manifest.json"))):
            author, _, name = os.path.basename(os.path.dirname(path)).partition("-")
            if not (self.R_NAME.fullmatch(author) and self.R_NAME.fullmatch(name)) or name in self.SKIP:
                continue
            try:
                with open(path, encoding="utf-8-sig") as f:
                    o = json.loads(f.read(1 << 20))
            except (OSError, ValueError):
                continue
            if isinstance(o, dict) and str(o.get("name", "")).lower() == name.lower():
                out.append((author, name, str(o.get("version_number") or "")[:32]))
        self.pkgs, self.pkgs_ts = out, now
        return out

    def player(self, raw):
        # EN: the nickname for a label: without a platform id, not too long
        # RU: ник для метки: без id платформы и не слишком длинный
        name = self.R_PLATFORM_ID.sub(" ", raw).strip()[:self.MAX_NAME].strip()
        return name or None

    def prune_net(self, now):
        for p in [p for p, v in self.net.items() if not 0 <= now - v[4] <= self.NET_WINDOW]:
            del self.net[p]

    def feed(self, line):
        line = ANSI.sub("", line)
        self.lines += 1
        if self.R_HEAD.match(line):
            self.loaded.clear()
            self.errors.clear()
            self.exceptions = self.startup_done = 0
            self.start_ts, self.perf, self.net = 0.0, None, {}
            return
        if (x := self.R_NET.match(line)):
            now, name = time.time(), self.player(x.group(1))
            self.prune_net(now)
            if name and (name in self.net or len(self.net) < self.MAX_PLAYERS):
                try:
                    self.net[name] = (float(x.group(2).replace(",", ".")) / 100, int(x.group(3)), int(x.group(4)),
                                      int(x.group(5)), now)
                # EN: "1.2.3%": skip this line, not the rest of the batch
                # RU: "1.2.3%": пропускаем эту строку, а не остаток пачки
                except ValueError:
                    pass
            return
        if not self.start_ts and (x := self.R_DATE.search(line)):
            mo, d, y, h, mi, s = (int(v) for v in x.groups())
            try:
                self.start_ts = datetime(y, mo, d, h, mi, s).timestamp()
            except (ValueError, OverflowError):
                pass
        if (x := self.R_LOADING.match(line)):
            self.loaded[x.group(1).strip()] = x.group(2)
        elif self.R_DONE.match(line):
            self.startup_done = 1
        elif (x := self.R_PERF.match(line)):
            try:
                self.perf = tuple(float(v) for v in x.groups())
                self.perf_ts = time.time()
            # EN: "1.2.3 FPS": skip this line, not the rest of the batch
            # RU: "1.2.3 FPS": пропускаем эту строку, а не остаток пачки
            except ValueError:
                pass
        elif (x := self.R_LEVEL.match(line)):
            source = x.group(2)[:self.MAX_NAME]
            if source not in self.sources:
                if len(self.sources) >= self.MAX_SOURCES:
                    source = "other"
                else:
                    self.sources.add(source)
            key = (x.group(1), source)
            self.errors[key] += 1
            self.errors_total[key] += 1
            if self.R_EXC.search(line):
                self.exceptions += 1

    def check_updates(self):
        res, bad = {}, 0
        for a, n, _v in self.packages():
            try:
                req = urllib.request.Request(f"https://thunderstore.io/api/experimental/package/{a}/{n}/",
                                             headers={"User-Agent": f"valheim-exporter/{VERSION}"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    body = r.read((1 << 20) + 1)
                if len(body) > 1 << 20:
                    raise ValueError("the answer is bigger than 1 MiB")
                o = json.loads(body)
                latest = (o.get("latest") or {}).get("version_number") if isinstance(o, dict) else None
                if not isinstance(o, dict) or not isinstance(latest, str) or not self.R_VERSION.fullmatch(latest):
                    raise ValueError("no version like 1.2.3 in the answer")
                res[f"{a}/{n}"] = (latest, o.get("is_deprecated") is True)
            # EN: no network or Thunderstore is down: try again next time
            # RU: нет сети или Thunderstore не работает: попробуем в следующий раз
            except Exception as e:
                bad += 1
                print(f"check updates {a}/{n}: {e!r}", file=sys.stderr, flush=True)
            time.sleep(1)
        with self.lock:
            self.latest.update(res)
            self.check_ts = time.time()
            self.check_errors += bad

    def render(self):
        L = []
        pkgs = self.packages()
        now = time.time()
        with self.lock:
            metric(L, "valheim_mods_log_readable", "1 = the exporter can read BepInEx/LogOutput.log", [("", self.readable)])
            metric(L, "valheim_mods_loaded_plugins", "Plugins loaded by BepInEx in this start", [("", len(self.loaded))])
            metric(L, "valheim_mods_startup_complete", "1 = BepInEx loaded all plugins (Chainloader startup complete)",
                   [("", self.startup_done)])
            metric(L, "valheim_mods_log_start_timestamp_seconds", "First line with a date in the BepInEx log. Much older than "
                   "valheim_server_start_timestamp_seconds = the server started without BepInEx", [("", int(self.start_ts))])
            metric(L, "valheim_mod_loaded_info", "Loaded plugin and its version",
                   [(f'plugin="{esc(p)}",version="{esc(v)}"', 1) for p, v in sorted(self.loaded.items())])
            metric(L, "valheim_mods_log_errors", "Error, Fatal and Warning lines in the BepInEx log in this start",
                   [(f'level="{esc(lv)}",source="{esc(s)}"', n) for (lv, s), n in sorted(self.errors.items())])
            metric(L, "valheim_mods_log_errors_total", "Error, Fatal and Warning lines in the BepInEx log since the exporter started",
                   [(f'level="{esc(lv)}",source="{esc(s)}"', n) for (lv, s), n in sorted(self.errors_total.items())], "counter")
            metric(L, "valheim_mods_exceptions", "Lines with an exception in the BepInEx log in this start", [("", self.exceptions)])
            metric(L, "valheim_mods_log_lines_total", "BepInEx log lines read", [("", self.lines)], "counter")
            metric(L, "valheim_mods_packages", "Thunderstore packages in BepInEx/plugins", [("", len(pkgs))])
            rows, upd = [], []
            for a, n, v in pkgs:
                lt, dep = self.latest.get(f"{a}/{n}", ("", False))
                rows.append((f'package="{esc(a)}/{esc(n)}",version="{esc(v)}",latest="{esc(lt)}",deprecated="{int(dep)}"', 1))
                upd.append((f'package="{esc(a)}/{esc(n)}"', 1 if lt not in ("", v) else 0))
            metric(L, "valheim_mod_package_info", "Installed Thunderstore package, its version and the latest one (empty = not checked)",
                   rows)
            metric(L, "valheim_mod_update_available", "1 = Thunderstore has another version of the package", upd)
            metric(L, "valheim_mod_update_check_timestamp_seconds", "Last check of Thunderstore, 0 = never or turned off",
                   [("", int(self.check_ts))])
            metric(L, "valheim_mod_update_check_errors_total", "Failed requests to Thunderstore", [("", self.check_errors)], "counter")
            if self.perf:
                pl, fps, avg, med, p95, p99, worst, slow = self.perf
                metric(L, "valheim_ds_perf_players", "Dedicated Simulation: players in the 5 minutes", [("", int(pl))])
                metric(L, "valheim_ds_server_fps", "Dedicated Simulation: average server FPS in 5 minutes", [("", fps)])
                metric(L, "valheim_ds_frame_ms", "Dedicated Simulation: server frame time in 5 minutes",
                       [('stat="avg"', avg), ('stat="median"', med), ('stat="p95"', p95), ('stat="p99"', p99), ('stat="worst"', worst)])
                metric(L, "valheim_ds_slow_frames", "Dedicated Simulation: frames longer than 100 ms in 5 minutes", [("", int(slow))])
                metric(L, "valheim_ds_perf_timestamp_seconds", "When the last Performance line was read", [("", int(self.perf_ts))])
            # EN: old lines go away from memory too, not only from the output
            # RU: старые строки уходят и из памяти, а не только из вывода
            self.prune_net(now)
            net = self.net
            P = lambda p: f'player="{esc(p)}"'
            metric(L, "valheim_ds_net_queue_full_ratio", "Dedicated Simulation: share of send ticks with a full queue in 5 minutes "
                   "(0..1, lag on the server side)", [(P(p), round(v[0], 4)) for p, v in sorted(net.items())])
            metric(L, "valheim_ds_net_send_ticks", "Dedicated Simulation: send ticks in 5 minutes", [(P(p), v[1]) for p, v in sorted(net.items())])
            metric(L, "valheim_ds_net_queue_max_kb", "Dedicated Simulation: most data in the send queue in 5 minutes and the limit, KB",
                   [(f'{P(p)},kind="max"', v[2]) for p, v in sorted(net.items())] +
                   [(f'{P(p)},kind="limit"', v[3]) for p, v in sorted(net.items())])
        return "\n".join(L) + "\n"


def follow_mods(mods, interval=5.0):
    # EN: like follow(), but only the first line of a new start (R_HEAD) resets the state:
    #   logrotate with copytruncate only makes the file shorter
    # RU: как follow(), но состояние сбрасывает только первая строка нового запуска (R_HEAD):
    #   logrotate с copytruncate лишь делает файл короче
    f, ino, pos, buf, problem = None, None, 0, b"", None
    while True:
        try:
            try:
                s = os.stat(mods.log_path)
            # EN: no BepInEx (yet): quiet, valheim_mods_log_readable 0
            # RU: BepInEx (ещё) нет: молчим, valheim_mods_log_readable 0
            except FileNotFoundError:
                mods.readable = 0
                time.sleep(interval)
                continue
            if f is None or s.st_ino != ino or s.st_size < pos:
                if f:
                    f.close()
                f = open(mods.log_path, "rb")
                ino, pos, buf = s.st_ino, 0, b""
            mods.readable = 1
            if s.st_size > pos:
                f.seek(pos)
                chunk = f.read()
                pos = f.tell()
                buf += chunk
                *lines, buf = buf.split(b"\n")
                with mods.lock:
                    for ln in lines:
                        mods.feed(ln.decode("utf-8", "replace").rstrip("\r"))
            problem = None
        except Exception as e:
            mods.readable = 0
            if repr(e) != problem:
                problem = repr(e)
                print(f"bepinex: {problem}", file=sys.stderr, flush=True)
        time.sleep(interval)


def check_loop(mods):
    time.sleep(120)                                  # let the server start first · даём серверу сначала запуститься
    while True:
        try:
            mods.check_updates()
        except Exception as e:
            print(f"check updates: {e!r}", file=sys.stderr, flush=True)
        time.sleep(mods.check_every)


def follow(path, st, interval=2.0):
    # EN: bytes, not text: the position is a real offset even if a letter is cut in half at the end of the file
    # RU: байты, а не текст: позиция остаётся настоящим смещением, даже если буква в конце файла разрезана пополам
    f, ino, pos, buf, problem = None, None, 0, b"", None
    while True:
        try:
            s = os.stat(path)
            if f is None or s.st_ino != ino or s.st_size < pos:
                if f:
                    f.close()
                    with st.lock:
                        st.resets += 1
                        st.reset_session()
                f = open(path, "rb")
                ino, pos, buf = s.st_ino, 0, b""
            if s.st_size > pos:
                f.seek(pos)
                chunk = f.read()
                pos = f.tell()
                buf += chunk
                *lines, buf = buf.split(b"\n")
                with st.lock:
                    for ln in lines:
                        st.feed(ln.decode("utf-8", "replace"))
            problem = None
        # EN: one strange line must not stop the exporter
        # RU: одна странная строка не должна останавливать экспортёр
        except Exception as e:
            if repr(e) != problem:   # say it once, not every 2 seconds · сообщаем один раз, а не каждые 2 секунды
                problem = repr(e)
                print(f"{path}: {problem}", file=sys.stderr, flush=True)
        time.sleep(interval)


def env_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def main():
    ap = argparse.ArgumentParser(description="Valheim server metrics for Prometheus from the console log")
    ap.add_argument("--log", default="/logs/vhserver-console.log", help="console log of the server")
    ap.add_argument("--listen", default="0.0.0.0", help="address to listen on")
    ap.add_argument("--port", type=int, default=27001)
    ap.add_argument("--max-players", type=int, default=10, help="player slots, 10 in the vanilla game")
    ap.add_argument("--stale", type=int, default=900, help="seconds without news in the log before a2s_server_up becomes 0")
    ap.add_argument("--worlds", default="", help="optional: the worlds_local folder, for the day, bosses and size of the save")
    ap.add_argument("--world", default="", help="folder of the world in --worlds, default: the world from the log")
    ap.add_argument("--bepinex", default="", help="optional: the BepInEx folder of a modded server")
    ap.add_argument("--check-updates", type=int, default=env_int("CHECK_UPDATES", 21600),
                    help="with --bepinex: ask Thunderstore for new versions every N seconds, 0 = never (env CHECK_UPDATES)")
    ap.add_argument("--once", action="store_true", help="print the metrics and exit")
    a = ap.parse_args()
    st = State(a.max_players)
    save = Save(a.worlds, a.world, lambda: st.world) if a.worlds else None
    mods = Mods(a.bepinex, a.check_updates) if a.bepinex else None

    def render():
        return (st.render(a.stale, a.log) + (save.render() if save else "") + (mods.render() if mods else ""))

    if a.once:
        with open(a.log, encoding="utf-8", errors="replace") as f:
            for ln in f:
                st.feed(ln)
        if save:
            try:
                save.poll(force=True)
            # EN: a broken or missing save must not stop --once
            # RU: испорченное или отсутствующее сохранение не должно мешать --once
            except Exception as e:
                print(f"worlds: {e!r}", file=sys.stderr, flush=True)
        if mods and os.path.exists(mods.log_path):
            mods.readable = 1
            with open(mods.log_path, encoding="utf-8", errors="replace") as f:
                for ln in f:
                    mods.feed(ln.rstrip("\r\n"))
        sys.stdout.write(render())
        return
    # EN: In a container this process is PID 1, and PID 1 ignores SIGTERM without a handler: every stop took 10 s
    # RU: В контейнере у этого процесса PID 1, а PID 1 без обработчика игнорирует SIGTERM: каждая остановка занимала 10 с
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    threading.Thread(target=follow, args=(a.log, st), daemon=True).start()
    if save:
        threading.Thread(target=follow_world, args=(save,), daemon=True).start()
    if mods:
        threading.Thread(target=follow_mods, args=(mods,), daemon=True).start()
        if a.check_updates > 0:
            threading.Thread(target=check_loop, args=(mods,), daemon=True).start()

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.split("?")[0] != "/metrics":
                self.send_response(404)
                self.end_headers()
                return
            body = render().encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    extra = "".join(f" + {p}" for p in (a.worlds, a.bepinex) if p)
    check = f", Thunderstore every {a.check_updates} s" if mods and a.check_updates > 0 else ""
    print(f"valheim-exporter {VERSION}: {a.log}{extra} -> :{a.port}/metrics{check}", flush=True)
    http.server.ThreadingHTTPServer((a.listen, a.port), H).serve_forever()


if __name__ == "__main__":
    main()
