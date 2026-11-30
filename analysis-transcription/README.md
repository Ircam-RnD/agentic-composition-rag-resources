This collection gathers the workflows that turn audio analyses into scores or notation in a broad sense: data to visualize or to synthesize (partials, chords, notes, markers), converted for a target application (OpenMusic, MuseScore, and later Pd, Max...). See the [main README](../README.md) for the layout of a collection.

## Architecture

A workflow is a chain of three steps, one document per step, so that an analysis is described once and reused by every target application:

```text
documents/
  Overview of the analysis transcription workflows.md   # entry point: goals -> chains of documents, rules, terms
  Analyses/        # run and check an analysis, read or save its results (Partiels)
    scripts/       #   snap_markers.py (synchronization), drums_to_beats.py (beats and bars)
  Conversions/     # application-independent formulas: pitch, amplitude, rhythm
  Applications/    # one directory per target application, with its scripts
    OpenMusic/     #   LISP lists, CHORD-SEQ, scripts/partiels_csv_to_lisp.py
    MusicXML/      #   scores for MuseScore, Dorico, Sibelius, Finale, scripts/partiels_csv_to_musicxml.py
```

| Analysis | Conversion | Application |
|---|---|---|
| Inharmonic partials | script of the application | OpenMusic (lists, CHORD-SEQ) |
| Partials of chords and single notes | notes and rhythms (in the script) | MusicXML (MuseScore...) |
| Marker synchronization (script) | | Partiels (in place) |
| Beats and bars from the MT3 drum hits (script) | | Partiels (new track), MusicXML (`--beats`) |

## Adding a workflow

- New analysis (notes, pitch, onsets...): a document in `Analyses/` that ends with the format of the results (rows, units, breaks) and links to its next steps.
- New target (Pd, Max, MIDI...): a directory in `Applications/` with its document and its scripts in `scripts/`; reuse the formulas of `Conversions/` instead of repeating them. Prefer a script that writes a file the user opens to writing through the MCP server of the application (the MCP server of MuseScore proved unreliable for writing scores).
- Add the chain to *Choose a workflow by goal* in the overview, remove the target from *Export to Pd, Max, or MIDI*, and add judged queries.

## Writing for local models

The documents must be usable by small local models (Qwen 9B to 27B): short imperative sentences, one action per line, explicit tool names and values, a *Previous step* / *Next step* line at the top of each document, and sections under 1200 characters.

The scripts were tested with CSV files written in the format of the CSV export of Partiels (generic and specific headers, comma and tab separators, several channels, breaks), and the MusicXML files were imported in MuseScore 4 (4/4, 3/4, and 6/8, quarter tones, ties across the barlines). Run a script with `--help` for its options.
