"""
Natural movie stimulus.

Displays the same movie segment `repeats` times at a fixed screen location (pos),
scaled to the configured width and height (size). The movie is loaded once using
visual.MovieStim3, without audio, and reset and seeked to offset before each repeat.
Each repeat lasts int(duration * measured display refresh rate) screen frames,
following the frame-count playback in psychopy2/set1.py.
The configured background_brightness fills blank frames and the area outside the movie.

Uses one window, waits for a TTL HIGH in channel 2 or keyboard input, and waits
five seconds before and after presentation. Channel 1 pulses on the first screen
frame of each repeat and again after its final movie-frame flip (also on Escape).
The end pulse stays HIGH for two measured refresh intervals, followed by a LOW
gap of two refresh intervals before the next repeat. These waits use time.sleep;
the last movie frame remains visible throughout. Channel 3 signals session end.

Key bindings:
    Escape      : end session during playback

Parameters (NaturalMovieParams):
    movie_path : path to the movie file
    pos        : screen position at which the movie is drawn (pix)
    size       : displayed movie (width, height) in pixels; sets the aspect ratio
    offset     : start time within the movie (s)
    duration   : duration of each repeat (s), converted to a screen-frame count
    repeats    : number of times the same movie segment is presented
    background_brightness : blank/background intensity (-1=black, 0=gray, 1=white)
"""
from psychopy import visual, event, data, logging
import os
from datetime import datetime
from serial import Serial
import time
from dataclasses import dataclass
from typing import Tuple


@dataclass
class NaturalMovieParams:
    movie_path: str
    pos: Tuple[float, float] = (0.0, 0.0)
    size: Tuple[float, float] = (300.0, 300.0)
    offset: float = 0.0
    duration: float = 60.0
    repeats: int = 12
    background_brightness: float = -1.0


def main(p, exp_name, logdir, monitor_name, screen_idx, com_port, code_on, code_off):
    if not -1.0 <= p.background_brightness <= 1.0:
        raise ValueError("background_brightness must be in [-1, 1].")

    dlp = Serial(port=com_port, baudrate=115200)
    dlp.write(code_off)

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
                        units='pix', color=[p.background_brightness] * 3, colorSpace='rgb',
                        allowGUI=False, waitBlanking=True)

    movie = None
    try:
        # Load the movie once before the timed presentation loop.
        movie = visual.MovieStim3(
            win,
            filename=p.movie_path,
            size=p.size,
            pos=p.pos,
            flipVert=False,
            flipHoriz=False,
            loop=False,
            noAudio=True,
            autoLog=False,
        )

        frame_rate = win.getActualFrameRate()
        if frame_rate is None or frame_rate <= 0:
            raise RuntimeError("Could not measure the display refresh rate for frame-count playback.")
        n_frames = int(p.duration * frame_rate)
        if n_frames < 1:
            raise ValueError("duration must span at least one screen frame.")

        movie_name = os.path.basename(p.movie_path)
        trial_num = 0
        frame_counter = 0

        # Wait for TTL HIGH in channel 2 or keyboard input.
        while True:
            dlp.write(b'S')
            x = dlp.read(3).decode('utf-8')
            if x[0] == '1':
                break
            keys = event.getKeys()
            if keys:
                break

        time.sleep(5.0)

        try:
            for rep in range(p.repeats):
                trial_num += 1

                exp_handler.addData('trial', trial_num)
                exp_handler.addData('repeat', rep)
                exp_handler.addData('movie', movie_name)
                exp_handler.addData('frame', frame_counter)
                exp_handler.addData('offset', p.offset)
                exp_handler.addData('duration', p.duration)
                exp_handler.addData('n_frames', n_frames)
                exp_handler.addData('frame_rate', frame_rate)
                exp_handler.addData('background_brightness', p.background_brightness)
                exp_handler.nextEntry()
                print(f"  Trial {trial_num}: repeat={rep + 1}/{p.repeats}, movie={movie_name}")

                event.clearEvents()
                movie.reset()
                movie.seek(p.offset)
                movie.play()

                stop_loop = False
                for i in range(n_frames):
                    dlp.write(code_on if i == 0 else code_off)
                    movie.draw()
                    win.flip()
                    frame_counter += 1
                    if event.getKeys(['escape']):
                        stop_loop = True
                        break

                # Keep onset and end pulses distinct, even after just one frame.
                dlp.write(code_off)
                if i == 0:
                    time.sleep(1.0 / frame_rate)

                # Pulse at presentation end while holding the final movie frame.
                dlp.write(code_on)
                time.sleep(2.0 / frame_rate)
                dlp.write(code_off)
                time.sleep(2.0 / frame_rate)

                if stop_loop:
                    raise StopIteration

        except StopIteration:
            pass

        dlp.write(code_off)
        time.sleep(5.0)

        # TTL to signal the end of the stimuli.
        dlp.write(b'3')
        time.sleep(0.1)

    finally:
        dlp.write(code_off)
        dlp.write(b'E')
        dlp.close()
        if movie is not None:
            movie.stop()
        exp_handler.close()
        win.close()


if __name__ == "__main__":

    ###### PARAMETERS BEGIN ######
    exp_name = "test"
    logdir = r"D:\experiments\20260702"
    p = NaturalMovieParams(
        movie_path=r"C:\Users\tomoy\Documents\visual_stim\20250922_natural_movie\touch_of_the_evil.avi",
        pos=(0.0, 0.0),
        size=(300.0, 300.0),
        offset=0.0,
        duration=60.0,
        repeats=12,
        background_brightness=-1.0,  # -1=black, 0=gray, 1=white.
    )
    monitor_name = "DLP3010EVM-LC"
    screen_idx = 0
    com_port = "COM3"
    code_on = b'1'
    code_off = b'Q'
    ###### PARAMETERS END ######

    main(p, exp_name, logdir, monitor_name, screen_idx, com_port, code_on, code_off)
