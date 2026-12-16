#!/usr/bin/env python3
"""Builds dashboards/valheim-exporter-{en,ru}.json. Edit this file, not the JSON.

  python3 tools/make-dashboards.py           write the files
  python3 tools/make-dashboards.py --check   only compare, for CI
"""
import itertools
import json
import pathlib
import sys

OUT = pathlib.Path(__file__).resolve().parent.parent / "dashboards"
DS = {"type": "prometheus", "uid": "${datasource}"}
GREEN, RED, ORANGE, BLUE, PURPLE, GREY, TEXT = "#56A64B", "#E02F44", "#FF9830", "#3274D9", "#A352CC", "#8e8e8e", "text"
S = '{server=~"$server"}'


def build(lang):
    ids = itertools.count(1)
    panels = []

    def t(en, ru):
        return ru if lang == "ru" else en

    def tgt(expr, legend="", ref="A", instant=False, fmt=None, interval=None):
        q = {"datasource": DS, "expr": expr, "legendFormat": legend, "refId": ref, "range": not instant, "instant": instant}
        if fmt:
            q["format"] = fmt
        if interval:
            q["interval"] = interval
        return q

    def panel(typ, title, targets, x, y, w, h, defaults=None, options=None, overrides=None, desc="", transformations=None):
        p = {"id": next(ids), "type": typ, "title": title, "description": desc, "datasource": DS,
             "gridPos": {"h": h, "w": w, "x": x, "y": y}, "targets": targets,
             "fieldConfig": {"defaults": defaults or {}, "overrides": overrides or []}, "options": options or {}}
        if transformations:
            p["transformations"] = transformations
        panels.append(p)

    def row(title, y):
        panels.append({"id": next(ids), "type": "row", "title": title, "collapsed": False, "panels": [],
                       "gridPos": {"h": 1, "w": 24, "x": 0, "y": y}})

    def stat(title, expr, x, y, w, h=4, unit="none", legend="", background=False, mappings=None, steps=None, color=BLUE,
             decimals=None, desc="", no_value="—"):
        d = {"unit": unit, "color": {"mode": "thresholds"}, "noValue": no_value,
             "thresholds": {"mode": "absolute", "steps": steps or [{"color": color, "value": None}]}}
        if mappings:
            d["mappings"] = mappings
        if decimals is not None:
            d["decimals"] = decimals
        panel("stat", title, [tgt(expr, legend, instant=True)], x, y, w, h, d,
              {"colorMode": "background" if background else "value", "graphMode": "none", "justifyMode": "center",
               "textMode": "name" if legend else "value", "wideLayout": True, "showPercentChange": False, "orientation": "auto",
               "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False}}, desc=desc)

    def graph(title, targets, x, y, w, h, unit="none", overrides=None, draw="line", fill=18, desc="", decimals=None):
        d = {"unit": unit, "min": 0, "color": {"mode": "palette-classic"},
             "custom": {"drawStyle": draw, "lineWidth": 2, "fillOpacity": fill, "gradientMode": "opacity", "showPoints": "never",
                        "lineInterpolation": "smooth" if draw == "line" else "linear", "spanNulls": True}}
        if decimals is not None:
            d["decimals"] = decimals
        panel("timeseries", title, targets, x, y, w, h, d,
              {"legend": {"displayMode": "list", "placement": "bottom", "showLegend": True, "calcs": []},
               "tooltip": {"mode": "multi", "sort": "desc"}}, overrides, desc)

    def paint(name, color, *extra):
        return {"matcher": {"id": "byName", "options": name},
                "properties": [{"id": "color", "value": {"mode": "fixed", "fixedColor": color}}] + [{"id": k, "value": v} for k, v in extra]}

    updown = [{"type": "value", "options": {"0": {"text": "OFFLINE", "color": RED, "index": 0},
                                            "1": {"text": "ONLINE", "color": GREEN, "index": 1}}}]
    up_steps = [{"color": RED, "value": None}, {"color": GREEN, "value": 1}]
    timeline = {"showValue": "never", "mergeValues": True, "alignValue": "center", "rowHeight": 0.8,
                "legend": {"showLegend": False, "displayMode": "list", "placement": "bottom"}, "tooltip": {"mode": "single"}}

    # ---- now
    y = 0
    row(t("Now", "Сейчас"), y)
    y += 1
    stat(t("Status", "Статус"), f"a2s_server_up{S}", 0, y, 3, 5, background=True, mappings=updown, steps=up_steps,
         no_value=t("no data", "нет данных"),
         desc=t("From the log: there are fresh lines and the server was not stopped", "По логу: есть свежие строки, сервер не остановлен"))
    players, slots = t("players", "игроки"), t("slots", "слоты")
    panel("gauge", t("Players", "Игроки"),
          [tgt(f"a2s_server_players{S}", players, "A", True), tgt(f"a2s_server_max_players{S}", slots, "B", True)], 3, y, 4, 5,
          {"unit": "none", "min": 0, "decimals": 0, "color": {"mode": "thresholds"},
           "thresholds": {"mode": "percentage", "steps": [{"color": BLUE, "value": None}, {"color": GREEN, "value": 20},
                                                          {"color": ORANGE, "value": 70}, {"color": RED, "value": 90}]}},
          {"reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False}, "showThresholdLabels": False,
           "showThresholdMarkers": True, "orientation": "auto", "minVizHeight": 75, "minVizWidth": 75, "sizing": "auto"},
          transformations=[{"id": "configFromData", "options": {"configRefId": "B", "mappings": [{"fieldName": slots, "handlerKey": "max"}]}}])
    stat(t("Server", "Сервер"), f"a2s_server_info{S}", 7, y, 5, 5, legend="{{server_name}}", color=TEXT)
    stat(t("World", "Мир"), f"a2s_server_info{S}", 12, y, 4, 5, legend="{{map}}", color=PURPLE)
    stat(t("Join code", "Код подключения"), f"valheim_join_code_info{S}", 16, y, 4, 5, legend="{{join_code}}", color=ORANGE,
         desc=t("Crossplay code: Join game, then Join by code. It changes after a restart", "Код для кроссплея, меняется после перезапуска"))
    stat(t("Version", "Версия"), f"a2s_server_info{S}", 20, y, 4, 5, legend="{{version}}", color=TEXT)
    y += 5
    stat(t("Peak, 24 h", "Пик за 24 ч"), f"max_over_time(a2s_server_players{S}[24h])", 0, y, 3, color=GREEN)
    stat(t("Peak, 7 days", "Пик за 7 дней"), f"max_over_time(a2s_server_players{S}[7d])", 3, y, 4, color=GREEN)
    stat(t("Last world save", "Последний сейв мира"), f"time() - (valheim_world_last_save_timestamp_seconds{S} > 0)", 7, y, 5,
         unit="s", decimals=0, no_value=t("not yet", "ещё не было"),
         steps=[{"color": GREEN, "value": None}, {"color": ORANGE, "value": 4000}, {"color": RED, "value": 7500}],
         desc=t("Time since the last save. Orange after about 1 hour, red after about 2",
                "Сколько прошло с сохранения. Оранжевый примерно после часа, красный после двух"))
    stat(t("Save number", "Номер сейва"), f"valheim_world_save_number{S}", 12, y, 4)
    stat(t("Server works for", "Сервер работает"), f"time() - (valheim_server_start_timestamp_seconds{S} > 0)", 16, y, 4, unit="s", decimals=1)
    stat("Steam", f"valheim_steam_connected{S}", 20, y, 4, background=True, mappings=updown, steps=up_steps,
         desc=t("The link between the server and Steam", "Связь сервера со Steam"))
    y += 4

    # ---- players
    row(t("Players", "Игроки"), y)
    y += 1
    graph(t("Players online", "Игроки онлайн"), [tgt(f"a2s_server_players{S}", players), tgt(f"a2s_server_max_players{S}", slots, "B")],
          0, y, 16, 9, decimals=0,
          overrides=[paint(players, GREEN, ("custom.lineInterpolation", "stepAfter")),
                     paint(slots, GREY, ("custom.fillOpacity", 0), ("custom.lineStyle", {"fill": "dash", "dash": [8, 6]}), ("custom.lineWidth", 1))])
    panel("state-timeline", t("Server and Steam", "Доступность"),
          [tgt(f"a2s_server_up{S}", t("server", "сервер")), tgt(f"valheim_steam_connected{S}", "Steam", "B")], 16, y, 8, 9,
          {"mappings": updown, "color": {"mode": "thresholds"}, "thresholds": {"mode": "absolute", "steps": up_steps},
           "custom": {"fillOpacity": 85, "lineWidth": 0}}, timeline)
    y += 9
    panel("state-timeline", t("Who was in the game", "Кто был в игре"),
          [tgt(f"max by (player_name) (valheim_player_online{S} > bool 0)", "{{player_name}}")], 0, y, 16, 8,
          {"color": {"mode": "palette-classic"}, "custom": {"fillOpacity": 80, "lineWidth": 0},
           "mappings": [{"type": "value", "options": {"1": {"text": " "}}}]}, {**timeline, "rowHeight": 0.75},
          desc=t("A bar = the player was in the world", "Полоса = игрок был в мире"))
    joins, peak = t("joins", "входов"), t("most players", "пик онлайна")
    graph(t("By day", "По дням"), [tgt(f"sum(increase(valheim_player_joins_total{S}[1d]))", joins, interval="1d"),
                                  tgt(f"max_over_time(a2s_server_players{S}[1d])", peak, "B", interval="1d")],
          16, y, 8, 8, draw="bars", fill=70, decimals=0, overrides=[paint(joins, BLUE), paint(peak, GREEN)])
    y += 8
    player, in_game, last = t("Player", "Игрок"), t("In the game", "В игре"), t("Last time", "Последний вход")

    def table(title, expr, x, value, unit, empty, desc=""):
        panel("table", title, [tgt(expr, instant=True, fmt="table")], x, y, 12, 7,
              {"noValue": empty, "custom": {"align": "auto", "cellOptions": {"type": "auto"}}},
              {"showHeader": True, "cellHeight": "sm", "footer": {"show": False}, "sortBy": [{"displayName": value, "desc": True}]},
              [{"matcher": {"id": "byName", "options": value}, "properties": [{"id": "unit", "value": unit}, {"id": "decimals", "value": 1}]}],
              desc, [{"id": "organize", "options": {"excludeByName": {"Time": True}, "indexByName": {"player_name": 0, "Value": 1},
                                                    "renameByName": {"player_name": player, "Value": value}}}])

    table(t("On the server now", "Кто сейчас на сервере"), f"time() - max by (player_name) (valheim_player_online{S})", 0, in_game, "s",
          t("nobody", "никого нет"))
    table(t("Last visits, 30 days", "Последние заходы, 30 дней"),
          f"max by (player_name) (last_over_time(valheim_player_last_seen_timestamp_seconds{S}[30d])) * 1000", 12, last, "dateTimeAsLocal",
          t("nobody yet", "пока никого"))
    y += 7

    # ---- world
    row(t("World", "Мир"), y)
    y += 1
    save, objects, saves, backup = t("save", "сейв"), t("objects", "объекты"), t("saves per hour", "сейвов за час"), t("since the last backup", "с последней автокопии")
    graph(t("How long a save takes", "Время сохранения мира"), [tgt(f"valheim_world_save_duration_seconds{S} > 0", save)], 0, y, 8, 8, unit="s",
          overrides=[paint(save, PURPLE)], desc=t("It grows when the world grows or the disk is slow", "Растёт, когда мир большой или диск медленный"))
    graph(t("World objects (ZDOs)", "Объекты мира (ZDO)"), [tgt(f"valheim_zdos{S} > 0", objects)], 8, y, 8, 8, decimals=0,
          overrides=[paint(objects, BLUE), {"matcher": {"id": "byName", "options": objects}, "properties": [{"id": "min", "value": None}]}])
    graph(t("Saves and backups", "Сейвы и автокопии"),
          [tgt(f"increase(valheim_world_saves_total{S}[1h])", saves, interval="1h"),
           tgt(f"time() - (valheim_world_last_backup_timestamp_seconds{S} > 0)", backup, "B")], 16, y, 8, 8, decimals=0,
          overrides=[paint(saves, GREEN), paint(backup, ORANGE, ("unit", "s"), ("custom.axisPlacement", "right"))])

    return {"uid": f"valheim-exporter-{lang}", "title": t("Valheim server", "Сервер Valheim"),
            "description": t("Valheim server from its console log, works with crossplay",
                             "Сервер Valheim по его консольному логу, работает с кроссплеем")
            + ". https://github.com/play4cake/grafana-dashboards-valheim-exporter",
            "tags": ["valheim", "game-server"], "timezone": "browser", "schemaVersion": 41, "editable": True,
            "time": {"from": "now-7d", "to": "now"}, "refresh": "1m", "graphTooltip": 1, "panels": panels,
            "templating": {"list": [
                {"name": "datasource", "label": "Prometheus", "type": "datasource", "query": "prometheus", "hide": 0,
                 "refresh": 1, "current": {}, "options": [], "includeAll": False, "multi": False, "regex": ""},
                {"name": "server", "label": t("Server", "Сервер"), "type": "query", "datasource": DS, "hide": 0,
                 "definition": "label_values(valheim_zdos, server)", "refresh": 2, "sort": 1, "regex": "",
                 "query": {"query": "label_values(valheim_zdos, server)", "refId": "server"},
                 "includeAll": False, "multi": False, "current": {}, "options": []}]}}


bad = 0
for language in ("en", "ru"):
    path = OUT / f"valheim-exporter-{language}.json"
    text = json.dumps(build(language), ensure_ascii=False, indent=2) + "\n"
    if "--check" in sys.argv:
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            print(f"{path.name}: old, run tools/make-dashboards.py")
            bad = 1
    else:
        path.write_text(text, encoding="utf-8")
        print(path.name)
sys.exit(bad)
