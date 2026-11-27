"""
GenomeGuide Shared State Schema (V2)
TypedDict that flows through the entire LangGraph pipeline.
Each agent reads upstream fields and appends its own output.
Nothing downstream can be computed without upstream evidence being present.
"""
from typing import TypedDict, Optional


class _ParsedVariantOptional(TypedDict, total=False):
    splice_offset: Optional[int]
    transcript_id: Optional[str]


class ParsedVariant(_ParsedVariantOptional):
    gene: str
    hgvs_c: str
    hgvs_p: Optional[str]
    variant_type: str  # deletion | substitution | duplication | frameshift | nonsense | indel | splice | intronic | insertion


class ClinVarResult(TypedDict):
    found: bool
    variation_id: Optional[str]
    classification: Optional[str]   # Pathogenic | Likely pathogenic | VUS | Likely benign | Benign
    review_status: Optional[str]    # e.g. "criteria provided, multiple submitters, no conflicts"
    star_rating: int                # 0-4
    submitters: int
    conflicting: bool


class _GnomADResultOptional(TypedDict, total=False):
    grpmax_af: Optional[float]      # V2: max AF across 7 sub-populations
    grpmax_pop: Optional[str]       # V2: e.g. "SAS" | "ASJ" | "NFE"
    populations: Optional[dict]     # V2: {AFR, AMR, ASJ, EAS, FIN, NFE, SAS}


class GnomADResult(_GnomADResultOptional):
    found: bool
    allele_frequency: Optional[float]
    allele_count: Optional[int]
    allele_number: Optional[int]
    dataset: str                    # gnomad_r4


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


class _ACMGEvidenceOptional(TypedDict, total=False):
    bayesian_points: int            # V2: Tavtigian net score (-10 .. +12+)
    bayesian_posterior: float       # V2: calibrated pathogenicity posterior
    criteria_points: dict           # V2: criterion -> signed point weight
    vus_resolution_paths: list      # V2: minimal evidence combos to flip VUS
    in_silico_scores: dict          # V2: {alphamissense, revel, spliceai}
    protein_domains: dict           # V2: {uniprot_id, protein_length, protein_pos, domains, matched_domain}


class ACMGEvidence(_ACMGEvidenceOptional):
    triggered_criteria: list        # e.g. ["PVS1", "PM2"]
    criteria_details: dict          # criterion -> reason string
    classification: str             # Pathogenic | Likely Pathogenic | Variant of Uncertain Significance | Likely Benign | Benign
    confidence: str                 # High | Moderate | Low


class CriticVerdict(TypedDict):
    passed: bool
    unsupported_claims: list        # list of claim strings rejected
    retry_count: int


class GenomeGuideState(TypedDict, total=False):
    # Input
    raw_variant_input: str

    # Agent 1 output
    parsed: Optional[ParsedVariant]
    parse_error: Optional[str]

    # Agent 2 output (Database + Literature + Ensembl + MyVariant RAG)
    clinvar_result: Optional[ClinVarResult]
    gnomad_result: Optional[GnomADResult]
    literature_evidence: Optional[list]  # list of PubMed papers [{pmid, title, journal, authors, url}]
    ensembl_data: Optional[EnsemblResult]
    myvariant_data: Optional[MyVariantResult]

    # Agent 3 output (deterministic — no LLM)
    acmg_evidence: Optional[ACMGEvidence]

    # Agent 4 output
    draft_explanation: Optional[str]
    explainer_retry_count: int

    # Agent 5 output
    critic_verdict: Optional[CriticVerdict]

    # Execution telemetry & traces
    traces: Optional[list]  # [{stage, agent, duration_ms, status, details}]

    # Final
    final_output: Optional[str]
    pipeline_error: Optional[str]
