#!/usr/bin/env python3
"""Convert the partials of Partiels (CSV files) or a chord table (JSON) into a MusicXML score.

The script reads the CSV files exported by Partiels for the linked tracks of a partial analysis
(Chord Partial, Harmonic Partial or Inharmonic Partial of the PM2 plugins), groups the partials that
start together into chords, rounds their pitches to semitones or quarter tones, quantizes the onsets
and the durations on a grid of the tempo, and writes a MusicXML score (a two-staff piano part by
default) that MuseScore, Dorico, Sibelius or Finale open.

Each CSV row is `time,duration,frequency,amplitude,phase,amplitudeDb` (the header line, if any, is
ignored); a break is a row without frequency (`time,0,`); the channels of a file are separated by an
empty line. The separator is detected automatically (comma, tab, space, colon, pipe or slash).

The chords can be saved as an editable JSON table (--chords-out) and read back instead of the CSV
files (a single .json argument): {"chords": [{"onset": s, "duration": s, "notes": [{"midi": 60.0}]}]}.
The table of the chords (bar, beat, notes) is always printed on the standard output, and a summary on
the error output.

Only the Python standard library is required. The script reads the files given on the command line,
writes only the files given with --output and --chords-out, never deletes anything and does not
access the network.

Examples:
  python3 partiels_csv_to_musicxml.py /path/to/export/directory --chords-out chords.json
  python3 partiels_csv_to_musicxml.py chords.json --tempo 72 --meter 4/4 --output score.musicxml
"""

import argparse
import csv
import json
import math
import re
import statistics
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SEPARATORS = {"comma": ",", "tab": "\t", "space": " ", "colon": ":", "pipe": "|", "slash": "/"}
NATURALS = {0: "C", 2: "D", 4: "E", 5: "F", 7: "G", 9: "A", 11: "B"}
ALTER_SIGNS = {0.0: "", 1.0: "#", -1.0: "b", 0.5: "+", -0.5: "-"}
# Note types from the longest to the shortest, in quarter notes
NOTE_TYPES = [("whole", 4.0), ("half", 2.0), ("quarter", 1.0), ("eighth", 0.5), ("16th", 0.25), ("32nd", 0.125), ("64th", 0.0625), ("128th", 0.03125)]


# ---------------------------------------------------------------- CSV files of Partiels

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


def read_rows(path, separator):
    """Returns the data rows of a file as lists of fields, with an empty list between the channels."""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    if separator is None:
        separator = detect_separator(lines)
    rows = []
    for line in lines:
        if not line.strip():
            rows.append([])
            continue
        fields = split_line(line, separator)
        if fields and to_float(fields[0]) is not None:
            rows.append(fields)
        elif fields and ("LABEL" in [field.strip().upper() for field in fields] or "VALUE0" in [field.strip().upper() for field in fields]):
            rows.append(None)
    return rows


def read_voices(path, separator):
    """Returns the voices of a file (one per channel) as lists of rows; None marks a break."""
    voices = [[]]
    for number, fields in enumerate(read_rows(path, separator), 1):
        if fields is None:
            raise SystemExit(f"error: {path.name} is not a partial track (markers or columns): export only the linked tracks of the partials")
        if not fields:
            if voices[-1]:
                voices.append([])
            continue
        value = fields[2].strip() if len(fields) > 2 else ""
        frequency = to_float(value)
        if value and frequency is None:
            raise SystemExit(f"error: {path.name}: the value '{value}' is not a frequency (is it a marker track?)")
        if frequency is None or frequency <= 0.0:
            voices[-1].append(None)
            continue
        time = to_float(fields[0])
        duration = to_float(fields[1]) if len(fields) > 1 else None
        amplitude = to_float(fields[3]) if len(fields) > 3 else None
        decibels = to_float(fields[5]) if len(fields) > 5 else None
        if decibels is None and amplitude is not None:
            decibels = 20.0 * math.log10(amplitude) if amplitude > 0.0 else -120.0
        voices[-1].append((time, duration or 0.0, frequency, amplitude, decibels))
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


def estimate_hop(partials):
    """The smallest interval between two consecutive frames of a partial (0 for one-frame partials)."""
    intervals = [b[0] - a[0] for partial in partials for a, b in zip(partial, partial[1:]) if b[0] > a[0]]
    return min(intervals, default=0.0)


def to_midi(frequency):
    return 69.0 + 12.0 * math.log2(frequency / 440.0)


def partial_note(partial, hop):
    """Onset, offset (None if unknown), mean pitch weighted by the amplitude, and peak level of a partial."""
    weights = [row[3] if row[3] is not None and row[3] > 0.0 else 0.0 for row in partial]
    total = sum(weights)
    frequency = sum(row[2] * w for row, w in zip(partial, weights)) / total if total > 0.0 else sum(row[2] for row in partial) / len(partial)
    offset = max(row[0] + (row[1] if row[1] > 0.0 else hop) for row in partial)
    levels = [row[4] for row in partial if row[4] is not None]
    return {
        "onset": partial[0][0],
        "offset": offset if offset > partial[0][0] else None,
        "frequency": frequency,
        "midi": to_midi(frequency),
        "db": max(levels) if levels else None,
    }


def chords_from_csv(paths, args):
    separator = None if args.separator == "auto" else SEPARATORS[args.separator]
    files = collect_files(paths)
    partials = [partial for path in files for voice in read_voices(path, separator) for partial in split_partials(voice)]
    if not partials:
        raise SystemExit(f"error: no partial in {len(files)} files")
    hop = estimate_hop(partials)
    notes = [partial_note(partial, hop) for partial in partials]
    found = len(notes)
    if args.min_db is not None:
        notes = [note for note in notes if note["db"] is not None and note["db"] >= args.min_db]
    if args.min_duration > 0.0:
        notes = [note for note in notes if note["offset"] is None or note["offset"] - note["onset"] >= args.min_duration]
    if not notes:
        raise SystemExit(f"error: no partial left ({found} found): relax --min-db or --min-duration")
    # The partials that start within the tolerance of the first partial of a chord form this chord
    notes.sort(key=lambda note: note["onset"])
    groups = []
    for note in notes:
        if groups and note["onset"] - groups[-1][0]["onset"] <= args.onset_tolerance:
            groups[-1].append(note)
        else:
            groups.append([note])
    chords = []
    for group in groups:
        offsets = [note["offset"] for note in group if note["offset"] is not None]
        onset = group[0]["onset"]
        chords.append({
            "onset": round(onset, 4),
            "duration": round(max(offsets) - onset, 4) if offsets else None,
            "notes": [{"midi": round(note["midi"], 2), "frequency": round(note["frequency"], 2), "db": None if note["db"] is None else round(note["db"], 1)} for note in group],
        })
    print(f"{found} partials read from {len(files)} files, {sum(len(c['notes']) for c in chords)} kept", file=sys.stderr)
    return chords


def chords_from_json(path):
    try:
        data = json.loads(Path(path).expanduser().read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise SystemExit(f"error: cannot read the chord table {path}: {error}")
    chords = data["chords"] if isinstance(data, dict) else data
    result = []
    for index, chord in enumerate(chords, 1):
        notes = []
        for note in chord.get("notes", []):
            midi = note.get("midi")
            if midi is None and note.get("frequency"):
                midi = to_midi(float(note["frequency"]))
            if midi is not None:
                notes.append({"midi": float(midi), "frequency": note.get("frequency"), "db": note.get("db")})
        if "onset" not in chord:
            raise SystemExit(f"error: chord {index} of {path} has no onset")
        result.append({"onset": float(chord["onset"]), "duration": None if chord.get("duration") is None else float(chord["duration"]), "notes": notes})
    return sorted(result, key=lambda chord: chord["onset"])


def chord_table(chords):
    """The chords as JSON, one chord and one note per line, easy to edit."""
    lines = ['{"chords": [']
    for index, chord in enumerate(chords):
        lines.append(f'  {{"onset": {json.dumps(chord["onset"])}, "duration": {json.dumps(chord["duration"])}, "notes": [')
        notes = [f'    {{"midi": {json.dumps(n["midi"])}, "frequency": {json.dumps(n.get("frequency"))}, "db": {json.dumps(n.get("db"))}}}' for n in chord["notes"]]
        lines.append(",\n".join(notes))
        lines.append("  ]}" + ("," if index < len(chords) - 1 else ""))
    lines.append("]}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- Beats, tempo and meter

def read_beats(path, separator):
    """Times and labels of a beat track (Beat Detection: labels 'bar.beat')."""
    beats = []
    for fields in read_rows(Path(path).expanduser(), None if separator == "auto" else SEPARATORS[separator]):
        if fields:
            beats.append((to_float(fields[0]), fields[2].strip() if len(fields) > 2 else ""))
    beats = sorted(beat for beat in beats if beat[0] is not None)
    if len(beats) < 2:
        raise SystemExit(f"error: the beat track {path} has less than two beats")
    return beats


def analyse_beats(beats):
    intervals = [b[0] - a[0] for a, b in zip(beats, beats[1:]) if b[0] > a[0]]
    tempo = 60.0 / statistics.median(intervals)
    variation = statistics.pstdev(intervals) / statistics.mean(intervals)
    numbers = []
    for _, label in beats:
        match = re.match(r"^\s*\d+\s*[.:]\s*(\d+)", label)
        if match:
            numbers.append(int(match.group(1)))
    meter = max(numbers) if numbers else None
    downbeats = [time for (time, label), number in zip(beats, numbers) if number == 1] if len(numbers) == len(beats) else []
    return tempo, variation, meter, (downbeats[0] if downbeats else None)


# ---------------------------------------------------------------- Pitches

def round_pitch(midi, precision):
    return float(round(midi)) if precision == "semitone" else round(midi * 2.0) / 2.0


def spell(pitch, flats):
    """Step, alter, octave and name of a MIDI pitch (semitones or quarter tones)."""
    if pitch == math.floor(pitch):
        pitch = int(pitch)
        if pitch % 12 in NATURALS:
            natural, alter = pitch, 0.0
        elif flats:
            natural, alter = pitch + 1, -1.0
        else:
            natural, alter = pitch - 1, 1.0
    else:
        low = int(math.floor(pitch))
        high = low + 1
        if flats:
            natural, alter = (high, -0.5) if high % 12 in NATURALS else (low, 0.5)
        else:
            natural, alter = (low, 0.5) if low % 12 in NATURALS else (high, -0.5)
    step, octave = NATURALS[natural % 12], natural // 12 - 1
    return step, alter, octave, f"{step}{ALTER_SIGNS[alter]}{octave}"


# ---------------------------------------------------------------- Quantization

def quantize(chords, args, step_seconds, steps_per_bar, start):
    """Returns the events {step, length, pitches} and the time of bar 1, beat 1."""
    if not chords:
        raise SystemExit("error: no chord to write")
    first = min(chord["onset"] for chord in chords)
    if first < start:
        # Move bar 1 back by whole bars so that no chord is lost
        bars = math.ceil((start - first) / (step_seconds * steps_per_bar) - 1e-9)
        start -= bars * step_seconds * steps_per_bar
    events = {}
    for chord in chords:
        pitches = sorted({round_pitch(note["midi"], args.precision) for note in chord["notes"]})
        if args.max_notes and len(pitches) > args.max_notes:
            loudest = sorted(chord["notes"], key=lambda note: -(note["db"] if note.get("db") is not None else -120.0))
            pitches = sorted({round_pitch(note["midi"], args.precision) for note in loudest[: args.max_notes]})
        if not pitches:
            continue
        step = round((chord["onset"] - start) / step_seconds)
        length = None if chord["duration"] is None else max(1, round(chord["duration"] / step_seconds))
        event = events.setdefault(step, {"step": step, "length": length, "pitches": set(), "onset": chord["onset"]})
        event["pitches"].update(pitches)
        if length is not None:
            event["length"] = max(event["length"] or 0, length)
    events = sorted(events.values(), key=lambda event: event["step"])
    for event, following in zip(events, events[1:] + [None]):
        limit = following["step"] - event["step"] if following else None
        if event["length"] is None:
            # Unknown duration: until the next chord, or until the end of the bar
            event["length"] = limit if limit else steps_per_bar - event["step"] % steps_per_bar
        event["pitches"] = sorted(event["pitches"])
    return events, start


def staff_events(events, staff_count, split):
    """Splits the chords between the staves, each staff being a sequence of chords without overlap."""
    staves = []
    for staff in range(staff_count):
        selected = []
        for event in events:
            if staff_count == 1:
                pitches = event["pitches"]
            else:
                pitches = [p for p in event["pitches"] if (p >= split) == (staff == 0)]
            if pitches:
                selected.append({"step": event["step"], "length": event["length"], "pitches": pitches})
        for event, following in zip(selected, selected[1:]):
            event["length"] = min(event["length"], following["step"] - event["step"])
        staves.append(selected)
    return staves


def durations(position, length, divisions_per_quarter, grid, rest):
    """Splits a length (in divisions) that starts at a position of the bar into note values aligned on
    the beats: (divisions, type, dots). A value starts on a multiple of its undotted value (twice this
    value if dotted) and ends on the grid; rests have no dots."""
    values = []
    for name, quarters in NOTE_TYPES:
        base = quarters * divisions_per_quarter
        if base != int(base) or base < 1:
            continue
        values.append((int(base), name, 0, int(base)))
        dotted = base * 1.5
        if not rest and dotted == int(dotted):
            values.append((int(dotted), name, 1, int(2 * base)))
    values.sort(reverse=True)
    parts, remaining = [], length
    while remaining > 0:
        value = next((v for v in values if v[0] <= remaining and position % v[3] == 0 and (position + v[0]) % grid == 0), None)
        if value is None:
            raise SystemExit("error: a duration cannot be written with note values (use --division 1, 2, 4 or 8)")
        parts.append(value[:3])
        position += value[0]
        remaining -= value[0]
    return parts


# ---------------------------------------------------------------- MusicXML

def sub(parent, tag, text=None, **attributes):
    element = ET.SubElement(parent, tag, {key.replace("_", "-"): str(value) for key, value in attributes.items()})
    if text is not None:
        element.text = str(text)
    return element


def bar_segments(sequence, steps_per_bar, bar_count):
    """Fills a staff with rests, then cuts the notes at the barlines: per bar, (start, length, pitches, tie_stop, tie_start)."""
    segments, cursor = [], 0
    for event in sequence:
        if event["step"] > cursor:
            segments.append((cursor, event["step"] - cursor, None))
        segments.append((event["step"], event["length"], event["pitches"]))
        cursor = event["step"] + event["length"]
    if cursor < bar_count * steps_per_bar:
        segments.append((cursor, bar_count * steps_per_bar - cursor, None))
    bars = [[] for _ in range(bar_count)]
    for start, length, pitches in segments:
        position, end = start, start + length
        while position < end:
            bar = position // steps_per_bar
            piece_end = min(end, (bar + 1) * steps_per_bar)
            bars[bar].append((position - bar * steps_per_bar, piece_end - position, pitches, position > start, piece_end < end))
            position = piece_end
    return bars


def write_note(measure, pitches, divisions, note_type, dots, tie_stop, tie_start, voice, staff, flats):
    for index, pitch in enumerate(pitches or [None]):
        note = sub(measure, "note")
        if index > 0:
            sub(note, "chord")
        accidental = None
        if pitch is None:
            sub(note, "rest")
        else:
            step, alter, octave, _ = spell(pitch, flats)
            element = sub(note, "pitch")
            sub(element, "step", step)
            if alter:
                sub(element, "alter", f"{alter:g}")
            sub(element, "octave", octave)
            if alter in (0.5, -0.5):
                accidental = "quarter-sharp" if alter > 0 else "quarter-flat"
        sub(note, "duration", divisions)
        if pitch is not None:
            if tie_stop:
                sub(note, "tie", type="stop")
            if tie_start:
                sub(note, "tie", type="start")
        sub(note, "voice", voice)
        sub(note, "type", note_type)
        for _ in range(dots):
            sub(note, "dot")
        if accidental:
            sub(note, "accidental", accidental)
        sub(note, "staff", staff)
        if pitch is not None and (tie_stop or tie_start):
            notations = sub(note, "notations")
            if tie_stop:
                sub(notations, "tied", type="stop")
            if tie_start:
                sub(notations, "tied", type="start")


def write_musicxml(staves, clefs, args, beats, beat_type, steps_per_bar, bar_count, tempo):
    divisions_per_step = 4
    divisions_per_quarter = beat_type * args.division  # one step = 4 divisions
    bar_divisions = steps_per_bar * divisions_per_step
    root = ET.Element("score-partwise", version="4.0")
    if args.title:
        sub(sub(root, "work"), "work-title", args.title)
    part_list = sub(root, "part-list")
    score_part = sub(part_list, "score-part", id="P1")
    sub(score_part, "part-name", args.part_name or ("Piano" if len(staves) == 2 else "Chords"))
    part = sub(root, "part", id="P1")
    staff_bars = [bar_segments(sequence, steps_per_bar, bar_count) for sequence in staves]
    for bar in range(bar_count):
        measure = sub(part, "measure", number=bar + 1)
        if bar == 0:
            attributes = sub(measure, "attributes")
            sub(attributes, "divisions", divisions_per_quarter)
            sub(sub(attributes, "key"), "fifths", 0)
            time = sub(attributes, "time")
            sub(time, "beats", beats)
            sub(time, "beat-type", beat_type)
            if len(staves) > 1:
                sub(attributes, "staves", len(staves))
            for number, (sign, line) in enumerate(clefs, 1):
                clef = sub(attributes, "clef", number=number)
                sub(clef, "sign", sign)
                sub(clef, "line", line)
            direction = sub(measure, "direction", placement="above")
            metronome = sub(sub(direction, "direction-type"), "metronome")
            sub(metronome, "beat-unit", {1: "whole", 2: "half", 4: "quarter", 8: "eighth", 16: "16th"}.get(beat_type, "quarter"))
            sub(metronome, "per-minute", f"{tempo:g}")
            sub(direction, "staff", 1)
            sub(direction, "sound", tempo=f"{tempo * 4.0 / beat_type:.4g}")
        for index, bars in enumerate(staff_bars):
            if index > 0:
                sub(sub(measure, "backup"), "duration", bar_divisions)
            staff, voice = index + 1, 1 + 4 * index
            pieces = bars[bar]
            if all(pitches is None for _, _, pitches, _, _ in pieces):
                note = sub(measure, "note")
                sub(note, "rest", measure="yes")
                sub(note, "duration", bar_divisions)
                sub(note, "voice", voice)
                sub(note, "staff", staff)
                continue
            for start, length, pitches, tie_stop, tie_start in pieces:
                values = durations(start * divisions_per_step, length * divisions_per_step, divisions_per_quarter, divisions_per_step, pitches is None)
                for position, (divisions, note_type, dots) in enumerate(values):
                    first, last = position == 0, position == len(values) - 1
                    write_note(measure, pitches, divisions, note_type, dots, tie_stop or not first, tie_start or not last, voice, staff, args.spelling == "flats")
    ET.indent(root)
    header = '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 4.0 Partwise//EN" "http://www.musicxml.org/dtds/partwise.dtd">\n'
    return header + ET.tostring(root, encoding="unicode") + "\n"


# ---------------------------------------------------------------- Main

def main():
    parser = argparse.ArgumentParser(description="Convert the partials of Partiels (CSV files) or a chord table (JSON) into a MusicXML score.")
    parser.add_argument("paths", nargs="+", help="CSV files of the linked tracks, directories that contain them, or one chord table (.json)")
    parser.add_argument("-o", "--output", help="the MusicXML file to write (.musicxml); without it, only the table is printed")
    parser.add_argument("--chords-out", help="write the chords as an editable JSON table")
    parser.add_argument("--precision", choices=["semitone", "quarter-tone"], default="semitone", help="pitch grid (default: semitone)")
    parser.add_argument("--tempo", type=float, help="tempo in beats per minute (default: from --beats, or 60)")
    parser.add_argument("--meter", help="time signature, for instance 4/4 or 3/4 (default: from --beats, or 4/4)")
    parser.add_argument("--beats", help="CSV file of a beat track (Beat Detection) to estimate the tempo, the meter, and the first downbeat")
    parser.add_argument("--division", type=int, choices=[1, 2, 4, 8], default=2, help="grid steps per beat: 1 beat, 2 eighths (default), 4 sixteenths, 8 thirty-seconds")
    parser.add_argument("--start", type=float, help="time in seconds of bar 1, beat 1 (default: the first downbeat of --beats, or 0)")
    parser.add_argument("--staves", choices=["piano", "single"], default="piano", help="two staves split at --split (default), or one staff")
    parser.add_argument("--split", type=float, default=60.0, help="lowest MIDI pitch of the treble staff (default: 60, middle C)")
    parser.add_argument("--spelling", choices=["sharps", "flats"], default="sharps", help="spelling of the altered notes (default: sharps)")
    parser.add_argument("--max-notes", type=int, help="keep only the N loudest notes of each chord")
    parser.add_argument("--min-db", type=float, help="ignore the partials whose peak amplitude is below this level in dB (CSV input)")
    parser.add_argument("--min-duration", type=float, default=0.0, help="ignore the partials shorter than this duration in seconds (CSV input)")
    parser.add_argument("--onset-tolerance", type=float, default=0.03, help="partials starting within this time in seconds form one chord (CSV input, default: 0.03)")
    parser.add_argument("--title", help="title of the score")
    parser.add_argument("--part-name", help="name of the instrument (default: Piano, or Chords for one staff)")
    parser.add_argument("--separator", choices=["auto", *SEPARATORS], default="auto", help="column separator of the CSV files (default: auto)")
    args = parser.parse_args()

    if len(args.paths) == 1 and args.paths[0].lower().endswith(".json"):
        chords = chords_from_json(args.paths[0])
    else:
        chords = chords_from_csv(args.paths, args)
    if args.chords_out:
        Path(args.chords_out).expanduser().write_text(chord_table(chords), encoding="utf-8")

    tempo, meter, start, tempo_source = args.tempo, args.meter, args.start, "--tempo"
    if args.beats:
        beat_tempo, variation, beat_meter, downbeat = analyse_beats(read_beats(args.beats, args.separator))
        if tempo is None:
            tempo, tempo_source = round(beat_tempo, 1), "beats"
            if variation >= 0.1:
                print(f"warning: the tempo is not stable (the beat intervals vary by {variation:.0%}): ask the user", file=sys.stderr)
        if meter is None and beat_meter:
            meter = f"{beat_meter}/4"
        if start is None and downbeat is not None:
            start = downbeat
    if tempo is None:
        tempo, tempo_source = 60.0, "default (1 beat = 1 second)"
    meter, start = meter or "4/4", start or 0.0
    match = re.fullmatch(r"\s*(\d+)\s*/\s*(1|2|4|8|16)\s*", meter)
    if not match or tempo <= 0.0:
        raise SystemExit("error: --meter must be like 4/4 or 6/8, and --tempo positive")
    beats, beat_type = int(match.group(1)), int(match.group(2))
    steps_per_bar = beats * args.division
    step_seconds = 60.0 / tempo / args.division

    events, start = quantize(chords, args, step_seconds, steps_per_bar, start)
    bar_count = max(1, math.ceil(max(event["step"] + event["length"] for event in events) / steps_per_bar))
    flats = args.spelling == "flats"

    print("| Chord | Bar | Beat | Onset (s) | Length (steps) | Notes |")
    print("|---|---|---|---|---|---|")
    for index, event in enumerate(events, 1):
        bar, beat = event["step"] // steps_per_bar + 1, (event["step"] % steps_per_bar) / args.division + 1
        names = " ".join(spell(pitch, flats)[3] for pitch in event["pitches"])
        print(f"| {index} | {bar} | {beat:g} | {event['onset']:.3f} | {event['length']} | {names} |")

    pitches = [pitch for event in events for pitch in event["pitches"]]
    extreme = sorted({spell(p, flats)[3] for p in pitches if p > 96 or p < 21})
    if args.output:
        staff_count = 2 if args.staves == "piano" else 1
        if staff_count == 2:
            clefs = [("G", 2), ("F", 4)]
        else:
            clefs = [("G", 2)] if statistics.median(pitches) >= 60 else [("F", 4)]
        text = write_musicxml(staff_events(events, staff_count, args.split), clefs, args, beats, beat_type, steps_per_bar, bar_count, tempo)
        Path(args.output).expanduser().write_text(text, encoding="utf-8")
    print(
        f"{len(events)} chords, {len(pitches)} notes, tempo {tempo:g} ({tempo_source}), meter {beats}/{beat_type}, "
        f"grid 1/{args.division} beat, bar 1 at {start:.3f} s, {bar_count} bars"
        + (f", notes hard to read (above C7 or below A0): {' '.join(extreme)}" if extreme else "")
        + (f", written to {args.output}" if args.output else ", no MusicXML file written (no --output)")
        + (f", chords saved to {args.chords_out}" if args.chords_out else ""),
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
