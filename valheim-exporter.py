#!/usr/bin/env python3
"""valheim-exporter: metrics of a Valheim server for Prometheus, taken from its console log.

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

The main metrics have the same names as in a2s-exporter (a2s_server_up, a2s_server_players, ...),
so dashboards and alerts for other game servers work with Valheim too.

LinuxGSM starts a new log on every start of the server. Then the session starts from zero,
the counters (_total) keep growing.

Valheim writes local time without a time zone. Set TZ to the time zone of the game server
if it is not UTC.

Run:
  valheim-exporter.py --log /logs/vhserver-console.log
  valheim-exporter.py --log ... --once                   print the metrics and exit
"""
import argparse, http.server, os, re, sys, threading, time
from datetime import datetime

TS = re.compile(r"^(\d\d)/(\d\d)/(\d{4}) (\d\d):(\d\d):(\d\d): (.*)$")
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


class State:
    def __init__(self, max_players):
        self.lock = threading.Lock()
        self.max_players = max_players
        self.joins = 0
        self.leaves = 0
        self.saves = 0
        self.lines = 0
        self.resets = 0
        self.last_seen = {}          # nickname -> last time the player entered the world
        self.reset_session()

    def reset_session(self):
        self.running = False         # the session is registered and not stopped
        self.last_alive = 0.0        # time of the last line that shows the server is alive
        self.server_name = ""
        self.world = ""
        self.version = ""
        self.join_code = ""
        self.connections = 0
        self.zdos = 0
        self.online = {}             # uid -> (nickname, join time)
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
        m = TS.match(line.rstrip("\r\n"))
        if not m:
            return
        mo, d, y, hh, mi, ss, msg = m.groups()
        try:
            when = datetime(int(y), int(mo), int(d), int(hh), int(mi), int(ss))
            t = when.timestamp()
            if t < self.last_line:                   # clocks went back in autumn: this is the second 02:30, not the first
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
            self.online[uid] = (name, prev[1] if prev else t)   # respawn: same uid, keep the join time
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
            g("valheim_exporter_log_lines_total", "Log lines read", self.lines, typ="counter")
            g("valheim_exporter_log_resets_total", "How many times the log started again", self.resets, typ="counter")
            readable = os.access(log_path, os.R_OK)
            g("valheim_exporter_log_readable", "1 = the exporter can read the log", int(readable))
            if readable:
                g("valheim_exporter_log_mtime_seconds", "Last change of the log file", int(os.stat(log_path).st_mtime))
        return "\n".join(L) + "\n"


def follow(path, st, interval=2.0):
    # bytes, not text: the position is a real offset even if a letter is cut in half at the end of the file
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
        except Exception as e:                       # one strange line must not stop the exporter
            if repr(e) != problem:                   # say it once, not every 2 seconds
                problem = repr(e)
                print(f"{path}: {problem}", file=sys.stderr, flush=True)
        time.sleep(interval)


def main():
    ap = argparse.ArgumentParser(description="Valheim server metrics for Prometheus from the console log")
    ap.add_argument("--log", default="/logs/vhserver-console.log", help="console log of the server")
    ap.add_argument("--listen", default="0.0.0.0", help="address to listen on")
    ap.add_argument("--port", type=int, default=27001)
    ap.add_argument("--max-players", type=int, default=10, help="player slots, 10 in the vanilla game")
    ap.add_argument("--stale", type=int, default=900, help="seconds without news in the log before a2s_server_up becomes 0")
    ap.add_argument("--once", action="store_true", help="print the metrics and exit")
    a = ap.parse_args()
    st = State(a.max_players)
    if a.once:
        with open(a.log, encoding="utf-8", errors="replace") as f:
            for ln in f:
                st.feed(ln)
        sys.stdout.write(st.render(a.stale, a.log))
        return
    threading.Thread(target=follow, args=(a.log, st), daemon=True).start()

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.split("?")[0] != "/metrics":
                self.send_response(404)
                self.end_headers()
                return
            body = st.render(a.stale, a.log).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    print(f"valheim-exporter: {a.log} -> :{a.port}/metrics", flush=True)
    http.server.ThreadingHTTPServer((a.listen, a.port), H).serve_forever()


if __name__ == "__main__":
    main()
