# How to create beat and bar markers from the drum hits?
Keywords: Beats, Bars, Measures, Downbeat, Tempo, BPM, Pulse, Beat Tracking, Beat Markers, Meter, Time Signature, MT3, Drums, Percussion, Beat This, Beat Detection, Partiels

Create a marker track of beats labelled `bar.beat` from the drum hits of MT3, with a script. Use it when the tempo analyses of Partiels (Beat This!, Beat Detection) are not reliable: double tempo, bars of one beat, drifting beats. The script finds the regular pulse of the drums, groups the pulses into beats, and places each beat on a drum hit (a transient).

Previous step: [synchronize the drum hits on the transients](How%20to%20synchronize%20marker%20tracks%20on%20the%20transients%20of%20a%20reference%20track.md). Next step: the beats give the tempo, the meter, and bar 1 of [the MusicXML score](../Applications/MusicXML/How%20to%20export%20chords%20into%20a%20MusicXML%20score.md) (`--beats`).

## Ask the user before the beat analysis

- The approximate tempo, or which level is the beat (quarter notes or eighth notes), when the user knows it.
- The meter: the number of beats per bar (4 by default).
- The permission to read the files of Partiels and to run the script.

## Prepare the drum hits

1. Create an MT3 - drums track `{"identifier": "ircammt3:mt3", "feature": "drums"}` if none exists. Its first extra value is the General MIDI percussion key (36 kick, 38 snare, 42 hi-hat).
2. Synchronize the drum hits on a transient detection first (see the previous step): the beats are placed on the drum hits.
3. Save the drum track with `save_track_results` (`format` `"csv"`, `applyExtraThresholds` false). All its channels are merged.
4. Save a beat track of Beat This! or Beat Detection, if it exists, in a separate call: it aligns the bars and is compared with the result.
5. Get the duration of the audio file with `get_audio_file_info`: no beat after the end.

## Run the beat script

Run [the beat script](scripts/drums_to_beats.py) `drums_to_beats.py` (Python 3, standard library only):

```sh
python3 drums_to_beats.py /path/to/drums.csv --reference /path/to/beat-this.csv --end 49.94 --output /path/to/beats.csv
```

The output file contains one row per beat, `time,0,"bar.beat",downbeat`, in the format of `set_track_results_raw`. The extra value downbeat is 1 on beat 1 of a bar and 0 otherwise, as in Beat Detection. The beats before the first downbeat are a pickup in bar 0 (`0.4`). The summary is printed on the error output.

## How the beat script finds the beats

1. Pulse: the period between 0.1 and 0.5 s that best fits the drum hits, in windows of 6 s. Kick, snare, toms, and congas weigh 1, hi-hat and ride 0.5, cymbals, tambourine, and shakers 0.25.
2. Beat: N pulses. N is `--pulses-per-beat`, else the N that gives the tempo closest to `--tempo`, else the N that gives a tempo between 70 and 140 BPM.
3. Phase: the beats fall on the pulses with the most kicks and snares.
4. Tracking: each beat is placed on the heaviest drum hit near its predicted time. Without a hit, it stays at the predicted time (interpolated). The beats follow small tempo changes (up to 10 %).
5. Bars: beat 1 follows the downbeats of `--reference`, else the kicks and crashes.

## Check the beats with the user

Tell the user the summary of the script:

- The tempo, the range of the beat intervals, and the number of interpolated beats.
- The coherence of the pulse by window: a window below 0.4 has a weak pulse (fills, breaks, free rhythm). Check its beats with the user.
- The comparison with the reference: its beats on these beats, and between them. Many reference beats between them means that the reference counts twice too fast.
- The other beat levels (tempo × 2, tempo ÷ 2).

The user wants another beat level: run the script again with `--pulses-per-beat` or `--tempo`. The bars start on the wrong beat: give `--reference`, or ask the user where bar 1 starts.

## Write the beats into a new marker track

1. Create an empty marker track in the group of the drums: New Track - markers `{"identifier": "partiels-vamp-plugins:partielsnewtrack", "feature": "markers"}`, with a `name` such as `MT3 - Beats`.
2. Send the content of the output file to `set_track_results_raw` without `timeRange`: it replaces the first marker of the new track. `--channels 2` repeats the beats in two channels. If Partiels refuses the extra value, run the script again with `--no-downbeat`.
3. Check the number of markers with `get_track_results_summary`, and ask the user to check the beats on the audio.

## Options of the beat script

| Option | Effect |
|---|---|
| `--output FILE` | file of the beat markers (standard output by default) |
| `--tempo BPM` | approximate tempo, to choose the beat level |
| `--pulses-per-beat N` | number of pulses per beat (4 for sixteenths, 2 for eighths) |
| `--meter N` | beats per bar (4 by default) |
| `--reference FILE` | beat track labelled `bar.beat` (Beat This!, Beat Detection): bar alignment and comparison |
| `--end S` | duration of the audio file in seconds |
| `--snap F` | tolerance to place a beat on a hit, as a fraction of the pulse (0.4 by default) |
| `--channels N` | number of channels of the output (1 by default) |
| `--no-downbeat` | no extra value downbeat (labels only) |
| `--key-column N` | column of the percussion key (3, the first extra value, by default) |

## Errors of the beat script

- *less than 8 drum hits*: the file is not the CSV file of an MT3 - drums track, or the sound has almost no drums.
- Beats twice too fast or too slow: run the script with `--pulses-per-beat` or `--tempo`.
- Many interpolated beats: the drums play few hits on the beats. Increase `--snap` (up to 0.45), or synchronize the drums on the transients first.
