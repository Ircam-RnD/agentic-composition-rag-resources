# Overview of the analysis transcription workflows
Keywords: Transcription, Sound to Score, Notation, Partials, Spectral Chords, Additive Synthesis, Markers, Partiels, OpenMusic, OM, OM#, MusicXML, MuseScore, Pd, Max, Export, Workflow

The collection turns audio analyses into scores, lists, or synthesis data. Each workflow has three steps, each in its own document:

1. Analysis: run and check the analysis in Partiels (`Analyses` documents).
2. Conversion: turn the results into notes, rhythms, or other units (`Conversions` documents).
3. Application: write a file for the target application with a script (`Applications` documents).

Prefer the scripts and the files (LISP, MusicXML) to writing directly in an application through its MCP server: the scripts are tested and the user opens the file.

Follow the steps in order. Load the document of each step before starting it.

## Choose a workflow by goal

- Partials of a sound as lists for additive synthesis or curves in OpenMusic: [inharmonic partials](Analyses/How%20to%20analyze%20the%20inharmonic%20partials%20of%20a%20sound.md), then [OpenMusic](Applications/OpenMusic/How%20to%20export%20partials%20into%20OpenMusic%20as%20LISP%20lists.md).
- Partials of a sound as a score in OpenMusic (CHORD-SEQ): same steps, with the chord-seq layout of the OpenMusic script.
- Spectral chords in a score for MuseScore, Dorico, Sibelius, or Finale (one chord per sound event): [partials of chords and single notes](Analyses/How%20to%20analyze%20the%20partials%20of%20chords%20and%20single%20notes.md), then [MusicXML score](Applications/MusicXML/How%20to%20export%20chords%20into%20a%20MusicXML%20score.md). The MusicXML script applies [the notes and rhythms conversions](Conversions/How%20to%20convert%20partials%20into%20notes%20and%20rhythms.md).
## Choose a workflow for markers and beats

- Markers (percussion, beats, tempo) aligned on the attacks of the sound: [synchronize marker tracks](Analyses/How%20to%20synchronize%20marker%20tracks%20on%20the%20transients%20of%20a%20reference%20track.md). The result stays in Partiels.
- Reliable beats and bars when Beat This! or Beat Detection fail (double tempo, bars of one beat): [synchronize the MT3 drum hits](Analyses/How%20to%20synchronize%20marker%20tracks%20on%20the%20transients%20of%20a%20reference%20track.md), then [create beat and bar markers from the drum hits](Analyses/How%20to%20create%20beat%20and%20bar%20markers%20from%20the%20drum%20hits.md). The beats stay in Partiels and give the tempo and the bars of the MusicXML score (`--beats`).

## Rules for all the workflows

- Ask the questions of every step of the workflow before the analysis: the analysis takes time, and the user must not be interrupted later.
- Ask for the permissions (read the files of Partiels, run a script) before the analysis.
- Show the results to the user and wait for validation before writing in the target application.
- Tell the user what was approximated (rounded pitches, quantized rhythm, removed partials).

## Export to Pd, Max, or MIDI

Pd (Pure Data), Max, and MIDI files have no workflow yet. To export partials or markers to these applications: run the analysis step, save the results as CSV files (`save_track_results`), and tell the user the format of the rows, described in the analysis document. Do not invent a format of the target application.

## Terms of the analysis transcription

- Partial: a sinusoidal component of a sound, with a frequency (Hz), an amplitude, and a phase over time.
- Linked tracks: the N tracks created together by one partial analysis in Partiels. Each linked track is a voice.
- Voice: a linked track. It holds successive partials, not a single partial.
- Break: a row without value (`time,0,`). It ends a partial or a chord region.
- Chord region: a time region of the sound that gives one chord. It is defined by a marker (onset and duration).
- Marker: a time point (with a duration and a label) of a label track, such as a transient, a beat, or a percussion hit.
- Pulse: the shortest regular interval of the rhythm (often the sixteenth note). A beat groups several pulses.
- Beat label `bar.beat`: `3.1` is the downbeat (beat 1) of bar 3. Bar 0 is a pickup.
- Midicents: pitch unit of OpenMusic, 100 per semitone (6900 = A4 = 440 Hz).
