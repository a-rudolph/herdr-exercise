#!/usr/bin/env python3
"""Exercise prompts between Claude prompts, for the Herdr app's `exercise` mod.

Commands:
  prompt   Called by the UserPromptSubmit hook. Selects the next exercise if none is pending,
           the cooldown is over and there is no snooze. Prints nothing (hook stdout goes to Claude).
  now      Selects the next exercise at once, with no cooldown check. Prints the state.
  state    Prints the state as JSON.
  done     Records the pending exercise as done. Prints the state.
  skip     Records the pending exercise as skipped. Prints the state.
  snooze   Stops new exercises for `snooze_minutes` and removes the pending one. Prints the state.
  resume   Ends a snooze. Prints the state.
  equipment <a,b,...>  Records the equipment the person has. Prints the state.

The person's files, all in <app folder>/data/exercise/, where the app keeps the data of each mod
(an update of the mod does not touch them):
  exercises.json  the list and the settings (edit this one; copied from the mod on the first run)
  state.json      the pending exercise, the rotation position, the cooldown and the snooze
  log.jsonl       one line for each done or skipped exercise
  profile.json    the equipment the person has (the install steps record it, see INSTALL.md)

Files of the mod, beside this script:
  exercises.json  the list a new install starts with
  body.json       the body polygons for the muscle image (from react-body-highlighter, MIT)
"""
import fcntl
import hashlib
import json
import os
import sys
import tempfile
import time
from datetime import datetime, timedelta
from pathlib import Path

MOD = Path(__file__).resolve().parent
# The app folder (~/.config/herdr-app): this script is in <app folder>/mods/exercise/.
APP = MOD.parent.parent
# The person's files. Not in the mod's folder: a changed file there reloads the mod.
DIR = APP / "data" / "exercise"
CONFIG = DIR / "exercises.json"
STATE = DIR / "state.json"
LOG = DIR / "log.jsonl"
PROFILE = DIR / "profile.json"
DEFAULTS = MOD / "exercises.json"
BODY = MOD / "body.json"
# The mod shows images by their path below the app folder.
FIGURES = "data/exercise/body"
# Not in DIR: the mod watches DIR, and each lock would start a new read.
LOCK = Path(tempfile.gettempdir()) / f"herdr-exercise-{os.getuid()}.lock"


def read_json(path, default):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def write_state(state):
    tmp = STATE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=1))
    os.replace(tmp, STATE)


def clock(ts):
    return datetime.fromtimestamp(ts).strftime("%H:%M")


def done_rows():
    """The log lines of the done exercises, oldest first."""
    rows = []
    try:
        with LOG.open() as f:
            for line in f:
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if row.get("result") == "done":
                    rows.append(row)
    except OSError:
        pass
    return rows


def stats(now, rows):
    """Totals for today, the all-time count, the streak and the week, from the done log lines."""
    days = {}  # date -> number of done exercises
    today = datetime.fromtimestamp(now).date()
    key = today.strftime("%Y-%m-%d")
    reps = seconds = 0
    for row in rows:
        days[row.get("date")] = days.get(row.get("date"), 0) + 1
        if row.get("date") == key:
            if row.get("unit") == "seconds":
                seconds += int(row.get("amount") or 0)
            else:
                reps += int(row.get("amount") or 0)

    # Streak: days in a row with one or more done exercises. A Saturday or Sunday with none
    # does not break it. Today with none does not break it either: the day is not over.
    streak = 0
    day = today
    if key not in days:
        day -= timedelta(days=1)
    for _ in range(3660):
        if day.strftime("%Y-%m-%d") in days:
            streak += 1
        elif day.weekday() < 5:
            break
        day -= timedelta(days=1)

    # This week, Monday to Sunday.
    monday = today - timedelta(days=today.weekday())
    week = []
    for i in range(7):
        d = monday + timedelta(days=i)
        week.append({"day": d.strftime("%a"), "count": days.get(d.strftime("%Y-%m-%d"), 0), "today": d == today})
    return {
        "done_today": days.get(key, 0),
        "reps_today": reps,
        "seconds_today": seconds,
        "done_total": len(rows),
        "streak": streak,
        "week": week,
    }


def rest(now, rows, exercises, owned, state):
    """What the block shows between exercises: today's muscles, the weak spot, the next exercise."""
    by_id = {e.get("id"): e for e in exercises}
    today = datetime.fromtimestamp(now).strftime("%Y-%m-%d")
    since = (datetime.fromtimestamp(now) - timedelta(days=6)).strftime("%Y-%m-%d")

    # Today: how many done exercises used each muscle. 3 or more gives the strongest red.
    count = {}
    names = []
    for row in rows:
        if row.get("date") == today:
            names.append(row.get("name") or row.get("id") or "")
            for muscle in (by_id.get(row.get("id")) or {}).get("muscles") or []:
                count[muscle] = count.get(muscle, 0) + 1
    colors = {m: HEAT[min(n, 3)] for m, n in count.items()}
    image = None
    if colors:
        key = hashlib.md5(json.dumps(sorted(colors.items())).encode()).hexdigest()[:10]
        image = draw_body(colors, f"{FIGURES}/today-{key}.png", replaces="today-*.png")

    # The last 7 days: the group with the fewest done exercises, among the groups the person can do.
    groups = {}
    for e in exercises:
        if usable(e, owned) and e.get("group"):
            groups.setdefault(e["group"], 0)
    recent = 0
    for row in rows:
        group = (by_id.get(row.get("id")) or {}).get("group")
        if (row.get("date") or "") >= since and group in groups:
            groups[group] += 1
            recent += 1
    weak = min(groups, key=groups.get) if groups and recent >= 5 else None

    # The exercise the rotation gives next.
    upcoming = None
    if exercises:
        start = int(state.get("next_index") or 0)
        order = [(start + i) % len(exercises) for i in range(len(exercises))]
        index = next((i for i in order if usable(exercises[i], owned)), None)
        if index is not None:
            e = exercises[index]
            upcoming = {"name": e.get("name"), "amount": e.get("amount"), "unit": e.get("unit")}
    return {"today_figure": image, "today_names": names[::-1], "weak": weak, "upcoming": upcoming}


def finish(state, result, now):
    pending = state.get("pending")
    if not pending:
        return
    row = {
        "ts": int(now),
        "date": datetime.fromtimestamp(now).strftime("%Y-%m-%d"),
        "id": pending.get("id"),
        "name": pending.get("name"),
        "amount": pending.get("amount"),
        "unit": pending.get("unit"),
        "result": result,
    }
    with LOG.open("a") as f:
        f.write(json.dumps(row) + "\n")
    state["pending"] = None
    state["last_finished_at"] = int(now)


RED = (229, 72, 77, 255)
GREY = (93, 93, 93, 255)
# Today's muscle map: 1, 2, and 3 or more done exercises for a muscle.
HEAT = {1: (138, 72, 76, 255), 2: (190, 72, 77, 255), 3: (245, 78, 84, 255)}


def figure(muscles):
    """The app path of a front and back body image with these muscles in red, or None."""
    hit = sorted(set(muscles or []))
    return draw_body({m: RED for m in hit}, f"{FIGURES}/{'+'.join(hit)}.png")


def draw_body(colors, rel, replaces=None):
    """The app path `rel` of a front and back body image with the muscles in `colors` in their
    color, or None. Makes the image if it is not there. `replaces`: a file pattern in the same
    folder; a new image removes the older images that match it."""
    body = read_json(BODY, {})
    front, back = body.get("front") or {}, body.get("back") or {}
    colors = {m: c for m, c in colors.items() if m in front or m in back}
    if not colors:
        return None
    path = APP / rel
    try:
        if path.exists() and path.stat().st_mtime >= BODY.stat().st_mtime:
            return rel
        # A PNG, not an SVG: the app draws SVG shapes with no edge smoothing.
        # Drawn 4 times too large, then made smaller, which gives smooth edges.
        from PIL import Image, ImageDraw

        width, height, over = 2100, 2000, 4  # the drawing space; the PNG is 420 x 400
        scale = over * 400 / height
        big = Image.new("RGBA", (int(width * scale), int(height * scale)), (0, 0, 0, 0))
        draw = ImageDraw.Draw(big)
        for side, dx in ((front, 0), (back, 1100)):
            # The two drawings have different heights in the data: make both 2000 high.
            top = max(float(y) for shapes in side.values() for points in shapes for y in points.split()[1::2])
            fit = height / top
            # Colored muscles last, so they are on top of their neighbours.
            for name in sorted(side, key=lambda n: n in colors):
                fill = colors.get(name, GREY)
                for points in side[name]:
                    v = [float(n) for n in points.split()]
                    xy = [((dx + x * fit) * scale, y * fit * scale) for x, y in zip(v[0::2], v[1::2])]
                    if len(xy) >= 3:
                        draw.polygon(xy, fill=fill)
        path.parent.mkdir(parents=True, exist_ok=True)
        if replaces:
            for old in path.parent.glob(replaces):
                old.unlink()
        tmp = path.with_suffix(".tmp")
        big.resize((big.width // over, big.height // over), Image.LANCZOS).save(tmp, "PNG")
        os.replace(tmp, path)
        return rel
    except Exception:  # No Pillow, a bad shape, no disk space: show the exercise with no image.
        return None


def usable(exercise, owned):
    """True if the person has all the equipment this exercise needs."""
    return all(item in owned for item in exercise.get("equipment") or [])


def view(state, config, now, profile):
    """The state plus the values the mod shows."""
    options = []  # each equipment name in the list, in order of first use
    for e in config.get("exercises") or []:
        for item in e.get("equipment") or []:
            if item not in options:
                options.append(item)
    cooldown = float(config.get("cooldown_minutes", 25)) * 60
    snooze_until = state.get("snooze_until") or 0
    next_at = (state.get("last_finished_at") or 0) + cooldown
    pending = state.get("pending")
    if pending:
        # The muscles come from the list, so an edit there shows at once.
        listed = next((e for e in config.get("exercises") or [] if e.get("id") == pending.get("id")), pending)
        muscles = listed.get("muscles") or []
        pending = {**pending, "muscles": muscles, "figure": figure(muscles)}
    rows = done_rows()
    owned = set((profile or {}).get("equipment") or [])
    last = state.get("last_finished_at") or 0
    out = {
        "pending": pending,
        **stats(now, rows),
        # Between exercises only: it costs an image the first time the muscles of today change.
        **(rest(now, rows, config.get("exercises") or [], owned, state) if not pending else {}),
        # 0 to 1: how much of the cooldown is over.
        "cooldown_done": round(min(1, max(0, (now - last) / cooldown)), 3) if cooldown and next_at > now else None,
        "snoozed_until": clock(snooze_until) if snooze_until > now else None,
        "next_after": clock(next_at) if next_at > now else None,
        "snooze_minutes": config.get("snooze_minutes", 30),
        # No profile: the mod asks for the equipment first.
        "onboarding": profile is None,
        "equipment": (profile or {}).get("equipment") or [],
        "equipment_options": options,
    }
    if not config.get("exercises"):
        out["error"] = f"No exercises in {CONFIG}"
    return out


def main(command, arg=""):
    DIR.mkdir(parents=True, exist_ok=True)
    if not CONFIG.exists() and DEFAULTS.exists():
        CONFIG.write_text(DEFAULTS.read_text())  # First run: the person gets a list of their own to edit.
    with LOCK.open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        config = read_json(CONFIG, {})
        state = read_json(STATE, {})
        exercises = config.get("exercises") or []
        profile = read_json(PROFILE, None)
        owned = set((profile or {}).get("equipment") or [])
        now = time.time()
        before = json.dumps(state, sort_keys=True)

        if command in ("prompt", "now"):
            cooldown = float(config.get("cooldown_minutes", 25)) * 60
            # The next exercise in the rotation that needs no equipment the person does not have.
            start = int(state.get("next_index") or 0)
            order = [(start + i) % len(exercises) for i in range(len(exercises))]
            index = next((i for i in order if usable(exercises[i], owned)), None)
            ready = index is not None and not state.get("pending")
            if command == "now":
                # The person asked for one: ignore the cooldown and end a snooze.
                state["snooze_until"] = 0
            else:
                ready = (
                    ready
                    and now >= (state.get("snooze_until") or 0)
                    and now >= (state.get("last_finished_at") or 0) + cooldown
                )
            if ready:
                state["pending"] = {**exercises[index], "since": int(now)}
                state["next_index"] = (index + 1) % len(exercises)
        elif command == "done":
            finish(state, "done", now)
        elif command == "skip":
            finish(state, "skip", now)
        elif command == "snooze":
            # A snooze is not a skip: the same exercise comes back after the snooze.
            if state.get("pending"):
                state["next_index"] = (int(state.get("next_index") or 0) - 1) % max(len(exercises), 1)
                state["pending"] = None
            state["snooze_until"] = int(now + float(config.get("snooze_minutes", 30)) * 60)
        elif command == "resume":
            state["snooze_until"] = 0
        elif command == "equipment":
            profile = {"equipment": sorted({item.strip() for item in arg.split(",") if item.strip()})}
            tmp = PROFILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(profile, indent=1))
            os.replace(tmp, PROFILE)
        elif command != "state":
            return {"error": f"Unknown command: {command}"}

        if json.dumps(state, sort_keys=True) != before:
            write_state(state)
        return view(state, config, now, profile)


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "state"
    if command == "prompt":
        # Hook mode: never print, never fail. Headless runs (`claude -p`) are not the person at the desk.
        try:
            if not os.environ.get("CLAUDE_CODE_ENTRYPOINT", "cli").startswith("sdk"):
                main("prompt")
        except Exception:
            pass
        sys.exit(0)
    try:
        print(json.dumps(main(command, sys.argv[2] if len(sys.argv) > 2 else "")))
    except Exception as e:  # Always print JSON so the mod can show the problem.
        print(json.dumps({"error": str(e)[:200]}))
