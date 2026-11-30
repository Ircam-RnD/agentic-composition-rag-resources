#!/usr/bin/env python3
"""Create beat and bar markers from the drum hits of MT3 (CSV files of Partiels).

The beat trackers (Beat This!, Beat Detection) often count twice too fast, make bars of one beat, or
drift. This script finds the regular pulse of the drum hits, groups the pulses into beats, places each
beat on the nearest drum hit (a transient), and numbers the beats as `bar.beat` labels.

Steps:
  1. Pulse: the period P (0.1 to 0.5 s) whose comb best fits the hits, measured in windows of 6 s.
     The hits are weighted by instrument: kick, snare, toms and congas 1, hi-hat and ride 0.5,
     cymbals, tambourine and shakers 0.25.
  2. Beat: N pulses (--pulses-per-beat, or the N that gives the tempo closest to --tempo, or a tempo
     between 70 and 140 BPM). The phase that puts the most heavy hits on the beats is chosen.
  3. Tracking: each beat is placed on the heaviest hit within --snap x P of its predicted time
     (previous beat + local beat period); without a hit, it stays at the predicted time.
  4. Bars: --meter beats per bar. Beat 1 follows the downbeats of --reference (a beat track labelled
     `bar.beat`) if given, otherwise the kicks and crashes. The beats before the first downbeat are a
     pickup (bar 0).

Input: the CSV files of an MT3 - drums track, rows `time,duration,label,key...` (the first extra value
is the General MIDI percussion key); all the channels are merged. Output: the rows of a marker track in
the format of set_track_results_raw, `time,0,"bar.beat",downbeat` (the extra value downbeat is 1 on
beat 1 of a bar, 0 otherwise, as in Beat Detection), and a summary on the error output.

Only the Python standard library is required. The script reads the files given on the command line,
writes only the file given with --output (or the standard output), never deletes anything and does
not access the network.

Examples:
  python3 drums_to_beats.py drums.csv --end 49.94 --output beats.csv
  python3 drums_to_beats.py drums.csv --reference beat-this.csv --tempo 90 --meter 4 --end 49.94 --output beats.csv
"""

import argparse
import bisect
import cmath
import csv
import math
import re
import statistics
import sys
from pathlib import Path

SEPARATORS = [",", "\t", " ", ":", "|", "/"]
HEAVY = {35, 36, 37, 38, 39, 40, 41, 43, 45, 47, 48, 50, 60, 61, 62, 63, 64}
MEDIUM = {42, 44, 46, 51, 53, 56, 59, 65, 66, 67, 68, 75, 76, 77}
DOWNBEAT_KEYS = {35, 36, 49, 57}
WINDOW, HOP = 6.0, 3.0


def to_float(text):
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def split_line(line, separator):
    return next(csv.reader([line], delimiter=separator, quotechar='"', escapechar="\\"))


def read_rows(path):
    path = Path(path).expanduser()
    if not path.is_file():
        raise SystemExit(f"error: {path} does not exist")
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    separator = ","
    for line in lines:
        found = next((s for s in SEPARATORS if line.strip() and len(split_line(line, s)) >= 2 and to_float(split_line(line, s)[0]) is not None and to_float(split_line(line, s)[1]) is not None), None)
        if found:
            separator = found
            break
    return [fields for fields in (split_line(line, separator) for line in lines if line.strip()) if fields and to_float(fields[0]) is not None]


def weight(key):
    if key in HEAVY:
        return 1.0
    if key in MEDIUM or key is None:
        return 0.5
    return 0.25


def read_hits(paths, key_column):
    """Drum hits (time, weight, key), the hits closer than 15 ms merged."""
    raw = []
    for path in paths:
        for fields in read_rows(path):
            key = to_float(fields[key_column]) if len(fields) > key_column else None
            if key is None and len(fields) > 2:
                match = re.search(r"\d+", fields[2])
                key = float(match.group()) if match else None
            key = int(key) if key is not None else None
            raw.append((float(fields[0]), weight(key), key))
    if len(raw) < 8:
        raise SystemExit("error: less than 8 drum hits: is it the CSV file of an MT3 - drums track?")
    raw.sort()
    hits = []
    for time, w, key in raw:
        if hits and time - hits[-1][0] < 0.015:
            previous = hits[-1]
            keys = previous[2] | {key}
            hits[-1] = (previous[0], max(previous[1], w), keys)
        else:
            hits.append((time, w, {key}))
    return hits


def coherence(hits, period):
    total = sum(w for _, w, _ in hits)
    z = sum(w * cmath.exp(2j * math.pi * t / period) for t, w, _ in hits)
    return abs(z) / total if total else 0.0


def windows(hits):
    end = hits[-1][0]
    start = 0.0
    while True:
        selected = [hit for hit in hits if start <= hit[0] < start + WINDOW]
        if len(selected) >= 8:
            yield start, selected
        if start + WINDOW >= end:
            break
        start += HOP


def estimate_pulse(hits):
    periods = [0.1 + 0.0005 * i for i in range(801)]
    parts = list(windows(hits)) or [(0.0, hits)]
    spectrum = [statistics.mean(coherence(selected, p) for _, selected in parts) for p in periods]
    best = max(spectrum)
    # The subdivisions of the pulse fit as well as the pulse: take the longest period that fits almost as well
    candidates = [i for i, value in enumerate(spectrum) if value >= 0.9 * best and (i == 0 or value >= spectrum[i - 1]) and (i == len(spectrum) - 1 or value >= spectrum[i + 1])]
    pulse = periods[max(candidates)] if candidates else periods[spectrum.index(best)]
    local = []
    for start, selected in parts:
        around = [pulse * (0.95 + 0.0025 * i) for i in range(41)]
        scores = [coherence(selected, p) for p in around]
        local.append((start, around[scores.index(max(scores))], max(scores), len(selected)))
    return pulse, local


def choose_pulses_per_beat(pulse, tempo):
    if tempo:
        return min((1, 2, 3, 4, 6, 8), key=lambda n: abs(math.log(60.0 / (n * pulse) / tempo)))
    for n in (1, 2, 4, 8):
        if 70.0 <= 60.0 / (n * pulse) < 140.0:
            return n
    return min((1, 2, 4, 8), key=lambda n: abs(math.log(60.0 / (n * pulse) / 100.0)))


def nearest_hit(times, time, tolerance):
    index = bisect.bisect_left(times, time)
    candidates = [j for j in (index - 1, index) if 0 <= j < len(times) and abs(times[j] - time) <= tolerance]
    return min(candidates, key=lambda j: abs(times[j] - time)) if candidates else None


def best_hit(hits, times, time, tolerance):
    """The heaviest hit within the tolerance, the nearest one among equals."""
    low, high = bisect.bisect_left(times, time - tolerance), bisect.bisect_right(times, time + tolerance)
    candidates = range(low, high)
    return max(candidates, key=lambda j: (hits[j][1], -abs(times[j] - time))) if candidates else None


def track(hits, anchor, beat, tolerance, first, last):
    """Beats from the anchor forwards and backwards: (time, hit index or None). Each beat is placed on a
    hit, but the next prediction starts half way between the hit and the predicted time, so that one
    wrong hit does not move the whole grid."""
    times = [t for t, _, _ in hits]

    def walk(direction):
        beats, period, intervals = [], beat, []
        base = previous = anchor
        while True:
            predicted = base + direction * period
            if (direction > 0 and predicted > last) or (direction < 0 and predicted < first):
                return beats
            index = best_hit(hits, times, predicted, tolerance)
            new = times[index] if index is not None else predicted
            intervals.append(abs(new - previous))
            period = min(1.1 * beat, max(0.9 * beat, statistics.median(intervals[-4:])))
            beats.append((new, index))
            base, previous = 0.5 * (new + predicted), new

    index = best_hit(hits, times, anchor, tolerance)
    start = [(times[index] if index is not None else anchor, index)]
    anchor = start[0][0]
    return list(reversed(walk(-1))) + start + walk(1)


def read_reference(path):
    beats = []
    for fields in read_rows(path):
        label = fields[2].strip() if len(fields) > 2 else ""
        match = re.match(r"^\s*\d+\s*[.:]\s*(\d+)", label)
        beats.append((float(fields[0]), int(match.group(1)) if match else None))
    return sorted(beats)


def main():
    parser = argparse.ArgumentParser(description="Create beat and bar markers from the drum hits of MT3 (CSV files of Partiels).")
    parser.add_argument("paths", nargs="+", help="CSV files of the MT3 - drums track (all the channels are merged)")
    parser.add_argument("--tempo", type=float, help="approximate tempo in BPM, to choose the number of pulses per beat")
    parser.add_argument("--pulses-per-beat", type=int, help="number of pulses per beat (for instance 4 sixteenths)")
    parser.add_argument("--meter", type=int, default=4, help="beats per bar (default: 4)")
    parser.add_argument("--reference", help="CSV file of a beat track labelled bar.beat (Beat This!, Beat Detection) to align the bars and compare")
    parser.add_argument("--end", type=float, help="duration of the audio file in seconds: no beat after it")
    parser.add_argument("--snap", type=float, default=0.4, help="tolerance to place a beat on a hit, as a fraction of the pulse (default: 0.4)")
    parser.add_argument("--key-column", type=int, default=3, help="column of the General MIDI percussion key (default: 3, the first extra value)")
    parser.add_argument("--no-downbeat", action="store_true", help="do not write the extra value downbeat (1 on beat 1, 0 otherwise)")
    parser.add_argument("--channels", type=int, default=1, help="number of channels of the output, the beats being repeated in each (default: 1)")
    parser.add_argument("-o", "--output", help="file of the beat markers (default: the standard output)")
    args = parser.parse_args()
    if args.meter < 1 or args.channels < 1 or not 0.0 < args.snap < 0.5:
        parser.error("--meter and --channels must be positive, and --snap between 0 and 0.5")

    hits = read_hits(args.paths, args.key_column)
    pulse, local = estimate_pulse(hits)
    count = args.pulses_per_beat or choose_pulses_per_beat(pulse, args.tempo)
    beat, tolerance = count * pulse, args.snap * pulse
    times = [t for t, _, _ in hits]
    first, last = max(0.0, times[0] - tolerance), times[-1] + tolerance
    if args.end is not None:
        last = min(last, args.end)

    # Phase: the candidate anchor (one of the N pulses after the first heavy hit) that puts the most heavy hits on the beats
    heavy = next((t for t, w, _ in hits if w >= 1.0), times[0])
    best = None
    for offset in range(count):
        beats = track(hits, heavy + offset * pulse, beat, tolerance, first, last)
        score = sum(hits[index][1] for _, index in beats if index is not None)
        if best is None or score > best[0]:
            best = (score, beats)
    beats = [(time, index) for time, index in best[1] if first <= time <= last]
    if args.end is not None:
        beats = [(time, index) for time, index in beats if time <= args.end]

    # Bars: the downbeat offset that matches the reference downbeats, or the kicks and crashes
    reference = read_reference(args.reference) if args.reference else []
    reference_downbeats = [t for t, number in reference if number == 1]
    beat_times = [t for t, _ in beats]
    scores = []
    for k in range(args.meter):
        downbeats = [(t, index) for i, (t, index) in enumerate(beats) if (i - k) % args.meter == 0]
        if reference_downbeats:
            down_times = [t for t, _ in downbeats]
            score = sum(1 for r in reference_downbeats if nearest_hit(down_times, r, beat / 4) is not None)
        else:
            score = sum(1.0 for _, index in downbeats if index is not None and hits[index][2] & DOWNBEAT_KEYS)
        scores.append(score)
    k = scores.index(max(scores))
    first_downbeat = k % args.meter
    rows = []
    for i, time in enumerate(beat_times):
        position = (i - k) % args.meter
        bar = 0 if i < first_downbeat else (i - first_downbeat) // args.meter + 1
        downbeat = "" if args.no_downbeat else f",{1 if position == 0 else 0}"
        rows.append(f'{time:.4f},0,"{bar}.{position + 1}"{downbeat}')

    block = "\n".join(rows)
    text = "\n\n".join([block] * args.channels) + "\n"
    if args.output:
        Path(args.output).expanduser().write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)

    intervals = [b - a for a, b in zip(beat_times, beat_times[1:])]
    snapped = sum(1 for _, index in beats if index is not None)
    print(f"{len(hits)} drum hits, pulse {pulse:.4f} s, {count} pulses per beat, tempo {60.0 / statistics.median(intervals):.1f} BPM "
          f"(median beat interval {statistics.median(intervals):.3f} s, from {min(intervals):.3f} to {max(intervals):.3f} s)", file=sys.stderr)
    print(f"{len(beats)} beats from {beat_times[0]:.3f} to {beat_times[-1]:.3f} s: {snapped} on a drum hit, {len(beats) - snapped} interpolated; "
          f"meter {args.meter}, first downbeat at {beat_times[first_downbeat]:.3f} s" + (f", {first_downbeat} pickup beats" if first_downbeat else ""), file=sys.stderr)
    print("other beat levels: " + ", ".join(f"{n} pulses per beat = {60.0 / (n * pulse):.1f} BPM" for n in (1, 2, 3, 4, 6, 8) if n != count and 40.0 <= 60.0 / (n * pulse) <= 240.0), file=sys.stderr)
    weak = [f"{start:.0f}-{start + WINDOW:.0f} s ({value:.2f})" for start, _, value, _ in local if value < 0.4]
    print("pulse coherence by window: " + ", ".join(f"{start:.0f} s {60.0 / (period * count):.1f} BPM {value:.2f}" for start, period, value, _ in local), file=sys.stderr)
    if weak:
        print(f"warning: the pulse is weak in {', '.join(weak)}: check these beats with the user", file=sys.stderr)
    if reference:
        tol = beat / 4
        on_beats = sum(1 for t, _ in reference if nearest_hit(beat_times, t, tol) is not None)
        halves = [(a + b) / 2 for a, b in zip(beat_times, beat_times[1:])]
        on_halves = sum(1 for t, _ in reference if nearest_hit(halves, t, tol) is not None)
        down_times = beat_times[first_downbeat::args.meter]
        on_downbeats = sum(1 for t in reference_downbeats if nearest_hit(down_times, t, tol) is not None)
        print(f"reference: {on_beats} of {len(reference)} beats on these beats, {on_halves} between them (double tempo)"
              + (f", {on_downbeats} of {len(reference_downbeats)} downbeats on beat 1" if reference_downbeats else ""), file=sys.stderr)
    if args.output:
        print(f"written to {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
