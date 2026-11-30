# How to analyze the inharmonic partials of a sound?
Keywords: Inharmonic Partials, Partial Tracking, Sinusoidal Analysis, Additive Synthesis, PM2, Partiels, Bell, Gong, Piano, Multiphonics, Frequency, Amplitude, Phase, CSV Export

Track the partials of a sound with the Inharmonic Partial plugin (PM2) in Partiels, check them, and save them as CSV files. It suits the sounds whose partials are not harmonic: bells, gongs, piano, percussions, multiphonics, polyphonic or noisy sounds.

Next step: [export the partials into OpenMusic](../Applications/OpenMusic/How%20to%20export%20partials%20into%20OpenMusic%20as%20LISP%20lists.md).

## Ask the user before the inharmonic partial analysis

- N, the maximum number of simultaneous partials: 1 to 100, 30 by default. N is [adjusted after the analysis](#adjust-the-number-of-linked-tracks).
- The questions of the target application. For OpenMusic: lists or CHORD-SEQ, the units, and the path of the `.lisp` file.
- The permission to read the files that Partiels saves in its temporary directory, and to run the conversion script.

## Run the inharmonic partial analysis in Partiels

1. Use a group that contains a frequency spectrogram. If none exists, create one with a Fast Fourier Transform - Spectrogram track `{"identifier": "ircamsvp:supervpspectrogramfft", "feature": "spectrogram"}`.
2. In this group, create one Inharmonic Partial track `{"identifier": "ircampm2:pm2inharmonicpartialtracking", "feature": "frequency"}` with `linkedTrackCount` = N. The N linked tracks are created together. No input track is needed.
3. Color the linked tracks in the order of the `linkedTracks` property (`get_track_properties`): `set_track_graphics` with `"colorGradient": {"colorMap": "Viridis", "properties": ["colorForeground", "colorText"]}`.
4. Wait for the analysis (`waitSeconds`) and check that the linked tracks have results.

## Understand the results of the partial tracks

- A linked track is a voice, not a partial. A new partial takes the first free voice and keeps it until it ends.
- A break (a row without value, `time,0,`) separates two partials of the same voice. A run of rows with values is one partial.
- The last voices are used only when all the lower voices are busy. When all the voices are busy, the new partials are ignored.
- Each row is a frame: `time,duration,frequency,amplitude,phase,amplitudeDb` (seconds, 0, Hz, linear, radians, dB).
- The Harmonic Partial and Chord Partial tracks give the same rows (see [the partials of chords and single notes](How%20to%20analyze%20the%20partials%20of%20chords%20and%20single%20notes.md)).

## Adjust the number of linked tracks

Check the last linked track (the last identifier of `linkedTracks`) with `get_track_results_summary`. It has values when `count` is greater than `breakCount` (the breaks are counted in `count`).

- The last track has values: partials may have been ignored. Increase N with `set_linked_track_count` (for instance 30 to 50, up to 100), wait for the analysis, and check the new last track.
- The last track has no values: find the highest voice with values (check the summaries from the last track downwards). Export only the voices up to it, and propose to remove the empty tracks (`set_linked_track_count` with the number of voices used).

Tell the user the number of voices used.

## Check the partials with the user

Show the user the number of voices used and the frequency range, and ask them to check the partials on the spectrogram. Adapt the analysis if needed:

- Analysis parameters: `set_track_parameters` on one linked track (the parameters are shared, and the analysis runs again).
  - Too many weak partials: lower `"amplitudethreshold"`.
  - Too many short partials: raise `"smoothingminimumpartialduration"`.
  - Low partials not separated: a longer `"windowduration"`.
- Hide the weak frames without a new analysis: `set_track_properties` with the identifiers of all the linked tracks in `tracks` and `"extraThresholds": [null, null, -60]` (the third extra value is the amplitude in dB). An empty array removes the thresholds.

After a new analysis, [adjust the number of linked tracks](#adjust-the-number-of-linked-tracks) again. Continue only when the user accepts the partials.

## Save the partials as CSV files

Call `save_track_results` with:

- the identifiers of the linked tracks up to the highest voice used (not the group: it would also export the spectrogram);
- `format` `"csv"`, with the default header and separator;
- `applyExtraThresholds` true if the user set extra thresholds, false otherwise. The frames below the thresholds are removed.

Partiels writes one file per track in a new directory of its temporary directory, outside the working directory of the agent, and returns the directory and the paths of the files. Read them with the permission asked before the analysis. Do not convert large results by hand (`get_track_results_raw`) when a script can run.

Without the MCP server, the user exports the linked tracks from Partiels (*File → Export...*, CSV format) into an empty directory.
