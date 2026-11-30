#!/usr/bin/env python3
"""Snap the markers of a track onto the closest markers of a reference track (CSV files of Partiels).

The typical reference is a transient detection (the real attacks of the sound), and the typical track
to synchronize is a percussion transcription (MT3 - drums), a beat tracker (Beat This!), or a tempo
detection (Beat Detection), whose markers are often a few tens of milliseconds early or late. Only the
times change: the durations, labels and extra values are kept.

Each CSV row is `time,duration,label,extraValues...` (the header line, if any, is ignored); the channels
of a file are separated by an empty line and are paired by index (channel 0 with channel 0).

The systematic offset of the markers (the latency, by default the median offset to the nearest
reference marker) is compensated first: each marker is moved by the latency, then snapped onto the
nearest reference marker if it is within the tolerance. Without the compensation, a late marker can be
snapped onto a later attack (the second stroke of a flam).

Without --tolerance, the script only measures the offsets (reference - marker) of each channel and
proposes a tolerance. With --tolerance, it snaps the markers and writes the result in the format of set_track_results_raw: `time,duration,"label",extraValues...`, the
channels separated by an empty line.

Modes for the markers snapped onto the same reference marker:
  hits   (percussion, notes) drop the exact duplicates (same time, label and extra values)
  beats  (beats, tempo) keep only the nearest marker on the reference marker, leave the others at
         their original time, so that no beat is lost and the beats stay strictly increasing

Only the Python standard library is required. The script reads the files given on the command line,
writes only the file given with --output (or the standard output), never deletes anything and does
not access the network.

Examples:
  python3 snap_markers.py --reference transients.csv drums.csv
  python3 snap_markers.py --reference transients.csv drums.csv --tolerance 0.06 --output drums-synchronized.csv
  python3 snap_markers.py --reference transients.csv beats.csv --mode beats --tolerance 0.08 --output beats-synchronized.csv
"""

import argparse
import bisect
import csv
import math
import statistics
import sys
from pathlib import Path

SEPARATORS = [",", "\t", " ", ":", "|", "/"]


def to_float(text):
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def split_line(line, separator):
    return next(csv.reader([line], delimiter=separator, quotechar='"', escapechar="\\"))


def detect_separator(lines):
    for line in lines:
        if line.strip():
            for separator in SEPARATORS:
                fields = split_line(line, separator)
                if len(fields) >= 2 and to_float(fields[0]) is not None and to_float(fields[1]) is not None:
                    return separator
    return ","


def read_channels(path):
    """The channels of a marker file, each a list of rows (lists of fields), sorted by time."""
    path = Path(path).expanduser()
    if not path.is_file():
        raise SystemExit(f"error: {path} does not exist")
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    separator = detect_separator(lines)
    channels = [[]]
    for line in lines:
        if not line.strip():
            if channels[-1]:
                channels.append([])
            continue
        fields = split_line(line, separator)
        if fields and to_float(fields[0]) is not None:
            channels[-1].append(fields)
    channels = [sorted(channel, key=lambda fields: float(fields[0])) for channel in channels if channel]
    if not channels:
        raise SystemExit(f"error: {path.name} contains no marker")
    return channels


def nearest(reference, time):
    index = bisect.bisect_left(reference, time)
    candidates = [reference[j] for j in (index - 1, index) if 0 <= j < len(reference)]
    return min(candidates, key=lambda value: abs(value - time))


def format_row(time, fields):
    label = fields[2] if len(fields) > 2 else ""
    duration = fields[1] if len(fields) > 1 else "0"
    return ",".join([f"{time:.6f}".rstrip("0").rstrip("."), duration.strip(), '"' + label.replace('"', "'") + '"'] + [field.strip() for field in fields[3:]])


def measure(times, reference):
    """Offsets to the nearest reference marker, their median (the latency), and a proposed tolerance
    around the times corrected by the latency."""
    offsets = [nearest(reference, time) - time for time in times]
    latency = statistics.median(offsets)
    residuals = [abs(nearest(reference, time + latency) - (time + latency)) for time in times]
    gaps = [b - a for a, b in zip(reference, reference[1:]) if b > a]
    limit = 0.4 * statistics.median(gaps) if gaps else 0.1
    proposal = round(min(max(0.02, 3.0 * statistics.median(residuals)), limit), 3)
    return offsets, latency, proposal


def histogram(offsets):
    """Counts of the offsets in steps of 20 ms, from -200 ms to 200 ms."""
    counts = {}
    for offset in offsets:
        step = max(-10, min(9, math.floor(offset / 0.02)))
        counts[step] = counts.get(step, 0) + 1
    parts = []
    for step in sorted(counts):
        low, high = step * 20, step * 20 + 20
        name = f"<{high}" if step == -10 else (f">={low}" if step == 9 else f"{low}..{high}")
        parts.append(f"{name} ms: {counts[step]}")
    return ", ".join(parts)


def snap_channel(rows, reference, tolerance, mode, latency):
    times = [float(fields[0]) for fields in rows]
    if latency is None:
        latency = statistics.median(nearest(reference, time) - time for time in times)
    # The systematic latency is compensated first, so that a late marker is not snapped onto a later attack
    targets = [nearest(reference, time + latency) for time in times]
    snapped = [abs(target - (time + latency)) <= tolerance for time, target in zip(times, targets)]
    new_times = [target if ok else time for time, target, ok in zip(times, targets, snapped)]
    dropped = 0
    if mode == "beats":
        # Only the nearest marker goes onto a reference marker; the others keep their time
        best = {}
        for index, (time, target, ok) in enumerate(zip(times, targets, snapped)):
            if ok and (target not in best or abs(target - time - latency) < abs(target - times[best[target]] - latency)):
                best[target] = index
        for index, (target, ok) in enumerate(zip(targets, snapped)):
            if ok and best[target] != index:
                snapped[index], new_times[index] = False, times[index]
        result = sorted(zip(new_times, range(len(rows))), key=lambda item: (item[0], item[1]))
        out = [(time, rows[index]) for time, index in result]
        for (a, _), (b, _) in zip(out, out[1:]):
            if b <= a:
                print(f"warning: two beats at {a:.3f} s and {b:.3f} s are not strictly increasing", file=sys.stderr)
    else:
        seen, out = set(), []
        for index in sorted(range(len(rows)), key=lambda i: (new_times[i], i)):
            key = (round(new_times[index], 6), tuple(field.strip() for field in rows[index][2:]))
            if key in seen:
                dropped += 1
                continue
            seen.add(key)
            out.append((new_times[index], rows[index]))
    offsets = [target - time for time, target, ok in zip(times, targets, snapped) if ok]
    return out, sum(snapped), len(rows) - sum(snapped), dropped, (statistics.median(offsets) if offsets else 0.0), latency


def main():
    parser = argparse.ArgumentParser(description="Snap the markers of a track onto the closest markers of a reference track (CSV files of Partiels).")
    parser.add_argument("track", help="CSV file of the markers to synchronize (read with applyExtraThresholds false)")
    parser.add_argument("--reference", required=True, help="CSV file of the reference markers (read with applyExtraThresholds true)")
    parser.add_argument("--tolerance", type=float, help="maximum distance in seconds between a marker corrected by the latency and its reference marker; without it, only measure the offsets")
    parser.add_argument("--latency", default="auto", help="systematic offset in seconds (reference - marker) compensated before the snap: auto (the median offset, default) or a value (0 to disable)")
    parser.add_argument("--mode", choices=["hits", "beats"], default="hits", help="hits: drop the exact duplicates (default); beats: keep every beat")
    parser.add_argument("--reference-channel", type=int, help="use this channel of the reference (from 0) for all the channels of the track")
    parser.add_argument("-o", "--output", help="file of the synchronized markers (default: the standard output)")
    args = parser.parse_args()

    track = read_channels(args.track)
    reference = [[float(fields[0]) for fields in channel] for channel in read_channels(args.reference)]
    if args.reference_channel is None and len(reference) == 1 and len(track) > 1:
        args.reference_channel = 0
        print(f"note: the single channel of the reference is used for the {len(track)} channels of the track", file=sys.stderr)
    if args.reference_channel is None and len(reference) < len(track):
        raise SystemExit(f"error: the reference has {len(reference)} channels and the track {len(track)}: ask the user which reference channel to use (--reference-channel)")
    pairs = [(rows, reference[args.reference_channel if args.reference_channel is not None else index]) for index, rows in enumerate(track)]

    if args.tolerance is None:
        for index, (rows, ref) in enumerate(pairs):
            offsets, latency, proposal = measure([float(fields[0]) for fields in rows], ref)
            print(f"channel {index}: {len(rows)} markers, {len(ref)} reference markers, offset median (latency) {latency * 1000:.0f} ms, mean {statistics.mean(offsets) * 1000:.0f} ms, proposed tolerance {proposal:.3f} s")
            print(f"  histogram: {histogram(offsets)}")
        print("no file written: give --tolerance after the user has chosen it", file=sys.stderr)
        return

    blocks = []
    for index, (rows, ref) in enumerate(pairs):
        latency = None if args.latency == "auto" else to_float(args.latency)
        if args.latency != "auto" and latency is None:
            raise SystemExit("error: --latency must be auto or a number of seconds")
        out, snapped, unchanged, dropped, median, latency = snap_channel(rows, ref, args.tolerance, args.mode, latency)
        blocks.append("\n".join(format_row(time, fields) for time, fields in out))
        print(f"channel {index}: latency {latency * 1000:.0f} ms, {snapped} snapped, {unchanged} unchanged, {dropped} dropped, {len(out)} markers written, median offset {median * 1000:.0f} ms", file=sys.stderr)
    text = "\n\n".join(blocks) + "\n"
    if args.output:
        Path(args.output).expanduser().write_text(text, encoding="utf-8")
        print(f"written to {args.output}", file=sys.stderr)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
