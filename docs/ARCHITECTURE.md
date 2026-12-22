# Architecture and evidence boundary

```mermaid
flowchart LR
 S[User-owned local FM save/export] --> R[read-only source adapter]
 R --> D[versioned SQLite facts / exact IDs]
 D --> C[deterministic football calculations]
 C --> UI[Classic Windows UI]
 C --> API[loopback read API / scoped tools]
 API --> A[optional local LLM agent]
 K[versioned knowledge cards and local research] --> A
 M[career-scoped experience and hypotheses] <--> A
 A --> V[validated, explainable drafts]
 V --> H[human decision]
```

Data and football interpretation are not interchangeable. Every observation should retain the source, revision, match and team scope. A player identity alone does not identify a national-team or club performance. Numeric comparisons must preserve units, role/position, league/age group and evidence coverage. Actual event timestamps and sequences are distinct from assumptions. No raw research benchmark is a universal match-engine mechanic; patch, protocol, and comparison group remain explicit. Unknown data are not zeros and are not invented.

The optional local model has access only to bounded read tools. It may independently choose queries, synthesize explanations, challenge prior recommendations, ask questions and propose drafts. Hypotheses remain hypotheses until reviewed; accepted drafts never automatically execute code or edit FM. The model weights, memory, knowledge data and CPU logic are separate files. The app can remain useful offline even without the model.
