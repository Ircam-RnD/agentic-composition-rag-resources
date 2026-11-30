# How to convert partials into notes and rhythms?
Keywords: Frequency to MIDI, Hz to Note, Pitch, Midicents, Quarter Tones, Microtones, Decibels, Velocity, Quantization, Rhythm, Tempo, BPM, Meter, Time Signature, Staves, Notation

Formulas that turn analysis results (frequencies in Hz, amplitudes, times in seconds) into notes and rhythms for a score. The scripts of the [MusicXML export](../Applications/MusicXML/How%20to%20export%20chords%20into%20a%20MusicXML%20score.md) and of the [OpenMusic export](../Applications/OpenMusic/How%20to%20export%20partials%20into%20OpenMusic%20as%20LISP%20lists.md) apply them by themselves: use the formulas to explain or check their results, or when no script can run.

## Convert the frequencies into MIDI notes

- Semitones: MIDI = round(69 + 12 × log2(f / 440)).
- Quarter tones: MIDI = round(2 × (69 + 12 × log2(f / 440))) / 2. Keep the half values (60.5).
- Midicents (OpenMusic): round(6900 + 1200 × log2(f / 440)). 6900 is A4 at 440 Hz, 100 midicents is a semitone.
- Merge the partials of a chord that round to the same note. Sort the notes from low to high.

## Convert the amplitudes into decibels and velocities

- Decibels: dB = 20 × log10(a), for a linear amplitude a.
- Velocity (1 to 127): velocity = round(127 × (1 + dB / 60)), limited to 1-127. The peak amplitude of the note is used: -60 dB gives 1, 0 dB gives 127.

## Split the notes between the staves

- Two-staff piano part: the notes below middle C (MIDI 60) on the bass staff, the others on the treble staff.
- Notes above C7 (MIDI 96) or below A0 (MIDI 21) are hard to read: report them to the user, who can transpose them by octaves, use an octave sign, or remove them.

## Estimate the tempo and the meter

- Tempo: BPM = 60 / the median interval between consecutive beats (in seconds).
- The intervals vary by 10 % or more: the tempo is not stable. Tell the user and ask whether to add tempo changes.
- Meter: the number of beats between two downbeats.
- Without a beat track: ask the user for the tempo and the meter. Otherwise use 60 BPM: one beat per second gives a proportional notation of the times of the sound.

## Quantize the onsets and the durations of the chords

The rhythm of the chords is quantized on a grid, so that the chords fall on the beats and their durations become note values.

1. Choose the grid (eighth notes by default): grid step = 60 / BPM / 2 seconds for eighth notes.
2. For each chord: onset in steps = round(onset / grid step), length in steps = round(duration / grid step). When the tempo drifts, use the times of the beats instead of a uniform grid.
3. Length to note value, with eighth-note steps: 1 eighth, 2 quarter, 3 dotted quarter, 4 half, 6 dotted half, 8 whole. Fill the rest of the bar with rests.
4. Quarter tones in MusicXML: the alteration is 0.5 (quarter sharp) or -0.5 (quarter flat).
5. Bar number = onset in steps // steps per bar. A chord must not cross a barline: shorten it or tie it.
6. List the chords whose length is half way between two values, and ask the user.
