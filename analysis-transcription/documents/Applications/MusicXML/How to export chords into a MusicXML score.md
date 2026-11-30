# How to export chords into a MusicXML score?
Keywords: MusicXML, Score, Notation, Sheet Music, MuseScore, Dorico, Sibelius, Finale, Spectral Chords, Chords, Quarter Tones, Quantization, Tempo, Meter, Conversion Script, Python

Convert the partials of Partiels (CSV files) into a MusicXML score with a script: the partials that start together become a chord, the pitches are rounded to semitones or quarter tones, and the rhythm is quantized on a grid of the tempo. The score is a two-staff piano part by default. MuseScore, Dorico, Sibelius, and Finale open the file. Do not write the score through the MCP server of MuseScore: write this file.

Previous step: [the partials of chords and single notes](../../Analyses/How%20to%20analyze%20the%20partials%20of%20chords%20and%20single%20notes.md) (the script also reads [the inharmonic partials](../../Analyses/How%20to%20analyze%20the%20inharmonic%20partials%20of%20a%20sound.md)). The script applies [the conversion formulas](../../Conversions/How%20to%20convert%20partials%20into%20notes%20and%20rhythms.md).

## Ask the user before the MusicXML export

Ask before the analysis:

- The pitch precision: semitones (default) or quarter tones.
- The tempo and the meter, unless a beat track gives them. The grid: eighth notes by default.
- The staves: a piano part (two staves split at middle C, the default) or a single staff.
- The maximum number of notes per chord, the title, and the path of the `.musicxml` file.
- The permission to read the CSV files of Partiels and to run the script.

## Extract the chord table with the MusicXML script

Run [the MusicXML script](scripts/partiels_csv_to_musicxml.py) `partiels_csv_to_musicxml.py` (Python 3, standard library only) on the directory of the partials returned by `save_track_results`:

```sh
python3 partiels_csv_to_musicxml.py /path/to/partials/directory --chords-out /path/to/chords.json --beats /path/to/beats.csv
```

Without `--output`, the script writes no score. It prints the table of the chords (chord, bar, beat, onset, length in grid steps, note names) and a summary on the error output (tempo, meter, bars, notes hard to read). `--chords-out` saves the chords as an editable JSON file. `--beats` is optional: a Beat Detection track, or [the beats from the drum hits](../../Analyses/How%20to%20create%20beat%20and%20bar%20markers%20from%20the%20drum%20hits.md).

## Validate and edit the chords with the user

Show the table to the user. Apply the changes in the JSON file of the chords:

- Delete a note: remove its line (keep the commas between the remaining lines).
- Correct an octave: add or subtract 12 to its `"midi"` value.
- Move or lengthen a chord: change its `"onset"` or `"duration"` in seconds.
- Fewer notes per chord: `--max-notes N` keeps the N loudest notes.
- Weak or short partials: run the script again on the CSV files with `--min-db` or `--min-duration`.

Run the script on the JSON file to print the new table. Continue only when the user accepts it.

Note names: C4 is middle C (MIDI 60). `#` is sharp, `b` flat, `+` a quarter tone higher, `-` a quarter tone lower (`D+4`).

## Write the MusicXML file

Run the script on the validated JSON file, with the same options as the validated table:

```sh
python3 partiels_csv_to_musicxml.py /path/to/chords.json --beats /path/to/beats.csv --output /path/to/score.musicxml
```

Tell the user the path of the file and the summary. The user opens it in MuseScore with *File → Open*.

## Options of the MusicXML script

| Option | Effect |
|---|---|
| `--output FILE` | MusicXML file to write (no file without it) |
| `--chords-out FILE` | save the chords as an editable JSON file |
| `--precision semitone` or `quarter-tone` | pitch grid (semitone by default) |
| `--tempo BPM`, `--meter 3/4` | tempo and time signature (default: from `--beats`, or 60 and 4/4) |
| `--beats FILE` | CSV file of a beat track labelled `bar.beat` (Beat Detection, or the beats from the drum hits): tempo, meter, first downbeat |
| `--division 1`, `2`, `4`, or `8` | grid steps per beat: beats, eighths (default), sixteenths, thirty-seconds |
| `--start S` | time of bar 1, beat 1 in seconds (default: first downbeat, or 0) |
| `--staves piano` or `single` | two staves split at `--split` (MIDI 60 by default), or one staff |
| `--spelling sharps` or `flats` | spelling of the altered notes (sharps by default) |
| `--max-notes N` | keep the N loudest notes of each chord |
| `--min-db DB`, `--min-duration S` | ignore the weak or short partials (CSV input) |
| `--onset-tolerance S` | partials starting within S seconds form one chord (0.03 by default) |
| `--title TEXT`, `--part-name TEXT` | title of the score and name of the instrument |

## JSON file of the chords

One chord per onset, one line per note. `midi` is the pitch before rounding; `frequency` and `db` are informative.

```json
{"chords": [
  {"onset": 0.52, "duration": 0.75, "notes": [
    {"midi": 45.0, "frequency": 110.0, "db": -6.0},
    {"midi": 61.0, "frequency": 277.2, "db": -12.0}
  ]}
]}
```

A chord without `duration` (`null`) lasts until the next chord.

## How the MusicXML script builds the score

- Chords: the partials that start within the onset tolerance form a chord. The pitch of a note is the mean frequency of its partial, weighted by the amplitude. The notes rounded to the same pitch are merged.
- Tempo: `--tempo`, else the median interval of the beats of `--beats`, else 60 (one beat per second). Meter: `--meter`, else the highest beat number of the beat labels (`1.1`, `1.2`...), else 4/4.
- Bar 1: `--start`, else the first downbeat of `--beats`, else 0 s. It moves back by whole bars when a chord starts before it.
- Rhythm: the onsets and durations are rounded to the grid. A chord is cut at the next chord of its staff. The notes across a barline are tied, and the note values are aligned on the beats.
- Quarter tones are written with quarter-tone accidentals.

## Report the approximations of the score

Tell the user what was approximated: the rounded pitches, the quantized rhythm, the single tempo (no tempo changes), the notes removed or corrected, and the spelling of the altered notes. The script warns when the tempo is not stable (beat intervals that vary by 10 % or more) and lists the notes above C7 or below A0.

## Errors of the MusicXML script

- *no CSV file to convert*: the directory contains no `.csv` file. Check the path returned by `save_track_results`.
- *is not a partial track*: a marker, beat, or spectrogram track is in the files of the partials. Give the beat track with `--beats` only.
- *no partial left*: `--min-db` or `--min-duration` removed all the partials. Relax them.
- *cannot read the chord table*: the JSON file is invalid after an edit (check the commas and brackets).
- *a duration cannot be written*: use `--division` 1, 2, 4, or 8.
