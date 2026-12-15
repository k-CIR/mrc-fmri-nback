# n-back task

PsychoPy task script for fMRI scanning sessions: a letter n-back
working-memory task, block design cycling through 1-back, 2-back, and
3-back (5 cycles of each, 15 blocks total, 8 minutes). See
`nback_task.py` for the full implementation and timing parameters.

Participants respond on keys `1`-`4` (any of the four counts as a single
"match" response) whenever the current letter matches the letter shown
`n` positions earlier, where `n` is the active block's n-back level.

## Installation

This task requires [PsychoPy](https://www.psychopy.org/) and a couple of
small dependencies, listed in `requirements.txt`. The PsychoPy version is
pinned (`psychopy==2026.2.5`) for reproducibility - the script was written
and tested against this version, and PsychoPy has a history of breaking
changes between releases, so pinning avoids behavior/timing drift on a
fresh install. Bump the pin deliberately (and re-test) if you need a newer
PsychoPy. The recommended way to set this up is a dedicated
[conda](https://docs.conda.io/) environment.

1. Install [Miniconda](https://docs.conda.io/en/latest/miniconda.html) or
   [Anaconda](https://www.anaconda.com/download) if you don't already have
   it.
2. Create and activate the environment. PsychoPy 2026.2.5 requires Python
   `>=3.10,<3.13`; Python 3.10 is recommended:
   ```
   conda create -n nback python=3.10
   conda activate nback
   ```
3. Install the requirements (from the repository root, with the `nback`
   environment active):
   ```
   pip install -r requirements.txt
   ```
   > PsychoPy has many dependencies (wxPython, pyglet, etc.) and installing
   > it via `pip` inside a conda env is the standard approach. If you hit
   > build errors for `wxPython` on Linux, install it from conda-forge
   > first: `conda install -c conda-forge wxpython`, then re-run the
   > `pip install` above.
4. Verify the install:
   ```
   python -c "import psychopy; import serial; print('OK')"
   ```

## Running

```
conda activate nback
python nback_task.py
```

A dialog box asks for the participant ID and session number before the
task window opens. The task then waits for a scanner start trigger
(keyboard key `s`, or a serial trigger on `COM3` at `57600` baud) before
stimulus timing begins, falling back to keyboard-only triggering if the
serial port can't be opened - no scanner hardware is required to test the
task. Press `escape` at any time to stop early; whatever trials have been
completed so far are still saved (see Output below).

## Output

Each run writes `data/<participant>_nback_<date>.csv` (trial-by-trial data,
wide format), `.psydat` (pickled `ExperimentHandler`), and `.log` (PsychoPy
run log) files. These are written both at normal completion and if the
run is stopped early with `escape` - whatever trials were completed before
the stop are still saved, so an interrupted session doesn't lose data.

## Example output

`data/2345_nback_2026-12-15_11h05.04.210.{log,csv,psydat}` are example
output files from a short (manually aborted) test run, kept in the repo to
show what a real run produces. Alongside the usual PsychoPy setup/trigger
lines (window creation, `Keypress: s` for the scanner trigger, etc.), the
`.log` contains one `DATA` row per completed trial, e.g.:

```
27.9690 	DATA 	Trial 1 (block 0, 1-back): letter=M target=True responded=True rt=0.617 outcome=HIT onset=4.1005
42.0555 	DATA 	Trial 8 (block 0, 1-back): letter=S target=False responded=True rt=0.967 outcome=FALSE_ALARM onset=18.1700
```

Each row reports, for that trial: the absolute block/level, the letter
shown, whether it was a target (i.e. matched the letter `n` positions
back), whether the participant responded, their reaction time, and the
resulting `outcome`. `outcome` is one of:

- **HIT** - target trial, participant responded (correct response)
- **CORRECT_REJECTION** - non-target trial, participant did not respond
  (also a correct response)
- **FALSE_ALARM** - non-target trial, but the participant responded anyway
  (an incorrect/false-positive response)
- **MISS** - target trial, but the participant failed to respond (an
  incorrect response)

The `onset=` value embedded in each `.log` trial row above is the true
letter-presentation time, in seconds relative to the scanner trigger
(`onset = 0` is when `Scanner trigger received` was logged). The same
value is saved as the `onset` column in the `.csv`/`.psydat`. `rt` is on
that same reference frame (seconds from that trial's own `onset`), so a
response's absolute time since the trigger is `onset + rt`.

## Timing relative to the scan

- **Trigger (`t=0`)**: captured the moment the scan-start trigger (keyboard
  `s`, or serial byte 115 on `COM3`) is detected. An explicit
  `Scanner trigger received (source=...)` line is logged at that instant
  regardless of trigger source, so it's always present - unlike the
  `Keypress: s` line, which only appears for a keyboard-triggered test run
  (a real scan session, triggered over the serial port, never generates a
  `Keypress` line at all).
- **`.csv` `onset`**: already relative to the trigger - use this directly.
- **`.log` per-trial onset**: use the `onset=` value embedded in each
  `Trial N ...` message text (identical to the `.csv` value), **not**
  arithmetic on that line's own leading timestamp. The `Trial N` line is
  written after the trial's response window ends, so its own timestamp
  (column 1) is close to that trial's *end* time, not its onset -
  subtracting the trigger timestamp from it would overestimate the true
  onset by roughly one trial's duration (~2s). The leading timestamp
  column remains meaningful for sequencing/debugging (e.g. roughly when a
  line was written relative to the log being opened), just not as a
  precise per-trial onset reference.

**Verified**: a patched, shortened end-to-end run of `nback_task.py`
(real trigger-wait/trial-loop code, simulated keypresses) confirmed the
`onset=` value embedded in each `.log` `Trial N` line exactly matches that
trial's `onset` in the `.csv`, to 4 decimal places, across all trials
tested.
