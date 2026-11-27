# GenomeGuide: System Architecture & Data Flow Guide 🧬

This document provides a comprehensive technical reference for the **GenomeGuide** platform. It details the underlying problems, clinical motivation, architectural design, state machine flow, node-by-node data transformations, API endpoint specifications, and live biomedical integrations.

---

## Table of Contents

1. [Executive Summary & Problem Statement](#1-executive-summary--problem-statement)
2. [The GenomeGuide V2 Solution: 5-Source RAG, Bayesian ACMG & Deterministic Guardrails](#2-the-genomeguide-v2-solution-5-source-rag-bayesian-acmg--deterministic-guardrails)
3. [System Architecture Diagrams](#3-system-architecture-diagrams)
   - [3.1 Multi-Tier System Topology](#31-multi-tier-system-topology)
   - [3.2 State Machine Sequence & Feedback Loop](#32-state-machine-sequence--feedback-loop)
4. [Shared State Schema (`GenomeGuideState`)](#4-shared-state-schema-genomeguidestate)
5. [Node-by-Node Data Flow (`Input → Process → Output`)](#5-node-by-node-data-flow-input--process--output)
   - [5.1 Node 1: Variant Parser Agent & Splice Offset Guard](#51-node-1-variant-parser-agent--splice-offset-guard)
   - [5.2 Node 2: 5-Source Concurrent RAG Lookup Engine](#52-node-2-5-source-concurrent-rag-lookup-engine)
   - [5.3 Node 3: Deterministic ClinGen Bayesian ACMG Engine](#53-node-3-deterministic-clingen-bayesian-acmg-engine)
   - [5.4 Node 4: Patient-Centered Explainer Agent](#54-node-4-patient-centered-explainer-agent)
   - [5.5 Node 5: Two-Stage Adversarial Verification Critic](#55-node-5-two-stage-adversarial-verification-critic)
6. [End-to-End Execution Walkthroughs](#6-end-to-end-execution-walkthroughs)
   - [6.1 Trace 1: Pathogenic Frameshift Deletion (`BRCA1 c.68_69delAG`)](#61-trace-1-pathogenic-frameshift-deletion-brca1-c68_69delag)
   - [6.2 Trace 2: Non-Canonical Splice Trap (`NM_007294.4(BRCA1):c.5152+6del`) & VUS Gap Solver](#62-trace-2-non-canonical-splice-trap-nm_0072944brca1c51526del--vus-gap-solver)
   - [6.3 Trace 3: Terminal-Exon NMD-Escape & Ancestry `GrpMax` Guard](#63-trace-3-terminal-exon-nmd-escape--ancestry-grpmax-guard)
   - [6.4 Trace 4: Two-Stage Critic Rejection & Reflexive Retry Loop](#64-trace-4-two-stage-critic-rejection--reflexive-retry-loop)
7. [API Endpoint Flow & Communication Protocol](#7-api-endpoint-flow--communication-protocol)
   - [7.1 Transport Architecture (SSE Stream)](#71-transport-architecture-sse-stream)
   - [7.2 Endpoint Catalog](#72-endpoint-catalog)
   - [7.3 Detailed Endpoint Specifications](#73-detailed-endpoint-specifications)
   - [7.4 Client Consumption Pipeline](#74-client-consumption-pipeline)
8. [Observability, Telemetry & Failure Recovery](#8-observability-telemetry--failure-recovery)

---

## 1. Executive Summary & Problem Statement

### 1.1 The Genetic Counseling Bottleneck
Next-Generation Sequencing (NGS) has made whole-exome and targeted panel sequencing accessible at low cost. However, the downstream clinical interpretation process suffers from severe systemic friction:
* **Severe Personnel Shortages**: In the US and worldwide, the ratio of certified genetic counselors to the general population is approximately **1 per 75,000**. Appointment wait times for post-test genetic counseling commonly range from **12 to 24 weeks**.
* **Opaque Molecular Nomenclature**: Patients receive lab PDF reports stating HGVS coordinates (such as `BRCA1 c.68_69delAG (p.Glu23fs)` or `CFTR c.1521_1523delCTT`). Without rapid, compassionate clinical translation, patients turn to uncurated search engines, causing high levels of distress.

### 1.2 The Catastrophic Failure Mode of Generic LLMs in Genomics
When general-purpose conversational LLMs (such as ChatGPT or Claude) are asked to interpret raw genomic variants:
1. **Stochastic Clinical Decisions**: LLMs are statistical autoregressive text generators. They frequently hallucinate pathogenic classifications for completely benign population polymorphisms.
2. **Nomenclature Confusion**: Generic LLMs mix up coding DNA positions (`c.`), genomic coordinates (`g.`), and protein residues (`p.`), frequently mistaking synonymous substitutions for catastrophic frameshift mutations.
3. **Fabricated Biomedical Literature**: LLMs regularly fabricate plausible-sounding PubMed IDs (PMIDs), author lists, and journal citations that do not exist.
4. **Directional Medical Disasters**: Advising a patient with a benign variant that they carry an actionable oncogenic mutation can trigger unnecessary prophylactic organ removal (e.g., bilateral mastectomy). Conversely, misclassifying a high-penetrance mutation as benign leads to missed oncologic screening.

---

## 2. The GenomeGuide V2 Solution: 5-Source RAG, Bayesian ACMG & Deterministic Guardrails

GenomeGuide V2 solves clinical interpretation challenges via an **auditable LangGraph state machine** governed by four architectural pillars:

1. **Deterministic ClinGen Bayesian Verdicts (`14+` Criteria)**:
   Classifications (**Pathogenic**, **Likely Pathogenic**, **Variant of Uncertain Significance**, **Likely Benign**, **Benign**) are computed in **pure Python** via the Tavtigian / ClinGen Bayesian point model (`+8/+4/+2/+1` vs `-8/-4/-1`), canonical `±1,2` splice offset & 3' NMD-escape guards, and calibrated posterior probability $P(\text{Path} \mid E)$. **Zero LLM involvement in clinical verdicts.**
2. **Concurrent 5-Source Biomedical RAG (`asyncio.gather`)**:
   - **NCBI ClinVar E-Utilities**: Review stars (`0–4★`), expert assertions, submitter counts, conflict detection, and dbSNP `rsID`.
   - **Broad Institute gnomAD v4 GraphQL**: Global AF plus 7-ancestry sub-population frequencies (`AFR, AMR, ASJ, EAS, FIN, NFE, SAS`) and `GrpMax` equity checks.
   - **Ensembl REST VEP**: Canonical/MANE transcript resolution, exon numbering, `±1,2` splice status, and 3' NMD-escape detection (`<= 5s` timeout).
   - **MyVariant.info + UniProt REST**: `AlphaMissense`, `REVEL`, `SpliceAI` delta max, and functional protein domain boundaries (`PM1`).
   - **NCBI PubMed Entrez E-Utilities**: Peer-reviewed literature with verified PMIDs.
3. **Zero-LLM Counterfactual VUS Gap Solver**:
   For uncertain variants (`0–5` pts), deterministically computes the exact point deltas and minimal clinical/lab evidence combinations needed to cross `+6` (*Likely Pathogenic*) or `-1` (*Likely Benign*).
4. **Two-Stage Adversarial Critic Auditor**:
   Runs deterministic pre-LLM Python assertions (`NM_*` transcript match, `PMID` membership in `literature_evidence`, gnomAD AF `±10%` relative precision) before Groq LLM semantic red-flag auditing, routing rejections back to the Explainer via conditional retry edges (`max 2`).

---

## 3. System Architecture Diagrams

### 3.1 Multi-Tier System Topology

```mermaid
graph TD
    subgraph Client ["Client Layer"]
        UI["Single-Variant SSE Client & Batch VCF Triage"]
        TelemetryTab["Pipeline Traces & Eval Inspector"]
    end

    subgraph Gateway ["FastAPI Transport Layer (backend/main.py)"]
        FastAPI["FastAPI App (:8000) · CORS & Lifespan"]
        SSEStream["POST /api/analyze (StreamingResponse SSE)"]
        TriageAPI["POST /api/triage (<=25 VCF / HGVS Priority Sorter)"]
        FastAPI --> SSEStream
        FastAPI --> TriageAPI
    end

    subgraph StateMachine ["LangGraph State Machine Engine (graph.py)"]
        StateChannel["GenomeGuideState (TypedDict Shared Memory)"]
        Parser["1. Parser Agent<br/>Groq LLM + Regex + Signed Splice Offset"]
        Lookup["2. 5-Source Concurrent RAG<br/>ClinVar · gnomAD 7-Pop · Ensembl · MyVariant/UniProt · PubMed"]
        Classifier["3. ClinGen Bayesian Classifier<br/>Alg 2 GrpMax -> Alg 1 Bayesian (14+ Rules) -> Alg 3 VUS Solver"]
        Explainer["4. Explainer Agent<br/>Groq LLM Constrained Synthesis"]
        Critic["5. Two-Stage Critic Auditor<br/>Alg 4 Deterministic Checks + LLM Red-Flags"]

        FastAPI -->|Init State| StateChannel
        StateChannel --> Parser --> StateChannel
        StateChannel --> Lookup --> StateChannel
        StateChannel --> Classifier --> StateChannel
        StateChannel --> Explainer --> StateChannel
        StateChannel --> Critic
        Critic -- "passed == False & retry < 2" -->|Conditional Retry Edge| Explainer
        Critic -- "passed == True" -->|Final Result Payload| SSEStream
    end

    subgraph External ["External Biomedical APIs & AI Services"]
        NCBI_ClinVar["NCBI ClinVar & PubMed E-Utils"]
        Broad_gnomAD["Broad gnomAD v4 (Global + 7 Pops)"]
        Ensembl["Ensembl REST VEP (HGVS & Region POST)"]
        MyVariant["MyVariant.info + UniProt REST"]
        GroqCloud["Groq Cloud (openai/gpt-oss-120b)"]
        LangSmith["LangSmith v2 Observability"]

        Parser -.-> GroqCloud
        Lookup -.-> NCBI_ClinVar & Broad_gnomAD & Ensembl & MyVariant
        TriageAPI -.-> Ensembl
        Explainer -.-> GroqCloud
        Critic -.-> GroqCloud
        StateMachine -.-> LangSmith
    end

    UI <-->|HTTP /api/analyze & /api/triage| FastAPI
    UI --> TelemetryTab

    classDef client fill:#f8fafc,stroke:#64748b,stroke-width:1px;
    classDef gateway fill:#f1f5f9,stroke:#334155,stroke-width:1.5px;
    classDef state fill:#ecfdf5,stroke:#0d9488,stroke-width:2px;
    classDef node fill:#f0fdfa,stroke:#0f766e,stroke-width:1px;
    classDef rule fill:#fef2f2,stroke:#b91c1c,stroke-width:2px;
    classDef ext fill:#090d16,stroke:#475569,stroke-width:1px,color:#f8fafc;

    class UI,TelemetryTab client;
    class FastAPI,SSEStream,TriageAPI gateway;
    class StateChannel state;
    class Parser,Lookup,Explainer,Critic node;
    class Classifier rule;
    class NCBI_ClinVar,Broad_gnomAD,Ensembl,MyVariant,GroqCloud,LangSmith ext;
```

---

### 3.2 State Machine Sequence & Feedback Loop

```mermaid
sequenceDiagram
    autonumber
    actor User as Patient / Clinician
    participant Client as Client UI
    participant API as FastAPI (main.py)
    participant LangGraph as LangGraph Coordinator
    participant ExtAPIs as ClinVar · gnomAD · Ensembl · MyVariant · PubMed
    participant LLM as Groq Cloud LPU

    User->>Client: Submit "NM_007294.4(BRCA1):c.5152+6del"
    Client->>API: POST /api/analyze { variant }
    API-->>Client: HTTP 200 (text/event-stream)
    API-->>Client: event: progress {"step": "parsing"}

    API->>LangGraph: invoke(initial_state)
    Note over LangGraph: Node 1: Parser Agent
    LangGraph->>LLM: Parse HGVS + extract splice_offset & transcript_id
    LLM-->>LangGraph: {gene: "BRCA1", hgvs_c: "c.5152+6del", splice_offset: 6, variant_type: "intronic"}

    Note over LangGraph: Node 2: Concurrent 5-Source RAG
    par Phase 1
        LangGraph->>ExtAPIs: ClinVar esearch/esummary
        ExtAPIs-->>LangGraph: VarID 4883931, VUS, 1★
    and
        LangGraph->>ExtAPIs: Ensembl VEP HGVS (<=5s)
        ExtAPIs-->>LangGraph: tx=NM_007294.4, is_canonical_splice=False, nmd_escape=False
    end
    par Phase 2
        LangGraph->>ExtAPIs: gnomAD v4 GraphQL (Global + 7 Pops)
        ExtAPIs-->>LangGraph: Absent (AF=0.0, GrpMax=0.0)
    and
        LangGraph->>ExtAPIs: MyVariant.info + UniProt REST (<=5s)
        ExtAPIs-->>LangGraph: UniProt P38398 domains, SpliceAI < 0.8
    and
        LangGraph->>ExtAPIs: PubMed E-Utils
        ExtAPIs-->>LangGraph: []
    end

    Note over LangGraph: Node 3: Zero-LLM Bayesian Classifier
    LangGraph->>LangGraph: Block PVS1 (|offset|=6 > 2) -> PM2 (+2 pts) -> VUS (P=32.5%) + VUS Paths

    Note over LangGraph: Node 4: Explainer Agent
    LangGraph->>LLM: Prompt with authoritative VUS + VUS checklist + evidence
    LLM-->>LangGraph: Draft summary

    Note over LangGraph: Node 5: Two-Stage Critic Auditor
    LangGraph->>LangGraph: Stage 1 Deterministic Audit (NM_*, PMID, AF ±10%)
    LangGraph->>LLM: Stage 2 Semantic Red-Flag Audit
    alt Critic Rejects Draft (passed == False and retry < 2)
        LangGraph->>LLM: Re-prompt Explainer with rejected claims
        LLM-->>LangGraph: Revised draft
        LangGraph->>LangGraph: Re-verify Stage 1 + Stage 2
    end

    LangGraph-->>API: Final GenomeGuideState
    API-->>Client: event: progress (lookup -> classifying -> explaining -> verifying -> complete)
    API-->>Client: event: result {parsed, clinvar, gnomad, ensembl, acmg, explanation, critic, traces}
```

---

## 4. Shared State Schema (`GenomeGuideState`)

In LangGraph, all agent nodes share a single typed data structure defined in `backend/state.py`. As the state flows from node to node, each agent inspects the fields it requires and attaches its generated findings.

```python
class GenomeGuideState(TypedDict, total=False):
    # --- Input Payload ---
    raw_variant_input: str

    # --- Node 1: Parser Agent ---
    parsed: Optional[ParsedVariant]
    parse_error: Optional[str]

    # --- Node 2: Concurrent 5-Source Biomedical RAG ---
    clinvar_result: Optional[ClinVarResult]
    gnomad_result: Optional[GnomADResult]
    literature_evidence: Optional[list]
    ensembl_data: Optional[EnsemblResult]
    myvariant_data: Optional[MyVariantResult]

    # --- Node 3: ClinGen Bayesian ACMG Engine ---
    acmg_evidence: Optional[ACMGEvidence]

    # --- Node 4: Patient Explainer Agent ---
    draft_explanation: Optional[str]
    explainer_retry_count: int

    # --- Node 5: Two-Stage Critic Auditor ---
    critic_verdict: Optional[CriticVerdict]

    # --- Telemetry & Trace Observability ---
    traces: Optional[list]

    # --- Final Output ---
    final_output: Optional[str]
    pipeline_error: Optional[str]
```

### Sub-Type Definitions

#### `ParsedVariant`
```python
class ParsedVariant(_ParsedVariantOptional):
    gene: str                        # HGNC official symbol (e.g. "BRCA1")
    hgvs_c: str                      # cDNA notation (e.g. "c.5152+6del")
    hgvs_p: Optional[str]            # Protein notation (e.g. "p.Glu23fs")
    variant_type: str                # frameshift | nonsense | deletion | insertion | duplication | substitution | indel | splice | intronic
    splice_offset: Optional[int]     # V2: signed intronic offset (e.g. +6, -2, None)
    transcript_id: Optional[str]     # V2: extracted RefSeq/Ensembl ID (e.g. "NM_007294.4")
```

#### `EnsemblResult` & `MyVariantResult` (`backend/state.py` — V2)
```python
class EnsemblResult(TypedDict, total=False):
    found: bool
    canonical_transcript: Optional[str]
    enst_id: Optional[str]
    exon_number: Optional[int]
    total_exons: Optional[int]
    splice_distance: Optional[int]
    is_canonical_splice: Optional[bool]
    nmd_escape: Optional[bool]
    nmd_reason: Optional[str]
    consequence_terms: list
    protein_start: Optional[int]
    protein_end: Optional[int]
    protein_length: Optional[int]
    hgvsp: Optional[str]

class MyVariantResult(TypedDict, total=False):
    found: bool
    alphamissense_score: Optional[float]
    alphamissense_class: Optional[str]
    revel_score: Optional[float]
    spliceai_max: Optional[float]
    spliceai_details: Optional[dict]
    uniprot_id: Optional[str]
    protein_length: Optional[int]
    protein_domains: list
    in_functional_domain: Optional[bool]
    matched_domain: Optional[str]
```

#### `ClinVarResult`
```python
class ClinVarResult(TypedDict):
    found: bool
    variation_id: Optional[str]    # NCBI ClinVar Variation ID (e.g. "17662")
    classification: Optional[str]  # Pathogenic | Likely pathogenic | VUS | Likely benign | Benign
    review_status: Optional[str]   # e.g. "reviewed by expert panel"
    star_rating: int               # 0 to 4 stars
    submitters: int                # Count of independent submitter SCVs
    conflicting: bool              # True if conflicting submissions exist
```

#### Extended `GnomADResult` & `ACMGEvidence` (`backend/state.py` — V2)
```python
class GnomADResult(TypedDict):
    found: bool
    allele_frequency: Optional[float]  # Global population AF (e.g. 0.0001157)
    allele_count: Optional[int]        # AC (observed mutant alleles)
    allele_number: Optional[int]       # AN (total alleles sequenced)
    dataset: str                       # "gnomad_r4" or "gnomad_clinvar_record"
    grpmax_af: Optional[float]         # V2: max AF across 7 sub-populations
    grpmax_pop: Optional[str]          # V2: e.g. "SAS" | "ASJ" | "NFE"
    populations: Optional[dict]        # V2: {AFR, AMR, ASJ, EAS, FIN, NFE, SAS}
```

#### `ACMGEvidence`
```python
class ACMGEvidence(TypedDict):
    triggered_criteria: List[str]      # V2: up to 14+ ClinGen criteria
    criteria_details: Dict[str, str]   # Criterion -> rationale explanation
    classification: str                # Pathogenic | Likely Pathogenic | Variant of Uncertain Significance | Likely Benign | Benign
    confidence: str                    # High | Moderate | Low
    bayesian_points: int               # V2: Tavtigian net score (-10 .. +12+)
    bayesian_posterior: float          # V2: calibrated pathogenicity posterior
    criteria_points: Dict[str, int]    # V2: per-criterion signed point weights
    vus_resolution_paths: List[Dict]   # V2: minimal evidence combos to flip VUS
    in_silico_scores: Dict             # V2: AlphaMissense, REVEL, SpliceAI
    protein_domains: Dict              # V2: UniProt functional domains & residue position
```

#### `CriticVerdict`
```python
class CriticVerdict(TypedDict):
    passed: bool
    unsupported_claims: List[str]      # Problematic quotes rejected by critic
    retry_count: int                   # Current retry attempt index (max 2)
```

---

## 5. Node-by-Node Data Flow (`Input → Process → Output`)

### 5.1 Node 1: Variant Parser Agent & Splice Offset Guard
* **Source File**: `backend/agents/parser_agent.py`
* **Execution Mechanism**: Groq Cloud LLM (`ChatGroq`, `max_tokens=1200`) with deterministic regex fallback (`regex_parse_hgvs`).

| Dimension | Specification |
| :--- | :--- |
| **Reads from State** | `state["raw_variant_input"]` |
| **Processing Logic** | 1. Extracts RefSeq/Ensembl `transcript_id` (`extract_transcript_id`) and signed intronic `splice_offset` (`extract_splice_offset`).<br/>2. Sends raw string to Groq LLM to extract `gene`, `hgvs_c`, `hgvs_p`, and `variant_type`.<br/>3. Deterministically overrides `variant_type` to `"intronic"` if `abs(splice_offset) > 2`, preventing LLM misclassification of `+5`/`+6` intronic variants as canonical `"splice"`. |
| **Writes to State** | `parsed: ParsedVariant`, `parse_error: Optional[str]` |

---

### 5.2 Node 2: 5-Source Concurrent RAG Lookup Engine
* **Source Files**: `backend/agents/lookup_agent.py`, `backend/agents/literature_agent.py`, `backend/agents/ensembl_client.py`, `backend/agents/myvariant_client.py`
* **Execution Mechanism**: Two-phase `asyncio.gather(..., return_exceptions=True)` via `httpx.AsyncClient`.

```
Phase 1 (parallel):
  parsed ──► 2A: ClinVar E-Utils (returns ClinVarResult + rsID + fallback AF)
         ──► 2B: Ensembl REST VEP (<=5s timeout -> canonical tx, exon, NMD flag)

Phase 2 (parallel, using rsID & protein_start from Phase 1):
         ──► 2C: gnomAD v4 GraphQL (Global AF + 7 Populations -> GrpMax)
         ──► 2D: MyVariant.info + UniProt REST (AlphaMissense, REVEL, SpliceAI, PM1 domains)
         ──► 2E: NCBI PubMed Entrez E-Utils (up to 3 peer-reviewed PMIDs)
```

---

### 5.3 Node 3: Deterministic ClinGen Bayesian ACMG Engine
* **Source File**: `backend/agents/classifier_agent.py`
* **Execution Mechanism**: **Pure Python algorithmic logic (Zero LLM).**

| Algorithm | Specification |
| :--- | :--- |
| **Alg 2: gnomAD `GrpMax` Ancestry Equity** | Computes $\text{effective\_af} = \max(\text{global\_af}, \text{grpmax\_af})$ across `AFR, AMR, ASJ, EAS, FIN, NFE, SAS`. Evaluates `BA1 (-8)` at `> 5%` and `BS1 (-4)` at `> 0.1%` (dominant) / `> 2.0%` (recessive `CFTR, MUTYH, HFE, GJB2, PAH, SMN1`), guarding against penalizing `>= 2★` unanimous Pathogenic founder alleles. Suppresses `PM2` whenever `BA1` or `BS1` fires. |
| **Alg 1: Tavtigian Bayesian Point Scoring (`14+` Rules) + Splice/NMD Guard** | - **`PVS1 (+8)`**: Null frameshift/nonsense in `LOF_GENES` outside terminal NMD-escape regions, OR canonical `±1,2` splice (`|offset| <= 2` / Ensembl `splice_donor/acceptor`).<br/>- **`PVS1_Strong (+4)` / `PVS1_Moderate (+2)`**: Automatic NMD-escape downgrade for terminal-exon truncations/splices, or non-canonical splice with `SpliceAI >= 0.80`.<br/>- **`PS3 (+4)` / `PP5 (+1)`**: ClinVar non-conflicting Pathogenic (`>=2★` multi-submitter) vs single reputable submitter.<br/>- **`PM1 (+2)` / `PM2 (+2)` / `PM4 (+2)`**: UniProt functional domain hit (`PM1`), gnomAD `GrpMax < 0.01%` (`PM2`), in-frame indel in disease gene (`PM4`).<br/>- **`PP3 (+1)` / `BP4 (-1)`**: Calibrated `AlphaMissense` (`>0.564` / `<0.340`), `REVEL` (`>=0.644` / `<=0.290`), `SpliceAI` (`>=0.20` / `<0.10`).<br/>- **`BP6 (-1)` / `BP7 (-1)`**: ClinVar Benign (`>=1★`), synonymous variant with `SpliceAI < 0.10`.<br/>- **Classification & Posterior**: `>=10` Pathogenic, `6..9` Likely Pathogenic, `0..5` VUS, `-1..-6` Likely Benign, `<=-7` Benign; $P(\text{Path}\mid E)$ computed via $O_{PVSt}=350$, $\text{Prior}=0.10$. |
| **Alg 3: Counterfactual VUS Gap Solver** | For `VUS` classifications, computes $\Delta_+ = 6 - S$ and $\Delta_- = S + 1$ and outputs minimal missing evidence combinations (`PS2 +4`, `PS3 +4`, `PM1 +2`, `BS3 -4`, etc.). |

---

### 5.4 Node 4: Patient-Centered Explainer Agent
* **Source File**: `backend/agents/explainer_agent.py`
* **Execution Mechanism**: Groq Cloud LLM (`max_tokens=1500`) constrained by authoritative verdict, Bayesian score, Ensembl NMD status, gnomAD global + `GrpMax` AF, in-silico predictors, `vus_resolution_paths`, and PubMed PMIDs.

---

### 5.5 Node 5: Two-Stage Adversarial Verification Critic
* **Source File**: `backend/agents/critic_agent.py`
* **Stage 1 (`_deterministic_audit`)**: Pre-LLM Python assertions checking quoted `NM_*` RefSeq transcripts, `PMID` membership inside `literature_evidence`, and gnomAD AF precision within `±10%` relative tolerance.
* **Stage 2 (LLM Red-Flag Check)**: Groq Cloud LLM (`temperature=0`, `max_tokens=1200`) checking 6 semantic red flags. Routes `"retry"` back to Node 4 if `passed == False` and `explainer_retry_count < 2`.

---

## 6. End-to-End Execution Walkthroughs

### 6.1 Trace 1: Pathogenic Frameshift Deletion (`BRCA1 c.68_69delAG`)

```json
// Step 1: Parser
"parsed": { "gene": "BRCA1", "hgvs_c": "c.68_69delAG", "hgvs_p": null, "variant_type": "frameshift", "splice_offset": null }

// Step 2: Concurrent 5-Source RAG
"clinvar_result": { "found": true, "variation_id": "17662", "classification": "Pathogenic", "review_status": "reviewed by expert panel", "star_rating": 3, "submitters": 98, "conflicting": false }
"gnomad_result": { "found": true, "allele_frequency": 0.00011576, "allele_count": 169, "allele_number": 1459934, "dataset": "gnomad_r4", "grpmax_af": 0.0041585, "grpmax_pop": "ASJ", "populations": {"AFR": 0.0, "AMR": 0.00005, "ASJ": 0.0041585, "EAS": 0.0, "FIN": 0.0, "NFE": 0.0000331, "SAS": 0.00005492} }

// Step 3: Bayesian Classifier (PVS1 +8, PS3 +4)
"acmg_evidence": { "triggered_criteria": ["PVS1", "PS3"], "criteria_points": {"PVS1": 8, "PS3": 4}, "bayesian_points": 12, "bayesian_posterior": 0.9986, "classification": "Pathogenic", "confidence": "High" }
```

---

### 6.2 Trace 2: Non-Canonical Splice Trap (`NM_007294.4(BRCA1):c.5152+6del`) & VUS Gap Solver

```json
// Step 1: Parser extracts +6 intronic offset
"parsed": { "gene": "BRCA1", "hgvs_c": "c.5152+6del", "variant_type": "intronic", "splice_offset": 6, "transcript_id": "NM_007294.4" }

// Step 2: Ensembl VEP + ClinVar + gnomAD
"ensembl_data": { "found": true, "canonical_transcript": "NM_007294.4", "is_canonical_splice": false, "nmd_escape": false }
"clinvar_result": { "found": true, "variation_id": "4883931", "classification": "Uncertain significance", "star_rating": 1, "submitters": 1 }
"gnomad_result": { "found": false, "allele_frequency": 0.0, "grpmax_af": 0.0 }

// Step 3: Classifier blocks PVS1 -> PM2 (+2) -> VUS + Counterfactual Paths
"acmg_evidence": {
  "triggered_criteria": ["PM2"],
  "criteria_points": {"PM2": 2},
  "bayesian_points": 2,
  "bayesian_posterior": 0.3246,
  "classification": "Variant of Uncertain Significance",
  "confidence": "Low",
  "vus_resolution_paths": [
    { "target": "Likely Pathogenic", "points_needed": 4, "direction": "pathogenic", "options": ["PS2 (+4): Confirmed de novo...", "PS3 (+4): Functional assay..."] },
    { "target": "Likely Benign", "points_needed": -3, "direction": "benign", "options": ["BS3 (-4): Normal protein activity..."] }
  ]
}
```

---

### 6.3 Trace 3: Terminal-Exon NMD-Escape & Ancestry `GrpMax` Guard

1. **Terminal-Exon NMD Downgrade**: When `ensembl_data["nmd_escape"] == True` (e.g., `exon_number == total_exons`), `PVS1 (+8)` automatically downgrades to `PVS1_Strong (+4)`. Combined with `PM2 (+2)`, net score is `+6` ($P=90.0\%$) → **`Likely Pathogenic`** instead of blind `Pathogenic`.
2. **Ancestry `GrpMax` Guard**: If `global_af = 0.0002` (`0.02%`) but `SAS` `grpmax_af = 0.015` (`1.5%`), `BS1 (-4)` triggers and `PM2` is suppressed → score `-4` ($P=0.6\%$) → **`Likely Benign`**. If `grpmax_af > 0.05`, `BA1 (-8)` overrides to **`Benign`**.

---

### 6.4 Trace 4: Two-Stage Critic Rejection & Reflexive Retry Loop

```
[Explainer Draft 1]
"...Documented in research [PMID: 398059]..."  (truncated PMID)
        │
        ▼
[Critic Stage 1: _deterministic_audit(state, draft)]
Detects: "Cited PMID '398059' is not present in retrieved PubMed literature_evidence."
Returns {passed: false, unsupported_claims: [...]} WITHOUT calling Critic LLM.
        │
        ▼
[LangGraph Conditional Edge -> Explainer Attempt 2]
Fixes citation to [PMID: 39805914].
        │
        ▼
[Critic Stage 1 + Stage 2 LLM Verification]
Both deterministic assertions and 6 red-flag checks pass -> {passed: true} -> END.
```

---

## 7. API Endpoint Flow & Communication Protocol

### 7.1 Transport Architecture (SSE Stream)
GenomeGuide uses **Server-Sent Events (SSE)** over standard HTTP. SSE offers distinct advantages over WebSockets for this application:
* **Uni-directional Streaming**: Progress updates flow strictly from backend to frontend.
* **Lightweight Protocol**: Operates over standard HTTP/1.1 and HTTP/2 without socket connection upgrades.
* **Proxy Resilient**: Works out-of-the-box through standard corporate firewalls, reverse proxies, and edge networks with headers:
  ```http
  Content-Type: text/event-stream; charset=utf-8
  Cache-Control: no-cache
  Connection: keep-alive
  X-Accel-Buffering: no
  ```

---

### 7.2 Endpoint Catalog

| HTTP Method | Route | Purpose | Input Format | Output Format |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/analyze` | Initiates pipeline analysis & streams SSE progress | JSON Body | `text/event-stream` |
| `GET` | `/api/analyze/stream` | Streams SSE progress via URL query parameter | Query String | `text/event-stream` |
| `POST` | `/api/triage` | Batch clinical triage for up to 25 `.vcf` or HGVS lines | JSON Body | `application/json` |
| `GET` | `/api/health` | Service health, version & API credentials check | None | `application/json` |
| `GET` | `/api/examples` | Curated clinical reference variants catalog | None | `application/json` |
| `GET` | `/api/eval-results` | Accuracy benchmarks on 300 multi-bucket stress cases | None | `application/json` |

---

### 7.3 Detailed Endpoint Specifications

#### 1. `POST /api/analyze`
Executes the full 5-agent LangGraph state machine.

* **Request Headers**:
  ```http
  Content-Type: application/json
  Accept: text/event-stream
  ```
* **Request Body Schema**:
  ```json
  {
    "variant": "string (Required, 1-500 characters)"
  }
  ```
* **Event Sequence**:
  1. `event: progress` (`step: "parsing"`)
  2. `event: progress` (`step: "lookup"`)
  3. `event: progress` (`step: "classifying"`)
  4. `event: progress` (`step: "explaining"`)
  5. `event: progress` (`step: "verifying"`)
  6. `event: progress` (`step: "complete"`)
  7. `event: result` (full payload)

* **Sample Progress Event**:
  ```http
  event: progress
  data: {"step": "lookup", "label": "ClinVar, gnomAD, PubMed, Ensembl & MyVariant queried", "agent": "Database & Literature Agent"}
  ```

* **Sample Result Event**:
  ```http
  event: result
  data: {
    "variant": "BRCA1 c.68_69delAG",
    "parsed": { "gene": "BRCA1", "hgvs_c": "c.68_69delAG", "variant_type": "frameshift", "splice_offset": null },
    "clinvar": { "found": true, "variation_id": "17662", "classification": "Pathogenic", "star_rating": 3, "submitters": 98, "conflicting": false },
    "gnomad": { "found": true, "allele_frequency": 0.00011576, "allele_count": 169, "allele_number": 1459934, "grpmax_af": 0.0041585, "grpmax_pop": "ASJ" },
    "ensembl": { "found": false, "canonical_transcript": null, "nmd_escape": null },
    "literature": [{ "pmid": "42676320", "title": "BRCA1 Gene's Mutations...", "url": "https://pubmed.ncbi.nlm.nih.gov/42676320/" }],
    "acmg": { "triggered_criteria": ["PVS1", "PS3"], "classification": "Pathogenic", "confidence": "High", "bayesian_points": 12, "bayesian_posterior": 0.9986, "vus_resolution_paths": [] },
    "explanation": "### Genetic Variant Summary: BRCA1 c.68_69delAG...",
    "critic": { "passed": true, "unsupported_claims": [], "retry_count": 1 },
    "traces": [...],
    "total_latency_ms": 3450
  }
  ```

---

#### 2. `GET /api/analyze/stream?variant={notation}`
Allows streaming analysis using simple HTTP GET requests. Ideal for CLI testing with `curl` or direct browser inspection:
```bash
curl -N "http://localhost:8000/api/analyze/stream?variant=BRCA1%20c.68_69delAG"
```

---

#### 3. `POST /api/triage`
Batch clinical triage for up to `25` non-comment `.vcf` or HGVS lines:
```json
// Request
{
  "lines": ["BRCA1 c.68_69delAG", "NM_007294.4(BRCA1):c.5152+6del", "17 43094464 . G A"]
}
```
Batch-resolves genomic `.vcf` coordinates via Ensembl VEP region POST, evaluates all variants concurrently (`asyncio.Semaphore(5)`), and sorts results deterministically: `Pathogenic` > `Likely Pathogenic` > `Hot VUS` > `VUS` > `Likely Benign` > `Benign`.

#### 4. `GET /api/health`
Returns service health and configuration status:
```json
{
  "status": "ok",
  "version": "2.0.0",
  "groq_configured": true,
  "ncbi_key_configured": false
}
```

---

#### 5. `GET /api/examples`
Returns 6 pre-curated test cases including Pathogenic, Likely Benign, VUS, and the non-canonical `NM_007294.4(BRCA1):c.5152+6del` splice trap.

---

#### 6. `GET /api/eval-results`
Serves empirical accuracy metrics (`eval/eval_results.json`) across `300` multi-bucket stress variants (`accuracy_pct: 91.0`, `coverage_pct: 100.0`, `directional_errors: 0`, `calibration_ece: 0.0431`, plus `per_bucket` breakdown and 5×5 `confusion_matrix`).

---

### 7.4 Client Consumption Pipeline

The React frontend processes data through three distinct layers:

```
[FastAPI Backend] ──SSE HTTP Stream──► [frontend/src/api/genomeguide.js]
                                              │
                                        Reader Buffer &
                                        Event Parsing
                                              │
                                              ▼
                                 [useVariantAnalysis Hook]
                                  - status: 'loading' | 'success'
                                  - activeStep: 'parsing' | 'lookup'...
                                  - result: full JSON object
                                              │
                                              ▼
                                    [React Presentation UI]
                                  - Modal / Progress Bar
                                  - ResultsReport.jsx
                                  - Pipeline Traces Tab
```

1. **`genomeguide.js`**: Uses `fetch()` with `response.body.getReader()` and `TextDecoder`. Accumulates incoming byte chunks into a string buffer, splits on newlines (`\n\n`), parses `event: ` and `data: `, and invokes callbacks: `onProgress(data)`, `onResult(data)`, or `onError(msg)`.
2. **`useVariantAnalysis.js`**: React state management hook. Tracks `activeStep`, appends completed steps to `progress`, handles errors, and returns an `abort()` handle to cancel in-flight requests.
3. **`ResultsReport.jsx`**: Dynamically mounts when `result` is populated, rendering the Pathogenicity Banner, ACMG Criteria Pills, ClinVar Evidence, gnomAD Frequency Meter, authentic PubMed Cards, and Critic Verification Pills.

---

## 8. Observability, Telemetry & Failure Recovery

### 8.1 In-App Execution Trace Telemetry
For every executed variant, the backend records execution metrics for each state node. These metrics are transmitted in the final payload under the `traces` key and rendered in the **Pipeline Traces** tab:

```json
{
  "agent": "Parser Agent",
  "step": "HGVS Extraction & Normalization",
  "type": "LLM (Groq LPU)",
  "status": "success",
  "duration_ms": 280,
  "inputs": { "raw_input": "BRCA1 c.68_69delAG" },
  "outputs": { "gene": "BRCA1", "hgvs_c": "c.68_69delAG", "variant_type": "frameshift" }
}
```

### 8.2 LangSmith Cloud Tracing
GenomeGuide supports deep tracing via LangSmith v2. When configured in `backend/.env`:
```ini
LANGCHAIN_TRACING_V2=true
LANGCHAIN_ENDPOINT=https://api.smith.langchain.com
LANGCHAIN_API_KEY=lsv2_pt_...
LANGCHAIN_PROJECT=GenomeGuide
```
Every invocation automatically publishes tokens, prompt inputs, agent latencies, and state transitions to the LangSmith cloud monitoring dashboard.

### 8.3 Failure Recovery & Graceful Degradation

| Failure Mode | Detection Point | Automated Recovery Action |
| :--- | :--- | :--- |
| **Groq Cloud Outage / Empty Reasoning Output** | Node 1 / 4 / 5 | `max_tokens=1200/1500` prevents `openai/gpt-oss-120b` reasoning truncation; Parser falls back to `regex_parse_hgvs`, Explainer falls back to `_build_fallback_explanation`, and Critic passes if Stage 1 deterministic assertions succeed. |
| **NCBI E-Utilities Timeout** | Node 2A (ClinVar) | Logs warning, proceeds with `found=False`; classifier relies on gnomAD `GrpMax`, Ensembl, MyVariant, and LOF gene mechanisms. |
| **Ensembl VEP Timeout (`> 5s`)** | Node 2B (Ensembl) | Returns `None` without blocking pipeline; `parser_agent` signed `splice_offset` still protects against non-canonical splice `PVS1` errors. |
| **MyVariant / UniProt Timeout (`> 5s`)** | Node 2D (MyVariant) | Returns `None` gracefully; classifier skips `PM1`/`PP3`/`BP4` without failing. |
| **gnomAD GraphQL Outage** | Node 2C (gnomAD) | Falls back to ClinVar-recorded gnomAD allele frequency, or treats variant as absent (`PM2`). |
| **Client Disconnection** | HTTP Transport | Fast cleanup handle cancels stream reading cleanly. |
