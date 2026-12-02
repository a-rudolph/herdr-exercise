# Exercise

A sidebar block for the Herdr app that gives the person one short exercise to do while their coding agent works. Each prompt the person sends to Claude Code can start the next exercise, at most one per cooldown. The block shows the exercise, the muscles it uses on a front and back body image, and buttons to record it.

![Exercise](preview.png)

## What you see

One block, made for a sidebar column 236 px wide or more, 344 px high. Background `chrome`, a 1 px `border` line at the top, text 12 px. From top to bottom:

- **Header** (11 px, `dim`): the word "Exercise", then `🔥 N` (the streak, `muted`, only when N > 0). At the right: the totals for today, for example `6 done · 62 reps · 60 s`. Sums that are zero are not shown.
- **Exercise line**: the amount in 18 px semibold `accent` (`10 reps`, or `30 s` for a timed exercise), then the name in 13 px semibold `foreground`, cut with an ellipsis if too long.
- **Hint** (10.5 px, `dim`): one or two sentences on form. It wraps.
- **Agents line** (10.5 px, `blocked` color, only when an agent waits): `1 agent waits for you` or `N agents wait for you`.
- **Muscle image**: 189 x 180 px, centered. The front and the back of a body made of flat polygons in `#5d5d5d`. The muscles of this exercise are `#e5484d`.
- **Buttons** (11.5 px, 9 px horizontal padding, 5 px radius, 6 px gap): `Done` (primary: `solid` background), `Skip`, `Snooze` (`raised` background, `muted` text). A timed exercise also has `▶ Start` first, as the primary button, and `Done` is then secondary.

With no exercise pending, the body starts with one `dim` line and one row of buttons:

- `Next exercise after 12:21`, then the cooldown bar, with `Start now` (primary) and `Snooze`.
- `Snoozed until 12:45`, with `Resume`.
- `Ready. Your next prompt starts an exercise.`, with `Start now`.
- `Loading…` before the first read. An error from the script shows in `#e0a03d`.

Below the buttons, the rest screen (5 px gap between its parts):

- **Cooldown bar** (only in the first state, between the line and the buttons): 3 px high, the full width, `border` color, with an `accent` part that grows from left to right.
- **Next line** (11 px, `muted`): `Next: halos · 10 reps`.
- **Today's muscle map**: 158 x 150 px, centered. The same body image. Each muscle used by an exercise done today is red: `#8a484c` for 1 exercise, `#be484d` for 2, `#f54e54` for 3 or more. With nothing done today, a `dim` line: `No exercise done today. Your muscle map for the day shows here.`
- **Weak spot** (10.5 px, `dim`): `Least worked in the last 7 days: pull`. Only when 5 or more exercises are done in the last 7 days.
- **Week strip**: 7 columns, Monday to Sunday, 4 px gap, bottoms aligned. Each has a bar and the first letter of the day (9.5 px). The bar height is 3 to 22 px, in proportion to the done count of the day against the best day. A day with none has a 2 px `border` line. Today's bar is `accent` and its letter `foreground`. The other bars are `muted` and their letters `dim`.

## How it behaves

- **Trigger**: each prompt the person sends to Claude Code can start the next exercise. It starts only if none is pending, the cooldown since the last Done or Skip is over, and no snooze is active. Prompts from headless runs start nothing.
- **Rotation**: the exercises come in the order of the list. An exercise that needs equipment the person does not have is passed over.
- **Done**: records the exercise in the log, starts the cooldown.
- **Skip**: records a skip, starts the cooldown. A skip does not count for the totals or the streak.
- **Snooze**: no new exercise for the snooze time (30 minutes at the start). A pending exercise goes back in the rotation and returns first.
- **Resume**: ends the snooze.
- **Start now**: selects the next exercise at once. It ignores the cooldown and ends a snooze.
- **▶ Start** (timed exercises): the amount counts down each second (`23 s`), and the button becomes `■ Stop`. At zero the app plays its `done` sound and the exercise is recorded as done. `■ Stop` cancels and records nothing. Done, Skip and Snooze also stop the countdown.
- **Agent statuses**: the count of agents with status `blocked` or `done` shows on the agents line. `working` and `idle` show nothing.
- **Hover**: the streak shows the streak rule. The totals show the totals for today and the all-time count. The image shows the muscle names. Each button shows what it does. Today's muscle map shows the exercises done today, newest first. Each day of the week strip shows its done count.
- **Cooldown bar**: the filled part is the part of the cooldown that is over. It moves when the block refreshes.
- **Weak spot**: the exercise group with the fewest done exercises in the last 7 days, among the groups the person has equipment for.
- **Next line**: the exercise the rotation gives next, for the person's equipment.
- **Streak**: days in a row with one or more done exercises. A Saturday or Sunday with none does not break it. Today with none does not break it.
- **Refresh**: the block reads the state when the person's files change, and each 30 seconds (the cooldown and the snooze end with no file change).

## Built from

- **Layout**: one `block` with `content: { "mod": "exercise" }`, `size: { "px": 326 }`. `mod.json` is `{ "place": "none", "title": "Exercise" }`, so a layout must place it.
- **`main.js`**: one `View`. All state comes from the script as JSON. The view keeps only the last JSON and the running countdown.
  - `herdr` functions: `theme`, `settings`, `appHome`, `exec`, `checking`, `agents`, `watchFolder`, `playSound`.
  - It runs `python3 <appHome>/mods/exercise/exercise.py <command>` with `exec`, timeout 10 s. Commands: `state`, `now`, `done`, `skip`, `snooze`, `resume`.
  - The countdown is one `cx.spawn` loop with `cx.sleep` to the next second, then `cx.notify()`.
  - The image is `image(pending.figure)`, a path below the app folder.
- **`exercise.py`** (Python 3, standard library, plus Pillow for the image): all the logic. Each command except `prompt` prints the state as one JSON object: `pending` (the exercise, with `muscles` and `figure`), `done_today`, `reps_today`, `seconds_today`, `done_total`, `streak`, `week`, `cooldown_done`, and between exercises `today_figure`, `today_names`, `weak` and `upcoming`, `snoozed_until`, `next_after`, `snooze_minutes`, `onboarding`, `equipment`, `equipment_options`, and `error` if there is a problem.
  - `prompt` is the hook mode, run by a Claude Code `UserPromptSubmit` hook: it prints nothing and always exits with code 0. It does nothing when `CLAUDE_CODE_ENTRYPOINT` starts with `sdk` (a headless run).
  - The mod watches `<appHome>/data/exercise/` with `watchFolder` and reads the state on each change.
  - `equipment <a,b,...>` records the person's equipment.
  - A file lock in the system's temporary folder makes concurrent hooks safe. State writes are atomic.
- **The person's files**, in `~/.config/herdr-app/data/exercise/`: `exercises.json` (copied from the mod on the first run), `state.json`, `log.jsonl`, `profile.json`.
- **`exercises.json`**: `cooldown_minutes`, `snooze_minutes`, and `exercises`. Each exercise has `id`, `name`, `amount`, `unit` (`reps` or `seconds`), `group`, `muscles`, `hint`, and optionally `equipment`.
- **Art**: `body.json` has the polygons for each muscle, front and back, from [react-body-highlighter](https://github.com/giavinh79/react-body-highlighter) (MIT, see `body-LICENSE.txt`). The script draws one PNG for each set of muscles the first time it shows, 420 x 400 px, into `<appHome>/data/exercise/body/`. Today's muscle map is one more PNG there (`today-<hash>.png`); a new one removes the old one. The two drawings have different heights in the data, so each is scaled to the same height.
- **Hook and equipment question**: `INSTALL.md` has the steps for the agent that installs the mod.

## Watch out

- **Draw the image as a PNG.** The app draws SVG polygons with no edge smoothing, so an SVG shows pixel staircases. Draw 4 times too large with Pillow, then reduce with Lanczos.
- **Keep all written files out of the mod folder.** A changed file below `mods/exercise/` reloads the mod, which stops a countdown. The person's files and the images go in `data/exercise/`, where the app keeps the data of each mod.
- **Keep the lock file out of the watched folder.** The mod watches `~/.config/herdr-app/data/exercise/`. A lock file there makes each read start the next read.
- **The hook must be silent.** Text that a `UserPromptSubmit` hook prints goes into the person's prompt.
- **One click handler for each button.** A second `on_click` on the same element does not replace the first.
- **The cooldown bar needs the block's width in px.** Read it with `on_size_change` on the root, and divide by `settings().zoom`.
- **No fast redraw loop.** A redraw of a mod draws the whole window. The countdown redraws one time each second.
- **Muscle names** must be names in `body.json`: front `chest`, `abs`, `obliques`, `biceps`, `triceps`, `forearm`, `front-deltoids`, `quadriceps`, `abductors`, `calves`, `neck`, `knees`, `head`; back `trapezius`, `upper-back`, `lower-back`, `back-deltoids`, `triceps`, `forearm`, `gluteal`, `hamstring`, `adductor`, `calves`, `left-soleus`, `right-soleus`, `knees`, `head`. There is no hip flexor shape.
- **Limits**: the profile records equipment names, not weights. The streak has no exception for holidays. The block has no screen to change the equipment: an agent does that in chat.
- **Assumes**: Claude Code for the hook, `python3` on the path, Linux or macOS (the lock uses `fcntl`).

## Done when

- `herdr-app check ~/.config/herdr-app/mods/exercise` passes.
- `exercise.py now` makes the block show an exercise with a muscle image in 3 seconds or less.
- `exercise.py prompt` prints nothing and exits with code 0. A second call does not change a pending exercise.
- After `done`, a `prompt` call inside the cooldown selects nothing, and the block shows `Next exercise after HH:MM`, the cooldown bar, the next line, today's muscle map with the muscles of the done exercise in red, and the week strip with a bar for today.
- With `equipment ""`, a full rotation gives no exercise that has an `equipment` field.
- A click on `▶ Start` on a timed exercise counts down, and at zero the done count for today goes up by one.
