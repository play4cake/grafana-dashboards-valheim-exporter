#!/usr/bin/env python3
"""EN: Run: python3 -m unittest discover -s tests
RU: Запуск: python3 -m unittest discover -s tests
"""
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime

sys.dont_write_bytecode = True
ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("valheim_exporter", ROOT / "valheim-exporter.py")
vx = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vx)


def line(text, ago=0):
    return time.strftime("%m/%d/%Y %H:%M:%S", time.localtime(time.time() - ago)) + ": " + text


START = ["Valheim version: l-1.0.0 (network version 42)", "Game server connected", "ZNet.LoadWorld: Midgard (Midgard), save number 7",
         'Session "My server" registered with join code 123456']


class Case(unittest.TestCase):
    def setUp(self):
        self.state = vx.State(10)

    def feed(self, *texts, ago=0):
        for text in texts:
            self.state.feed(line(text, ago))

    def metrics(self, stale=900):
        text = self.state.render(stale, "/nothing")
        return dict(row.rsplit(" ", 1) for row in text.splitlines() if not row.startswith("#"))

    def test_start(self):
        self.assertEqual(self.metrics()["a2s_server_up"], "0")
        self.feed(*START)
        m = self.metrics()
        self.assertEqual((m["a2s_server_up"], m["a2s_server_players"], m["valheim_steam_connected"]), ("1", "0", "1"))
        self.assertIn('a2s_server_info{server_name="My server",map="Midgard",game="Valheim",version="l-1.0.0"}', m)
        self.assertIn('valheim_join_code_info{join_code="123456"}', m)

    def test_players(self):
        self.feed(*START, "Player joined server \"My server\"", "Got character ZDOID from Astrid : -1234567:1",
                  "Got character ZDOID from Bjorn : 7654321:1", "Got character ZDOID from Astrid : -1234567:9")
        m = self.metrics()
        self.assertEqual((m["a2s_server_players"], m["valheim_player_joins_total"]), ("2", "1"))
        self.feed("Destroying abandoned non persistent zdo -1234567:1 owner -1234567")
        m = self.metrics()
        self.assertEqual(m["a2s_server_players"], "1")
        self.assertNotIn('valheim_player_online{player_name="Astrid"}', m)
        self.assertIn('valheim_player_last_seen_timestamp_seconds{player_name="Astrid"}', m)

    def test_death_is_not_a_new_player(self):
        self.feed(*START, "Got character ZDOID from Astrid : 1234567:1", "Got character ZDOID from Astrid : 0:0",
                  "Got character ZDOID from Astrid : 1234567:40")
        self.assertEqual(self.metrics()["a2s_server_players"], "1")

    def test_autumn_hour_happens_twice(self):
        old = os.environ.get("TZ")
        os.environ["TZ"] = "Europe/Berlin"
        time.tzset()
        try:
            self.state.feed('10/25/2026 02:59:00: Session "My server" registered with join code 123456')
            first = self.state.last_alive
            self.state.feed("10/25/2026 02:09:00:  Connections 0 ZDOS:1  sent:0 recv:0")
            self.assertEqual(self.state.last_alive - first, 600)
        finally:
            os.environ.pop("TZ") if old is None else os.environ.update(TZ=old)
            time.tzset()

    def test_nobody_connected(self):
        self.feed(*START, "Got character ZDOID from Olaf : 5:1", " Connections 0 ZDOS:412000  sent:0 recv:0")
        m = self.metrics()
        self.assertEqual((m["a2s_server_players"], m["valheim_zdos"]), ("0", "412000"))

    def test_saves(self):
        self.feed(*START, "World save (5/5) done. Total time [321ms]", "World saved => Save number 8", "World auto backup saved")
        m = self.metrics()
        self.assertEqual((m["valheim_world_save_duration_seconds"], m["valheim_world_save_number"], m["valheim_world_saves_total"]),
                         ("0.321", "8", "1"))

    def test_down(self):
        self.feed(*START, ago=1000)
        self.assertEqual(self.metrics()["a2s_server_up"], "0")
        self.assertEqual(self.metrics(stale=2000)["a2s_server_up"], "1")
        self.feed("Net scene destroyed")
        m = self.metrics(stale=2000)
        self.assertEqual((m["a2s_server_up"], m["valheim_steam_connected"], m["valheim_server_start_timestamp_seconds"]), ("0", "0", "0"))
        self.assertEqual(m["valheim_exporter_log_readable"], "0")

    def test_new_log_after_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = tmp + "/vhserver-console.log"

            def wait(check):
                for _ in range(200):
                    if check():
                        return True
                    time.sleep(0.02)
                return False

            with open(path, "wb") as f:
                # EN: the last letter is cut in half, the rest comes later
                # RU: последняя буква разрезана пополам, остальное придёт позже
                f.write("\n".join(map(line, START)).encode() + b"\n" + line("Got character ZDOID from Фр").encode()[:-1])
            threading.Thread(target=vx.follow, args=(path, self.state, 0.01), daemon=True).start()
            self.assertTrue(wait(lambda: self.state.running))
            with open(path, "ab") as f:
                f.write("р".encode()[-1:] + "ейя : 5:1\n".encode())
            self.assertTrue(wait(lambda: self.state.online))
            self.assertEqual([n for n, _ in self.state.online.values()], ["Фрейя"])
            self.assertEqual(self.state.resets, 0)
            os.replace(path, path + ".old")
            with open(path, "w", encoding="utf-8") as f:
                f.write(line(START[0]) + "\n")
            self.assertTrue(wait(lambda: self.state.resets == 1 and not self.state.online))


    def test_color_code_at_the_start(self):
        # EN: some console lines start with ESC[37m, "Game server connected" was lost because of it
        # RU: некоторые строки консоли начинаются с ESC[37m, из-за этого терялась строка «Game server connected»
        self.state.feed("\x1b[37m" + line(START[0]))
        self.state.feed("\x1b[37m" + line("Game server connected") + "\x1b[0m")
        self.feed(*START[2:])
        m = self.metrics()
        self.assertEqual((m["a2s_server_up"], m["valheim_steam_connected"]), ("1", "1"))
        self.assertIn('a2s_server_info{server_name="My server",map="Midgard",game="Valheim",version="l-1.0.0"}', m)


def db2(path, nettime, keys, zones=3, ver=42):
    """EN: A small world file in the format of the game: header, then a gzip block with zones and global keys.
    RU: Маленький файл мира в формате игры: заголовок, затем блок gzip с зонами и глобальными ключами.
    """
    import gzip
    import struct
    body = struct.pack("<i", zones) + b"\0\0\0\0" * zones + struct.pack("<i", 0) + struct.pack("<i", len(keys))
    for k in keys:
        b = k.encode()
        body += bytes([len(b)]) + b
    body += b"\0" + struct.pack("<i", 0)   # the rest of the block is not read · остаток блока не читается
    block = gzip.compress(body)
    pathlib.Path(path).write_bytes(struct.pack("<idi", ver, nettime, len(block)) + block)


class World(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self.tmp.name)
        (self.base / "Midgard").mkdir()
        (self.base / "Other").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def save(self, world, n, nettime, keys, ok=True):
        db2(self.base / world / f"_main.{n}.db2", nettime, keys)
        if ok:
            (self.base / world / f"_main.{n}.ok").write_bytes(b"")

    def metrics(self, save):
        save.poll(force=True)
        return dict(row.rsplit(" ", 1) for row in save.render().splitlines() if not row.startswith("#"))

    def test_day_bosses_and_size(self):
        self.save("Midgard", 41, 120 * 1800 + 900, ["defeated_eikthyr", "defeated_gdking", "activebosses 0", "nomap"])
        self.save("Midgard", 42, 121 * 1800 + 60, ["defeated_eikthyr", "defeated_gdking", "defeated_bonemass", "activebosses 0"])
        self.save("Midgard", 43, 999 * 1800, ["defeated_fader"], ok=False)            # not finished yet · ещё не завершено
        (self.base / "Midgard" / "00_00__0_1.chunk").write_bytes(b"x" * 1000)
        m = self.metrics(vx.Save(str(self.base), "Midgard"))
        self.assertEqual((m["valheim_world_day"], m["valheim_world_save_file_number"], m["valheim_world_bosses_defeated"]),
                         ("121", "42", "3"))
        self.assertEqual(m['valheim_world_boss_defeated{boss="Bonemass",order="3"}'], "1")
        self.assertEqual(m['valheim_world_boss_defeated{boss="Moder",order="4"}'], "0")
        self.assertIn('valheim_world_global_key{key="activebosses",value="0"}', m)
        self.assertNotIn('valheim_world_global_key{key="nomap",value=""}', m)
        self.assertEqual((m['valheim_world_save_bytes{file="chunks"}'], m["valheim_world_chunk_files"]), ("1000", "1"))
        self.assertGreater(int(m['valheim_world_save_bytes{file="db2"}']), 16)

    def test_world_from_the_log(self):
        self.save("Midgard", 5, 10 * 1800, [])
        self.save("Other", 900, 50 * 1800, [])
        name = ["Midgard"]
        save = vx.Save(str(self.base), "", lambda: name[0])
        self.assertEqual(self.metrics(save)["valheim_world_day"], "10")
        # EN: nothing in the log yet: the newest save of any world
        # RU: в журнале ещё ничего нет: самое новое сохранение любого мира
        name[0] = ""
        self.assertEqual(self.metrics(save)["valheim_world_day"], "50")

    def test_broken_file(self):
        (self.base / "Midgard" / "_main.7.db2").write_bytes(b"not a world")
        (self.base / "Midgard" / "_main.7.ok").write_bytes(b"")
        save = vx.Save(str(self.base), "Midgard")
        m = self.metrics(save)
        self.assertEqual(m["valheim_world_save_parse_errors_total"], "1")
        self.assertNotIn("valheim_world_day", m)
        # EN: the same file is not read again
        # RU: тот же файл второй раз не читается
        self.assertEqual(self.metrics(save)["valheim_world_save_parse_errors_total"], "1")

    def test_bad_world_time(self):
        self.save("Midgard", 8, float("nan"), ["defeated_eikthyr"])
        save = vx.Save(str(self.base), "Midgard")
        m = self.metrics(save)   # render() must not fail on NaN or inf · render() не должен падать на NaN или inf
        self.assertEqual(m["valheim_world_save_parse_errors_total"], "1")
        self.assertNotIn("valheim_world_day", m)
        self.save("Midgard", 9, float("inf"), [])
        self.assertEqual(self.metrics(save)["valheim_world_save_parse_errors_total"], "2")

    def test_save_is_not_read_whole(self):
        import struct
        self.save("Midgard", 8, 3 * 1800, ["defeated_eikthyr"])
        path = self.base / "Midgard" / "_main.8.db2"
        with open(path, "ab") as f:
            f.write(b"\0" * 100000)   # the rest of a real file is not needed · остальное из настоящего файла не нужно
        reads = []
        real_open = open

        class Watch:
            def __init__(self, f):
                self.f = f

            def __enter__(self):
                return self

            def __exit__(self, *args):
                self.f.close()

            def read(self, n=-1):
                data = self.f.read(n)
                reads.append(len(data))
                return data

            def fileno(self):
                return self.f.fileno()

        vx.open = lambda p, mode="r", *a, **k: Watch(real_open(p, mode, *a, **k))
        try:
            ver, nettime, keys, size = vx.Save.parse(str(path))
        finally:
            del vx.open
        self.assertEqual((keys, size), (["defeated_eikthyr"], path.stat().st_size))
        self.assertLess(sum(reads), 1000)
        with open(path, "r+b") as f:                         # a block length bigger than the file · длина блока больше файла
            f.write(struct.pack("<idi", 42, 1.0, 10 ** 9))
        with self.assertRaises(ValueError):
            vx.Save.parse(str(path))

    def test_save_removed_while_reading(self):
        (self.base / "Midgard" / "_main.9.ok").write_bytes(b"")
        # EN: found, then it is gone
        # RU: файл найден, а потом его уже нет
        os.symlink(self.base / "Midgard" / "gone.db2", self.base / "Midgard" / "_main.9.db2")
        m = self.metrics(vx.Save(str(self.base), "Midgard"))
        self.assertEqual(m, {"valheim_world_save_parse_errors_total": "0"})

    def test_no_save_yet(self):
        m = self.metrics(vx.Save(str(self.base / "nothing")))
        self.assertEqual(m, {"valheim_world_save_parse_errors_total": "0"})


BEPINEX = """[Message:   BepInEx] BepInEx 5.4.2333 - valheim_server (12/24/2026 10:00:00)
[Info   :   BepInEx] Running under Unity v2022.3.62
[Info   :   BepInEx] Loading [Auto Doors 1.2.0]
[Info   :   BepInEx] Loading [Server Tweaks 3.0.1]
[Message:   BepInEx] Chainloader startup complete
[Info   : Unity Log] 12/24/2026 10:00:05: Valheim version: l-1.0.0 (network version 42)
[Warning:Server Tweaks] Config value out of range, using 10
[Error  :Auto Doors] NullReferenceException: Object reference not set to an instance of an object
[Info   :Sarkastic.gg Dedicated Simulation] Performance over 5 min, 2 player(s): 49.5 FPS, frame avg 20.2 ms, median 19.8, 95% 25.1, 99% 33.0, worst 120.4 ms, 3 over 100 ms
[Info   :Sarkastic.gg Dedicated Simulation] Networking Astrid: send queue full in 2,5% of 3000 send ticks, at most 180 of 256 KB queued
"""


class Mod(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = pathlib.Path(self.tmp.name)
        self.mods = vx.Mods(str(self.base), 0)

    def tearDown(self):
        self.tmp.cleanup()

    def package(self, folder, name, version, bom=True):
        d = self.base / "plugins" / folder
        d.mkdir(parents=True)
        text = json.dumps({"name": name, "version_number": version, "website_url": "", "description": "", "dependencies": []})
        (d / "manifest.json").write_bytes(("\ufeff" if bom else "").encode() + text.encode())

    def feed(self, text):
        for ln in text.splitlines():
            self.mods.feed(ln)

    def metrics(self):
        return dict(row.rsplit(" ", 1) for row in self.mods.render().splitlines() if not row.startswith("#"))

    def test_log(self):
        self.feed(BEPINEX)
        m = self.metrics()
        self.assertEqual((m["valheim_mods_loaded_plugins"], m["valheim_mods_startup_complete"], m["valheim_mods_exceptions"]),
                         ("2", "1", "1"))
        self.assertIn('valheim_mod_loaded_info{plugin="Server Tweaks",version="3.0.1"}', m)
        self.assertEqual(m['valheim_mods_log_errors{level="Error",source="Auto Doors"}'], "1")
        self.assertEqual(m['valheim_mods_log_errors{level="Warning",source="Server Tweaks"}'], "1")
        self.assertEqual(int(m["valheim_mods_log_start_timestamp_seconds"]), int(datetime(2026, 12, 24, 10, 0, 5).timestamp()))
        self.assertEqual((m["valheim_ds_server_fps"], m['valheim_ds_frame_ms{stat="p99"}'], m["valheim_ds_slow_frames"]),
                         ("49.5", "33.0", "3"))
        self.assertEqual(m['valheim_ds_net_queue_full_ratio{player="Astrid"}'], "0.025")
        self.assertEqual(m['valheim_ds_net_queue_max_kb{player="Astrid",kind="limit"}'], "256")
        # EN: a new start of the server: the plugins of this start only, the total counter keeps growing
        # RU: новый запуск сервера: плагины только этого запуска, общий счётчик продолжает расти
        self.feed(BEPINEX.split("[Info   :   BepInEx] Loading [Server")[0])
        m = self.metrics()
        self.assertEqual((m["valheim_mods_loaded_plugins"], m["valheim_mods_startup_complete"], m["valheim_mods_exceptions"]),
                         ("1", "0", "0"))
        self.assertEqual(m['valheim_mods_log_errors_total{level="Error",source="Auto Doors"}'], "1")
        self.assertNotIn("valheim_ds_server_fps", m)

    def test_packages_and_updates(self):
        self.package("Author_1-AutoDoors", "AutoDoors", "1.2.0")
        self.package("Author_2-ServerTweaks", "ServerTweaks", "3.0.1", bom=False)
        # EN: the loader, not a plugin
        # RU: загрузчик, а не плагин
        self.package("denikson-BepInExPack_Valheim", "BepInExPack_Valheim", "5.4.2333")
        self.package("Bad-Name-1.0", "Bad", "1.0")   # not a Thunderstore folder · не папка Thunderstore
        # EN: the manifest is for another package
        # RU: манифест от другого пакета
        self.package("Author_3-Other", "NotTheSame", "1.0")
        (self.base / "plugins" / "loose.dll").write_bytes(b"")
        self.assertEqual(self.mods.packages(), [("Author_1", "AutoDoors", "1.2.0"), ("Author_2", "ServerTweaks", "3.0.1")])
        asked = []

        class Answer:
            def __init__(self, body):
                self.body = body

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self, n=-1):
                return self.body

        def urlopen(req, timeout=0):
            asked.append(req.full_url)
            if "AutoDoors" in req.full_url:
                return Answer(b'{"latest": {"version_number": "1.3.0"}, "is_deprecated": false}')
            raise OSError("no network")

        real_open, real_sleep = vx.urllib.request.urlopen, vx.time.sleep
        vx.urllib.request.urlopen, vx.time.sleep = urlopen, lambda s: None
        try:
            self.mods.check_updates()
        finally:
            vx.urllib.request.urlopen, vx.time.sleep = real_open, real_sleep
        self.assertEqual(asked, ["https://thunderstore.io/api/experimental/package/Author_1/AutoDoors/",
                                 "https://thunderstore.io/api/experimental/package/Author_2/ServerTweaks/"])
        m = self.metrics()
        self.assertEqual(m['valheim_mod_update_available{package="Author_1/AutoDoors"}'], "1")
        self.assertEqual(m['valheim_mod_update_available{package="Author_2/ServerTweaks"}'], "0")
        self.assertIn('valheim_mod_package_info{package="Author_1/AutoDoors",version="1.2.0",latest="1.3.0",deprecated="0"}', m)
        self.assertEqual((m["valheim_mods_packages"], m["valheim_mod_update_check_errors_total"]), ("2", "1"))
        self.assertNotEqual(m["valheim_mod_update_check_timestamp_seconds"], "0")

    def test_lag_lines_only_from_the_mod(self):
        # EN: a chat mod could write what players say to this log: that must not become lag or new players
        # RU: чат-мод может писать в этот журнал слова игроков: это не должно превращаться в лаги или новых игроков
        self.feed("[Info   :Chat Logger] Astrid: Networking Fake: send queue full in 99% of 1 send ticks, at most 1 of 1 KB queued\n"
                  "[Info   : Unity Log] 12/24/2026 10:00:05: Networking Fake2: send queue full in 99% of 1 send ticks, at most 1 of 1 KB queued\n"
                  "[Info   :Chat Logger] Performance over 5 min, 9 player(s): 1.0 FPS, frame avg 1.0 ms, median 1.0, 95% 1.0, "
                  "99% 1.0, worst 1.0 ms, 9 over 100 ms\n"
                  "[Message:Dedicated Simulation] Networking Bjorn: send queue full in 1.0% of 3000 send ticks, at most 10 of 256 KB queued")
        m = self.metrics()
        self.assertNotIn("valheim_ds_server_fps", m)
        self.assertEqual([k for k in m if k.startswith("valheim_ds_net_queue_full_ratio")], ['valheim_ds_net_queue_full_ratio{player="Bjorn"}'])

    def test_bad_number_skips_only_its_line(self):
        ds = "[Info   :Sarkastic.gg Dedicated Simulation] "
        self.feed(ds + "Networking Astrid: send queue full in 1.2.3% of 3000 send ticks, at most 10 of 256 KB queued\n"
                  + ds + "Performance over 5 min, 1 player(s): 1.2.3 FPS, frame avg 1.0 ms, median 1.0, 95% 1.0, "
                  "99% 1.0, worst 1.0 ms, 0 over 100 ms\n"
                  + ds + "Networking Bjorn: send queue full in 2% of 3000 send ticks, at most 10 of 256 KB queued")
        m = self.metrics()
        self.assertNotIn("valheim_ds_server_fps", m)
        self.assertEqual([k for k in m if k.startswith("valheim_ds_net_queue_full_ratio")], ['valheim_ds_net_queue_full_ratio{player="Bjorn"}'])

    def test_lag_players_are_limited(self):
        net = "[Info   :Sarkastic.gg Dedicated Simulation] Networking {}: send queue full in 1% of 3000 send ticks, at most 10 of 256 KB queued"
        real_time = vx.time.time
        try:
            vx.time.time = lambda: 1000.0
            for i in range(vx.Mods.MAX_PLAYERS + 20):
                self.mods.feed(net.format(f"Viking{i}"))
            self.mods.feed(net.format("X" * 300))
            self.mods.feed(net.format("Astrid (76561198000000001)"))
            self.mods.feed(net.format("Steam_76561198000000002"))
            self.assertEqual(len(self.mods.net), vx.Mods.MAX_PLAYERS)
            self.assertNotIn("Astrid", self.mods.net)              # over the limit: not taken · сверх лимита: не берётся
            # EN: 15 minutes later: old lines leave the memory
            # RU: 15 минут спустя: старые строки уходят из памяти
            vx.time.time = lambda: 1000.0 + vx.Mods.NET_WINDOW + 1
            self.mods.feed(net.format("X" * 300))
            self.mods.feed(net.format("Astrid (76561198000000001)"))
            self.mods.feed(net.format("Steam_76561198000000002"))
            # EN: no Steam id in a label
            # RU: в метке нет Steam id
            self.assertEqual(sorted(self.mods.net), ["Astrid", "X" * vx.Mods.MAX_NAME])
            self.mods.render()
            vx.time.time = lambda: 1000.0 + 3 * vx.Mods.NET_WINDOW
            self.assertNotIn("valheim_ds_net_queue_full_ratio{", self.mods.render())
            self.assertEqual(self.mods.net, {})
        finally:
            vx.time.time = real_time

    def test_error_sources_are_limited(self):
        for i in range(vx.Mods.MAX_SOURCES + 10):
            self.mods.feed(f"[Error  :Mod {i}] something went wrong")
        self.mods.feed("[Error  :Mod 0] again")
        m = self.metrics()
        sources = [k for k in m if k.startswith("valheim_mods_log_errors_total{")]
        self.assertEqual(len(sources), vx.Mods.MAX_SOURCES + 1)
        self.assertEqual(m['valheim_mods_log_errors_total{level="Error",source="other"}'], "10")
        self.assertEqual(m['valheim_mods_log_errors_total{level="Error",source="Mod 0"}'], "2")

    def test_packages_are_cached(self):
        real_time = vx.time.time
        try:
            vx.time.time = lambda: 5000.0
            self.assertEqual(self.mods.packages(), [])
            self.package("Author_1-AutoDoors", "AutoDoors", "1.2.0")
            # EN: the same minute: the folder is not read again
            # RU: та же минута: папка заново не читается
            self.assertEqual(self.mods.packages(), [])
            vx.time.time = lambda: 5000.0 + vx.Mods.PACKAGES_TTL
            self.assertEqual(self.mods.packages(), [("Author_1", "AutoDoors", "1.2.0")])
        finally:
            vx.time.time = real_time

    def test_names_and_versions_are_strict(self):
        self.assertFalse(vx.Mods.R_NAME.fullmatch("AutoDoors\n"))
        self.assertFalse(vx.Mods.R_NAME.fullmatch('Auto"Doors'))
        # EN: a folder name with a new line
        # RU: имя папки с переводом строки
        self.package("Author_1-AutoDoors\n", "AutoDoors\n", "1.0.0")
        # EN: a broken version in the manifest
        # RU: испорченная версия в манифесте
        self.package("Author_2-Tweaks", "Tweaks", '1.0.0"} 1\nfake_metric{a="')
        m = self.mods.render()
        self.assertNotIn("Author_1", m)
        # EN: quotes escaped, the new line is a space
        # RU: кавычки экранированы, перевод строки стал пробелом
        self.assertIn('version="1.0.0\\"} 1 fake_metric{a=\\""', m)
        self.assertFalse([row for row in m.splitlines() if row.startswith("fake_metric")])
        answers = iter([b'{"latest": {"version_number": "1.0.0\\"} 1\\nx"}}', b'{"latest": {"version_number": "2.0.0"}}',
                        b'{"latest": {"version_number": "2.0.0"}, "pad": "' + b"x" * (1 << 20) + b'"}'])

        class Answer:
            def __init__(self, body):
                self.body = body

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self, n=-1):
                return self.body[:n] if n >= 0 else self.body

        real_open, real_sleep = vx.urllib.request.urlopen, vx.time.sleep
        vx.urllib.request.urlopen, vx.time.sleep = (lambda req, timeout=0: Answer(next(answers))), (lambda s: None)
        try:
            self.mods.check_updates()   # a version that is not like 1.2.3: not taken · версия не вида 1.2.3: не берётся
            self.assertEqual((self.mods.latest, self.mods.check_errors), ({}, 1))
            self.mods.check_updates()
            self.assertEqual(self.mods.latest, {"Author_2/Tweaks": ("2.0.0", False)})
            self.mods.check_updates()   # more than 1 MiB: not read · больше 1 МиБ: не читается
            self.assertEqual(self.mods.check_errors, 2)
        finally:
            vx.urllib.request.urlopen, vx.time.sleep = real_open, real_sleep

    def test_no_bepinex_log(self):
        threading.Thread(target=vx.follow_mods, args=(self.mods, 0.01), daemon=True).start()
        time.sleep(0.1)
        m = self.metrics()
        self.assertEqual((m["valheim_mods_log_readable"], m["valheim_mods_loaded_plugins"], m["valheim_mods_packages"]), ("0", "0", "0"))
        (self.base / "LogOutput.log").write_text(BEPINEX, encoding="utf-8")
        for _ in range(200):
            if self.mods.startup_done:
                break
            time.sleep(0.02)
        self.assertEqual(self.metrics()["valheim_mods_log_readable"], "1")
        self.assertEqual(self.metrics()["valheim_mods_loaded_plugins"], "2")


class Once(unittest.TestCase):
    """EN: The whole exporter with --once, like a user runs it.
    RU: Весь экспортёр с --once, как его запускает пользователь.
    """
    def run_once(self, *args):
        out = subprocess.run([sys.executable, str(ROOT / "valheim-exporter.py"), "--once", *args],
                             capture_output=True, text=True, timeout=60, check=True).stdout
        return dict(row.rsplit(" ", 1) for row in out.splitlines() if not row.startswith("#"))

    def test_vanilla_server_has_no_mod_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            pathlib.Path(tmp, "console.log").write_text("\n".join(map(line, START)) + "\n", encoding="utf-8")
            m = self.run_once("--log", tmp + "/console.log")
        self.assertEqual(m["a2s_server_up"], "1")
        self.assertFalse([k for k in m if k.startswith(("valheim_mod", "valheim_ds_", "valheim_world_day"))])

    def test_everything(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            (base / "console.log").write_text("\n".join(map(line, START)) + "\n", encoding="utf-8")
            (base / "worlds" / "Midgard").mkdir(parents=True)
            (base / "worlds" / "Wrong").mkdir(parents=True)
            db2(base / "worlds" / "Midgard" / "_main.3.db2", 7 * 1800, ["defeated_eikthyr"])
            (base / "worlds" / "Midgard" / "_main.3.ok").write_bytes(b"")
            db2(base / "worlds" / "Wrong" / "_main.9.db2", 99 * 1800, [])
            (base / "worlds" / "Wrong" / "_main.9.ok").write_bytes(b"")
            (base / "BepInEx").mkdir()
            (base / "BepInEx" / "LogOutput.log").write_text(BEPINEX, encoding="utf-8")
            m = self.run_once("--log", str(base / "console.log"), "--worlds", str(base / "worlds"), "--bepinex", str(base / "BepInEx"))
        # EN: the world from the log
        # RU: мир из журнала
        self.assertEqual((m["valheim_world_day"], m["valheim_world_bosses_defeated"]), ("7", "1"))
        self.assertEqual((m["valheim_mods_loaded_plugins"], m["valheim_mods_log_readable"]), ("2", "1"))
        # EN: --once never asks
        # RU: --once никогда не спрашивает
        self.assertEqual(m["valheim_mod_update_check_timestamp_seconds"], "0")

    def test_once_with_a_save_that_is_gone(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = pathlib.Path(tmp)
            (base / "console.log").write_text("\n".join(map(line, START)) + "\n", encoding="utf-8")
            (base / "worlds" / "Midgard").mkdir(parents=True)
            (base / "worlds" / "Midgard" / "_main.3.ok").write_bytes(b"")
            os.symlink(base / "nothing", base / "worlds" / "Midgard" / "_main.3.db2")
            m = self.run_once("--log", str(base / "console.log"), "--worlds", str(base / "worlds"))
        self.assertEqual(m["a2s_server_up"], "1")

    def test_stops_on_sigterm(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = pathlib.Path(tmp) / "console.log"
            log.write_text(line(START[0]) + "\n", encoding="utf-8")
            p = subprocess.Popen([sys.executable, "-u", str(ROOT / "valheim-exporter.py"), "--log", str(log), "--listen", "127.0.0.1", "--port", "0"],
                                 stdout=subprocess.PIPE, text=True)
            self.addCleanup(p.kill)
            self.assertIn("/metrics", p.stdout.readline())     # started · запустился
            p.terminate()
            self.assertEqual(p.wait(timeout=5), 0)
            p.stdout.close()


if __name__ == "__main__":
    unittest.main()
