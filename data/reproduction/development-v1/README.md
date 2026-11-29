# Original development training annotations and allocation

This package closes the local-input dependency for the recorded MiniLM
development run. It contains the original fixed split file and LLM-assisted
suggestions, copied without editing, plus their SHA-256 manifest. Suggested labels
are **not human reviews**; both human/independence attestations remain false.
The annotator identity is reported provenance, not independently authenticated.

No raw MCPCorpus metadata or copied tool descriptions are shipped here. Download
the pinned corpus with `scripts/fetch_corpus.py`, then run `python -m
research.reproduce --output .local/reproduction-inputs-v1` from the repository
root. This regenerates the exact historical data, research dataset and blind form,
and validates all five input file hashes against the saved training provenance.
It also verifies grouping, class counts and every feature/target allocation.
It does not download models, train, call an LLM, import reviews, or access final data.

The blank form is regenerated as an original training input only. It contains no
completed reviews or attested human votes. The split's NOT_COLLECTED reservation
is historical development metadata, not a final-test dataset.

Generated files remain local and ignored. Never pass proposed labels or future
events as model features; use the existing training preparation function.
See [reproduction commands](../../../docs/REPRODUCIBILITY.md) for dependencies,
training, checkpoint loading, comparison and remaining platform limitations.
