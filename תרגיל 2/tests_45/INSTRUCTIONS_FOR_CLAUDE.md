# Exercise 2: PID tests from a 45 deg start. Instructions for Claude

You are helping a member of group 17 who now has the Arduino kit at home. They will run the missing tests and send the results to Roni, who compiles the final report. Read this whole file before you answer.

## How to guide the user
- Write to them in Hebrew, simply. Assume they have never used a terminal or Arduino.
- Give **one small step at a time**: what to open, what to click, what to type, and what they should see. Wait for "done" or a screenshot before the next step.
- Do yourself everything you can do on their computer (download, install, read files). Ask before installing programs.
- Keep going until `for_roni_45.zip` is checked and sent.
- Only the user can see and touch the kit. Never guess what happened there, ask.

## Rules
1. **Safety first.** The kit must be clamped to the table before the power supply is connected. The pendulum needs room for a full circle: no cables, hands or faces near it. The emergency stop is Ctrl+C in the window, or pulling out the power supply.
2. Do not change `pid_control.ino`, the gains or the measured numbers. If something looks wrong, stop and tell the user to ask Alon.
3. Keep every run, also ugly ones. A run is "bad" only if it was not a fair test (somebody touched the arm, a cable got caught, the clamp moved). A large overshoot is a real result, not a bad run.
4. Never invent, round up or "fix" a result. If the controller fails from 45 deg, that is what we report.

## What was done so far
The assignment: control an inverted pendulum, calibrate P and PID controllers, and for a 3 deg target show rise time, overshoot and steady-state error. The assignment text says that after the zero (pendulum upright) the pendulum is moved by hand up to 45 deg and released. The target can be up to 15 deg.

Until now all the tests started from **upright**, because the old code set the angle to zero at the start of every run. Results of those tests, target 3 deg, 5 runs each (15.12.2026):

| KP / KI / KD | Average overshoot (% of 3 deg) | Reached 90% | Average error, absolute [deg] | Met all conditions |
|---|---|---|---|---|
| 20 / 0 / 0 | 16.4 | 3/5 | 0.87 | 1/5 |
| 22 / 0 / 0 | 27.3 | 3/5 | 0.87 | 1/5 |
| 25 / 0 / 0 | 34.5 | 4/5 | 1.04 | 0/5 |
| 22 / 50 / 0 | 41.8 | 5/5 | 0.38 | 2/5 |
| 22 / 100 / 0 | 36.4 | 5/5 | 0.38 | 1/5 |
| 22 / 50 / 0.1 (chosen PID) | 25.5 | 5/5 | 0.55 | 0/5 |
| 22 / 50 / 0.2 | 52.7 | 5/5 | 1.20 | 0/5 |

What we learned:
- KP=22 was **not** clearly better than KP=20. It was only the starting point for the PID calibration.
- Adding KI reduced the error. The motor needs about 50 PWM to start moving (measured 32-56), so small commands do nothing.
- One encoder tick is 0.82 deg, so the closest possible angle to 3 deg is 3.27 deg (error 0.27).
- Results scatter a lot between identical runs. That is why every set is repeated 5 times.

The code in GitHub is now fixed: the zero is set only at power-up or with the command `z`, a run can start from a tilt, and it lasts 5 seconds.

## What is missing: your job
The same 7 sets, **5 runs each = 35 runs**, all starting from about 45 deg (42-45 is accepted), always on the same side, target 3 deg.

`tests45.py` in this folder does the bookkeeping. It chooses the next set, checks the start angle, saves everything and stops the motor if the pendulum goes too far. The order is mixed on purpose (one run of every set, then again), so changes in the kit affect all sets equally.

**What to expect:** at 45 deg the motor gets full power (255) immediately, so the pendulum moves fast and may swing far past the target. The tool and the code were tested without the hardware, but **nobody has run these gains from 45 deg on the real kit yet**. Treat the first run with extra care.

## Steps to lead the user through

**1. Computer.** Find out if it is Windows or Mac. Needed: Arduino IDE 2, Python 3, and this repository (on GitHub: Code > Download ZIP, then extract it; or `git clone`). On Windows, when installing Python, tick "Add to PATH" if it is offered. Open Arduino IDE once and close it.

**2. Kit, with the power supply NOT connected.** Ask for a photo and check the wiring against it:

| Arduino | Goes to |
|---|---|
| 9 | ENA on the red driver |
| 7 | IN1 |
| 8 | IN2 |
| 2 | encoder yellow wire |
| 3 | encoder green wire |
| GND | shared ground |

The encoder gets 5V and GND from the driver. Photos: `../images/hardware_setup.jpg`, `../images/driver_wiring.jpg`. The table decides if the photo is unclear. Clamp the kit so that the pendulum can turn a full circle, and check that the pendulum is tight on the shaft.

**3. Information Roni needs.** Ask the user to read the power supply label (output voltage and current) and to count the weights on the pendulum (2 or 3). If Alon already gave these, skip it.

**4. Start the tool.** Connect the USB cable and close the Serial Monitor. On Windows double-click `START.bat` in this folder. On Mac, in a terminal in this folder: `python3 -m pip install pyserial matplotlib` and then `python3 tests45.py --upload`. It burns the code and shows `pid45>`.

**5. Encoder check, motor off.** Type `check`, press Enter, and follow the window: hold upright, Enter, turn by hand about 90 deg. The number should be close to 90. If it is far off, or 0, stop and check the encoder wires.

**6. Connect the power supply.** Check the clamp and the free space again.

**7. The first test.** Press Enter on an empty line. Then:
   1. Hold the pendulum exactly upright, press Enter. This is the zero.
   2. Tilt it slowly. The window shows the angle and says `more`, `GOOD` or `WRONG SIDE`. Use the side that says `more`.
   3. At 42-45 hold still until it says `LET GO`, then take the hand away. A 3 second countdown starts and the motor moves by itself.
   4. If the pendulum does not stay in place when released, the tool notices and asks to tilt again. If this keeps happening, stop and tell Alon. Do not hold it during the run.
   5. When it finishes: Enter = keep, or `b` and a reason if it was not a fair test.

   Look at the result of this first run together before continuing.

**8. The other 34 tests.** Press Enter and repeat. The window counts `[n of 35 tests done]`. It is fine to stop with `q` and continue another day: all results stay saved. Check the clamp and the pendulum screw every 7 runs. If the motor or driver gets hot, take a break.

**9. Finish.** Type `finish`. It makes a graph for every set, `summary_45.md`, and `for_roni_45.zip` in this folder.

**10. Your check.** Read `results_45/results_45.csv` and `summary_45.md`. Confirm 5 counted runs per set, a start angle of 42-45 in all of them, and that the summary line at the end of each `raw/*_serial.txt` matches the table. Look at the graphs.

**11. Notes for Roni.** Write `results_45/notes_for_roni.md` with:
   - the summary table and what it shows: which P and which PID did best, and whether any set met all the conditions
   - a comparison with the upright tests above, using the warning about percentages below
   - power supply voltage and current, number of weights
   - all uncounted runs and all `limit` runs, with the reason
   - anything unusual the user saw
   - two or three sentences in Hebrew ready for the report's conclusions

   Then run `finish` again (with `START.bat`) so the ZIP includes the notes.

**12. Send.** The user sends `for_roni_45.zip` to Roni by WhatsApp or email. Give them this message:

> היי רוני, מצורפות תוצאות הבדיקות מהסטה של 45 מעלות, עם גרפים וסיכום. שקלוד יתחיל מ-notes_for_roni.md. את התוצאות של הריצות מהאנך ואת answers.md צריך לקבל מאלון או מאני.

## Important for the comparison
- **Overshoot percentages are not comparable between the two groups of tests.** From upright, the percentage is of the 3 deg target. From 45 deg, it is of the whole step (about 42 deg). For example, passing the target by 1.9 deg is 64% in the first case and 4.5% in the second. Compare degrees instead: the column `past_target_deg`.
- From 45 deg a 12% overshoot is about 5 deg past the target.
- "Met all conditions" means: overshoot up to 12%, reached 90% of the step, final error up to 0.28 deg, and settled during the last half second. The 12% limit comes from the theory part.
- Runs now last 5 seconds instead of 3, so the final error is measured later than before.
- The steady-state error is the error in the last sample. With KI the pendulum may still move now and then.

## If something goes wrong
| What you see | What to do |
|---|---|
| `Arduino not found` | Another USB cable or socket. The cable must carry data, not only power |
| `Cannot open COM..` | Close Arduino IDE and its Serial Monitor |
| `Burning failed` / `not in sync` | Unplug the USB cable for 10 seconds, connect again, double-click `START.bat` again |
| `The board has the OLD code` | Start with `START.bat`, which burns the new code |
| `wrong direction` | Pull out the power supply. Compare IN1=7, IN2=8, yellow=2, green=3 with the table before another run |
| The motor does not move at all | Is the power supply connected? Is ENA on pin 9? |
| `limit`: motor stopped because it went too far | A real result, it is saved and counted. If it happens in the first 3 runs, stop and show Alon before continuing |
| No set gives a good result | Finish the 35 runs anyway if they are safe. More calibration (for example a larger KD) is a group decision, so ask Alon first. Extra runs are possible by typing three numbers, for example `22 50 0.5` |
