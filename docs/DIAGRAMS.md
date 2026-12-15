# VeriLit Presentation Diagrams

## Research pipeline

```mermaid
flowchart LR
    Q[ResearchQuestion] --> G[Input Guard]
    G --> P[Planner]
    P --> O[OpenAlex Discovery]
    O --> R[Evidence Reader]
    R --> V[Deterministic Verifier]
    V --> J[Advisory Semantic Judge]
    J --> S[Grounded Synthesizer]
    S --> F[Final Report Validator]
    F -->|Valid| B[Verified Literature Brief]
    F -->|Invalid or insufficient| A[Safe Abstention]
```

## Evidence verification boundary

```mermaid
flowchart TD
    C[Candidate Claim] --> I[Source Identity]
    I --> E[Exact Evidence Span]
    E --> N[Numeric and Unit Check]
    N --> Y[Entity and Overlap Check]
    Y --> T[Citation Registry Check]
    T -->|Accepted| H[Semantic Judge is advisory]
    T -->|Rejected| X[Excluded from Synthesis]
```

## Trust boundaries

```mermaid
flowchart TD
    U[User question] --> SG[Security Guard]
    OA[OpenAlex metadata] --> IS[Injection Scanner]
    IS --> ER[Evidence Reader]
    SG --> P[Planner]
    ER --> DV[Deterministic Verifier]
    DV --> J[Advisory Judge]
    J --> SY[Synthesizer]
    SY --> FV[Final Validator]
```
