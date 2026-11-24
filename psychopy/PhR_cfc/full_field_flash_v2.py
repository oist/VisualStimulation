"""Full-field flashes with TTL outputs

Each repeat presents every value in fg_values once, in a newly randomized
order. Each trial displays the background bg for t1 seconds, then the
selected foreground value for t2 seconds. Luminance values use PsychoPy's
RGB scale: -1 is black, 0 is gray, and 1 is white. The rectangle fills the
1280 x 720 full-screen window.

The DLP-IO8-G outputs serve two purposes:
    Channel 4: intended to connect to a pulse injector that triggers a
        picopump to inject liquid into the brain. It goes HIGH (b'4') on
        the first t1 frame and LOW (b'R') on subsequent frames.
    Channel 1: recorded by other software to align calcium imaging with
        stimulus timing. It goes HIGH (b'1') on the first t2 frame and
        LOW (b'Q') on subsequent frames, preserving full_field_flash_v1.py's
        flash marker.

Timing and serial output follow chirp_v2.py: a clock controls each phase,
and TTL commands are sent before drawing and flipping each frame. Each
output is LOW during the other phase, and both are reset LOW at session end.
Pulses last approximately one frame; serial writes are not synchronized
to the display's actual light output. A phase with no frames emits no pulse.

The session waits for a HIGH input on channel 2 or any key, then waits
sleep_before seconds. Set com_port=None to disable serial communication
and start with a key. Escape or Q during either phase ends the session.
The background is restored before sleep_after, followed by a 100 ms pulse
on channel 3 (b'3'/b'E') to signal session completion, including a key exit.

Parameters are grouped in FlashParams and the PARAMETERS block below.
Logs use timestamped filenames. Each completed trial records its number,
starting stimulus-frame index, zero-based repeat index, foreground and
background values, and requested phase durations. A trial interrupted by
Escape or Q is not recorded as complete.
"""
from psychopy import visual, core, event, data, logging
import numpy as np
import os
from datetime import datetime
import time
from dataclasses import dataclass, field
from typing import List


@dataclass
class FlashParams:
    repeats: int = 150
    fg_values: List[float] = field(default_factory=lambda: [1.0])
    bg: float = -1.0
    t1: float = 4.0  # Background (seconds).
    t2: float = 4.0  # Foreground (seconds).
    sleep_before: float = 5.0
    sleep_after: float = 5.0


def main(p, exp_name, logdir, monitor_name, screen_idx, com_port):
    """Run a flash session using p, a FlashParams instance, and save its logs."""
    dlp = None
    if com_port is not None:
        from serial import Serial
        dlp = Serial(port=com_port, baudrate=115200)
        dlp.write(b'Q')  # Initialize channel 1 LOW.
        dlp.write(b'E')  # Initialize channel 3 LOW.
        dlp.write(b'R')  # Initialize channel 4 LOW.

    now = datetime.now()
    dt_string = now.strftime("%Y%m%d_%H%M%S")
    log_filename_raw = os.path.join(logdir, f"log_{exp_name}_{dt_string}_raw")
    log_filename = os.path.join(logdir, f"log_{exp_name}_{dt_string}")
    log_file = logging.LogFile(log_filename_raw, level=logging.EXP)
    exp_handler = data.ExperimentHandler(name=exp_name, version='',
                                         extraInfo={},
                                         runtimeInfo=None,
                                         dataFileName=log_filename,
                                         saveWideText=True,
                                         savePickle=False)

    win = visual.Window(monitor=monitor_name, size=[1280, 720], screen=screen_idx,
                        fullscr=True, units='pix', color=[p.bg, p.bg, p.bg],
                        allowGUI=False, waitBlanking=True)

    rect = visual.Rect(win=win, size=(1280, 720), pos=(0, 0),
                       units='pix', fillColor=p.bg, lineColor=None)

    trial_num = 0
    frame_counter = 0
    clock = core.Clock()

    # Wait for TTL HIGH in channel 2 (if connected) or keyboard input.
    while True:
        if dlp is not None:
            dlp.write(b'S')  # Listen to channel 2.
            x = dlp.read(3).decode('utf-8')
            if x[0] == '1':
                break
        keys = event.getKeys()
        if keys:
            break

    time.sleep(p.sleep_before)

    try:
        for rep in range(p.repeats):
            conditions = np.random.permutation(p.fg_values)
            for fg in conditions:
                trial_num += 1
                trial_start_frame = frame_counter
                event.clearEvents()

                phases = [
                    ('t1', p.t1, p.bg),
                    ('t2', p.t2, fg),
                ]

                for phase, duration, level in phases:
                    clock.reset()
                    first_frame = True
                    while clock.getTime() < duration:
                        keys = event.getKeys(keyList=['escape', 'q'])
                        if any(key in ['escape', 'q'] for key in keys):
                            raise StopIteration
                        if dlp is not None:
                            # Channel 1 marks flash onset; channel 4 marks background onset.
                            dlp.write(b'1' if first_frame and phase == 't2' else b'Q')
                            dlp.write(b'4' if first_frame and phase == 't1' else b'R')
                        first_frame = False

                        rect.fillColor = (level, level, level)
                        rect.draw()
                        win.flip()
                        frame_counter += 1

                exp_handler.addData('trial', trial_num)
                exp_handler.addData('frame', trial_start_frame)
                exp_handler.addData('rep', rep)
                exp_handler.addData('fg', fg)
                exp_handler.addData('bg', p.bg)
                exp_handler.addData('t1', p.t1)
                exp_handler.addData('t2', p.t2)
                exp_handler.nextEntry()
                print(f"  Trial {trial_num}: repeat={rep + 1}/{p.repeats}, fg={fg}")

    except StopIteration:
        pass

    # Return to the background and reset both stimulus TTL channels.
    if dlp is not None:
        dlp.write(b'Q')
        dlp.write(b'R')
    rect.fillColor = (p.bg, p.bg, p.bg)
    rect.draw()
    win.flip()

    time.sleep(p.sleep_after)

    exp_handler.close()

    # TTL to signal the end of the stimuli.
    if dlp is not None:
        dlp.write(b'3')  # Channel 3 HIGH.
        time.sleep(0.1)
        dlp.write(b'E')  # Channel 3 LOW.
        dlp.close()
    win.close()


if __name__ == "__main__":

    ###### PARAMETERS BEGIN ######
    exp_name = "rec3"
    logdir = r"D:\experiments\20260608"
    p = FlashParams(
        repeats=150,
        fg_values=[1],
        bg=-1,
        t1=4.0,
        t2=4.0,
        sleep_before=5.0,
        sleep_after=5.0,
    )
    monitor_name = "DLP3010EVM-LC"
    screen_idx = 1
    com_port = "COM3"  # Set to None to disable DLP communication and TTL pulses.
    ###### PARAMETERS END ######

    main(p, exp_name, logdir, monitor_name, screen_idx, com_port)
