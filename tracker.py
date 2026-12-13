import logging
import os
import re
import time
from datetime import datetime, timedelta, timezone
from itertools import batched

import httpx
import psycopg

URL = "https://api.steampowered.com/ISteamUser/GetPlayerSummaries/v2/"
STATES = ("Offline", "Online", "Beschäftigt", "Abwesend", "Schlummert",
          "Handelsbereit", "Spielbereit")


def settings(env):
    interval = int(env.get("POLL_SECONDS", "60"))
    if interval < 1:
        raise ValueError("POLL_SECONDS muss positiv sein")
    ids = list(dict.fromkeys(s.strip() for s in env.get("STEAM_IDS", "").split(",")
                             if s.strip()))
    key = env.get("STEAM_API_KEY", "").strip()
    if env.get("DEMO", "false").lower() == "true":
        if ids or key:
            raise ValueError("Für echte Daten DEMO=false setzen")
    elif not key or not ids or any(not re.fullmatch(r"[0-9]{17}", i) for i in ids):
        raise ValueError("STEAM_API_KEY und komma-getrennte SteamID64 erforderlich")
    return ids, key, interval


def parse(player):
    state = player.get("personastate")
    if type(state) is not int or not 0 <= state < len(STATES):
        return None
    sid = player["steamid"]
    game_id = player.get("gameid") or None
    game = player.get("gameextrainfo") or (f"App {game_id}" if game_id else None)
    return sid, player.get("personaname") or sid, STATES[state], game_id, game


def save(db, sample, now, step):
    sid, *values = sample
    last = db.execute("""
        SELECT player, status, game_id, game, started_at, ends_at FROM activity
        WHERE steam_id = %s ORDER BY started_at DESC LIMIT 1 FOR UPDATE
    """, (sid,)).fetchone()
    if last:
        start, end = last[-2:]
        if now <= start:
            return
        # Allow small scheduling jitter, never bridge a missed polling cycle.
        if now <= end + min(step / 4, timedelta(seconds=5)):
            same = tuple(values) == last[:4]
            db.execute("""
                UPDATE activity SET ends_at = %s
                WHERE steam_id = %s AND started_at = %s
            """, (now + step if same else now, sid, start))
            if same:
                return
    db.execute("INSERT INTO activity VALUES (%s,%s,%s,%s,%s,%s,%s)",
               (*sample, now, now + step))


def poll(db, client, ids, key, step):
    for batch in batched(ids, 100):
        try:
            response = client.get(URL, params={"key": key, "steamids": ",".join(batch)})
            response.raise_for_status()
            players = response.json()["response"]["players"]
            if not isinstance(players, list):
                raise ValueError
        except httpx.HTTPStatusError as exc:
            logging.warning("Steam HTTP %s", exc.response.status_code)
            continue
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            logging.warning("Steam-Abfrage fehlgeschlagen (%s)", type(exc).__name__)
            continue
        now = datetime.now(timezone.utc)
        missing = set(batch)
        with db.transaction():
            for player in players:
                if isinstance(player, dict) and player.get("steamid") in missing:
                    if sample := parse(player):
                        save(db, sample, now, step)
                        missing.remove(sample[0])
        if missing:
            logging.warning("Keine Statusdaten für %d Profile", len(missing))


def demo(db, step):
    now = datetime.now(timezone.utc)
    slots = [("Offline", None)] * 5 + [
        ("Online", None), ("Online", "Portal 2"), ("Abwesend", None),
        ("Online", "Hades"), ("Online", "Hades"), ("Beschäftigt", None),
        ("Online", "Stardew Valley"), ("Online", None), ("Schlummert", None)]
    hour = timedelta(hours=1)
    with db.transaction():
        fresh = not db.execute("SELECT 1 FROM activity WHERE steam_id='demo0'").fetchone()
        for i, name in enumerate(("Mira", "Finn", "Nova", "Jules", "Emil")):
            for offset in range(24 if fresh else 0, -1, -1):
                at = now - offset * hour
                status, game = slots[(int(at.timestamp() // 3600) + i * 3) % len(slots)]
                save(db, (f"demo{i}", f"{name} · Demo", status, None, game),
                     at, hour if offset else step)


def main():
    ids, key, seconds = settings(os.environ)
    step = timedelta(seconds=seconds)
    print(f"{len(ids)} Steam-Profile" if ids else "Demo-Modus", f"alle {seconds} s")
    with httpx.Client(timeout=15) as client:
        while True:
            start = time.monotonic()
            try:
                with psycopg.connect(connect_timeout=10, autocommit=True) as db:
                    if ids:
                        poll(db, client, ids, key, step)
                    else:
                        demo(db, step)
            except psycopg.Error as exc:
                logging.error("Datenbankfehler (%s)", type(exc).__name__)
            time.sleep(max(1, seconds - (time.monotonic() - start)))


if __name__ == "__main__":
    main()
