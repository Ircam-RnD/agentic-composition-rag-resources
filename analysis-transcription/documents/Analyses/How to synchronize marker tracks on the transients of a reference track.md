# How to synchronize marker tracks on the transients of a reference track?
Keywords: Synchronization, Realignment, Snap, Markers, Label Tracks, Transient Detection, Onset, Reference Track, Latency, MT3, Drum Transcription, Percussion Detection, Beat This, Beat Detection, Tempo Detection, Beats, Partiels

Move the markers of one or more tracks onto the closest markers of a reference track in Partiels, with a script. The reference is usually a transient detection (the real attacks). The tracks to synchronize are usually a percussion transcription (MT3 - drums), a beat tracker (Beat This! - Beats), or a tempo detection (Beat Detection - Beat Marker), whose markers are often a few tens of milliseconds early or late. Only the times change: durations, labels, and extra values are kept.

Next step for the drums: [create beat and bar markers from the drum hits](How%20to%20create%20beat%20and%20bar%20markers%20from%20the%20drum%20hits.md).

## Identify the tracks to synchronize and the reference track

1. Get the tracks with `get_document_state`. Ask the user which tracks to synchronize and which track is the reference: never guess.
2. Check with `get_track_properties` (`"type"`) that all these tracks are label tracks (markers).
3. Check the `"extraThresholds"` of the reference track (see [hidden markers](#hidden-markers-of-the-transient-detection)).
4. Ask for the permission to read the files of Partiels and to run the script.

## Hidden markers of the transient detection

A transient detection often shows fewer markers in Partiels than its raw results contain. Its `"extraThresholds"` (for instance on the `"energy"` extra value) hide the weak markers, but the raw results keep them. Save the reference with `applyExtraThresholds` true to keep only the visible markers, and compare the counts of `get_track_results_summary` with and without the thresholds.

## Read the results of the tracks

1. `get_track_results_summary` gives the number of markers of each channel.
2. Save each track with its own `save_track_results` call, `format` `"csv"`: the reference with `applyExtraThresholds` true, a track to synchronize with `applyExtraThresholds` false (its hidden markers must not be lost).
3. Each row is `time,duration,label,extraValues...` in seconds. Channels are separated by an empty line.
4. The script pairs the channels by index (channel 0 with channel 0). A reference with one channel is used for all the channels. A reference with fewer channels: ask the user which channel to use (`--reference-channel`).

## Pair the markers with the reference markers

1. Measure the offsets with [the snap script](scripts/snap_markers.py) `snap_markers.py` (Python 3, standard library only), without `--tolerance`:

```sh
python3 snap_markers.py --reference /path/to/transients.csv /path/to/drums.csv
```

2. The script prints, for each channel, the median offset (the latency, for instance MT3 markers 30 to 60 ms late), a histogram in steps of 20 ms, and a proposed tolerance. Show them to the user, who chooses the tolerance. Never use a default tolerance.
3. The latency is compensated before the snap, so the tolerance is a small distance around the corrected time (20 to 40 ms). Without the compensation, a late marker is snapped onto the next attack (the second stroke of a flam). `--latency 0` disables it.
4. Snap the markers with the chosen tolerance and [mode](#choose-the-snap-mode-for-percussion-or-beats):

```sh
python3 snap_markers.py --reference /path/to/transients.csv /path/to/drums.csv --tolerance 0.03 --output /path/to/drums-synchronized.csv
```

## Choose the snap mode for percussion or beats

The mode decides what happens to several markers snapped onto the same reference marker:

- `--mode hits` (percussion, notes, default): drop the exact duplicates (same time, label, and extra values). Different labels are kept (simultaneous hits).
- `--mode beats` (beats, tempo): keep only the nearest marker on the reference marker and leave the others at their time. No beat is lost, so the numbering and the downbeats are kept.

## Write the synchronized markers into the track

1. Offer to keep the original results first (`save_track_results` in a CSV file): they are stored nowhere else, except in the undo history of Partiels.
2. Send the content of the output file to `set_track_results_raw`: it is already in its format (`time,duration,"label",extraValues...`, channels separated by an empty line). Without `timeRange`, all the results are replaced. Large results can be sent in several calls, each with a `timeRange` that contains its rows.
3. Check with `get_track_results_summary`: the number of markers of each channel is the original number minus the dropped duplicates, and the statistics of the extra values (downbeats, percussion keys) are unchanged.
4. Tell the user the summary of the script for each channel: latency, markers snapped, unchanged, and dropped.
