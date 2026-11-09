# Agentic AI RAG Resources

The database containing RAG resources for the agentic IA subgroup

## Creating resources to feed the model through RAG

One of the main challenges of the agentic IA subgroup is to provide the model with the knowledge it needs (how to use the applications, which workflows to apply, which analyses or objects fit a musical intention) without injecting all of it into its context. Resources are indexed by a RAG engine and retrieved on demand by the model with `search_docs` and `load_docs` (see [Specifications/Resource Management](https://github.com/Ircam-RnD/agentic-composition-docs/blob/main/specifications/ResourceManagement.md)).

Resource quality directly determines retrieval quality. Resources should be written in Markdown and should:
- Focus on information that is useful for the model's tasks.
- Use descriptive headings: the heading path is indexed with the content, and a section is often found through its heading.
- Keep sections short and self-contained (in the reference implementation, chunks are limited to 1200 characters).
- Use the terms users are likely to employ in their requests, including synonyms and keywords.
- Avoid splitting definitions, procedures, or lists across sections.

With Partiels, resources can be tested without modifying the application: add Markdown files to the `Context` directory (revealed from the agent settings), click the reload button, and check what `search_docs` returns for representative queries.
