# Agentic AI RAG Resources

The database containing RAG resources for the agentic AI subgroup

One of the main challenges of the agentic AI subgroup is to provide the model with the knowledge it needs (how to use the applications, which workflows to apply, which analyses or objects fit a musical intention) without injecting all of it into its context. Resources are indexed by a RAG engine and retrieved on demand by the model with `search_docs` and `load_docs` (see [Specifications/Resource Management](https://github.com/Ircam-RnD/agentic-composition-docs/blob/main/specifications/ResourceManagement.md)).

This repository gathers the shared **collections** of [Sake](https://ircam-rnd.github.io/sake/), the documentation server that indexes them: Sake installs its releases as its *online collections*. The [manual of Sake](https://ircam-rnd.github.io/sake/manual/#6-creating-a-collection) explains how to create a collection: its format (`collection.json`, `documents`, `queries.json`), how to write the documents for the search, the images, the links, the scripts, the judged queries, and how to test it. This README only gives the conventions of this repository.

## Organization

- One directory per collection (a software, a practice, a workflow) at the root of the repository, named after the identifier of the collection (for instance `analysis-transcription`).
- A collection can have a `README.md` next to its `collection.json`, with notes for its contributors (it is not indexed).
- Documentation that an application already exposes through its MCP server (for instance the Partiels manual) does not need to be copied here: Sake reads it from the application as a collection of its own (`partiels-app` for Partiels). Do not use this identifier here: Sake would ignore the collection of the application.
- A collection of this repository replaces the collection of Sake with the same identifier: use `sake-collections` only to publish a newer version of the collection shipped with Sake, *Creating Sake Collections*.

## Collections

| Collection | Identifier | Content |
|---|---|---|
| [Analysis Transcription](analysis-transcription) | `analysis-transcription` | Workflows that turn audio analyses into scores, lists, or synthesis data, in three steps (analysis in Partiels, conversion, target application): the inharmonic partials of a sound as LISP lists or a CHORD-SEQ for OpenMusic (with a CSV to LISP script), the partials of chords and notes as spectral chords in a MusicXML score (with a CSV to MusicXML script), the synchronization of marker tracks on the transients, and beat and bar markers created from the drum hits of MT3 (with scripts). |

## Contributing resources

To add resources, add your Markdown files to an existing collection, or create a new collection directory at the root of the repository ([manual of Sake](https://ircam-rnd.github.io/sake/manual/#6-creating-a-collection)), and add it to the table of the [collections](#collections). Then test the whole repository, where all the judged queries of all the collections must succeed, and open a pull request with the report:

```sh
sake-cli eval path/to/agentic-composition-rag-resources            # all collections
sake-cli eval path/to/agentic-composition-rag-resources --collections analysis-transcription
```

An agent connected to Sake (for instance Claude Code or Claude Desktop) can do it for you: Sake ships the *Creating Sake Collections* collection, enabled at its first launch, which explains to the models how to gather the sources, write the documents and the judged queries, evaluate them with `sake-cli eval`, and open a pull request on this repository. Ask the agent, for instance, *"Create a Sake collection from these notes, test it, and publish it"*; it asks you before downloading the models, pushing, or opening the pull request.

Scripts are reviewed like the documents before a release: no network access or deletion that the document does not explain, and the arguments read from the command line.

If you are not familiar with Git, you can upload your documents to this [shared folder](https://nubo.ircam.fr/index.php/s/82Sc3dRHis2snez) and/or contact Pierre Guillot directly.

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
