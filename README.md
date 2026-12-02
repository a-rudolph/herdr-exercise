# Exercise: a Herdr app mod

Do one short exercise while your coding agent works.

![Exercise](preview.png)

When you send a prompt to Claude Code, this mod can give you the next exercise: squats, a kettlebell swing set, a wrist stretch. The block in your [Herdr app](https://herdr.dev) sidebar shows the exercise, the muscles it uses, and buttons to record it.

- At most one exercise per cooldown (15 minutes at the start, you can change it).
- 41 exercises. You get only those for the equipment you have, or those that need none.
- A countdown for timed exercises, which records the exercise at zero.
- Totals for today and a streak.
- Between exercises: a muscle map of your day, the least worked group, and a bar for each day of the week.
- Snooze for meetings.

## Install

Tell your agent:

```text
Read ~/.config/herdr-app/AGENTS.md, then add this mod: https://github.com/a-rudolph/herdr-exercise
```

The agent copies the mod, adds the block to your layout, adds one hook to `~/.claude/settings.json`, and asks you which equipment you have. The steps are in [`mods/exercise/INSTALL.md`](mods/exercise/INSTALL.md).

Requirements: `python3`, and the Pillow library for the muscle image. Linux or macOS.

## Change it

Your list and settings are in `~/.config/herdr-app/data/exercise/exercises.json`. An update of the mod does not change that file.

- `cooldown_minutes`: the minimum time between exercises.
- `snooze_minutes`: the length of a snooze.
- `exercises`: the rotation follows the order of this list.

## What it does on your computer

- It runs `python3` with the script in the mod folder.
- It reads and writes files in `~/.config/herdr-app/data/exercise/` only.
- It does not use the network.

## License

MIT. See [`LICENSE`](LICENSE).

## Credits

The body shapes are from [react-body-highlighter](https://github.com/giavinh79/react-body-highlighter) by GV79, MIT License. See [`mods/exercise/body-LICENSE.txt`](mods/exercise/body-LICENSE.txt).

`RECIPE.md` is the brief to build this mod from an empty folder.
