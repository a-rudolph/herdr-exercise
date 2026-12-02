# Exercise mod: install steps for the agent

Do these steps in the chat with the person. The mod does not ask these questions itself.

## Before you start

Tell the person what this mod does on their computer, and get their agreement:

- It runs `python3` (the script `exercise.py` in the mod folder) each time the block refreshes and each time the person clicks a button.
- It reads and writes files in `~/.config/herdr-app/data/exercise/` (the person's exercise list, state, log and equipment).
- It adds one `UserPromptSubmit` hook to `~/.claude/settings.json`. The hook runs the script each time the person sends a prompt to Claude Code.
- It does not use the network.

Requirements:

- `python3`, version 3.8 or later.
- The Pillow library for the muscle image (`python3 -c "import PIL"`). Without Pillow, the mod works and shows no image.
- Claude Code, for the hook. Without the hook, the person starts each exercise with the Start now button.

## 1. Copy the mod

Copy the folder `mods/exercise/` to `~/.config/herdr-app/mods/exercise/`.
If that folder exists already, stop and ask the person.

## 2. Add the block to the layout

Add this block to the layout the person uses (`~/.config/herdr-app/layouts/<name>.json`).
A sidebar column is the usual location. The block needs a width of 236 px or more.

```json
{
  "id": "exercise",
  "type": "block",
  "content": { "mod": "exercise" },
  "size": { "px": 326 },
  "min": 60
}
```

After the edit, make sure that no `layouts/<name>.error` file exists.

## 3. Add the hook

Add this entry to the `hooks` object in `~/.claude/settings.json`.
Keep all the entries that are there. If `UserPromptSubmit` exists already, add this item to its list.

```json
"UserPromptSubmit": [
  {
    "hooks": [
      {
        "type": "command",
        "command": "python3 ~/.config/herdr-app/mods/exercise/exercise.py prompt",
        "timeout": 5
      }
    ]
  }
]
```

In hook mode the script prints nothing and always exits with code 0.

## 4. Ask for the equipment

Ask the person: "What exercise equipment do you have near your desk?"

Give these options. The person can select more than one, or none.

- `kettlebell`
- `dumbbells`
- `resistance-band`
- `mat`
- `pull-up-bar`
- `grippers`
- `finger-extenders`
- `rice-bucket`

The options are the `equipment` names used in `mods/exercise/exercises.json`.

## 5. Record the answer

Run this command with the selected names, separated by commas:

```sh
python3 ~/.config/herdr-app/mods/exercise/exercise.py equipment kettlebell,mat
```

If the person has no equipment, run it with an empty value:

```sh
python3 ~/.config/herdr-app/mods/exercise/exercise.py equipment ""
```

The command writes `~/.config/herdr-app/data/exercise/profile.json` and prints the state as JSON.
Make sure that the `equipment` field in the output shows the answer.

The first run of the script also copies the exercise list to `~/.config/herdr-app/data/exercise/exercises.json`.
That copy is the person's own list. An update of the mod does not change it.

## 6. Check

```sh
herdr-app check ~/.config/herdr-app/mods/exercise
python3 ~/.config/herdr-app/mods/exercise/exercise.py now
```

The check must pass. The second command starts an exercise: the block must show it, with the muscle image.

## 7. Tell the person the result

- Exercises that need equipment the person does not have stay out of the rotation.
- With no equipment, the rotation has only exercises that use the body, a chair, a desk or a wall.
- The cooldown, the snooze time and the exercises are in `~/.config/herdr-app/data/exercise/exercises.json`.
- A Claude Code session that was open before the install possibly needs a restart before the hook operates.
- To change the equipment later, the person asks an agent to do steps 4 and 5 again.

## If the person adds an exercise that needs new equipment

Add `"equipment": ["<name>"]` to the exercise in `~/.config/herdr-app/data/exercise/exercises.json`. Then do steps 4 and 5 again.
