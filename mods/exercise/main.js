// An exercise to do while Claude works. A UserPromptSubmit hook selects the next one
// (exercise.py prompt, beside this file), at most one per cooldown. This block shows it, with
// Done, Skip and Snooze. The list and the settings are in data/exercise/exercises.json.
// An exercise with a time (a stretch, a plank) has a countdown: Start runs it, and at zero
// the app plays the done sound and records the exercise as done.
// Exercises that need equipment you do not have stay out of the rotation. The agent that installs
// this mod asks for your equipment in chat and records it (see INSTALL.md).
import { View, div, image } from "gpui-kit";
import { h_flex, v_flex } from "gpui-base";
import { theme, settings, appHome, exec, checking, agents, watchFolder, playSound } from "herdr";

const SCRIPT = `${appHome()}/mods/exercise/exercise.py`;
const DIR = `${appHome()}/data/exercise`; // the person's list, state, log and equipment
const EVERY = 30 * 1000; // The cooldown and the snooze end with no file change.

// "2 done", then the sums that are not zero: "22 reps", "30 s".
const totals = (d) => [
  `${d.done_today ?? 0} done`,
  ...(d.reps_today ? [`${d.reps_today} reps`] : []),
  ...(d.seconds_today ? [`${d.seconds_today} s`] : []),
];

const amount = (p) => (p.unit === "seconds" ? `${p.amount} s` : `${p.amount} reps`);

export default class Exercise extends View {
  init(_props, cx) {
    this.data = null;
    this.timer = null; // { since, endsAt } while a countdown runs
    this.width = 268; // the block's width in px, for the cooldown bar
    if (checking()) return;
    this.load("state", cx);
    cx.timer.every(EVERY, (cx) => this.load("state", cx));
    // The hook writes state.json: show the new exercise at once.
    cx.spawn(async (cx) => {
      for (;;) {
        try {
          await watchFolder(DIR);
        } catch (_e) {
          return; // The timer still refreshes.
        }
        this.load("state", cx);
      }
    });
  }

  async fetch(command, ...args) {
    try {
      const r = await exec("python3", [SCRIPT, command, ...args], { timeout: 10000 });
      this.data = JSON.parse(r.stdout || "null") ?? { error: "No output from exercise.py" };
    } catch (e) {
      this.data = { ...this.data, error: String(e).slice(0, 120) };
    }
  }

  load(command, cx, ...args) {
    if (command !== "state") this.timer = null; // Done, Skip and Snooze stop a countdown.
    cx.spawn(async (cx) => {
      await this.fetch(command, ...args);
      cx.notify();
    });
  }

  // Seconds left in the countdown for this pending exercise, or null if none runs.
  left(p) {
    if (!this.timer || this.timer.since !== p?.since) return null;
    return Math.max(0, Math.ceil((this.timer.endsAt - Date.now()) / 1000));
  }

  startTimer(p, cx) {
    const mine = { since: p.since, endsAt: Date.now() + p.amount * 1000 };
    this.timer = mine;
    cx.notify();
    cx.spawn(async (cx) => {
      // One redraw for each second, not a fast loop: a redraw draws the whole window.
      while (this.timer === mine && Date.now() < mine.endsAt) {
        await cx.sleep((mine.endsAt - Date.now()) % 1000 || 1000);
        cx.notify();
      }
      // Stopped, or the exercise changed in the meantime: record nothing.
      if (this.timer !== mine || this.data?.pending?.since !== mine.since) return;
      this.timer = null;
      playSound("done");
      await this.fetch("done");
      cx.notify();
    });
  }

  // `act`: what a click does. With none, the click sends `id` to the script as a command.
  button(id, label, tip, t, primary, act) {
    return div().id(`ex-${id}`).px(9).py(3).rounded(5).cursor_pointer().text_size(11.5)
      .bg(primary ? t.solid : t.raised).text_color(primary ? t.solid_foreground : t.muted)
      .hover((s) => s.bg(primary ? t.accent : t.hover).text_color(primary ? t.accent_foreground : t.foreground))
      .tooltip(tip)
      .on_click((_e, cx) => (act ? act(cx) : this.load(id, cx)))
      .child(label);
  }

  // Between exercises: the next one, today's muscle map, the weak spot and the week.
  rest(d, t) {
    const most = Math.max(1, ...(d.week ?? []).map((w) => w.count));
    const up = d.upcoming;
    return v_flex().gap(5)
      .when(Boolean(up), (el) => el.child(div().truncate().text_size(11).text_color(t.muted)
        .child(`Next: ${up.name} · ${amount(up)}`)))
      .when(Boolean(d.today_figure), (el) => el.child(h_flex().justify_center()
        .child(div().id("ex-today").flex_none()
          .tooltip(`Done today, newest first:\n${(d.today_names ?? []).join("\n")}`)
          .child(image(d.today_figure).w(158).h(150)))))
      .when(!d.today_figure, (el) => el.child(div().py(8).text_size(10.5).text_color(t.dim)
        .child("No exercise done today. Your muscle map for the day shows here.")))
      .when(Boolean(d.weak), (el) => el.child(div().truncate().text_size(10.5).text_color(t.dim)
        .child(`Least worked in the last 7 days: ${d.weak}`)))
      // One bar for each day of this week. The height is the done count of the day.
      .child(h_flex().gap(4).items_end().children((d.week ?? []).map((w) =>
        v_flex().id(`ex-day-${w.day}`).flex_1().gap(2).items_center()
          .tooltip(`${w.day}: ${w.count} done`)
          .child(div().w_full().h(w.count ? Math.max(3, Math.round((22 * w.count) / most)) : 2).rounded(2)
            .bg(w.count ? (w.today ? t.accent : t.muted) : t.border))
          .child(div().text_size(9.5).text_color(w.today ? t.foreground : t.dim).child(w.day[0])))));
  }

  render() {
    const t = theme();
    const d = this.data;
    const p = d?.pending;
    const timed = p?.unit === "seconds";
    const left = this.left(p);
    // A button that acts in the mod only, with the look of the others.
    const local = (id, label, tip, primary, act) => this.button(id, label, tip, t, primary, act);
    // An agent that waits for you comes before the exercise.
    const waiting = agents().filter((a) => a.status === "blocked" || a.status === "done").length;

    const header = h_flex().px(16).pt(8).pb(4).gap(6).items_center().text_size(11).text_color(t.dim)
      .child(div().flex_none().child("Exercise"))
      .when(d?.streak > 0, (el) => el.child(div().id("ex-streak").flex_none().text_color(t.muted)
        .tooltip(`Streak: ${d.streak} ${d.streak === 1 ? "day" : "days"} in a row. Weekends do not break it.`)
        .child(`🔥 ${d.streak}`)))
      .child(div().flex_1())
      .when(Boolean(d) && !d.error, (el) => el.child(div().id("ex-totals").truncate()
        .tooltip(`Today: ${totals(d).join(", ")}\nAll time: ${d.done_total ?? 0} done`)
        .child(totals(d).join(" · "))));

    let body;
    if (!d) body = div().px(16).text_color(t.dim).child("Loading…");
    else if (d.error) body = div().px(16).text_color("#e0a03d").child(d.error);
    else if (p) {
      body = v_flex().px(16).gap(4)
        .child(h_flex().gap(6).items_center()
          .child(div().flex_none().text_size(18).font_semibold().text_color(t.accent).child(left === null ? amount(p) : `${left} s`))
          .child(div().flex_1().min_w(0).truncate().text_size(13).font_semibold().text_color(t.foreground).child(p.name)))
        .when(Boolean(p.hint), (el) => el.child(div().text_size(10.5).text_color(t.dim).child(p.hint)))
        .when(waiting > 0, (el) => el.child(div().text_size(10.5).text_color(t.blocked)
          .child(waiting === 1 ? "1 agent waits for you" : `${waiting} agents wait for you`)))
        // Front and back of the body, with the muscles of this exercise in red.
        .when(Boolean(p.figure), (el) => el.child(h_flex().justify_center()
          .child(div().id("ex-figure").flex_none()
            .tooltip(p.muscles.map((m) => m.replace("-", " ")).join(", "))
            .child(image(p.figure).w(189).h(180)))))
        .child(h_flex().pt(4).gap(6)
          .when(timed && left === null, (el) => el.child(local("start", "▶ Start", `Count down ${p.amount} seconds, then record this exercise as done`, true, (cx) => this.startTimer(p, cx))))
          .when(left !== null, (el) => el.child(local("stop", "■ Stop", "Stop the countdown", true, (cx) => { this.timer = null; cx.notify(); })))
          .child(this.button("done", "Done", "Record this exercise as done", t, !timed))
          .child(this.button("skip", "Skip", "Go to the next exercise, no penalty", t, false))
          .child(this.button("snooze", "Snooze", `No exercises for ${d.snooze_minutes} minutes`, t, false)));
    } else if (d.snoozed_until) {
      body = v_flex().px(16).gap(6)
        .child(div().text_color(t.dim).child(`Snoozed until ${d.snoozed_until}`))
        .child(h_flex().child(this.button("resume", "Resume", "End the snooze now", t, false)))
        .child(this.rest(d, t));
    } else if (d.next_after) {
      const full = Math.max(40, this.width - 32);
      body = v_flex().px(16).gap(6)
        .child(div().text_color(t.dim).child(`Next exercise after ${d.next_after}`))
        // The cooldown: the bar is full when the next exercise is available.
        .child(div().w(full).h(3).rounded(2).bg(t.border)
          .child(div().w(Math.round(full * (d.cooldown_done ?? 0))).h(3).rounded(2).bg(t.accent)))
        .child(h_flex().gap(6)
          .child(this.button("now", "Start now", "Start the next exercise now, with no wait", t, true))
          .child(this.button("snooze", "Snooze", `No exercises for ${d.snooze_minutes} minutes`, t, false)))
        .child(this.rest(d, t));
    } else {
      body = v_flex().px(16).gap(6)
        .child(div().text_color(t.dim).child("Ready. Your next prompt starts an exercise."))
        .child(h_flex().child(this.button("now", "Start now", "Start the next exercise now", t, true)))
        .child(this.rest(d, t));
    }

    return v_flex().id("ex-root").on_size_change((size, cx) => {
      const width = size.width / (settings()?.zoom || 1);
      if (Math.abs(width - this.width) > 1) { this.width = width; cx.notify(); }
    }).size_full().bg(t.chrome).border_t(1).border_color(t.border).text_size(12).pb(6)
      .child(header)
      .child(body);
  }
}
