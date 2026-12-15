#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Letter n-back task, block design cycling through 1-back, 2-back and 3-back.

Participant confirms a match (current letter == letter shown n positions
earlier) by pressing any of buttons 1-4 (e.g. an MRI-compatible response
pad, any finger/button counts as the same "match" response). No response
is required/expected on non-match trials.

Runs for exactly 8 minutes: 5 cycles x (1-back, 2-back, 3-back) = 15 blocks
x 32s/block (2s cue + 12 trials x 2s + 6s rest).

Uses only long-stable PsychoPy APIs, same as the checkerboard/emotion tasks,
so it isn't tied to a particular PsychoPy version.
"""

import os
import random
import serial
from psychopy import visual, core, event, data, logging, gui

# =========================
# CONFIG
# =========================
TRIGGER_PORT = 'COM3'
TRIGGER_BAUD = 57600

LEVELS = [1, 2, 3]           # n-back levels, cycled in order
N_CYCLES = 5                 # 5 x 3 levels = 15 blocks
TRIALS_PER_BLOCK = 12
LETTER_DUR = 0.5             # seconds letter is shown
ISI_DUR = 1.5                # seconds fixation after the letter
CUE_DUR = 2.0                # seconds the "N-BACK" cue is shown before a block
REST_DUR = 6.0                # seconds fixation rest after a block
TARGET_RATE = 0.3            # proportion of eligible trials that are targets
RESPONSE_KEYS = ['1', '2', '3', '4']
LETTER_POOL = list('BCDFGHJKLMNPQRSTVWXYZ')  # consonants only

_thisDir = os.path.dirname(os.path.abspath(__file__))
os.chdir(_thisDir)
if not os.path.isdir('data'):
    os.makedirs('data')

expName = 'nback'

# =========================
# PARTICIPANT INFO / DATA FILE
# =========================
expInfo = {'participant': '', 'session': '001'}
dlg = gui.DlgFromDict(expInfo, title=expName, sortKeys=False)
if not dlg.OK:
    core.quit()
expInfo['date'] = data.getDateStr()

filename = os.path.join('data', '%s_%s_%s' % (expInfo['participant'], expName, expInfo['date']))
thisExp = data.ExperimentHandler(
    name=expName, extraInfo=expInfo,
    dataFileName=filename, savePickle=True, saveWideText=True
)
logFile = logging.LogFile(filename + '.log', level=logging.INFO)

# =========================
# WINDOW
# =========================
win = visual.Window(fullscr=True, color='black', units='height', screen=0)
globalClock = core.Clock()


def saveAndQuit():
    """Save whatever trial data has been collected so far, then exit.

    Used at normal end-of-experiment as well as on an early stop (e.g.
    escape), so a run cut short still produces a usable partial
    .csv/.psydat alongside the .log. thisExp.abort() is called *after*
    saving (never before) purely to stop ExperimentHandler's
    atexit-registered save hook from re-saving (and creating a
    collision-renamed duplicate file) once core.quit() exits the
    process.
    """
    thisExp.saveAsWideText(filename + '.csv')
    thisExp.saveAsPickle(filename)
    thisExp.abort()
    win.close()
    core.quit()


# =========================
# INSTRUCTIONS (self-paced, shown before the scanner-sync trigger wait)
# =========================
instructions = visual.TextStim(
    win,
    text=(
        "N-BACK TASK\n\n"
        "Letters will appear one at a time.\n"
        "Before each block, a cue (e.g. \"2-BACK\") tells you how far back to compare.\n\n"
        "Press any of buttons 1-4 whenever the current letter matches the letter\n"
        "shown that many letters earlier.\n"
        "Do not press anything if it does not match.\n\n"
        "Press any key to continue."
    ),
    color='white', height=0.04, wrapWidth=1.4
)
instructions.draw()
win.flip()
keys = event.waitKeys()
if keys and 'escape' in keys:
    saveAndQuit()


# =========================
# STARTUP TRIGGER
# (same routine as the checkerboard/emotion tasks: keyboard 's', or serial 's' /
# ASCII 115 on COM3 @ 57600 baud; falls back to keyboard-only if the port can't
# be opened)
# =========================
def waitForStartTrigger(win, port=TRIGGER_PORT, baudrate=TRIGGER_BAUD, keyList=('s',)):
    ser = None
    try:
        ser = serial.Serial(port, baudrate, timeout=0)
    except Exception as err:
        logging.warning('Trigger: could not open serial port %s (%s) - keyboard only' % (port, err))
    triggerText = visual.TextStim(win, text='Waiting for start trigger (press S)...', color='white', height=0.03)
    event.clearEvents()
    triggered = False
    triggerSource = None
    while not triggered:
        triggerText.draw()
        win.flip()
        keys = event.getKeys(keyList=list(keyList) + ['escape'])
        if 'escape' in keys:
            saveAndQuit()
        elif keys:
            triggered = True
            triggerSource = 'keyboard'
        if not triggered and ser is not None and ser.in_waiting > 0:
            if 115 in ser.read(ser.in_waiting):
                triggered = True
                triggerSource = 'serial'
    if ser is not None:
        ser.close()
    # Explicit, source-agnostic marker so the .log timestamp of this line
    # can always be used as t=0 for the scan. A keyboard trigger is also
    # auto-logged separately (as "Keypress: s") by PsychoPy's event
    # module, but a serial trigger otherwise produces no log line at all -
    # this makes the .log usable as a scan-relative timing reference
    # regardless of trigger source.
    logging.data('Scanner trigger received (source=%s)' % triggerSource)


waitForStartTrigger(win)
expStart = globalClock.getTime()

# =========================
# STIMULI
# =========================
cueText = visual.TextStim(win, text='', color='yellow', height=0.08, autoLog=False)
letterText = visual.TextStim(win, text='', color='white', height=0.15, autoLog=False)
fixationText = visual.TextStim(win, text='+', color='white', height=0.05, autoLog=False)
# autoLog=False avoids a verbose/duplicated EXP-level log entry every time
# .text is reassigned each trial/block (PsychoPy logs several internal
# attribute recalculations per change); per-trial outcomes are logged
# explicitly below instead, and full stimulus history is in the .csv.


def showForDuration(stim, duration):
    clock = core.Clock()
    while clock.getTime() < duration:
        stim.draw()
        win.flip()
        if event.getKeys(keyList=['escape']):
            saveAndQuit()


def generateBlockLetters(n, nTrials, letterPool, targetRate):
    """Build a letter sequence for one block: the first n letters are random
    (no valid n-back reference), then each subsequent letter is either a
    target (matches the letter n positions back) or a non-target (guaranteed
    not to match it), at roughly `targetRate` of eligible trials."""
    letters = []
    isTarget = []
    nEligible = nTrials - n
    nTargets = round(targetRate * nEligible) if nEligible > 0 else 0
    targetPositions = set(random.sample(range(n, nTrials), nTargets)) if nEligible > 0 else set()
    for i in range(nTrials):
        if i < n:
            letters.append(random.choice(letterPool))
            isTarget.append(False)
        elif i in targetPositions:
            letters.append(letters[i - n])
            isTarget.append(True)
        else:
            nonMatching = [l for l in letterPool if l != letters[i - n]]
            letters.append(random.choice(nonMatching))
            isTarget.append(False)
    return letters, isTarget


# =========================
# BLOCK LOOP
# =========================
trialCounter = 0
blockIndex = 0

for cycle in range(N_CYCLES):
    for level in LEVELS:

        cueText.text = '%d-BACK' % level
        showForDuration(cueText, CUE_DUR)

        letters, targets = generateBlockLetters(level, TRIALS_PER_BLOCK, LETTER_POOL, TARGET_RATE)

        for t in range(TRIALS_PER_BLOCK):
            letterText.text = letters[t]
            isTargetTrial = targets[t]

            # True stimulus onset, relative to the scan trigger: captured
            # here (before the display loop below) so it reflects when the
            # letter actually appears, not when the trial's response
            # window ends. Same reference frame as rt/trialClock below.
            stimOnset = globalClock.getTime() - expStart

            trialClock = core.Clock()
            event.clearEvents()
            responded = False
            rt = None
            trialDur = LETTER_DUR + ISI_DUR

            while trialClock.getTime() < trialDur:
                tNow = trialClock.getTime()
                if tNow < LETTER_DUR:
                    letterText.draw()
                else:
                    fixationText.draw()
                win.flip()

                keys = event.getKeys(keyList=RESPONSE_KEYS + ['escape'])
                if 'escape' in keys:
                    saveAndQuit()
                elif keys and not responded:
                    responded = True
                    rt = trialClock.getTime()

            if isTargetTrial and responded:
                outcome = 'hit'
            elif isTargetTrial and not responded:
                outcome = 'miss'
            elif not isTargetTrial and responded:
                outcome = 'false_alarm'
            else:
                outcome = 'correct_rejection'

            # Explicit per-trial outcome row in the .log file: makes it
            # possible to tell, from the log alone, whether a given button
            # press (or lack thereof) was a correct response (hit/correct
            # rejection) or an incorrect one (false_alarm/miss), without
            # needing to cross-reference the .csv. This line is written
            # here (after the trial's response window), so its own .log
            # timestamp (column 1) is this trial's END time, not its
            # onset - the scan-relative onset is embedded directly in the
            # message text (onset=...) instead, identical to the CSV's
            # onset value, so no clock arithmetic on the .log timestamp
            # is needed to recover it.
            logging.data(
                'Trial %d (block %d, %d-back): letter=%s target=%s responded=%s rt=%s outcome=%s onset=%.4f'
                % (
                    trialCounter, blockIndex, level, letters[t], isTargetTrial, responded,
                    ('%.3f' % rt) if rt is not None else 'None', outcome.upper(), stimOnset
                )
            )

            thisExp.addData('trial', trialCounter)
            thisExp.addData('block_index', blockIndex)
            thisExp.addData('nback_level', level)
            thisExp.addData('trial_in_block', t)
            thisExp.addData('letter', letters[t])
            thisExp.addData('is_target', isTargetTrial)
            thisExp.addData('responded', responded)
            thisExp.addData('rt', rt)
            thisExp.addData('outcome', outcome)
            thisExp.addData('onset', stimOnset)
            thisExp.nextEntry()

            trialCounter += 1

        showForDuration(fixationText, REST_DUR)
        blockIndex += 1

# =========================
# END EXPERIMENT
# =========================
saveAndQuit()
