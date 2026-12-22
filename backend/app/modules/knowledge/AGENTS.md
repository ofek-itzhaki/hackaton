# Documents

Read [the shared rules](../../../../AGENTS.md) first.

- Search returns documents of the same incident and global ones, and nothing else. Filter in the query, before ranking.
- A result carries the document's ID, name and the passage it came from, so an answer can cite it.
- Deleting a document removes everything derived from it. A deleted source must not be cited again.
- Label past incidents as history. They suggest what to check and do not prove a cause.
- `mapping.csv` is stored in both modes. `runbook.md` and `history.json` are invented examples in `app/demo/data`: they are stored only with `DEMO=true`, and a start without it removes them. The past incidents that the agent reads as a tool come from the stored reports and alerts, in `modules/agent`, not from here.
- The runbook is in Hebrew. Search must find a word with a prefix, such as "לאופטיקה" for "אופטיקה".
- Everything has to work on SQLite. Search returns sections: Markdown splits by headings, other files by paragraphs.
- Search adds closeness in meaning to the word match. Vectors live in `sections.vector` and sqlite-vec measures them. A rare word such as SW-01 must still outrank sections that are only close in meaning.
- Without `EMBEDDING_API_KEY`, or when the embedding service fails, documents are still stored and split, and search matches words only. The tests never call the service. Tests use `scripted_embeddings` from `tests/fakes.py`.
- Embedding runs after the upload response, in `embedding.py`. A failure marks the document `failed` and never fails the upload.
