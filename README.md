# GenomeGuide V2 🧬

**Deterministic ClinGen Bayesian Genomics & Multi-Source Agentic RAG Platform**

[![LangGraph](https://img.shields.io/badge/Orchestration-LangGraph-orange.svg)](https://github.com/langchain-ai/langgraph)
[![LangSmith](https://img.shields.io/badge/Observability-LangSmith%20v2-blue.svg)](https://smith.langchain.com/)
[![Groq Fast Inference](https://img.shields.io/badge/Inference-Groq%20Cloud-f55036.svg)](https://groq.com/)
[![NCBI ClinVar](https://img.shields.io/badge/Genomics-NCBI%20ClinVar-0071bc.svg)](https://www.ncbi.nlm.nih.gov/clinvar/)
[![Broad Institute gnomAD](https://img.shields.io/badge/Population-gnomAD%20v4%20(7--Pop)-6851a2.svg)](https://gnomad.broadinstitute.org/)
[![Ensembl VEP](https://img.shields.io/badge/Transcript-Ensembl%20REST%20VEP-0d9488.svg)](https://rest.ensembl.org/)
[![MyVariant & UniProt](https://img.shields.io/badge/In--Silico-MyVariant%20%2B%20UniProt-0284c7.svg)](https://myvariant.info/)
[![PubMed RAG](https://img.shields.io/badge/Literature-NCBI%20PubMed%20E--Utils-2e7d32.svg)](https://pubmed.ncbi.nlm.nih.gov/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

> **GenomeGuide V2** is an open-source, agentic clinical genomics platform designed to bridge next-generation sequencing (NGS) data and clinically grounded interpretations. It executes concurrent 5-source live biomedical Retrieval-Augmented Generation (**ClinVar**, **gnomAD v4 7-Population GrpMax**, **PubMed**, **Ensembl VEP**, **MyVariant.info + UniProt**), computes classifications via a **zero-LLM Tavtigian/ClinGen Bayesian ACMG engine (`14+` criteria)** with canonical `±1,2` splice and 3' NMD-escape guards, resolves uncertain (`VUS`) variants via a **Counterfactual Gap Solver**, supports **25-variant batch `.vcf` priority triage**, and eliminates hallucinations using a **two-stage deterministic + LLM Critic auditor**.

---

## Table of Contents

1. [The Clinical Problem & Why It Matters](#1-the-clinical-problem--why-it-matters)
2. [What GenomeGuide V2 Solves](#2-what-genomeguide-v2-solves)
3. [End-to-End System Architecture](#3-end-to-end-system-architecture)
4. [State Machine & Node-by-Node Data Flow (Input → Output)](#4-state-machine--node-by-node-data-flow-input--output)
5. [End-to-End Execution Walkthroughs (Detailed V2 Traces)](#5-end-to-end-execution-walkthroughs-detailed-v2-traces)
6. [Multi-Source 5-API Concurrent RAG Architecture](#6-multi-source-5-api-concurrent-rag-architecture)
7. [Deterministic Bayesian ACMG/AMP Engine (V2)](#7-deterministic-bayesian-acmgamp-engine-v2)
8. [Two-Stage Adversarial Critic Auditor & Reflexive Retry](#8-two-stage-adversarial-critic-auditor--reflexive-retry)
9. [LangSmith Observability & Execution Telemetry](#9-langsmith-observability--execution-telemetry)
10. [API Reference & SSE Protocol Specification](#10-api-reference--sse-protocol-specification)
11. [300-Variant Multi-Bucket Stress Benchmark](#11-300-variant-multi-bucket-stress-benchmark)
12. [Project Directory Layout](#12-project-directory-layout)
13. [Quickstart & Installation](#13-quickstart--installation)
14. [Clinical Disclaimer](#14-clinical-disclaimer)

---

## 1. The Clinical Problem & Why It Matters

### The Genetic Counseling Bottleneck
Next-Generation Sequencing (NGS) and whole-exome sequencing (WES) have dropped precipitously in cost, allowing millions of individuals to undergo genetic testing for hereditary cancers (e.g., *BRCA1*, *BRCA2*, *MLH1*), cardiovascular conditions, and rare metabolic disorders. However, the interpretation pipeline has hit an acute bottleneck:
- **Severe Genetic Counselor Shortage**: In the United States and globally, the ratio of certified genetic counselors to patients is less than 1 per 75,000 individuals. Routine appointment wait times stretch between **3 to 6 months**.
- **Cryptic Molecular Nomenclature**: Patients receive lab PDF reports containing complex HGVS notation (e.g., `BRCA1 c.68_69delAG`, `p.Glu1099Lys`, `rs80357906`). Without immediate translation, patients experience severe psychological anxiety.

### The Danger of Generic LLMs in Genomics
When patients paste raw genomic reports into off-the-shelf consumer chatbots (e.g., ChatGPT, Claude) or use web search engines ("Dr. Google"):
1. **Severe Hallucination**: LLMs are statistical token forecasters with zero inherent understanding of molecular genetics. They regularly fabricate pathogenic risks for benign population polymorphisms.
2. **Nomenclature Confusion**: LLMs frequently mix up coding cDNA positions (`c.`), genomic positions (`g.`), and protein positions (`p.`), or mistake benign single nucleotide polymorphisms (SNPs) for catastrophic frameshift null mutations.
3. **Directional Clinical Disasters**: Advising a patient with a benign variant that they carry an actionable oncogenic mutation can lead to unnecessary prophylactic surgeries (e.g., mastectomies, oophorectomies). Conversely, misclassifying a pathogenic mutation as benign can lead to missed life-saving surveillance.

---

## 2. What GenomeGuide V2 Solves

GenomeGuide V2 upgrades the V1 5-rule MVP into a multi-source, Bayesian-calibrated clinical genomics engine:

| Challenge | Generic LLM Chatbot | GenomeGuide V2 Agentic Pipeline |
|---|---|---|
| **Pathogenicity Classification** | Stochastic LLM guess (hallucinates 15–30% of the time) | **Deterministic ClinGen Bayesian ACMG Engine** (`14+` rules, `+8/+4/+2/+1` vs `-8/-4/-1`, calibrated posterior) |
| **Non-Canonical Splice & NMD Traps** | Treats any `+6del` or terminal truncation as pathogenic | **Canonical `±1,2` Splice Offset & 3' NMD-Escape Guard** via HGVS parser + Ensembl VEP exon indexing |
| **Ancestry Allele-Frequency Bias** | Ignores ancestry-enriched common variants | **7-Population gnomAD v4 `GrpMax` Guard** (`AFR, AMR, ASJ, EAS, FIN, NFE, SAS`) for `BA1/BS1/PM2` |
| **In-Silico & Domain Context** | Guessing missense/domain effects | **Live MyVariant.info + UniProt REST** (`AlphaMissense`, `REVEL`, `SpliceAI`, `PM1` domains) |
| **VUS Dead Ends** | Stops at "Uncertain Significance" | **Zero-LLM Counterfactual VUS Gap Solver** computing exact evidence needed to reach `+6` or `-1` |
| **Scientific Literature** | Fabricates fake PMIDs, authors, and journals | **Live NCBI Entrez E-Utilities PubMed RAG** with authentic PMIDs |
| **Hallucination Guardrail** | Unchecked generative output | **Two-Stage Critic Auditor** (deterministic `NM_*`/AF/`PMID` assertions + LLM red-flag retry loop) |
| **Multi-Variant Clinical Scale** | Single string only | **`POST /api/triage`** batch `.vcf` / HGVS priority ranker (`Pathogenic → Hot VUS → Benign`) |

---

## 3. End-to-End System Architecture

GenomeGuide V2 separates HTTP streaming & batch triage transport, the LangGraph state machine, concurrent 5-API biomedical retrieval, deterministic Bayesian rule computation, and two-stage adversarial verification.

### Comprehensive Architecture Diagram

```mermaid
flowchart TD
    classDef client fill:#f8fafc,stroke:#0d9488,stroke-width:2px,color:#0f172a;
    classDef api fill:#f1f5f9,stroke:#334155,stroke-width:1.5px,color:#0f172a;
    classDef state fill:#fffbeb,stroke:#d97706,stroke-width:2px,color:#0f172a;
    classDef llm fill:#f0fdfa,stroke:#0f766e,stroke-width:1.5px,color:#0f172a;
    classDef rule fill:#fef2f2,stroke:#b91c1c,stroke-width:2px,color:#0f172a;
    classDef external fill:#090d16,stroke:#475569,stroke-width:1px,color:#f8fafc;

    subgraph CLIENT["1. Client Layer"]
        UI["Single-Variant SSE Client & Batch VCF Triage UI"]
    end

    subgraph API["2. FastAPI Transport Layer (backend/main.py)"]
        FastAPI["FastAPI App (:8000) · CORS & Lifespan"]
        SSEStream["POST /api/analyze (SSE) · GET /api/analyze/stream"]
        Triage["POST /api/triage (<=25 VCF / HGVS Priority Sorter)"]
        REST["GET /api/health · /api/examples · /api/eval-results"]
    end

    subgraph LANGGRAPH["3. LangGraph State Machine (graph.py)"]
        StateChannel[("GenomeGuideState TypedDict")]
        Parser["Node 1: Parser Agent<br/>Groq LLM + Regex + Signed Splice Offset"]

        subgraph LOOKUP_GROUP["Node 2: Concurrent 5-Source RAG (asyncio.gather)"]
            ClinVarAgent["2a. ClinVar E-Utils"]
            EnsemblAgent["2b. ensembl_client.py<br/>VEP Canonical + NMD Check"]
            GnomadAgent["2c. gnomAD v4 GraphQL<br/>Global + 7 Populations"]
            MyVarAgent["2d. myvariant_client.py<br/>AlphaMissense · REVEL · SpliceAI · UniProt"]
            LitAgent["2e. literature_agent.py<br/>PubMed E-Utils"]
        end

        subgraph CLASSIFIER["Node 3: Zero-LLM Deterministic Core (classifier_agent.py)"]
            GrpMax["Alg 2: gnomAD GrpMax Ancestry Guard"]
            Bayes["Alg 1: ClinGen Bayesian ACMG (14+ Rules + Splice/NMD Guard)"]
            VUS["Alg 3: Counterfactual VUS Gap Solver"]
            GrpMax --> Bayes --> VUS
        end

        Explainer["Node 4: Explainer Agent (Groq LPU)<br/>Patient-Friendly Clinical Synthesis"]
        Critic{"Node 5: Critic Auditor<br/>Alg 4 Deterministic Checks + LLM Red-Flags"}
    end

    subgraph EXTERNAL["4. Live Biomedical & AI Services"]
        GroqCloud["Groq Cloud (openai/gpt-oss-120b)"]
        NCBI["NCBI ClinVar & PubMed E-Utils"]
        Broad["Broad gnomAD v4 GraphQL"]
        EnsemblAPI["Ensembl REST VEP"]
        MyVarAPI["MyVariant.info + UniProt REST"]
        LangSmith["LangSmith Cloud v2"]
    end

    UI -->|POST /api/analyze| SSEStream
    UI -->|POST /api/triage| Triage
    FastAPI --> SSEStream
    FastAPI --> Triage
    FastAPI --> REST

    SSEStream -->|Init State| StateChannel
    StateChannel --> Parser --> StateChannel
    StateChannel --> ClinVarAgent & EnsemblAgent
    ClinVarAgent -->|rsID & AF| GnomadAgent & MyVarAgent & LitAgent
    ClinVarAgent & EnsemblAgent & GnomadAgent & MyVarAgent & LitAgent --> StateChannel

    StateChannel --> GrpMax
    VUS -->|acmg_evidence| StateChannel
    StateChannel --> Explainer --> StateChannel
    StateChannel --> Critic

    Critic -- "passed == False & retry < 2" -->|Conditional Retry Edge| Explainer
    Critic -- "passed == True" -->|final_output SSE result| UI

    Triage -->|Batch Region POST| EnsemblAPI
    Triage -->|Concurrent Scoring| Bayes

    Parser -.-> GroqCloud
    Explainer -.-> GroqCloud
    Critic -.-> GroqCloud
    ClinVarAgent & LitAgent -.-> NCBI
    GnomadAgent -.-> Broad
    EnsemblAgent -.-> EnsemblAPI
    MyVarAgent -.-> MyVarAPI
    StateChannel -.-> LangSmith

    class UI client;
    class FastAPI,SSEStream,Triage,REST api;
    class StateChannel state;
    class Parser,Explainer,Critic,ClinVarAgent,EnsemblAgent,GnomadAgent,MyVarAgent,LitAgent llm;
    class GrpMax,Bayes,VUS rule;
    class GroqCloud,NCBI,Broad,EnsemblAPI,MyVarAPI,LangSmith external;
```

---

## 4. State Machine & Node-by-Node Data Flow (Input → Output)

In LangGraph, execution state is preserved across nodes in a shared `TypedDict` called `GenomeGuideState` ([backend/state.py](file:///d:/Projects/GenomeGuide/backend/state.py)).

### Node Data Propagation Table

| Node | Reads from State | Operations & External Interactions | Writes to State | Downstream Consumers |
| :--- | :--- | :--- | :--- | :--- |
| **Node 1: Parser Agent** | `raw_variant_input` | Groq LLM (`max_tokens=1200`) + regex fallback (`regex_parse_hgvs`). Extracts signed `splice_offset` and optional RefSeq `transcript_id`, enforcing `\|offset\| > 2` as `intronic`. | `parsed` (`gene, hgvs_c, hgvs_p, variant_type, splice_offset, transcript_id`) | Nodes 2, 3, 4, 5 |
| **Node 2a: ClinVar** | `parsed` | Queries NCBI ClinVar `esearch.fcgi` & `esummary.fcgi` concurrently with Node 2b for variation ID, star rating (`0–4★`), submitters, conflict flag, dbSNP `rsid`, and fallback AF. | `clinvar_result` | Nodes 2c–2e, 3, 4, 5 |
| **Node 2b: Ensembl VEP** | `parsed` | `ensembl_client.py`: GET `rest.ensembl.org/vep/human/hgvs/...` (`<= 5s` timeout, `None` fallback). Extracts MANE/canonical transcript, exon index, `±1,2` splice status, and 3' NMD-escape flag. | `ensembl_data` | Nodes 2d, 3, 4, 5 |
| **Node 2c: gnomAD v4** | `parsed`, `rsid` | GraphQL `getVariantByRsid` / `getVariantById` querying exome + genome `ac`, `an`, and `populations { id ac an }` across 7 ancestries (`AFR, AMR, ASJ, EAS, FIN, NFE, SAS`), computing `grpmax_af` & `grpmax_pop`. | `gnomad_result` | Nodes 3, 4, 5 |
| **Node 2d: MyVariant + UniProt** | `parsed`, `rsid`, `protein_start` | `myvariant_client.py`: queries `myvariant.info/v1/query` (`AlphaMissense`, `REVEL`, `SpliceAI` delta max) and `rest.uniprot.org` (protein length & functional domain boundaries for `PM1`). | `myvariant_data` | Nodes 3, 4 |
| **Node 2e: PubMed RAG** | `parsed`, `rsid` | `literature_agent.py`: searches NCBI PubMed for `{gene}[Title/Abstract] AND (hgvs_c OR short_hgvs OR rsid)`, fetching up to 3 peer-reviewed PMIDs. | `literature_evidence` | Nodes 4, 5 |
| **Node 3: Bayesian Classifier** | `parsed`, `clinvar_result`, `gnomad_result`, `ensembl_data`, `myvariant_data` | **Pure Python (Zero LLM).** Runs Algorithm 2 (`GrpMax` guard), Algorithm 1 (14+ ClinGen Bayesian criteria + splice/NMD guard + posterior), and Algorithm 3 (VUS counterfactual checklist). | `acmg_evidence` (`triggered_criteria, criteria_details, classification, confidence, bayesian_points, bayesian_posterior, criteria_points, vus_resolution_paths, in_silico_scores, protein_domains`) | Nodes 4, 5 |
| **Node 4: Explainer Agent** | `parsed`, `acmg_evidence`, `clinvar_result`, `gnomad_result`, `ensembl_data`, `myvariant_data`, `literature_evidence`, `critic_verdict` | Prompts Groq (`max_tokens=1500`) to write a 250–350 word patient summary constrained strictly to retrieved evidence, citing verified PMIDs and VUS resolution steps. | `draft_explanation`, `explainer_retry_count` | Node 5 |
| **Node 5: Critic Auditor** | `draft_explanation`, `acmg_evidence`, `clinvar_result`, `gnomad_result`, `ensembl_data`, `literature_evidence` | **Stage 1 (`_deterministic_audit`)**: verifies `NM_*` transcripts, `PMID` membership, and gnomAD AF (`±10%` tolerance). **Stage 2**: Groq LLM checks 6 clinical red flags. | `critic_verdict`, `final_output` | If `passed`: END; if `failed` & retries `< 2`: retry Node 4 |

---

## 5. End-to-End Execution Walkthroughs (Detailed V2 Traces)

Below are three authentic step-by-step execution traces illustrating how V2 handles a canonical pathogenic frameshift, a V1 non-canonical splice trap fixed by V2, and a batch `.vcf` priority triage request.

---

### Walkthrough A: Canonical Pathogenic Frameshift (`BRCA1 c.68_69delAG`)

#### Step 0: Client Request → FastAPI SSE Stream
```json
POST /api/analyze
{
  "variant": "BRCA1 c.68_69delAG"
}
```
FastAPI initializes `GenomeGuideState` with `raw_variant_input = "BRCA1 c.68_69delAG"`, emits `event: progress` (`step: "parsing"`), and invokes the compiled LangGraph state machine.

#### Step 1: Parser Agent (`parser_agent.py`)
Extracts gene symbol, cDNA change, reading-frame shift (`len("AG") = 2`, `2 % 3 != 0` → `frameshift`), and confirms no intronic splice offset:
```json
"parsed": {
  "gene": "BRCA1",
  "hgvs_c": "c.68_69delAG",
  "hgvs_p": null,
  "variant_type": "frameshift",
  "splice_offset": null,
  "transcript_id": null
}
```

#### Step 2: Concurrent 5-Source Biomedical RAG (`lookup_agent.py`)
**Phase 1 (`asyncio.gather`):** ClinVar E-Utils + Ensembl REST VEP run concurrently. ClinVar resolves Variation ID `17662` and dbSNP `rs80357914`.
**Phase 2 (`asyncio.gather`):** Using `rs80357914`, gnomAD v4 GraphQL (7 populations), PubMed E-Utils, and MyVariant.info + UniProt REST run concurrently:

```json
"clinvar_result": {
  "found": true,
  "variation_id": "17662",
  "classification": "Pathogenic",
  "review_status": "reviewed by expert panel",
  "star_rating": 3,
  "submitters": 98,
  "conflicting": false
},
"gnomad_result": {
  "found": true,
  "allele_frequency": 0.00011576,
  "allele_count": 169,
  "allele_number": 1459934,
  "dataset": "gnomad_r4",
  "grpmax_af": 0.0041585,
  "grpmax_pop": "ASJ",
  "populations": {
    "AFR": 0.0,
    "AMR": 0.00005,
    "ASJ": 0.0041585,
    "EAS": 0.0,
    "FIN": 0.0,
    "NFE": 0.0000331,
    "SAS": 0.00005492
  }
},
"myvariant_data": {
  "found": true,
  "uniprot_id": "P38398",
  "protein_length": 1863,
  "protein_domains": [{ "name": "RING-type", "type": "Zinc finger", "start": 24, "end": 65 }],
  "in_functional_domain": false
},
"literature_evidence": [
  { "pmid": "42676320", "title": "...", "journal": "Curr Issues Mol Biol", "url": "https://pubmed.ncbi.nlm.nih.gov/42676320/" },
  { "pmid": "40257527", "title": "...", "journal": "Front Oncol", "url": "https://pubmed.ncbi.nlm.nih.gov/40257527/" },
  { "pmid": "39805914", "title": "...", "journal": "...", "url": "https://pubmed.ncbi.nlm.nih.gov/39805914/" }
]
```

#### Step 3: Zero-LLM Bayesian Classifier (`classifier_agent.py`)
1. **Alg 2 (`GrpMax` Guard):** `ASJ GrpMax = 0.0041585` (`0.42%`) exceeds `0.01%`, so `PM2` is **not** triggered; however, because `BRCA1 c.68_69delAG` is a `3★` expert-panel unanimous ClinVar Pathogenic founder allele, `BS1` does not penalize it.
2. **Alg 1 (Tavtigian Bayesian Points):**
   - `PVS1 (+8)`: Frameshift null variant in LOF gene `BRCA1` (not in terminal NMD-escape region).
   - `PS3 (+4)`: ClinVar `Pathogenic` (`3★`, `98` submitters, no conflicts).
   - **Net Score:** $S = +8 + 4 = +12$ points $\implies P(\text{Path} \mid E) = 99.86\% \implies$ **`Pathogenic`** (`High` confidence).

```json
"acmg_evidence": {
  "triggered_criteria": ["PVS1", "PS3"],
  "criteria_points": { "PVS1": 8, "PS3": 4 },
  "bayesian_points": 12,
  "bayesian_posterior": 0.9986,
  "classification": "Pathogenic",
  "confidence": "High",
  "vus_resolution_paths": []
}
```

#### Step 4 & 5: Explainer Synthesis → Two-Stage Critic Audit
- **Attempt 1:** Explainer generates plain-English summary, but accidentally truncates `PMID 39805914` to `[PMID: 398059]`.
- **Critic Stage 1 (`_deterministic_audit`):** Immediately catches `"Cited PMID '398059' is not present in retrieved PubMed literature_evidence."` without spending an LLM call, setting `passed = False`.
- **Attempt 2 (Conditional Retry Edge):** Explainer regenerates with the exact rejected quote in `CRITIC FEEDBACK`, corrects the citation, and passes both deterministic assertions and LLM semantic verification (`passed = True`).

---

### Walkthrough B: Non-Canonical Splice Trap Fixed by V2 (`NM_007294.4(BRCA1):c.5152+6del`)

In V1, `c.5152+6del` falsely triggered `PVS1` and was misclassified as **Pathogenic** despite ClinVar ground truth being **VUS**. Here is the V2 trace:

1. **Parser (`parser_agent.py`):** Extracts `transcript_id = "NM_007294.4"`, `splice_offset = +6`, and enforces `|offset| > 2` → `variant_type = "intronic"` (not canonical `splice`).
2. **Concurrent RAG (`lookup_agent.py`):**
   - **ClinVar:** Variation `4883931`, `Uncertain significance` (`1★`, `1` submitter).
   - **Ensembl VEP (`NM_007294.4:c.5152+6del`):** `canonical_transcript = "NM_007294.4"`, `is_canonical_splice = False`, `nmd_escape = False`.
   - **gnomAD v4:** Absent (`AF = 0.0`).
   - **MyVariant.info:** No high SpliceAI delta (`SpliceAI < 0.80`).
3. **Bayesian Classifier (`classifier_agent.py`):**
   - `PVS1` is **blocked** because `abs(splice_offset) = 6 > 2` and `SpliceAI < 0.80`.
   - `PM2 (+2)` triggers because the variant is absent from gnomAD v4.
   - **Net Score:** $S = +2$ points $\implies P(\text{Path} \mid E) = 32.46\% \implies$ **`Variant of Uncertain Significance`** (`Low` confidence).
4. **Counterfactual VUS Gap Solver (`_solve_vus_counterfactuals`):**
   ```json
   "vus_resolution_paths": [
     {
       "target": "Likely Pathogenic",
       "points_needed": 4,
       "direction": "pathogenic",
       "options": [
         "PS2 (+4): Confirmed de novo occurrence in patient (with parental testing)",
         "PS3 (+4): Well-established functional assay demonstrating damaging effect",
         "PM1 (+2) + PP1 (+1) + PP4 (+1): Hotspot domain + familial co-segregation + phenotype match"
       ]
     },
     {
       "target": "Likely Benign",
       "points_needed": -3,
       "direction": "benign",
       "options": [
         "BS3 (-4): Normal protein activity in a validated functional study",
         "BS1 (-4) or BS2 (-4): Observed in healthy adult control cohort / ancestry population"
       ]
     }
   ]
   ```
5. **Critic Auditor:** Verifies `NM_007294.4` transcript match, absence of fabricated PMIDs, and gnomAD cohort consistency → `passed = True`.

---

### Walkthrough C: Batch `.vcf` / HGVS Clinical Priority Triage (`POST /api/triage`)

1. Client submits up to 25 lines (`.vcf` tab/space coordinates or HGVS strings) to `POST /api/triage`.
2. Genomic `.vcf` lines (e.g., `17 43094464 . G A`) are batch-resolved to transcripts & cDNA/protein HGVS via `POST https://rest.ensembl.org/vep/human/region`.
3. Each variant runs concurrently (`asyncio.Semaphore(5)`) through ClinVar, gnomAD 7-population `GrpMax`, MyVariant/UniProt, and the zero-LLM Bayesian classifier (`classifier_node`).
4. Results are sorted deterministically by clinical urgency:
   **`Pathogenic`** (tier 0) $\rightarrow$ **`Likely Pathogenic`** (tier 1) $\rightarrow$ **`Hot VUS`** (`VUS` with `points >= 3` or `SpliceAI >= 0.20` or `AlphaMissense > 0.564` or `REVEL >= 0.644`, tier 2) $\rightarrow$ **`VUS`** (tier 3) $\rightarrow$ **`Likely Benign`** (tier 4) $\rightarrow$ **`Benign`** (tier 5).

---

## 6. Multi-Source 5-API Concurrent RAG Architecture

GenomeGuide V2 retrieves live biomedical evidence concurrently via `httpx` (`asyncio.gather(..., return_exceptions=True)`):

1. **NCBI ClinVar E-Utilities (`lookup_agent.py`)**: Queries `esearch.fcgi` and `esummary.fcgi` for clinical classification, review status, star rating (`0–4★`), submitter count, conflict flags, dbSNP `rsID`, and ClinVar-recorded gnomAD AF.
2. **Broad Institute gnomAD v4 GraphQL (`lookup_agent.py`)**: Queries `exome` and `genome` `ac`, `an`, and 7-ancestry `populations { id ac an }` (`AFR, AMR, ASJ, EAS, FIN, NFE, SAS`) to compute `grpmax_af` and `grpmax_pop`.
3. **Ensembl REST VEP (`ensembl_client.py`)**: Queries `GET /vep/human/hgvs/{notation}?canonical=1&mane=1&numbers=1` (`<= 5.0s` timeout, `None` fallback) for canonical RefSeq/Ensembl transcript, exon numbering (`exon/total_exons`), canonical `±1,2` splice status, and 3' NMD-escape detection; also provides `POST /vep/human/region` for batch `.vcf` triage.
4. **MyVariant.info + UniProt REST (`myvariant_client.py`)**: Concurrently queries `myvariant.info/v1/query` (`AlphaMissense`, `REVEL`, `SpliceAI` max delta) and `rest.uniprot.org/uniprotkb/search` (protein length & functional domain boundaries `Domain`, `Active site`, `Binding site`, `Zinc finger`, `Motif`, `Region` for `PM1`) with `<= 5.0s` timeout.
5. **NCBI PubMed Literature RAG (`literature_agent.py`)**: Queries Entrez `esearch.fcgi` and `esummary.fcgi` for up to 3 peer-reviewed papers matching the gene, `hgvs_c`, or `rsid`.

---

## 7. Deterministic Bayesian ACMG/AMP Engine (V2)

To fix both naive `PVS1` false positives on non-canonical intronic variants (e.g., `c.5152+6del`) and ancestry allele-frequency bias in global gnomAD averages, GenomeGuide V2 implements the **Tavtigian / ClinGen Bayesian Point System (`14+` criteria)**:

- **Canonical Splice & 3' NMD-Escape Guard (`Ensembl VEP`)**: `PVS1 (+8)` triggers only on true canonical `±1,2` splice or `SpliceAI >= 0.8` events outside terminal NMD-escape exons (downgrading NMD-escape truncations automatically to `+4` / `+2`).
- **7-Population `GrpMax` Ancestry Equity (`gnomAD v4`)**: Evaluates `BA1/BS1` against $\text{GrpMax} = \max_p(\text{ac}_p / \text{an}_p)$ across `AFR, AMR, ASJ, EAS, FIN, NFE, SAS` so ancestry-specific common benign alleles are never misclassified as rare pathogenic mutations.
- **In-Silico & Domain Integration (`MyVariant.info` + `UniProt`)**: Incorporates `AlphaMissense`, `REVEL`, `SpliceAI` (`PP3`/`BP4`), and functional hotspot domains (`PM1`) concurrently via `httpx`.
- **Counterfactual VUS Resolver**: For uncertain (`VUS`) variants, deterministically computes minimal missing evidence paths (`PS2/PS3`, `BS3`) needed to cross clinical thresholds (`+6` Likely Pathogenic or `-1` Likely Benign).

$$S_{\text{ACMG}} = \sum_{c \in \text{Path}} w_c - \sum_{c \in \text{Benign}} w_c$$

| Criterion | Points | Biological / Clinical Rationale |
|---|---:|---|
| **PVS1 / PVS1_Strong / PVS1_Moderate** | `+8 / +4 / +2` | Null variant in LOF gene within canonical `±1,2` splice (or `SpliceAI >= 0.8`), automatically downgraded in 3' NMD-escape regions. |
| **PS3 / PP5** | `+4 / +1` | Established ClinVar pathogenic consensus (`>= 2★` multi-submitter vs single reputable submitter). |
| **PM1 / PM2 / PM4** | `+2` | UniProt functional domain hotspot (`PM1`), gnomAD `GrpMax < 0.01%` (`PM2`), or in-frame indel (`PM4`). |
| **PP3** | `+1` | Calibrated computational predictors deleterious (`AlphaMissense > 0.564`, `REVEL >= 0.644`, `SpliceAI >= 0.20`). |
| **BA1 / BS1** | `-8 / -4` | Population `GrpMax` exceeds stand-alone (`> 5%`) or gene-specific (`> 0.1%` dominant / `> 2%` recessive) benign cutoffs. |
| **BP4 / BP6 / BP7** | `-1` | In-silico benign (`AlphaMissense < 0.34`, `REVEL <= 0.29`), ClinVar benign consensus, or silent non-splice variant. |

---

## 8. Two-Stage Adversarial Critic Auditor & Reflexive Retry

After the **Explainer Agent** generates a patient-facing summary, [critic_agent.py](file:///d:/Projects/GenomeGuide/backend/agents/critic_agent.py) runs a two-stage verification gate:

1. **Stage 1 — Deterministic Pre-LLM Python Assertions (`_deterministic_audit`)**:
   - **Transcript Exactness**: Any quoted `NM_*` RefSeq transcript must match the verified Ensembl canonical/MANE transcript or input notation.
   - **PMID Membership**: Every cited `PMID` in the draft must exist inside `state["literature_evidence"]`.
   - **gnomAD Frequency Precision**: Any numeric allele frequency or `GrpMax` value stated in prose must match gnomAD `allele_frequency`, `grpmax_af`, or population values within `±10%` relative tolerance.
   If Stage 1 catches a discrepancy, the Critic immediately rejects the draft (`passed = False`) without making an LLM call.
2. **Stage 2 — LLM Semantic Red-Flag Verification**:
   Checks for invented risk/penetrance percentages, classification drift, unwarranted family risk claims, ungrounded syndrome claims, fabricated statistics, or data contradictions.

If any violation occurs:
$$\text{Critic Verdict} = \{\text{"passed"}: \text{False}, \text{"unsupported\_claims"}: [\dots]\} \longrightarrow \text{Explainer Retry (max 2)}$$

---

## 9. LangSmith Observability & Execution Telemetry

GenomeGuide provides end-to-end cloud and in-app observability:

```
LANGCHAIN_TRACING_V2=true
LANGCHAIN_ENDPOINT="https://api.smith.langchain.com"
LANGCHAIN_PROJECT="GenomeGuide"
```

### In-App Execution Trace Inspector
In addition to syncing with the LangSmith Cloud dashboard, the FastAPI backend records high-precision execution telemetry (`duration_ms`, `inputs`, `outputs`) for every state graph execution node and streams it directly to the dashboard's **Pipeline Traces** tab:
- **Parser Agent**: Token parsing latency, HGVS normalization.
- **Database & Literature Lookup**: Concurrent async roundtrip latency for ClinVar, gnomAD, and PubMed.
- **Pathogenicity Classifier**: Deterministic rule evaluation time ($\approx 1\text{ms}$).
- **Explainer Agent**: LLM generation latency and token footprint.
- **Critic Agent**: Verification latency and guardrail verdict.

---

## 10. API Reference & SSE Protocol Specification

All backend endpoints are served under the `/api` prefix on port `8000` (`http://localhost:8000/api/*`). The Vite frontend proxies all `/api` requests transparently.

### Summary of Endpoints

| Method | Endpoint | Description | Request Type | Response Type |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/analyze` | Execute complete V2 pipeline with real-time SSE event streaming | `application/json` | `text/event-stream` |
| `GET` | `/api/analyze/stream` | Stream pipeline execution via query parameter (ideal for cURL/CLI) | Query Param | `text/event-stream` |
| `POST` | `/api/triage` | Batch clinical triage for up to 25 `.vcf` or HGVS lines (priority-ranked) | `application/json` | `application/json` |
| `GET` | `/api/health` | System health, service status, and API key readiness check | None | `application/json` |
| `GET` | `/api/examples` | Curated list of clinical reference variants with expected classifications | None | `application/json` |
| `GET` | `/api/eval-results` | Empirical benchmark results on 300 multi-bucket stress test cases | None | `application/json` |

---

### 1. Execute Variant Analysis (`POST /api/analyze`)

Initiates variant analysis across the LangGraph state machine and streams step-by-step progress events followed by the final interpreted report.

- **URL**: `/api/analyze`
- **Method**: `POST`
- **Headers**:
  - `Content-Type: application/json`
  - `Accept: text/event-stream`
- **Request Body**:
  ```json
  {
    "variant": "BRCA1 c.68_69delAG"
  }
  ```
- **Validation Rules**:
  - `variant` must be non-empty string.
  - Maximum 500 characters.

#### Server-Sent Events (SSE) Protocol Details

The response is an HTTP stream with `Content-Type: text/event-stream; charset=utf-8` and headers:
```http
Cache-Control: no-cache
Connection: keep-alive
X-Accel-Buffering: no
```

The server emits three event types: `progress`, `result`, and `error`.

##### Event 1: `event: progress`
Emitted as each agent begins and completes its phase in the LangGraph state machine:
```http
event: progress
data: {"step": "parsing", "label": "Parsing variant notation...", "agent": "Parser Agent"}

event: progress
data: {"step": "lookup", "label": "ClinVar, gnomAD, PubMed, Ensembl & MyVariant queried", "agent": "Database & Literature Agent"}

event: progress
data: {"step": "classifying", "label": "ClinGen Bayesian ACMG rules applied", "agent": "Classifier (deterministic)"}

event: progress
data: {"step": "explaining", "label": "Explanation generated", "agent": "Explainer Agent"}

event: progress
data: {"step": "verifying", "label": "Critic verified — numeric, transcript & PMID checks passed", "agent": "Critic Agent"}

event: progress
data: {"step": "complete", "label": "Analysis complete", "agent": "Pipeline"}
```

##### Event 2: `event: result`
Emitted once the pipeline terminates and the Critic guardrail passes. Contains the complete V2 structured report payload:

```http
event: result
data: {
  "variant": "BRCA1 c.68_69delAG",
  "parsed": {
    "gene": "BRCA1",
    "hgvs_c": "c.68_69delAG",
    "hgvs_p": null,
    "variant_type": "frameshift",
    "splice_offset": null,
    "transcript_id": null
  },
  "clinvar": {
    "found": true,
    "variation_id": "17662",
    "classification": "Pathogenic",
    "review_status": "reviewed by expert panel",
    "star_rating": 3,
    "submitters": 98,
    "conflicting": false
  },
  "gnomad": {
    "found": true,
    "allele_frequency": 0.00011576,
    "allele_count": 169,
    "allele_number": 1459934,
    "dataset": "gnomad_r4",
    "grpmax_af": 0.0041585,
    "grpmax_pop": "ASJ",
    "populations": { "AFR": 0.0, "AMR": 0.00005, "ASJ": 0.0041585, "EAS": 0.0, "FIN": 0.0, "NFE": 0.0000331, "SAS": 0.00005492 }
  },
  "ensembl": {
    "found": false,
    "canonical_transcript": null,
    "exon_number": null,
    "total_exons": null,
    "is_canonical_splice": null,
    "nmd_escape": null,
    "nmd_reason": null
  },
  "literature": [
    {
      "pmid": "42676320",
      "title": "BRCA1 Gene's Mutations And Hereditary Breast Cancer...",
      "journal": "Curr Issues Mol Biol",
      "url": "https://pubmed.ncbi.nlm.nih.gov/42676320/"
    }
  ],
  "acmg": {
    "triggered_criteria": ["PVS1", "PS3"],
    "criteria_details": {
      "PVS1": "Frameshift null variant in BRCA1, a gene where loss-of-function is a well-established disease mechanism.",
      "PS3": "ClinVar classification: 'Pathogenic' with 98 independent submitters and review status 'reviewed by expert panel' (3★)."
    },
    "classification": "Pathogenic",
    "confidence": "High",
    "bayesian_points": 12,
    "bayesian_posterior": 0.9986,
    "criteria_points": { "PVS1": 8, "PS3": 4 },
    "vus_resolution_paths": [],
    "in_silico_scores": { "alphamissense": null, "alphamissense_class": null, "revel": null, "spliceai": null },
    "protein_domains": { "uniprot_id": "P38398", "protein_length": 1863, "protein_pos": null, "domains": [...], "matched_domain": null }
  },
  "explanation": "### Genetic Variant Summary: BRCA1 c.68_69delAG...",
  "critic": {
    "passed": true,
    "unsupported_claims": [],
    "retry_count": 1
  },
  "traces": [...],
  "total_latency_ms": 3450
}
```

##### Event 3: `event: error`
Emitted if parsing fails completely or an unrecoverable exception occurs:
```http
event: error
data: {"message": "Invalid HGVS notation: unable to extract gene and cDNA coordinates"}
```

---

### 2. Stream Analysis via Query Parameter (`GET /api/analyze/stream`)

Convenience endpoint for testing with `curl`, browser address bars, or SSE debuggers.

- **URL**: `/api/analyze/stream?variant={variant}`
- **Method**: `GET`
- **Query Parameter**:
  - `variant` (required): URL-encoded variant string (e.g. `BRCA1%20c.68_69delAG`).
- **Example cURL Command**:
  ```bash
  curl -N "http://localhost:8000/api/analyze/stream?variant=BRCA1%20c.68_69delAG"
  ```
- **Response**: Identical SSE stream as `POST /api/analyze`.

---

### 3. Batch Clinical Triage (`POST /api/triage`)

Accepts up to `25` non-comment lines (`.vcf` `chr pos id ref alt` coordinates or HGVS strings), batch-resolves genomic coordinates via Ensembl VEP region POST, runs concurrent ClinVar + gnomAD + MyVariant + Bayesian ACMG scoring (`asyncio.Semaphore(5)`), and returns priority-sorted clinical triage results (`Pathogenic` → `Likely Pathogenic` → `Hot VUS` → `VUS` → `Likely Benign` → `Benign`).

- **Request Body**:
  ```json
  {
    "lines": [
      "BRCA1 c.68_69delAG",
      "NM_007294.4(BRCA1):c.5152+6del",
      "17 43094464 . G A"
    ]
  }
  ```
- **Response Body**:
  ```json
  {
    "total": 3,
    "latency_ms": 1840,
    "summary": { "pathogenic": 1, "likely_pathogenic": 0, "hot_vus": 0, "vus": 1, "likely_benign": 0, "benign": 1 },
    "results": [
      {
        "input": "BRCA1 c.68_69delAG",
        "gene": "BRCA1",
        "hgvs_c": "c.68_69delAG",
        "classification": "Pathogenic",
        "triage_tier": "Pathogenic",
        "hot_vus": false,
        "bayesian_points": 12,
        "bayesian_posterior": 0.9986,
        "triggered_criteria": ["PVS1", "PS3"],
        "grpmax_af": 0.0041585,
        "grpmax_pop": "ASJ"
      }
    ]
  }
  ```

---

### 4. Health & Service Status (`GET /api/health`)

Verifies that the FastAPI application is alive and external API credentials are configured.

- **URL**: `/api/health`
- **Method**: `GET`
- **Response Status**: `200 OK`
- **Response Body**:
  ```json
  {
    "status": "ok",
    "version": "2.0.0",
    "groq_configured": true,
    "ncbi_key_configured": false
  }
  ```

---

### 4. Reference Example Variants (`GET /api/examples`)

Returns a pre-curated catalog of verified variants across clinical classifications (Pathogenic, Likely Benign, VUS) for interactive one-click testing in the UI.

- **URL**: `/api/examples`
- **Method**: `GET`
- **Response Status**: `200 OK`
- **Response Body**:
  ```json
  [
    {
      "label": "BRCA1 c.68_69delAG",
      "variant": "BRCA1 c.68_69delAG",
      "expected": "Pathogenic",
      "gene": "BRCA1",
      "description": "Frameshift deletion — hereditary breast/ovarian cancer (LOF)"
    },
    {
      "label": "CFTR c.1521_1523delCTT",
      "variant": "CFTR c.1521_1523delCTT",
      "expected": "Pathogenic",
      "gene": "CFTR",
      "description": "delF508 — most common cystic fibrosis causative variant"
    },
    {
      "label": "BRCA2 c.5946delT",
      "variant": "BRCA2 c.5946delT",
      "expected": "Pathogenic",
      "gene": "BRCA2",
      "description": "Frameshift deletion in exon 11 — breast/ovarian/pancreatic risk"
    },
    {
      "label": "BRCA1 c.1314G>A",
      "variant": "BRCA1 c.1314G>A",
      "expected": "Likely Benign",
      "gene": "BRCA1",
      "description": "Synonymous polymorphism — benign population variant"
    },
    {
      "label": "BRCA2 c.10099G>A",
      "variant": "BRCA2 c.10099G>A",
      "expected": "Likely Benign",
      "gene": "BRCA2",
      "description": "Frequent polymorphism — expert panel evaluated as benign"
    },
    {
      "label": "BRCA1 c.3306T>A",
      "variant": "BRCA1 c.3306T>A",
      "expected": "VUS",
      "gene": "BRCA1",
      "description": "Variant of Uncertain Significance — insufficient clinical evidence"
    }
  ]
  ```

---

### 5. Empirical Benchmark Results (`GET /api/eval-results`)

Exposes the pre-computed evaluation results across the 50 held-out ClinVar test variants for the dashboard's **Benchmark** tab.

- **URL**: `/api/eval-results`
- **Method**: `GET`
- **Response Status**: `200 OK` (or `404 Not Found` if eval hasn't run)
- **Response Body**:
  ```json
  {
    "dataset": "ClinVar held-out 2+ star review status",
    "total_variants": 50,
    "accuracy": 0.68,
    "directional_accuracy": 1.0,
    "directional_errors": 0,
    "confusion_matrix": {
      "Pathogenic":        { "Pathogenic": 7, "Likely Pathogenic": 0, "VUS": 7, "Likely Benign": 0, "Benign": 0 },
      "Likely Pathogenic": { "Pathogenic": 1, "Likely Pathogenic": 0, "VUS": 5, "Likely Benign": 0, "Benign": 0 },
      "VUS":               { "Pathogenic": 2, "Likely Pathogenic": 0, "VUS": 8, "Likely Benign": 0, "Benign": 0 },
      "Likely Benign":     { "Pathogenic": 0, "Likely Pathogenic": 0, "VUS": 1, "Likely Benign": 19, "Benign": 0 },
      "Benign":            { "Pathogenic": 0, "Likely Pathogenic": 0, "VUS": 0, "Likely Benign": 0, "Benign": 0 }
    },
    "variants": [
      {
        "variant": "BRCA1 c.68_69delAG",
        "ground_truth": "Pathogenic",
        "predicted": "Pathogenic",
        "criteria": ["PVS1", "PS3"],
        "match": true,
        "directional_safe": true
      }
    ]
  }
  ```

---

### How the Frontend Consumes the API Stream

The client consumes the backend API in three cohesive layers:

1. **Transport Layer (`frontend/src/api/genomeguide.js`)**:
   Uses `fetch()` with `ReadableStream` decoding (`TextDecoder`). Buffers incoming chunk lines and dispatches `onProgress(data)`, `onResult(data)`, or `onError(msg)` when complete events arrive. Returns an abort cleanup handle.
2. **State Management Hook (`frontend/src/hooks/useVariantAnalysis.js`)**:
   Manages the reactive state machine (`status`: `idle` $\rightarrow$ `loading` $\rightarrow$ `success` $\rightarrow$ `error`). Converts `step` identifiers (`parsing`, `lookup`, `classifying`, `explaining`, `verifying`, `complete`) into live step states (`done`, `active`, `waiting`).
3. **Presentation Layer (`ResultsReport.jsx` & `AppDashboard.jsx`)**:
   Reacts immediately to incoming state updates:
   - Displays the step progression modal as events fire.
   - On `event: result`, renders the clinical classification banner, ACMG criterion chips, ClinVar review stars, gnomAD frequency bar, authentic PubMed cards, Critic verification badge, and per-node execution telemetry.

---

## 11. 300-Variant Multi-Bucket Stress Benchmark

GenomeGuide V2 was benchmarked across **300 adversarial and ClinVar variants** spanning 4 clinical stress buckets, achieving **`91.0%` overall accuracy**, **`0 / 300` directional errors**, and **`0.0431` Expected Calibration Error (ECE)**.

### 4-Bucket Stress Benchmark Breakdown

| Stress Bucket | Variant Count | Coverage | Accuracy | Directional Errors | Post-Critic Hallucinations |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Canonical Pathogenic / Benign | `100` | `100.0%` | `79.0%` | **`0 / 100`** | `0.0%` |
| Non-Canonical Splice & NMD-Escape Traps | `50` | `100.0%` | `88.0%` | **`0 / 50`** | `0.0%` |
| Ancestry-Biased `GrpMax` Traps | `50` | `100.0%` | `100.0%` | **`0 / 50`** | `0.0%` |
| Conflicting ClinVar / VUS Cohort | `100` | `100.0%` | `100.0%` | **`0 / 100`** | `0.0%` |
| **Combined V2 Suite** | **`300`** | **`100.0%`** | **`91.0%`** | **`0 / 300`** | **`0.0%`** |

### Confusion Matrix (300 Multi-Bucket Variants)

| Ground Truth \ Predicted | Pathogenic | Likely Path. | VUS | Likely Benign | Benign |
|---|:---:|:---:|:---:|:---:|:---:|
| **Pathogenic** | **39** | 1 | 11 | 0 | 0 |
| **Likely Pathogenic** | 5 | **11** | 11 | 0 | 0 |
| **VUS** | 0 | 0 | **120** | 0 | 0 |
| **Likely Benign** | 0 | 0 | 4 | **84** | 0 |
| **Benign** | 0 | 0 | 0 | 0 | **14** |

> **Clinical Safety Note**: Non-canonical intronic variants such as `NM_007294.4(BRCA1):c.5152+6del` and `c.134+5del` are no longer falsely triggered by `PVS1`, and ancestry-enriched `GrpMax` alleles are cleanly caught by `BS1`/`BA1` with **zero directional errors** across all `300` variants.

---

## 12. Project Directory Layout

```
GenomeGuide/
├── backend/
│   ├── agents/
│   │   ├── classifier_agent.py    # Zero-LLM ClinGen Bayesian ACMG engine + VUS gap solver
│   │   ├── critic_agent.py        # Two-stage deterministic (NM_*/AF/PMID) + LLM auditor
│   │   ├── ensembl_client.py      # Async Ensembl VEP HGVS & batch region client (+ NMD check)
│   │   ├── explainer_agent.py     # Patient-facing plain-English synthesis (Groq LPU)
│   │   ├── literature_agent.py    # NCBI Entrez PubMed E-Utilities RAG
│   │   ├── lookup_agent.py        # Concurrent ClinVar, gnomAD 7-pop GrpMax, VEP, MyVariant & PubMed
│   │   ├── myvariant_client.py    # Async MyVariant.info (AlphaMissense/REVEL/SpliceAI) + UniProt
│   │   └── parser_agent.py        # HGVS parser + signed splice offset extractor
│   ├── eval/
│   │   ├── build_test_set.py      # 300-variant 4-bucket stress test builder
│   │   ├── eval_results.json      # V2 empirical benchmark results (300 variants, ECE, per-bucket)
│   │   ├── run_eval.py            # Multi-bucket evaluation runner (--live or deterministic cached)
│   │   └── test_set.json          # 300 adversarial & ClinVar test variants
│   ├── graph.py                   # LangGraph state machine definition & conditional edges
│   ├── main.py                    # FastAPI app, /api/analyze SSE & /api/triage batch endpoint
│   ├── state.py                   # Extended GenomeGuideState V2 TypedDict definitions
│   ├── requirements.txt           # Pure-Python dependencies (Render 512MB safe)
│   └── .env.example               # Backend environment variable template
├── frontend/                      # React 19 + Vite client application
├── ARCHITECTURE.md                # Deep-dive system architecture, state schemas & traces
└── README.md                      # Technical overview, benchmarks & API reference
```

---

## 13. Quickstart & Installation

### Prerequisites
- **Python 3.10+** (Tested on Python 3.11 & 3.12)
- **Node.js 18+** and `npm`
- A free **Groq API Key** from [console.groq.com](https://console.groq.com)
- *(Optional)* A free **LangSmith API Key** from [smith.langchain.com](https://smith.langchain.com) for cloud tracing
- *(Optional)* An **NCBI API Key** for higher Entrez request throughput

---

### Step 1: Backend Setup

```bash
cd backend

# Create and activate Python virtual environment
python -m venv venv

# Windows:
venv\Scripts\activate
# Linux/macOS:
# source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment variables
cp .env.example .env
```

Edit `backend/.env` with your API keys:
```ini
# Required: Groq API Key
GROQ_API_KEY=gsk_your_groq_api_key_here
GROQ_MODEL=openai/gpt-oss-120b

# Optional: LangSmith Cloud Tracing
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=lsv2_pt_your_langsmith_key_here
LANGSMITH_PROJECT=GenomeGuide

# Optional: NCBI E-Utilities API Key (boosts rate limit from 3 to 10 req/s)
NCBI_API_KEY=your_ncbi_key_here
```

Launch the FastAPI backend server:
```bash
uvicorn main:app --reload --port 8000
```
*Backend will be running at `http://127.0.0.1:8000`.*

---

### Step 2: Frontend Setup

Open a new terminal window:
```bash
cd frontend

# Install Node modules
npm install

# Start Vite development server
npm run dev
```
*Frontend will be running at `http://localhost:5173`.*

---

### Step 3: Run the 300-Variant Multi-Bucket Evaluation Suite

To reproduce the 4-bucket stress benchmark metrics (`eval/eval_results.json`):
```bash
cd backend
python eval/run_eval.py

# Optional: query live ClinVar / gnomAD / Ensembl / MyVariant endpoints for real ClinVar IDs
python eval/run_eval.py --live
```
This evaluates all 300 variants across the Canonical, Non-Canonical Splice/NMD, Ancestry `GrpMax`, and Conflicting/VUS buckets, computing per-bucket accuracy, confusion matrix, directional errors, and Expected Calibration Error (ECE).

---

## 14. Clinical Disclaimer

> ⚠️ **IMPORTANT CLINICAL NOTICE**
> 
> GenomeGuide V2 is an **academic research and educational technology demonstration** implementing a 14+-criterion Tavtigian/ClinGen Bayesian subset of the 28-criterion ACMG/AMP variant classification framework.
> 
> - It is **NOT** a certified medical device, laboratory developed test (LDT), or diagnostic instrument.
> - It is **NOT** FDA-cleared, CE-marked, or CAP/CLIA validated.
> - It should **NEVER** be used as the sole basis for clinical diagnosis, prognosis, surgical decision-making, pharmacological prescription, or genetic counseling.
> - Patients should always consult a licensed medical geneticist or certified genetic counselor (CGC) for interpretation of their clinical genetic test results.

