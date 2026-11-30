# How to analyze the partials of chords and single notes?
Keywords: Chord Partial, Harmonic Partial, Spectral Chords, Spectral Music, Spectralism, Partials, Spectrum, Chord Generation, Chord Regions, Transients, Pitch, Fundamental, PM2, Partiels

Extract the partials of each chord or note of a sound with Partiels: one set of partials per time region (chord region). The result is used to write spectral chords: one chord per sound event, the notes being the partials. Requires the MCP server of Partiels with the Ircam Vamp Plugins.

Next step: [export the chords into a MusicXML score](../Applications/MusicXML/How%20to%20export%20chords%20into%20a%20MusicXML%20score.md).

## Ask the user before the chord partial analysis

- The nature of the sound (instrument, voice, chord, bell, noise), when the file name and the metadata give no hint.
- N, the maximum number of partials per chord (typically 8 to 16).
- The questions of the score: pitch precision, tempo and meter, staves, path of the file (see [the MusicXML export](../Applications/MusicXML/How%20to%20export%20chords%20into%20a%20MusicXML%20score.md#ask-the-user-before-the-musicxml-export)).

## Choose between Chord Partial and Harmonic Partial

- Real chord, cluster, or inharmonic sound (bell, gong, piano resonance, percussion): Chord Partial. It needs a marker track with the chord regions.
- Single pitched note (bass, voice, string): Harmonic Partial. It needs a pitch track. Its partials are a harmonic series (integer multiples of the fundamental).
- Unsure: run Chord Partial first. If the partials of every region are almost integer multiples of the lowest one, the sound is a single harmonic note.

A harmonic series is a valid spectral chord: tell the user, and ask whether they want the spectrum as a chord or only the fundamental as a note.

## Prepare the group and the spectrogram

1. Get the audio file with `get_document_state` (`audioFileLayout`), then its duration, sample rate, and channels with `get_audio_file_info`.
2. Use a group that contains a frequency spectrogram. If none exists, create a group with a Fast Fourier Transform - Spectrogram track `{"identifier": "ircamsvp:supervpspectrogramfft", "feature": "spectrogram"}`.
3. Create all the next tracks in this group.

## Detect the chord regions with the transients

Each chord is a time region of the sound.

1. Sound events with attacks (plucked, struck, or played notes): create a Transient Detection - Marker track `{"identifier": "ircamsvp:supervptransientdetection", "feature": "transientinfo"}`. Each marker starts a chord.
2. `get_track_results_summary` (with `waitSeconds`) gives the number of chords. `get_track_results_raw` gives the onsets and durations.
3. No clear attacks (sustained or slowly evolving sound): ask the user for the regions, and write the markers with `set_track_results_raw`.

## Create the Chord Partial tracks

1. Create one Chord Partial track `{"identifier": "ircampm2:pm2chordpartialtracking", "feature": "frequency"}` with `linkedTrackCount` = N and a `name`. The N linked tracks are created together, the first one being the lowest partial. Do not create the others.
2. Set the marker track as the input of one linked track only (`set_track_inputs`, `"receiverInputIdentifier": "frequency"`). The other linked tracks follow.
3. Set the parameter `"useregionsduration"` to `1`: the durations of the markers define the chord regions.

## Create the Harmonic Partial tracks for a single note

1. Create a pitch track if none exists: Crepe `{"identifier": "ircamcrepe:crepe", "feature": "pitch"}` for a monophonic sound, or another pitch plugin suited to the instrument (pitched percussion for piano or guitar). Hide it.
2. Create one Harmonic Partial track `{"identifier": "ircampm2:pm2harmonicpartialtracking", "feature": "frequency"}` with `linkedTrackCount` = N.
3. Set the pitch track as the input of one linked track only (`"receiverInputIdentifier": "frequency"`).

## Add a beat analysis and an instrument check

Optional analyses that help to write the score:

- Beats: Beat Detection `{"identifier": "ircambeat:ircambeatdetection", "feature": "beatmarker"}`. The labels give the bar and the beat (`1.1`, `1.2`...), and the downbeat extra value marks the start of the bars. They give [the tempo and the meter](../Conversions/How%20to%20convert%20partials%20into%20notes%20and%20rhythms.md#estimate-the-tempo-and-the-meter). With drums, [the beats from the drum hits](How%20to%20create%20beat%20and%20bar%20markers%20from%20the%20drum%20hits.md) are often more reliable.
- Instrument check: the MT3 note transcription (CrispASR Notes) labels the notes with a General MIDI program (128 is percussion). It tells whether a high partial is a harmonic or another instrument (a celesta over a bass).

Wait for all the analyses (`waitSeconds`) and check that every track has results.

## Check the number of chords

Call `get_track_results_summary` before the raw results: the raw results are limited to 20 unless `allowLargeOutput` is true.

- A Chord Partial track gives one value then one break per region: `breakCount` is the number of chords, and the number of results is twice the number of chords.
- The number of chords differs from the number of markers: fix the markers first.
- The minimum and maximum of the first and last partials give the frequency range: check that it is plausible for the instrument.

## Check the partials of each chord

Read the frequencies of all the linked tracks (raw results, `applyExtraThresholds` false). For each chord, compute the ratios of the partials to the lowest one.

- Ratios close to integers (1, 2, 3, 4...): harmonic sound.
- Irregular ratios: real chord, cluster, or inharmonic sound. The partials are the notes.
- Outlier partial (more than an octave above its neighbours, or a jump of several octaves): another sound, noise, or a real high instrument. Check the spectrogram or the instrument analysis before deleting it.
- Weak partial: an amplitude below about -60 dB (an extra column of the results) is often noise.

## Tune the parameters of the partial analysis

Set the parameters on one linked track with `set_track_parameters`: they are shared by all the linked tracks.

- Window: `"windowduration"` in milliseconds, or its alias `"windowsize"` in samples (never both). A longer window separates the low partials better but blurs the time.
- Amplitude: `"amplitudethreshold"` (the maximum attenuation in dB) ignores or keeps the weak partials.
- Number of partials: `set_linked_track_count` adds or removes linked tracks.
- Regions: fix false or missing attacks with the parameters of the transient detection, its `"energy"` extra threshold (`extraThresholds`), or by editing the markers with `set_track_results_raw`.
- `erase_track_results` recomputes a track whose results look stale.

## Save the chord partials as CSV files

1. Ask the user to check the chords on the spectrogram, with the number of chords and the frequency range. Continue when the user accepts them.
2. Save the linked tracks of the partials with `save_track_results`: their identifiers (not the group, not the marker track), `format` `"csv"`, `applyExtraThresholds` false. Partiels returns a new directory with one file per track.
3. Save the beat track, if it exists, in a separate `save_track_results` call: its file must not be in the directory of the partials.
4. Read the files with the permission asked before the analysis, and [convert them into a MusicXML score](../Applications/MusicXML/How%20to%20export%20chords%20into%20a%20MusicXML%20score.md).
