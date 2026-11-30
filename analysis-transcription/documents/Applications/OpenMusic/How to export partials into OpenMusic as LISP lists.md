# How to export partials into OpenMusic as LISP lists?
Keywords: OpenMusic, OM, OM#, LISP List, CSV to LISP, Conversion Script, Partiels Export, Partials, Additive Synthesis, CHORD-SEQ, Midicents, TEXTBUFFER, BPF, Python, Computer-Assisted Composition

Convert the CSV files of the partial tracks of Partiels into a LISP file that OpenMusic (OM 6 or OM#) reads as a single list: one list per partial (times, frequencies, amplitudes, phases), or the lists of a CHORD-SEQ.

Previous step: [the inharmonic partials](../../Analyses/How%20to%20analyze%20the%20inharmonic%20partials%20of%20a%20sound.md). The script also reads the Harmonic Partial and Chord Partial tracks ([partials of chords and single notes](../../Analyses/How%20to%20analyze%20the%20partials%20of%20chords%20and%20single%20notes.md)).

## Ask the user before the OpenMusic export

Ask before the analysis:

- The use of the partials: additive synthesis or curves (one list per partial, the default), or a score (CHORD-SEQ).
- The units, when they matter: times in seconds or milliseconds, frequencies in Hz or midicents, amplitudes linear or in dB.
- The path of the `.lisp` file.
- The permission to read the CSV files of Partiels and to run the script.

## Convert the CSV files into a LISP file

Run [the conversion script](scripts/partiels_csv_to_lisp.py) `partiels_csv_to_lisp.py` (Python 3, standard library only) on the directory returned by `save_track_results`:

```sh
python3 partiels_csv_to_lisp.py /path/to/export/directory --output /path/to/partials.lisp
python3 partiels_csv_to_lisp.py /path/to/export/directory --layout chord-seq --output /path/to/chord-seq.lisp
```

The script splits the voices into partials at the breaks, sorts the partials by onset then frequency, numbers them from 1, and prints a summary on the error output: number of partials kept and found, frequency range, time range. Tell the user the summary and the path of the file. It reads only the given files, writes only the output file, and does not access the network.

## Input CSV files of the conversion script

- Arguments: CSV files or directories (a directory stands for all its `.csv` files). The order of the files does not matter.
- Each row is `time,duration,frequency,amplitude,phase,amplitudeDb`. A row without frequency (`time,0,`) is a break that ends a partial. Other columns are ignored.
- Missing frames also split a partial: a gap longer than 1.5 frame, when the results were saved with `applyExtraThresholds` true. `--keep-gaps` keeps the partial whole.
- The header is optional. The separator (comma, tab, space, colon, pipe, slash) is detected; `--separator` forces it.
- The channels of a file (separated by an empty line) are separate voices.
- A marker track or a spectrogram stops the script with an error: export only the linked tracks of the partials.

## Options of the conversion script

| Option | Effect |
|---|---|
| `--output FILE` | LISP file to write (standard output by default) |
| `--layout partials` or `chord-seq` | one list per partial (default), or the four lists of a CHORD-SEQ |
| `--time-unit s` or `ms` | times in seconds (default) or milliseconds |
| `--frequency-unit hz` or `midicents` | frequencies in Hz (default) or midicents (integers) |
| `--amplitude-unit linear` or `db` | amplitudes linear (default) or in dB |
| `--no-phases` | no list of phases |
| `--keep-gaps` | do not split the partials where frames are missing |
| `--min-duration S` | ignore the partials shorter than S seconds |
| `--min-db DB` | ignore the partials whose peak is below DB dB (for instance -60) |
| `--start S`, `--end S` | keep only the frames between these times |
| `--velocity-range DB` | dynamic range mapped to the velocities 1-127 (`chord-seq`, 60 dB by default) |

`--time-unit`, `--frequency-unit`, `--amplitude-unit`, and `--no-phases` apply only to the `partials` layout.

## Partials layout: one list per partial

The default layout writes one list per partial, `(index (times) (frequencies) (amplitudes) (phases))`, after a comment with the units:

```lisp
; (index (times s) (frequencies Hz) (amplitudes linear) (phases rad))
(
 (1 (0.0 0.0058 0.0116) (220.35 220.41 220.38) (0.1023 0.0987 0.0951) (1.5708 -2.1003 0.4127))
 (2 (0.0058 0.0116) (587.12 587.2) (0.0312 0.0305) (-0.8341 2.9917))
)
```

The partials are numbered from 1 in the order of their onsets. A partial of the Chord Partial plugin has a single frame (the onset of its region). Use this layout for additive synthesis, curves (BPF, BPF-LIB), or any processing of the partials.

## Chord-seq layout: the partials as a score

`--layout chord-seq` writes the four inputs of a CHORD-SEQ: `(lmidic lonset ldur lvel)`.

```lisp
; ((lmidic midicents) (lonset ms) (ldur ms) (lvel 1-127)) of a CHORD-SEQ, one note per partial
(
 ((4504 5703) (7399))
 (0 6)
 ((12 17) (12))
 ((114 85) (63))
)
```

- One note per partial: its pitch is the mean frequency of the partial, weighted by its amplitude, in midicents.
- One chord per onset in milliseconds: the partials that start together form a chord, from low to high.
- Duration of a note: the duration of its partial in milliseconds (at least 1). Velocity: the peak amplitude from -60 dB (1) to 0 dB (127).

Connect `first`, `second`, `third`, and `fourth` of the list to the `lmidic`, `lonset`, `ldur`, and `lvel` inputs of a CHORD-SEQ. Filter the weak and short partials (`--min-db`, `--min-duration`) to keep the score readable.

## Write the LISP file without the script

When the agent cannot run commands, write the file from the CSV files with the same rules:

1. Split each voice into partials at the breaks.
2. Sort all the partials by onset, and number them from 1.
3. Write one list per partial, in the [partials layout](#partials-layout-one-list-per-partial), the whole file being a single list.
4. Separate the numbers with spaces (no commas), and write them with a decimal point (`440.0`, never `440,0`).

Convert the units only when the user asks (see [the conversion formulas](../../Conversions/How%20to%20convert%20partials%20into%20notes%20and%20rhythms.md#convert-the-frequencies-into-midi-notes)): midicents = 6900 + 1200 × log2(f / 440), dB = 20 × log10(a).

## Load the LISP file in OpenMusic

The LISP file is a single list (the comment line starting with `;` is ignored).

- OM#: connect the path of the file to the first input of a TEXTBUFFER box, with the *single value* reading mode. The output is the whole list.
- OM 6 and OM#: evaluate `(with-open-file (in "/path/to/partials.lisp") (read in))` in a Lisp function.
- Copy the list into a box only for a few partials: the lists are long.

For each partial of the list: `second` gives the times, `third` the frequencies, and `fourth` the amplitudes (for instance the x-points and y-points of a BPF, or the parameters of an additive synthesis). Use `nth` or `mapcar` to process all the partials.

## Errors of the conversion script

- *no CSV file to convert*: the directory contains no `.csv` file. Check the path returned by `save_track_results`.
- *is not a partial track* or *is not a frequency*: a marker or spectrogram track was exported with the partials. Remove its file, or export the linked tracks only.
- *no partial left*: the filters (`--min-db`, `--min-duration`, `--start`, `--end`) removed all the partials. Relax them.
- Fewer partials than expected: all the voices were busy during the analysis (increase the number of linked tracks), or the amplitude threshold is too high.
