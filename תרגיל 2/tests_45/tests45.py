"""Recorder for the PID tests that start from a 45 deg tilt (group 17).

    python tests45.py --upload       burn ../pid_control.ino, then start
    python tests45.py                start without burning
    python tests45.py --port COM5    if the Arduino is not found automatically

Enter runs the next test of the plan. Every run is saved, nothing is deleted or overwritten.
"""
import argparse
import csv
import datetime
import shutil
import statistics as st
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import serial
from serial.tools import list_ports

HERE = Path(__file__).resolve().parent
INO = HERE.parent / "pid_control.ino"
BAUD = 115200
TARGET = 3.0                    # the angle the assignment asks for
START_MIN, START_MAX = 42.0, 45.1   # accepted start angle (55 encoder ticks = 45.00 deg)
REPEATS = 5
PLAN = [(20, 0, 0), (22, 0, 0), (25, 0, 0), (22, 50, 0), (22, 100, 0), (22, 50, 0.1), (22, 50, 0.2)]
MAX_OVERSHOOT = 12.0            # percent of the step from the start angle to the target
TICK = 360 / 440                # encoder resolution in degrees
BEST_ESS = 0.28                 # the closest tick to 3 deg is 3.27
TAIL_MS = 500                   # window used to check that the angle really settled
LIMIT_DEG = 180.0               # stop the motor if the pendulum goes this far
AWAY_DEG = 30.0                 # ... or this far beyond the start angle, away from the target
BOARD_VIDS = {0x2341, 0x2A03, 0x1A86, 0x0403, 0x10C4}   # Arduino, CH340, FTDI, CP210x

FIELDS = ["run", "time", "kp", "ki", "kd", "target", "start_deg", "peak_deg", "past_target_deg", "overshoot_pct",
          "rise_ms", "final_deg", "ess_deg", "settled", "status", "note", "file"]
# status: ok = full run; limit = the controller passed the angle limit and the motor was stopped
#         (a real result, counted as a failed run); bad = not a fair test (touched, wiring, stopped by hand)


# ---------- board ----------
def find_port():
    ports = list(list_ports.comports())
    boards = [p for p in ports if p.vid in BOARD_VIDS]
    if len(boards) == 1:
        return boards[0].device
    if not boards:
        seen = ", ".join(f"{p.device} ({p.description})" for p in ports) or "none"
        sys.exit(f"Arduino not found. Ports on this computer: {seen}\n"
                 "Check the USB cable, or choose a port yourself: python tests45.py --port COM5")
    sys.exit("Several boards found: " + ", ".join(p.device for p in boards) + ". Choose one with --port")


def find_cli():
    tail = "resources/app/lib/backend/resources/arduino-cli.exe"
    for p in (Path.home() / "AppData/Local/Programs/Arduino IDE" / tail, Path("C:/Program Files/Arduino IDE") / tail,
              Path("/Applications/Arduino IDE.app/Contents/Resources/app/lib/backend/resources/arduino-cli")):
        if p.exists():
            return str(p)
    return shutil.which("arduino-cli") or sys.exit(
        "Arduino IDE 2 was not found. Install it, or burn pid_control.ino yourself and run: python tests45.py")


def upload(port):
    cli = find_cli()
    sketch = HERE / "build" / "pid_control"         # Arduino needs a folder with the same name as the file
    sketch.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(INO, sketch / "pid_control.ino")
    cores = subprocess.run([cli, "core", "list"], capture_output=True, text=True).stdout
    if "arduino:avr" not in cores:
        print("Installing Arduino Uno support (one time, needs internet) ...")
        subprocess.run([cli, "core", "update-index"])
        subprocess.run([cli, "core", "install", "arduino:avr"])
    print(f"Compiling and burning pid_control.ino to {port} ...")
    r = subprocess.run([cli, "compile", "--upload", "-b", "arduino:avr:uno", "-p", port, str(sketch)])
    if r.returncode:
        sys.exit("Burning failed. Close Arduino IDE / Serial Monitor, reconnect the USB cable, and try again.")


def wait_ready(ser):
    """The board resets when the port opens, and then prints its two opening lines."""
    end = time.time() + 6
    while time.time() < end:
        line = ser.readline()
        if line.startswith(b"Move pendulum"):
            return
        if line.startswith(b"Send:"):
            sys.exit("The board has the OLD code. Burn the new one: python tests45.py --upload")
    sys.exit("The board does not answer. Reconnect the USB cable and burn the code: python tests45.py --upload")


def stop_board(ser):
    """Reset the board through DTR: the only way to stop a run in the middle. It also loses the zero."""
    ser.dtr = False
    time.sleep(0.1)
    ser.dtr = True
    ser.reset_input_buffer()
    wait_ready(ser)


def ask_board(ser, command, start):
    """Send z or a and return the answer line."""
    ser.reset_input_buffer()
    ser.write(command + b"\n")
    for _ in range(6):
        line = ser.readline().decode("ascii", "ignore").strip()
        if line.startswith(start):
            return line
    raise RuntimeError("The board did not answer. Reconnect the USB cable and start again.")


def read_angle(ser):
    return float(ask_board(ser, b"a", "angle_deg=").split("=")[1])


def set_zero(ser):
    ask_board(ser, b"z", "zeroed")
    time.sleep(0.5)
    if abs(read_angle(ser)) > TICK * 1.5:
        print("The pendulum moved right after the zero. Hold it upright until it stands still.")
        return False
    return True


def wait_for_tilt(ser):
    """Show the live angle until the pendulum stands in the start window, with no hand on it."""
    print("Tilt it SLOWLY by hand to one side, until the number is between 42 and 45.")
    hold = None
    while True:
        a = read_angle(ser)
        ok = START_MIN <= a <= START_MAX
        if a < -5:
            hint = "WRONG SIDE, go to the other side"
        elif ok:
            hint = "GOOD, stop here"
        else:
            hint = "more" if a < START_MIN else "too far, go back a little"
        print(f"\r  angle = {a:7.2f} deg   {hint:<34}", end="", flush=True)
        hold = (hold or time.time()) if ok else None
        if hold and time.time() - hold > 1.5:
            print("\n  Now LET GO and move your hand away.")
            for i in (3, 2, 1):
                print(f"  {i}", flush=True)
                time.sleep(1)
            a = read_angle(ser)
            if START_MIN <= a <= START_MAX:
                return a
            print(f"  It moved to {a:.2f} deg when you let go. Tilt it again.")
            hold = None
        time.sleep(0.1)


def record(ser, gains, target, log):
    """One run. Returns (rows, ending), rows = [(t_ms, angle, u), ...]."""
    ser.reset_input_buffer()
    ser.write("{:g} {:g} {:g} {:g}\n".format(*gains, target).encode())
    rows, last, best = [], time.time(), 0.0
    try:
        while True:
            line = ser.readline().decode("ascii", "ignore").strip()
            if line:
                log.append(line)
                last = time.time()
            elif time.time() - last > 4:
                stop_board(ser)
                return rows, "no data from the board"
            if line == "done":
                return rows, "done"
            if line.startswith("error"):
                return rows, line
            parts = line.split(",")
            if len(parts) != 3:
                continue
            try:
                rows.append((int(parts[0]), float(parts[1]), int(parts[2])))
            except ValueError:
                continue
            start, a = rows[0][1], rows[-1][1]
            s = 1 if target >= start else -1
            best = max(best, s * (a - start))
            if s * (start - a) > AWAY_DEG or abs(a) > LIMIT_DEG:
                stop_board(ser)
                return rows, "limit" if best >= 0.1 * abs(target - start) else "wrong direction"
    except KeyboardInterrupt:
        stop_board(ser)
        return rows, "stopped by hand"


# ---------- metrics (same definitions as the summary in pid_control.ino) ----------
def metrics(rows, target):
    t = [r[0] for r in rows]
    a = [round(r[1] / TICK) * TICK for r in rows]      # whole encoder ticks, like on the board
    start = a[0]
    s = 1 if target >= start else -1
    step = abs(target - start)
    prog = [s * (x - start) for x in a]
    peak = max(0.0, max(prog))
    t10 = next((x for x, y in zip(t, prog) if y >= 0.1 * step), None)
    t90 = next((x for x, y in zip(t, prog) if y >= 0.9 * step), None)
    tail = [y for x, y in zip(t, a) if x >= t[-1] - TAIL_MS]
    past = max(0.0, peak - step)
    return dict(start=start, peak=start + s * peak, past=past, overshoot=past / step * 100,
                t10=t10, t90=t90, rise=None if t90 is None else t90 - t10, final=a[-1], ess=target - a[-1],
                settled=max(tail) - min(tail) < 1.5 * TICK)      # at most one tick of movement


def passed(r):
    return (r["status"] == "ok" and float(r["overshoot_pct"]) <= MAX_OVERSHOOT and r["rise_ms"] != "none"
            and abs(float(r["ess_deg"])) <= BEST_ESS and r["settled"] == "yes")


# ---------- files ----------
class Store:
    def __init__(self, folder):
        self.dir = Path(folder)
        (self.dir / "raw").mkdir(parents=True, exist_ok=True)
        self.table = self.dir / "results_45.csv"

    def rows(self):
        if not self.table.exists():
            return []
        with open(self.table, encoding="utf-8-sig", newline="") as fh:
            return list(csv.DictReader(fh))

    def append(self, row):
        new = not self.table.exists()
        while True:
            try:
                with open(self.table, "a", encoding="utf-8-sig" if new else "utf-8", newline="") as fh:
                    w = csv.DictWriter(fh, FIELDS)
                    if new:
                        w.writeheader()
                    w.writerow(row)
                return
            except PermissionError:
                input("results_45.csv is open in Excel. Close it and press Enter ")

    def save_raw(self, gains, rows, log):
        used = [int(p.name[4:7]) for p in (self.dir / "raw").glob("run_*.csv")]
        n = max(used, default=0) + 1
        name = "run_{:03d}_P{:g}_I{:g}_D{:g}_from45.csv".format(n, *gains)
        with open(self.dir / "raw" / name, "x", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["t_ms", "angle_deg", "u_pwm"])
            w.writerows(rows)
        (self.dir / "raw" / (name[:-4] + "_serial.txt")).write_text("\n".join(log) + "\n", encoding="utf-8")
        return n, name

    def load_raw(self, name):
        with open(self.dir / "raw" / name, encoding="utf-8", newline="") as fh:
            return [(int(r["t_ms"]), float(r["angle_deg"]), int(r["u_pwm"])) for r in csv.DictReader(fh)]


def groups(store):
    """Fair runs of every set: full runs and runs that passed the angle limit."""
    out = {}
    for r in store.rows():
        if r["status"] in ("ok", "limit"):
            out.setdefault(tuple(float(r[k]) for k in ("kp", "ki", "kd")), []).append(r)
    return out


def next_test(store):
    """Round by round (one run of every set, five times), so slow changes in the kit affect all sets equally."""
    g = groups(store)
    have = {p: len(g.get(tuple(map(float, p)), [])) for p in PLAN}
    for rnd in range(REPEATS):
        for p in PLAN:
            if have[p] <= rnd:
                return p, sum(min(v, REPEATS) for v in have.values())
    return None, len(PLAN) * REPEATS


def avg(values, digits):
    return f"{st.mean(values):.{digits}f}" if values else "-"


def summary_rows(store):
    out = []
    for k, rs in groups(store).items():
        ok = [r for r in rs if r["status"] == "ok"]
        rise = [int(r["rise_ms"]) for r in ok if r["rise_ms"] != "none"]
        ov = [float(r["overshoot_pct"]) for r in ok]
        out.append([f"{k[0]:g} / {k[1]:g} / {k[2]:g}", str(len(rs)), str(len(rs) - len(ok)), avg(ov, 1),
                    f"{max(ov):.1f}" if ov else "-", f"{sum(x <= MAX_OVERSHOOT for x in ov)}/{len(rs)}",
                    f"{len(rise)}/{len(rs)}", f"{st.median(rise):g}" if rise else "-",
                    avg([abs(float(r["ess_deg"])) for r in ok], 2),
                    f"{sum(r['settled'] == 'yes' for r in ok)}/{len(rs)}", f"{sum(map(passed, rs))}/{len(rs)}"])
    return out


HEAD = ["KP / KI / KD", "runs", "limit", "OS% avg", "OS% max", "OS<=12", "got 90%", "rise ms", "avg error deg", "settled", "pass"]


def show_table(store):
    body = summary_rows(store)
    if not body:
        print("No results yet.")
        return
    width = [max(len(r[i]) for r in [HEAD] + body) for i in range(len(HEAD))]
    print()
    for r in [HEAD] + body:
        print("  " + "  ".join(x.ljust(w) for x, w in zip(r, width)))
    print("  limit = the pendulum passed the angle limit and was stopped (not in the averages, counted as failed)\n")


# ---------- graphs ----------
def plot(rows, target, title, path, others=()):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams["font.family"] = ["Arial", "DejaVu Sans"]
    m = metrics(rows, target)
    t, a = [r[0] for r in rows], [r[1] for r in rows]
    blue, red, green, orange = "#1f5fa8", "#b3261e", "#1b7f4b", "#c25e00"
    ltr = "\u200e"
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8), dpi=200, sharey=True)
    zoom = min(t[-1], max(600, (m["t90"] or 0) * 2))
    down = target < m["start"]
    tp = t[(min if down else max)(range(len(a)), key=lambda i: a[i])]
    for ax, end, name in zip(axes, (t[-1], zoom), ("כל הריצה", "תחילת התנועה")):
        for i, o in enumerate(others):
            ax.step([r[0] for r in o], [r[1] for r in o], where="post", color="#b8b8b8", lw=1,
                    label="חזרות נוספות" if i == 0 else None)
        if m["t90"] is not None:
            ax.axvspan(m["t10"], m["t90"], color=green, alpha=0.25, lw=0,
                       label=f"זמן עלייה (10%–90% מהקפיצה): {m['rise']} ms")
        else:
            ax.plot([], [], " ", label="זמן עלייה: לא הגיע ל-90%")
        ax.axhline(target, color="black", lw=1.2, ls="--", label=f"יעד: {target:g}°")
        ax.step(t, a, where="post", color=blue, lw=1.8, label="זווית נמדדת")
        ax.plot([tp], [m["peak"]], "o", color=red, ms=6,
                label=f"תגובת יתר: {m['overshoot']:.1f}% (שיא {ltr}{m['peak']:.2f}°{ltr})")
        ax.plot([], [], color=orange, lw=1.6, label=f"שגיאת מצב מתמיד: {ltr}{m['ess']:.2f}°{ltr}")
        ax.set_xlim(0, end * 1.04)
        ax.set_xlabel("זמן [ms]")
        ax.set_title(name, fontsize=10)
        ax.grid(alpha=0.25)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    if abs(m["ess"]) > 1e-9:
        axes[0].annotate("", (t[-1] * 1.015, target), (t[-1] * 1.015, m["final"]), annotation_clip=False,
                         arrowprops=dict(arrowstyle="<->", color=orange, lw=1.6, shrinkA=0, shrinkB=0))
    axes[0].set_ylabel("זווית [°]")
    fig.suptitle(title, fontsize=12)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", bbox_to_anchor=(0.5, 0.02), ncol=3, frameon=False, fontsize=9)
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def typical(runs):
    """The run closest to the average of all the repeats: not the best one, the representative one."""
    n = min(map(len, runs))
    mean = [st.mean(r[i][1] for r in runs) for i in range(n)]
    return min(range(len(runs)), key=lambda j: sum((runs[j][i][1] - mean[i]) ** 2 for i in range(n)))


def finish(store):
    """Graphs, summary table and one ZIP for the final report."""
    todo, done = next_test(store)
    if not store.rows():
        print("No results yet.")
        return
    if todo and input(f"Only {done} of {len(PLAN) * REPEATS} tests are done. Pack anyway? (y/n): ").strip().lower() != "y":
        return
    lines = ["# Results: start from 45 deg, target 3 deg", "",
             "Overshoot and rise time are relative to the step from the start angle to the target, as in pid_control.ino.",
             "`limit` = the pendulum passed the angle limit and the motor was stopped: not in the averages, counted as failed.",
             "`pass` = overshoot <= 12%, reached 90%, error up to 0.28 deg either way, and settled.", "",
             "| " + " | ".join(HEAD) + " |", "|" + "---|" * len(HEAD)]
    lines += ["| " + " | ".join(r) + " |" for r in summary_rows(store)]
    lines += ["", "## Graphs", "The blue line is the run closest to the average of the repeats, not the best run."]
    for k, rs in groups(store).items():
        ok = [r for r in rs if r["status"] == "ok"]
        if not ok:
            continue
        runs = [store.load_raw(r["file"]) for r in ok]
        i = typical(runs)
        kind = "P" if k[1] == k[2] == 0 else "PI" if k[2] == 0 else "PID"
        name = "graph45_{}_P{:g}_I{:g}_D{:g}.png".format(kind, *k)
        gains = f"KP={k[0]:g}" if kind == "P" else f"KP={k[0]:g}, KI={k[1]:g}, KD={k[2]:g}"
        plot(runs[i], TARGET, f"בקר {kind}: {gains}, התחלה מ-45°, יעד {TARGET:g}°", store.dir / name,
             [r for j, r in enumerate(runs) if j != i])
        lines.append(f"- `{name}`: blue line = run {ok[i]['run']}")
    bad = [r for r in store.rows() if r["status"] == "bad"]
    lines += ["", "## Runs not counted"] + ([f"- run {r['run']}: {r['note']}" for r in bad] or ["None."])
    (store.dir / "summary_45.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    out = HERE / "for_roni_45.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(store.dir.rglob("*")):
            if f.is_file() and not f.name.startswith("~$"):
                z.write(f, f.relative_to(store.dir))
        z.write(INO, "pid_control.ino")
    print(f"\nDONE. Send this file to Roni:\n  {out}")


# ---------- one experiment ----------
def experiment(ser, store, gains):
    print("\nKP={:g}  KI={:g}  KD={:g}  target={:g} deg".format(*gains, TARGET))
    while True:
        if input("Hold the pendulum exactly UPRIGHT and press Enter (x = cancel): ").strip().lower() == "x":
            return
        if set_zero(ser):
            break
    wait_for_tilt(ser)
    log = []
    rows, ending = record(ser, gains, TARGET, log)
    if len(rows) < 2:
        print(f"Nothing was recorded ({ending}). Try again.")
        return
    n, name = store.save_raw(gains, rows, log)
    m = metrics(rows, TARGET)
    rise = "none" if m["rise"] is None else m["rise"]
    print(f"\nRun {n}:  start {m['start']:.2f}   peak {m['peak']:.2f}   overshoot {m['overshoot']:.1f}%   rise {rise} ms   "
          f"final {m['final']:.2f}   ess {m['ess']:.2f}   settled {'yes' if m['settled'] else 'NO'}")
    status, note = "ok", ""
    if ending == "limit":
        status, note = "limit", "passed the angle limit, motor stopped"
        print("!!! The pendulum went too far and the motor was stopped. This is a real result and it is saved.")
    elif ending != "done":
        status, note = "bad", ending
        print(f"!!! Not counted: {ending}.")
        if ending == "wrong direction":
            print("!!! The motor pushed AWAY from the target. Do not continue: check the wiring table first.")
    if status != "bad":
        while True:
            answer = input("Enter = keep,  b + reason = bad run (for example: b touched the arm): ").strip()
            if not answer or answer.lower() == "b" or answer.lower().startswith("b "):
                break
        if answer:
            status, note = "bad", answer[1:].strip() or "bad"
    store.append(dict(run=n, time=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                      kp=f"{gains[0]:g}", ki=f"{gains[1]:g}", kd=f"{gains[2]:g}", target=f"{TARGET:g}",
                      start_deg=f"{m['start']:.2f}", peak_deg=f"{m['peak']:.2f}", past_target_deg=f"{m['past']:.2f}",
                      overshoot_pct=f"{m['overshoot']:.1f}", rise_ms=rise, final_deg=f"{m['final']:.2f}",
                      ess_deg=f"{m['ess']:.2f}", settled="yes" if m["settled"] else "no",
                      status=status, note=note, file=name))


def hand_check(ser):
    input("\nThe motor stays OFF. Hold the pendulum exactly UPRIGHT and press Enter: ")
    set_zero(ser)
    print("Turn it slowly by hand to one side, about 90 deg. You have 10 seconds.")
    end, seen = time.time() + 10, [0.0]
    while time.time() < end:
        seen.append(read_angle(ser))
        print(f"\r  angle = {seen[-1]:7.2f} deg ", end="", flush=True)
        time.sleep(0.1)
    print(f"\nAngles seen: {min(seen):.1f} to {max(seen):.1f} deg.")
    if max(seen) - min(seen) < 2:
        print("PROBLEM: the encoder did not count. Check yellow=2, green=3, and 5V + GND of the encoder.")
    else:
        print("The encoder counts. The number should be close to how far you really turned it.")


HELP = """
  check         encoder test by hand, the motor stays off (do this first)
  Enter         the next test of the plan
  table         all the results so far
  finish        graphs, summary and one ZIP for Roni
  22 50 0.1     an extra run with these KP KI KD (only if you were asked to)
  help / q
During a run: Ctrl+C stops the motor. You can also pull out the power supply.
"""


def numbers(words):
    try:
        return tuple(float(w) for w in words)
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port")
    ap.add_argument("--upload", action="store_true")
    ap.add_argument("--out", default=str(HERE / "results_45"))
    args = ap.parse_args()
    port = args.port or find_port()
    if args.upload:
        upload(port)
    try:
        ser = serial.Serial(port, BAUD, timeout=0.5)
    except serial.SerialException as e:
        sys.exit(f"Cannot open {port}: {e}\nClose the Serial Monitor in Arduino IDE and try again.")
    store = Store(args.out)
    with ser:
        wait_ready(ser)
        print(f"Connected to {port}. Results folder: {store.dir}\n{HELP}")
        while True:
            todo, done = next_test(store)
            print(f"[{done} of {len(PLAN) * REPEATS} tests done]" + ("" if todo else "  All done! Type: finish"))
            try:
                cmd = input("pid45> ").strip().lower().split()
            except (EOFError, KeyboardInterrupt):
                break
            if cmd and cmd[0] in ("q", "quit", "exit"):
                break
            try:
                if not cmd:
                    if todo:
                        experiment(ser, store, todo)
                elif cmd == ["check"]:
                    hand_check(ser)
                elif cmd == ["table"]:
                    show_table(store)
                elif cmd == ["finish"]:
                    finish(store)
                elif cmd == ["help"]:
                    print(HELP)
                elif len(cmd) == 3 and numbers(cmd):
                    gains = numbers(cmd)
                    if not (0 <= gains[0] <= 60 and 0 <= gains[1] <= 300 and 0 <= gains[2] <= 2):
                        print("Out of the safe range: KP 0-60, KI 0-300, KD 0-2.")
                        continue
                    experiment(ser, store, gains)
                else:
                    print("Not understood. Press Enter for the next test, or type: help")
            except KeyboardInterrupt:
                print("\nCancelled.")
            except RuntimeError as e:
                print(f"\n{e}")


if __name__ == "__main__":
    main()
