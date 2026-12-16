#!/usr/bin/env python3
"""python3 -m unittest discover -s tests"""
import importlib.util
import os
import pathlib
import sys
import tempfile
import threading
import time
import unittest

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("valheim_exporter", pathlib.Path(__file__).resolve().parent.parent / "valheim-exporter.py")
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
                # the last letter is cut in half, the rest comes later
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


if __name__ == "__main__":
    unittest.main()
