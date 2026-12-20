# Documents

Read [the shared rules](../../../../AGENTS.md) first.

- Search returns documents of the same incident and global ones, and nothing else. Filter in the query, before ranking.
- A result carries the document's ID, name and the passage it came from, so an answer can cite it.
- Deleting a document removes everything derived from it. A deleted source must not be cited again.
- Label past incidents as history. They suggest what to check and do not prove a cause.
- `history.json` is a starter document. The past incidents that the agent reads as a tool come from the stored reports and alerts, in `modules/agent`, not from here.
- The runbook is in Hebrew. Search must find a word with a prefix, such as "לאופטיקה" for "אופטיקה".
- Everything has to work on SQLite. Word search is enough for today, and vector search is out of scope.
