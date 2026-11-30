# Agentic AI RAG Resources

The database containing RAG resources for the agentic AI subgroup

## Creating resources

One of the main challenges of the agentic AI subgroup is to provide the model with the knowledge it needs (how to use the applications, which workflows to apply, which analyses or objects fit a musical intention) without injecting all of it into its context. Resources are indexed by a RAG engine and retrieved on demand by the model with `search_docs` and `load_docs` (see [Specifications/Resource Management](https://github.com/Ircam-RnD/agentic-composition-docs/blob/main/specifications/ResourceManagement.md)).

Resource quality directly determines retrieval quality. Resources should be written in Markdown and should:
- Focus on information that is useful for the model's tasks.
- Use descriptive headings: the heading path is indexed with the content, and a section is often found through its heading.
- Keep sections short and self-contained (in the reference implementation, chunks are limited to 1200 characters).
- Write short, direct sentences (imperative, one fact per bullet), with commands and examples to copy: small local models (for instance Qwen 3.5 9B) follow them better than long explanations.
- Use the terms users are likely to employ in their requests, including synonyms and keywords.
- Avoid splitting definitions, procedures, or lists across sections.
- Give every image a descriptive alternative text, and describe in the text what the model must know from the image (see [Images](#images)).

## Organization

The repository is organized in **collections**: one directory per subject (a software, a practice, a workflow) at the root of the repository. Collections are the unit that users enable or disable in [Sake](https://github.com/Ircam-RnD/agentic-composition-docs/blob/main/specifications/Sake.md), the documentation server that indexes this repository.

```text
analysis-transcription/
  collection.json       # required: identifies the collection
  queries.json          # optional: judged queries used to evaluate retrieval
  README.md             # optional: notes for the contributors (not indexed)
  documents/            # required: what Sake indexes and serves
    *.md                # documents (subdirectories are allowed)
    images/, sounds/... # optional: media files of the documents
    scripts/            # optional: Python and shell scripts for the agents
<collection>/           # for instance spectral-analysis, orchestration
```

`collection.json`:

```json
{
  "id": "analysis-transcription",
  "title": "Analysis Transcription",
  "description": "One sentence displayed to the user in Sake.",
  "authors": ["Name - Organization <name@example.com>"]
}
```

- `id` is a unique slug (lowercase letters and digits separated by single dashes, for instance `spectral-analysis`), `title` is the name shown to the user and to the model, and `description` and `authors` (a list of strings, one per author) are optional and shown in the tooltip of the collection. Name the directory of the collection after its identifier.
- A directory is a collection if it contains a `collection.json` file. Sake finds the collections at any depth, but this repository keeps them at its root. Do not put a collection in another collection: its `collection.json` file would be ignored.
- A collection whose `collection.json` is not valid, or whose identifier is already used, is ignored (Sake reports it).
- Only the files of the `documents` directory are indexed and served: the other files of the collection (`README.md`, license, tools of the contributors) are ignored, and a collection without `documents` directory is ignored (Sake reports it). Every `.md` file of `documents` is a document, whose name is its relative path in `documents` without extension, so name files descriptively (for instance `Analysis Workflows.md`).
- Documentation that an application already exposes through its MCP server (for instance the Partiels manual) does not need to be copied here: Sake reads it from the application as a collection of its own (`partiels-app` for Partiels), independent of the collections of this repository. Do not use the identifier of the collection of an MCP server in this repository: Sake would ignore the collection of the server.
- Sake ships a collection of its own, *Creating Sake Collections* (`sake-collections`), which explains how to create, test, and publish a collection (see [Contributing resources](#contributing-resources)). A collection of this repository with the same identifier replaces it: use this identifier only to publish a newer version of that collection.

## Collections

| Collection | Identifier | Content |
|---|---|---|
| [Analysis Transcription](analysis-transcription) | `analysis-transcription` | Workflows that turn audio analyses into scores, lists, or synthesis data, in three steps (analysis in Partiels, conversion, target application): the inharmonic partials of a sound as LISP lists or a CHORD-SEQ for OpenMusic (with a CSV to LISP script), the partials of chords and notes as spectral chords in a MusicXML score (with a CSV to MusicXML script), the synchronization of marker tracks on the transients, and beat and bar markers created from the drum hits of MT3 (with scripts). |

## Images

Documents can include images (diagrams, screenshots, scores) with the usual Markdown syntax: `![Window size parameter of the spectrogram](images/window-size.png)`.

- Put the images in the `documents` directory (for instance in `documents/images`) and reference them with a path relative to the document. A path that leaves the `documents` directory (`../`) is ignored.
- Use PNG, JPEG, WebP, or GIF files, and keep them small (screenshots cropped to what matters): Sake reduces the images that it sends to the model to 1568 pixels on their longest side.
- Images from the internet (`https://...`) are not downloaded, since Sake works offline: they remain simple links.
- An image that cannot be used (missing file, unsupported format, path outside the `documents` directory) is replaced by its alternative text, and `sake-cli search` and `sake-cli eval` report it as a warning.

## Links

Documents can link to the other documents of the collection, to their sections, and to the media files and the scripts of the collection with a path relative to the document: `[the export](Export.md)`, `[CSV export](Export.md#export-the-results-to-a-csv-file)`, `[the section](#window-size)`, `[listen](sounds/example.wav)`, or `[the conversion script](scripts/convert.py)`.

- The search only uses the text of a link and its optional title, not its destination.
- Sake replaces these links with the URIs of the resources (`sake://transcription/Export#export-the-results-to-a-csv-file`), so that the model can load the linked document or section (with its subsections) with `load_docs`. The anchor of a section is the anchor that GitHub gives to its heading: the heading in lowercase, without its punctuation, with a dash in place of each space (`## Load & Save` becomes `#load--save`), followed by `-1`, `-2`... when an earlier heading of the document has the same anchor. A link thus designates the same section on GitHub and in Sake.
- The supported media files are the images (PNG, JPEG, WebP, GIF) and the sounds (WAV, AIFF, FLAC, MP3, Ogg, M4A), and the scripts are the Python (`.py`) and shell (`.sh`, `.bash`, `.zsh`) files (see [Scripts](#scripts)).
- Links to the internet (`https://...`, `mailto:...`) are kept as they are.
- A link that cannot be resolved (missing file, file that is not a document, a media file, or a script, path outside the `documents` directory, including the `README.md` of the collection and the documents of other collections, anchor that matches no heading of the document) only keeps its text, and `sake-cli search` and `sake-cli eval` report it as a warning.
- The search only uses the alternative text of an image and its optional title (`![alternative text](images/window-size.png "title")`), not the image itself. Write an alternative text that says what the image shows, and describe in the text what the model must know: models receive the images only when they ask for them (`load_docs` with `images`), and many local models cannot read images. See the [Sake specification](https://github.com/Ircam-RnD/agentic-composition-docs/blob/main/specifications/Sake.md#45-images).

## Scripts

A collection can share Python (`.py`) and shell (`.sh`, `.bash`, `.zsh`) scripts that the agents read or run, for instance a script that converts the results of an analysis.

- Put the scripts in the `documents` directory (for instance in `documents/scripts`) and link to them from the document that explains them: what they do, their arguments, and what they need (Python packages, commands). The scripts themselves are not searched: the model finds them through these documents.
- When `load_docs` returns a document that links to scripts, it gives their URIs and their local files: the agent reads a script with `load_docs`, or runs its local file when it can run commands (with the permissions of its client, which usually asks the user). Sake never runs a script.
- Scripts are reviewed like the documents before a release: no network access or deletion that the document does not explain, and the arguments read from the command line. See the [Sake specification](https://github.com/Ircam-RnD/agentic-composition-docs/blob/main/specifications/Sake.md#46-scripts).

## Contributing resources

To add resources, add your Markdown files to an existing collection, or create a new collection directory with a `collection.json` file at the root of the repository, and add it to the table of the [collections](#collections).

An agent connected to Sake (for instance Claude Code or Claude Desktop) can do it for you: Sake ships the *Creating Sake Collections* collection, enabled at its first launch, which explains to the models how to gather the sources, write the documents and the judged queries, evaluate them with `sake-cli eval`, and open a pull request on this repository. Ask the agent, for instance, *"Create a Sake collection from these notes, test it, and publish it"*; it asks you before downloading the models, pushing, or opening the pull request.

If you are not familiar with Git, you can upload your documents to this [shared folder](https://nubo.ircam.fr/index.php/s/82Sc3dRHis2snez) and/or contact Pierre Guillot directly.

## Judged queries

Each collection can include a `queries.json` file with representative user queries and the sections that should be found. Sake evaluates them and reports, for each query, the rank, the reranker score, and the vector distance of the expected sections, and where they were lost if they are not returned. This shows whether a document is found, and helps calibrate the retrieval thresholds.

```json
{
  "queries": [
    {
      "query": "How do I change the window size of a spectrogram?",
      "relevant": [
        {"document": "How to configure a Fourier transform spectrogram", "section": "Window Size"}
      ],
      "notRelevant": [
        {"document": "Graphical Workflows"}
      ],
      "maxRank": 3
    },
    {
      "query": "What is the weather like in Paris?",
      "relevant": []
    }
  ]
}
```

- `document` is the document name (relative path without extension, with `/` between directories). `section` is optional and matches the last headings of a section, as whole headings (for instance `Window Size` matches `Parameters > Window Size`, but `Size` does not).
- A reference belongs to the collection of the `queries.json` file, unless it has a `collection` field with the identifier of another collection, for instance `{"collection": "spectral-analysis", "document": "Fourier Transform", "section": "Window Size"}` in the queries of the transcription.
- A query whose reference matches no section (for instance a misspelled document) is reported as invalid.
- A query succeeds when a relevant section is ranked at or before `maxRank` (default `5`) and no `notRelevant` section is ranked before it.
- A query with an empty `relevant` list checks that nothing is returned for an unrelated request (it cannot have `notRelevant` sections).
- A query is reported as invalid when a reference matches no section, when `maxRank` exceeds the maximum number of results of the search (10 by default), or when a section is both relevant and not relevant.
- Write queries the way users would phrase them, including in French, and add a few queries per document.

## Releases

Sake does not read the `main` branch: it installs the **releases** of this repository (its *online collections*), like software updates, and keeps them for offline use. Changes merged into `main` reach users only when a release is published.

- Releases are GitHub releases tagged with a semantic version: `vMAJOR.MINOR.PATCH`.
  - `MAJOR`: change of the format (layout, `collection.json`, `queries.json`). Sake only installs the major versions it supports.
  - `MINOR`: new collections or documents.
  - `PATCH`: corrections of existing documents.
- Pre-releases (for instance `v1.3.0-beta.1`, marked as *pre-release* on GitHub) are only installed by users who enabled *Include Pre-releases* in the *Online Collections* menu of Sake (the gear icon of its collections). Use them to test new documents with a few users.
- Before publishing a release, run the evaluation of the judged queries (`sake-cli eval`) and check that the results did not degrade.

## Examples and testing

Examples of Markdown resource files for Partiels are available in the Partiels repository:
- [Analysis Workflows](https://github.com/Ircam-Partiels/Partiels/blob/dev/neuralyzer-rc1/BinaryData/Neuralyzer/Tutorials/Analysis%20Workflows.md)
- [Graphical Workflows](https://github.com/Ircam-Partiels/Partiels/blob/dev/neuralyzer-rc1/BinaryData/Neuralyzer/Tutorials/Graphical%20Workflows.md)
- [Technical Workflows](https://github.com/Ircam-Partiels/Partiels/blob/dev/neuralyzer-rc1/BinaryData/Neuralyzer/Tutorials/Technical%20Workflows.md)
- [FFT](https://github.com/Ircam-Partiels/Partiels/blob/dev/neuralyzer-rc1/BinaryData/Neuralyzer/Tutorials/How%20to%20configure%20a%20Fourier%20transform%20spectrogram.md)

With Partiels, resources can be tested without modifying the application: add Markdown files to the `Context` directory (revealed from the agent settings), click the reload button, and check what `search_docs` returns for representative queries. You can try this feature with the [latest development version](https://github.com/orgs/Ircam-Partiels/discussions/348).

With Sake, add a collection directory of your local clone (a directory with a `collection.json` file and a `documents` directory) as a local collection, with the `+` icon of the collections, to test its documents before publishing them (it replaces the collection of the installed release with the same identifier, and Sake indexes it again when you save a file; *Dereference the Local Collection*, in the menu of its row, removes it from Sake without deleting its files, and a directory that no longer gives a collection, for instance once moved, stays in the list with a button that dereferences it). Use *Test Queries…* to inspect the scores of a query, *Evaluate Collections…* to evaluate the judged queries of a collection (with the collections that its queries reference), or run the evaluation from the command line, which also accepts the whole clone:

```sh
sake-cli eval path/to/agentic-composition-rag-resources            # all collections
sake-cli eval path/to/agentic-composition-rag-resources --collections analysis-transcription
sake-cli search "How do I convert a frequency into a MIDI note?" --source path/to/agentic-composition-rag-resources --content
```

- `eval` prints a Markdown report (or JSON with `--format json`, in a file with `--output`): for each query, the rank, the score, and the distance of the expected section, and for the failed queries the stage where the section was lost and the sections returned instead. Its exit code is 1 if a query fails or is invalid.
- `search` lists the results and the discarded candidates of a query, with their scores (`--content` also shows the text of the chunks). Use it to understand why a section is not found: a section discarded because of its distance is not similar enough to the query (try the words of the users in the headings and the text), a section discarded because of its score is similar but judged not relevant by the reranker.
- `sake-cli serve --source path/to/agentic-composition-rag-resources` serves your local clone to the MCP clients (at `http://127.0.0.1:3940/mcp`, or through `sake-cli mcp` for the stdio clients) without the application, so that you can try your documents in a conversation with a model before publishing them.
- The models are the default models of Sake (installed in its `Models` directory), with the thresholds calibrated for them (see the [Sake specification](https://github.com/Ircam-RnD/agentic-composition-docs/blob/main/specifications/Sake.md#52-retrieval-parameters)).