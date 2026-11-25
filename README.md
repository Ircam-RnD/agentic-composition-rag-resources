# Agentic AI RAG Resources

The database containing RAG resources for the agentic AI subgroup

## Creating resources

One of the main challenges of the agentic AI subgroup is to provide the model with the knowledge it needs (how to use the applications, which workflows to apply, which analyses or objects fit a musical intention) without injecting all of it into its context. Resources are indexed by a RAG engine and retrieved on demand by the model with `search_docs` and `load_docs` (see [Specifications/Resource Management](https://github.com/Ircam-RnD/agentic-composition-docs/blob/main/specifications/ResourceManagement.md)).

Resource quality directly determines retrieval quality. Resources should be written in Markdown and should:
- Focus on information that is useful for the model's tasks.
- Use descriptive headings: the heading path is indexed with the content, and a section is often found through its heading.
- Keep sections short and self-contained (in the reference implementation, chunks are limited to 1200 characters).
- Use the terms users are likely to employ in their requests, including synonyms and keywords.
- Avoid splitting definitions, procedures, or lists across sections.

## Organization

The repository is organized in **collections**, one per software or per practice. Collections are the unit that users enable or disable in [Sake](https://github.com/Ircam-RnD/agentic-composition-docs/blob/main/specifications/Sake.md), the documentation server that indexes this repository.

```text
software/
  partiels/
    collection.json     # required: identifies the collection
    queries.json        # optional: judged queries used to evaluate retrieval
    *.md                # documents (subdirectories are allowed)
  bach/
practices/
  <practice>/           # for instance spectral-analysis, orchestration
```

`collection.json`:

```json
{
  "id": "partiels",
  "title": "Partiels",
  "kind": "software",
  "description": "One sentence displayed to the user in Sake."
}
```

- `id` is a unique slug, `title` is the name shown to the user and to the model, and `kind` is `software` (in `software/`) or `practice` (in `practices/`).
- Every `.md` file of the collection is indexed, except `README.md` files, which are meant for contributors. The document name is the relative path of the file without extension, so name files descriptively (for instance `Analysis Workflows.md`).
- Documentation that an application already exposes through its MCP server (for instance the Partiels manual) does not need to be copied here: Sake reads it from the application and adds it to the collection with the same `id`.

## Contributing resources

To add resources, add your Markdown files to an existing collection, or create a new collection directory with a `collection.json` file in `software/` or `practices/`.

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

- `document` is the document name (relative path without extension). `section` is optional and matches the last headings of a section (for instance `Window Size` matches `Parameters > Window Size`).
- A query succeeds when a relevant section is ranked at or before `maxRank` (default `5`) and no `notRelevant` section is ranked before it.
- A query with an empty `relevant` list checks that nothing is returned for an unrelated request.
- Write queries the way users would phrase them, including in French, and add a few queries per document.

## Releases

Sake does not read the `main` branch: it installs the **releases** of this repository, like software updates, and keeps them for offline use. Changes merged into `main` reach users only when a release is published.

- Releases are GitHub releases tagged with a semantic version: `vMAJOR.MINOR.PATCH`.
  - `MAJOR`: change of the format (layout, `collection.json`, `queries.json`). Sake only installs the major versions it supports.
  - `MINOR`: new collections or documents.
  - `PATCH`: corrections of existing documents.
- Pre-releases (for instance `v1.3.0-beta.1`, marked as *pre-release* on GitHub) are only installed by users who enabled *Include pre-releases* in Sake. Use them to test new documents with a few users.
- Before publishing a release, run the evaluation of the judged queries (`sake-cli eval`) and check that the results did not degrade.

## Examples and testing

Examples of Markdown resource files for Partiels are available in the Partiels repository:
- [Analysis Workflows](https://github.com/Ircam-Partiels/Partiels/blob/dev/neuralyzer-rc1/BinaryData/Neuralyzer/Tutorials/Analysis%20Workflows.md)
- [Graphical Workflows](https://github.com/Ircam-Partiels/Partiels/blob/dev/neuralyzer-rc1/BinaryData/Neuralyzer/Tutorials/Graphical%20Workflows.md)
- [Technical Workflows](https://github.com/Ircam-Partiels/Partiels/blob/dev/neuralyzer-rc1/BinaryData/Neuralyzer/Tutorials/Technical%20Workflows.md)
- [FFT](https://github.com/Ircam-Partiels/Partiels/blob/dev/neuralyzer-rc1/BinaryData/Neuralyzer/Tutorials/How%20to%20configure%20a%20Fourier%20transform%20spectrogram.md)

With Partiels, resources can be tested without modifying the application: add Markdown files to the `Context` directory (revealed from the agent settings), click the reload button, and check what `search_docs` returns for representative queries. You can try this feature with the [latest development version](https://github.com/orgs/Ircam-Partiels/discussions/348).

With Sake, add your local clone (or a single collection directory) as a local source to test documents before publishing them, use the *Search tester* window to inspect the scores of a query, or run the evaluation from the command line:

```sh
sake-cli eval path/to/agentic-composition-rag-resources            # all collections
sake-cli eval path/to/agentic-composition-rag-resources --collections partiels
sake-cli search "How do I display a spectrogram?" --source path/to/agentic-composition-rag-resources
```