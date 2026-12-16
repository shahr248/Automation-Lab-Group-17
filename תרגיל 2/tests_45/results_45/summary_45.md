# Results: start from 45 deg, target 3 deg

Overshoot and rise time are relative to the step from the start angle to the target, as in pid_control.ino.
`limit` = the pendulum passed the angle limit and the motor was stopped: not in the averages, counted as failed.
`pass` = overshoot <= 12%, reached 90%, error up to 0.28 deg either way, and settled.

| KP / KI / KD | runs | limit | OS% avg | OS% max | OS<=12 | got 90% | rise ms | avg error deg | settled | pass |
|---|---|---|---|---|---|---|---|---|---|---|
| 20 / 0 / 0 | 5 | 0 | 87.9 | 90.7 | 0/5 | 5/5 | 40 | 21.44 | 0/5 | 0/5 |
| 22 / 0 / 0 | 5 | 0 | 89.0 | 90.3 | 0/5 | 5/5 | 40 | 14.94 | 0/5 | 0/5 |
| 25 / 0 / 0 | 5 | 0 | 89.1 | 92.4 | 0/5 | 5/5 | 40 | 18.06 | 0/5 | 0/5 |
| 22 / 50 / 0 | 5 | 0 | 88.4 | 90.3 | 0/5 | 5/5 | 40 | 27.93 | 0/5 | 0/5 |
| 22 / 100 / 0 | 5 | 0 | 88.5 | 92.7 | 0/5 | 5/5 | 40 | 20.62 | 0/5 | 0/5 |
| 22 / 50 / 0.1 | 5 | 0 | 67.7 | 71.7 | 0/5 | 5/5 | 40 | 5.13 | 1/5 | 0/5 |
| 22 / 50 / 0.2 | 5 | 0 | 52.5 | 57.2 | 0/5 | 5/5 | 40 | 0.33 | 5/5 | 0/5 |

## Graphs
The blue line is the run closest to the average of the repeats, not the best run.
- `graph45_P_P20_I0_D0.png`: blue line = run 1
- `graph45_P_P22_I0_D0.png`: blue line = run 2
- `graph45_P_P25_I0_D0.png`: blue line = run 24
- `graph45_PI_P22_I50_D0.png`: blue line = run 32
- `graph45_PI_P22_I100_D0.png`: blue line = run 12
- `graph45_PID_P22_I50_D0.1.png`: blue line = run 27
- `graph45_PID_P22_I50_D0.2.png`: blue line = run 7

## Runs not counted
None.
