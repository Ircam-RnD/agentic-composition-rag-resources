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

## Contributing resources

To add resources, use one of the existing subdirectories of this repository or create a new subdirectory dedicated to the application the resources are intended for, then simply add your Markdown files to it.

If you are not familiar with Git, you can upload your documents to this [shared folder](https://nubo.ircam.fr/index.php/s/82Sc3dRHis2snez) and/or contact Pierre Guillot directly.

## Examples and testing

Examples of Markdown resource files for Partiels are available in the Partiels repository:
- [Analysis Workflows](https://github.com/Ircam-Partiels/Partiels/blob/dev/neuralyzer-beta14/BinaryData/Neuralyzer/Tutorials/Analysis%20Workflows.md)
- [Graphical Workflows](https://github.com/Ircam-Partiels/Partiels/blob/dev/neuralyzer-beta14/BinaryData/Neuralyzer/Tutorials/Graphical%20Workflows.md)
- [Technical Workflows](https://github.com/Ircam-Partiels/Partiels/blob/dev/neuralyzer-beta14/BinaryData/Neuralyzer/Tutorials/Technical%20Workflows.md)
- [FFT](https://github.com/Ircam-Partiels/Partiels/blob/dev/neuralyzer-beta14/BinaryData/Neuralyzer/Tutorials/How%20to%20configure%20a%20Fourier%20transform%20spectrogram.md)

With Partiels, resources can be tested without modifying the application: add Markdown files to the `Context` directory (revealed from the agent settings), click the reload button, and check what `search_docs` returns for representative queries. You can try this feature with the [latest development version](https://github.com/orgs/Ircam-Partiels/discussions/348).