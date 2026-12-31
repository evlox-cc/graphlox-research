"""GraphLox v2.8 Research Candidate 01 (`v28-research-candidate-01`) — Isolated Package.

Built strictly on confirmed root causes from the overnight forensic audit & Dev split:
- RC-03: Filters 2-letter English prose stopwords while preserving 2-letter code tokens.
- RC-04: Clean verbatim `SOURCE (lines S-E):` sections (zero synthetic inline comments).
- RC-05: Budget-adaptive graph expansion weight (conservative <=2K, full >=4K).
- RC-06: Mtime-keyed in-process `file_hashes` cache (live disk SHA-256 still verified).
- RC-08: Eliminates self-loop & same-file graph boost so graph signals measure true
         cross-file structural dependencies.
- RC-09: Soft attenuation (0.70) for vendored third-party directories unless explicitly named.

Leaves GraphLox v2.6 (`repo_intel.py`), GraphLox v2.7 (`product/v27/`), and all frozen
research namespaces 100% untouched.
"""

from graphlox.product.v28_candidate.engine import (
    CANDIDATE_V28_VERSION,
    CandidateV28Config,
    CandidateV28Engine,
)

__all__ = [
    "CANDIDATE_V28_VERSION",
    "CandidateV28Config",
    "CandidateV28Engine",
]
