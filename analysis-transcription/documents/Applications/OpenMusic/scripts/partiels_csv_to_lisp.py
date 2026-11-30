#!/usr/bin/env python3
"""Convert the CSV files of the partial tracks of Partiels into a LISP list for OpenMusic (OM).

The script reads the CSV files exported by Partiels for the linked tracks of a partial analysis
(Inharmonic Partial, Harmonic Partial or Chord Partial of the PM2 plugins), splits each voice into
partials at the breaks (the rows without value), sorts the partials by onset and writes them as a
single LISP expression that OpenMusic reads as one value.

Each CSV row is `time,duration,frequency,amplitude,phase,amplitudeDb` (the header line, if any, is
ignored); a break is a row without frequency (`time,0,`); the channels of a file are separated by
an empty line. A partial is also split where frames are missing (a gap longer than 1.5 frame,
when the results were exported with the extra thresholds), unless --keep-gaps is given. The separator is detected automatically (comma, tab, space, colon, pipe or slash).

Layouts:
  partials   one list per partial: (index (times) (frequencies) (amplitudes) (phases))
  chord-seq  the four lists of a CHORD-SEQ of OM: ((lmidic) (lonset) (ldur) (lvel)), one chord per
             onset, one note per partial (its mean pitch weighted by the amplitude)

Only the Python standard library is required. The script reads the files given on the command
line (a directory stands for all its .csv files) and writes the LISP file given with --output (or
the standard output); it never deletes anything and does not access the network.

Example:
  python3 partiels_csv_to_lisp.py /path/to/export/directory --output partials.lisp
"""

import argparse
import csv
import math
import re
import sys
from pathlib import Path

SEPARATORS = {"comma": ",", "tab": "\t", "space": " ", "colon": ":", "pipe": "|", "slash": "/"}
# The pitch of a note in OM is expressed in midicents
MIDICENTS_A4 = 6900.0


def natural_key(path):
    """Sorts 'Partial 2' before 'Partial 10'."""
    return [int(text) if text.isdigit() else text.lower() for text in re.split(r"(\d+)", path.name)]


def collect_files(paths):
    files = []
    for path in paths:
        path = Path(path).expanduser()
        if path.is_dir():
            files.extend(sorted(path.glob("*.csv"), key=natural_key))
        elif path.is_file():
            files.append(path)
        else:
            raise SystemExit(f"error: {path} does not exist")
    if not files:
        raise SystemExit("error: no CSV file to convert")
    return files


def to_float(text):
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def split_line(line, separator):
    return next(csv.reader([line], delimiter=separator, quotechar='"', escapechar="\\"))


def detect_separator(lines):
    """Returns the separator that splits a data line into a time and a duration."""
    for line in lines:
        if not line.strip():
            continue
        for separator in SEPARATORS.values():
            fields = split_line(line, separator)
            if len(fields) >= 2 and to_float(fields[0]) is not None and to_float(fields[1]) is not None:
                return separator
    return ","


def read_voices(path, separator):
    """Returns the voices of a file (one per channel) as lists of rows; None marks a break."""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    if separator is None:
        separator = detect_separator(lines)
    voices = [[]]
    for number, line in enumerate(lines, 1):
        if not line.strip():
            # The channels are separated by an empty line
            if voices[-1]:
                voices.append([])
            continue
        fields = split_line(line, separator)
        time = to_float(fields[0]) if fields else None
        if time is None:
            # Header line (TIME,DURATION,VALUE,EXTRA0... or the names of the plugin outputs)
            header = [field.strip().upper() for field in fields]
            if "LABEL" in header or "VALUE0" in header:
                raise SystemExit(f"error: {path.name} is not a partial track (markers or columns): export only the linked tracks of the partials")
            continue
        duration = to_float(fields[1]) if len(fields) > 1 else None
        value = fields[2].strip() if len(fields) > 2 else ""
        frequency = to_float(value)
        if value and frequency is None:
            raise SystemExit(f"error: {path.name}, line {number}: the value '{value}' is not a frequency (is it a marker track?)")
        if frequency is None or frequency <= 0.0:
            voices[-1].append(None)
            continue
        amplitude = to_float(fields[3]) if len(fields) > 3 else None
        phase = to_float(fields[4]) if len(fields) > 4 else None
        decibels = to_float(fields[5]) if len(fields) > 5 else None
        if amplitude is None and decibels is not None:
            amplitude = 10.0 ** (decibels / 20.0)
        if decibels is None and amplitude is not None:
            decibels = 20.0 * math.log10(amplitude) if amplitude > 0.0 else -120.0
        voices[-1].append((time, duration or 0.0, frequency, amplitude, phase, decibels))
    return [voice for voice in voices if voice]


def split_partials(voice):
    """A run of consecutive rows with values is one partial."""
    partials, current = [], []
    for row in voice:
        if row is None:
            if current:
                partials.append(current)
            current = []
        else:
            current.append(row)
    if current:
        partials.append(current)
    return partials


def crop(partial, start, end):
    return [row for row in partial if (start is None or row[0] >= start) and (end is None or row[0] <= end)]


def onset(partial):
    return partial[0][0]


# The frames of the Inharmonic and Harmonic Partial tracks have no duration: a frame lasts one hop
HOP = [0.0]


def estimate_hop(partials):
    """The smallest interval between two consecutive frames of a partial."""
    intervals = [b[0] - a[0] for partial in partials for a, b in zip(partial, partial[1:]) if b[0] > a[0]]
    return min(intervals, default=0.0)


def split_gaps(partial, hop):
    """Splits a partial where frames are missing (removed by the extra thresholds of Partiels)."""
    if hop <= 0.0:
        return [partial]
    parts = [[partial[0]]]
    for previous, row in zip(partial, partial[1:]):
        if row[0] - previous[0] > 1.5 * hop:
            parts.append([])
        parts[-1].append(row)
    return parts


def offset(partial):
    return max(row[0] + (row[1] if row[1] > 0.0 else HOP[0]) for row in partial)


def peak_db(partial):
    return max((row[5] for row in partial if row[5] is not None), default=None)


def mean_frequency(partial):
    weights = [row[3] if row[3] is not None and row[3] > 0.0 else 0.0 for row in partial]
    total = sum(weights)
    if total <= 0.0:
        return sum(row[2] for row in partial) / len(partial)
    return sum(row[2] * weight for row, weight in zip(partial, weights)) / total


def to_midicents(frequency):
    return MIDICENTS_A4 + 1200.0 * math.log2(frequency / 440.0)


def lisp_float(value, digits):
    """A float that the LISP reader reads as a float (never an integer, never a comma)."""
    return repr(float(f"{value:.{digits}g}"))


def lisp_list(items):
    return "(" + " ".join(items) + ")"


def write_partials(partials, args):
    lines = []
    with_phases = not args.no_phases and all(row[4] is not None for partial in partials for row in partial)
    if not args.no_phases and not with_phases:
        print("warning: some frames have no phase, the phases are not written", file=sys.stderr)
    frequency_name = "midicents" if args.frequency_unit == "midicents" else "Hz"
    amplitude_name = "dB" if args.amplitude_unit == "db" else "linear"
    time_name = "ms" if args.time_unit == "ms" else "s"
    fields = f"(times {time_name}) (frequencies {frequency_name}) (amplitudes {amplitude_name})" + (" (phases rad)" if with_phases else "")
    lines.append(f"; (index {fields})")
    lines.append("(")
    for index, partial in enumerate(partials, 1):
        scale = 1000.0 if args.time_unit == "ms" else 1.0
        times = [lisp_float(row[0] * scale, 9) for row in partial]
        if args.frequency_unit == "midicents":
            frequencies = [str(round(to_midicents(row[2]))) for row in partial]
        else:
            frequencies = [lisp_float(row[2], 8) for row in partial]
        if args.amplitude_unit == "db":
            amplitudes = [lisp_float(row[5] if row[5] is not None else -120.0, 6) for row in partial]
        else:
            amplitudes = [lisp_float(row[3] if row[3] is not None else 0.0, 6) for row in partial]
        items = [str(index), lisp_list(times), lisp_list(frequencies), lisp_list(amplitudes)]
        if with_phases:
            items.append(lisp_list([lisp_float(row[4], 6) for row in partial]))
        lines.append(" " + lisp_list(items))
    lines.append(")")
    return "\n".join(lines) + "\n"


def write_chord_seq(partials, args):
    """One chord per onset (in ms), one note per partial; the velocity maps [-range dB, 0 dB] to [1, 127]."""
    chords = {}
    for partial in partials:
        milliseconds = round(onset(partial) * 1000.0)
        chords.setdefault(milliseconds, []).append(partial)
    lmidic, lonset, ldur, lvel = [], [], [], []
    for milliseconds in sorted(chords):
        notes = sorted(chords[milliseconds], key=mean_frequency)
        lonset.append(str(milliseconds))
        lmidic.append(lisp_list([str(round(to_midicents(mean_frequency(note)))) for note in notes]))
        ldur.append(lisp_list([str(max(1, round((offset(note) - onset(note)) * 1000.0))) for note in notes]))
        velocities = []
        for note in notes:
            decibels = peak_db(note)
            decibels = -args.velocity_range if decibels is None else decibels
            velocities.append(str(min(127, max(1, round(127.0 * (1.0 + decibels / args.velocity_range))))))
        lvel.append(lisp_list(velocities))
    lines = [
        "; ((lmidic midicents) (lonset ms) (ldur ms) (lvel 1-127)) of a CHORD-SEQ, one note per partial",
        "(",
        " " + lisp_list(lmidic),
        " " + lisp_list(lonset),
        " " + lisp_list(ldur),
        " " + lisp_list(lvel),
        ")",
    ]
    return "\n".join(lines) + "\n", len(chords)


def main():
    parser = argparse.ArgumentParser(description="Convert the CSV files of the partial tracks of Partiels into a LISP list for OpenMusic.")
    parser.add_argument("paths", nargs="+", help="CSV files of the linked tracks, or directories that contain them")
    parser.add_argument("-o", "--output", help="the LISP file to write (default: the standard output)")
    parser.add_argument("--layout", choices=["partials", "chord-seq"], default="partials", help="one list per partial (default) or the lists of a CHORD-SEQ")
    parser.add_argument("--time-unit", choices=["s", "ms"], default="s", help="unit of the times of the partials layout (default: s)")
    parser.add_argument("--frequency-unit", choices=["hz", "midicents"], default="hz", help="unit of the frequencies of the partials layout (default: hz)")
    parser.add_argument("--amplitude-unit", choices=["linear", "db"], default="linear", help="unit of the amplitudes of the partials layout (default: linear)")
    parser.add_argument("--no-phases", action="store_true", help="do not write the phases (partials layout)")
    parser.add_argument("--keep-gaps", action="store_true", help="do not split the partials where frames are missing (removed by the extra thresholds)")
    parser.add_argument("--min-duration", type=float, default=0.0, help="ignore the partials shorter than this duration in seconds")
    parser.add_argument("--min-db", type=float, help="ignore the partials whose peak amplitude is below this level in dB")
    parser.add_argument("--start", type=float, help="ignore the frames before this time in seconds")
    parser.add_argument("--end", type=float, help="ignore the frames after this time in seconds")
    parser.add_argument("--velocity-range", type=float, default=60.0, help="dynamic range in dB mapped to the velocities 1-127 (chord-seq layout, default: 60)")
    parser.add_argument("--separator", choices=["auto", *SEPARATORS], default="auto", help="column separator of the CSV files (default: auto)")
    args = parser.parse_args()
    if args.velocity_range <= 0.0:
        parser.error("--velocity-range must be positive")

    separator = None if args.separator == "auto" else SEPARATORS[args.separator]
    files = collect_files(args.paths)
    partials, voice_count = [], 0
    for path in files:
        for voice in read_voices(path, separator):
            voice_count += 1
            partials.extend(split_partials(voice))
    HOP[0] = estimate_hop(partials)
    if not args.keep_gaps:
        partials = [part for partial in partials for part in split_gaps(partial, HOP[0])]
    found = len(partials)
    partials = [crop(partial, args.start, args.end) for partial in partials]
    partials = [partial for partial in partials if partial]
    partials = [partial for partial in partials if offset(partial) - onset(partial) >= args.min_duration]
    if args.min_db is not None:
        partials = [partial for partial in partials if peak_db(partial) is not None and peak_db(partial) >= args.min_db]
    # The partials starting in the same frame are ordered by increasing frequency, as in PM2
    partials.sort(key=lambda partial: (onset(partial), partial[0][2]))
    if not partials:
        raise SystemExit(f"error: no partial left ({found} found in {voice_count} voices of {len(files)} files)")

    if args.layout == "chord-seq":
        text, chord_count = write_chord_seq(partials, args)
        details = f", {chord_count} chords"
    else:
        text, details = write_partials(partials, args), ""
    if args.output:
        Path(args.output).expanduser().write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)

    frequencies = [row[2] for partial in partials for row in partial]
    print(
        f"{len(partials)} partials (of {found}) from {voice_count} voices in {len(files)} files{details}, "
        f"{min(frequencies):.1f} Hz to {max(frequencies):.1f} Hz, "
        f"{min(map(onset, partials)):.3f} s to {max(map(offset, partials)):.3f} s"
        + (f", written to {args.output}" if args.output else ""),
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
