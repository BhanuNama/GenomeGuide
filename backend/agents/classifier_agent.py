"""
Agent 3 — Pathogenicity Classifier Agent (V2)
DETERMINISTIC rule engine — zero LLM.

Implements:
  Algorithm 1: Tavtigian / ClinGen Bayesian Point ACMG/AMP Engine (14+ criteria)
               with Canonical ±1,2 Splice & 3' NMD-Escape Guard
  Algorithm 2: gnomAD 7-Population GrpMax Ancestry Equity Guard (BA1 / BS1 / PM2)
  Algorithm 3: Counterfactual VUS Resolution Gap Solver
"""
import re
import logging
from typing import Optional
from state import GenomeGuideState, ACMGEvidence
from agents.parser_agent import extract_splice_offset

logger = logging.getLogger(__name__)

# Genes where loss-of-function IS the established disease mechanism
LOF_GENES = {
    "BRCA1", "BRCA2", "MLH1", "MSH2", "MSH6", "PMS2",
    "CFTR", "APC", "TP53", "PTEN", "RB1", "NF1", "NF2",
    "VHL", "STK11", "CDH1", "PALB2", "ATM", "CHEK2",
    "RAD51C", "RAD51D", "BRIP1", "MUTYH",
}

# Autosomal recessive genes with higher carrier allele frequency tolerances for BS1
RECESSIVE_GENES = {"CFTR", "MUTYH", "HFE", "GJB2", "PAH", "SMN1"}

TRUNCATION_TYPES = {"frameshift", "nonsense"}

# ClinGen / Tavtigian Bayesian Point Weights (+8/+4/+2/+1 vs -8/-4/-1)
CRITERIA_POINTS = {
    "PVS1":          +8,
    "PVS1_Strong":   +4,
    "PVS1_Moderate": +2,
    "PS1":           +4,
    "PS3":           +4,
    "PM1":           +2,
    "PM2":           +2,
    "PM4":           +2,
    "PP3":           +1,
    "PP5":           +1,
    "BA1":           -8,
    "BS1":           -4,
    "BS3":           -4,
    "BP4":           -1,
    "BP6":           -1,
    "BP7":           -1,
}

# Population frequency thresholds
AF_COMMON_BA1     = 0.05     # BA1: > 5% → stand-alone benign
AF_BS1_DOMINANT   = 0.001    # BS1: > 0.1% for dominant disease genes
AF_BS1_RECESSIVE  = 0.02     # BS1: > 2.0% for autosomal recessive genes
AF_RARE_PM2       = 0.0001   # PM2: < 0.01% → absent / ultra-rare

# In-silico thresholds (ClinGen PP3/BP4 calibrated guidance)
REVEL_PATH_CUTOFF      = 0.644
REVEL_BENIGN_CUTOFF    = 0.290
AM_PATH_CUTOFF         = 0.564
AM_BENIGN_CUTOFF       = 0.340
SPLICEAI_PVS1_CUTOFF   = 0.80
SPLICEAI_PP3_CUTOFF    = 0.20
SPLICEAI_BENIGN_CUTOFF = 0.10


def _compute_bayesian_posterior(points: int) -> float:
    """
    Tavtigian et al. (2018) ClinGen Bayesian pathogenicity posterior:
      Prior = 0.10, O_PVSt = 350
      Odds(S) = 350^(S / 8) * (Prior / (1 - Prior))
      P = Odds / (1 + Odds)
    """
    prior = 0.10
    odds_prior = prior / (1.0 - prior)
    # Clamp exponent safely for extreme point scores
    exponent = max(-3.0, min(3.0, float(points) / 8.0))
    odds_post = (350.0 ** exponent) * odds_prior
    posterior = odds_post / (1.0 + odds_post)
    return round(posterior, 4)


def _is_synonymous(parsed: dict, ensembl: Optional[dict]) -> bool:
    """Check if variant is synonymous."""
    hgvs_p = (parsed.get("hgvs_p") or "").lower()
    if "=" in hgvs_p or hgvs_p.endswith("=") or "synonymous" in parsed.get("variant_type", "").lower():
        return True
    if ensembl and "synonymous_variant" in (ensembl.get("consequence_terms") or []):
        return True
    return False


def _extract_effective_af(gnomad: Optional[dict]) -> tuple[Optional[float], Optional[float], Optional[str]]:
    """
    Algorithm 2: Compute effective allele frequency using gnomAD GrpMax ancestry guard.
    Returns (effective_af, grpmax_af, grpmax_pop).
    """
    if not gnomad:
        return None, None, None
    global_af = gnomad.get("allele_frequency")
    grpmax_af = gnomad.get("grpmax_af")
    grpmax_pop = gnomad.get("grpmax_pop")

    candidates = [x for x in (global_af, grpmax_af) if x is not None]
    effective_af = max(candidates) if candidates else None
    return effective_af, grpmax_af, grpmax_pop


def _evaluate_criteria(state: GenomeGuideState) -> tuple[list, dict, dict, dict, dict]:
    """
    Evaluate 14+ ACMG/AMP criteria deterministically.
    Returns (triggered, details, points_map, in_silico_summary, domain_summary).
    """
    parsed    = state.get("parsed") or {}
    clinvar   = state.get("clinvar_result") or {}
    gnomad    = state.get("gnomad_result") or {}
    ensembl   = state.get("ensembl_data") or {}
    myvariant = state.get("myvariant_data") or {}

    triggered: list[str] = []
    details: dict[str, str] = {}
    points_map: dict[str, int] = {}

    def add_criterion(code: str, reason: str):
        if code not in points_map:
            triggered.append(code)
            details[code] = reason
            points_map[code] = CRITERIA_POINTS[code]

    gene         = (parsed.get("gene") or "").upper()
    hgvs_c       = parsed.get("hgvs_c") or ""
    hgvs_p       = parsed.get("hgvs_p") or ""
    variant_type = (parsed.get("variant_type") or "").lower()

    # Splice offset check (fixes V1 c.5152+6del false positive)
    splice_offset = parsed.get("splice_offset")
    if splice_offset is None:
        splice_offset = extract_splice_offset(hgvs_c)

    cv_found    = bool(clinvar.get("found", False))
    cv_class    = (clinvar.get("classification") or "").lower()
    star_rating = int(clinvar.get("star_rating", 0) or 0)
    submitters  = int(clinvar.get("submitters", 0) or 0)
    conflicting = bool(clinvar.get("conflicting", False))

    effective_af, grpmax_af, grpmax_pop = _extract_effective_af(gnomad)

    am_score    = myvariant.get("alphamissense_score")
    revel_score = myvariant.get("revel_score")
    spliceai    = myvariant.get("spliceai_max")

    in_silico_summary = {
        "alphamissense": am_score,
        "alphamissense_class": myvariant.get("alphamissense_class"),
        "revel": revel_score,
        "spliceai": spliceai,
    }

    protein_pos = ensembl.get("protein_start")
    if protein_pos is None and hgvs_p:
        m_pos = re.search(r"p\.\(?[A-Za-z*]+(\d+)", hgvs_p)
        if m_pos:
            protein_pos = int(m_pos.group(1))

    domain_summary = {
        "uniprot_id": myvariant.get("uniprot_id"),
        "protein_length": myvariant.get("protein_length") or ensembl.get("protein_length"),
        "protein_pos": protein_pos,
        "domains": myvariant.get("protein_domains") or [],
        "matched_domain": myvariant.get("matched_domain"),
    }

    # -----------------------------------------------------------------------
    # 1. BA1 / BS1 — Population Frequency (Algorithm 2: GrpMax Ancestry Guard)
    # -----------------------------------------------------------------------
    bs1_cutoff = AF_BS1_RECESSIVE if gene in RECESSIVE_GENES else AF_BS1_DOMINANT
    global_af = gnomad.get("allele_frequency")

    if effective_af is not None and effective_af > AF_COMMON_BA1:
        pop_note = (
            f"driven by {grpmax_pop} sub-population GrpMax={grpmax_af*100:.2f}%"
            if grpmax_af is not None and grpmax_pop and (global_af is None or grpmax_af > global_af)
            else f"global gnomAD AF={effective_af*100:.2f}%"
        )
        add_criterion(
            "BA1",
            f"Allele frequency {effective_af:.4f} ({effective_af*100:.2f}%, {pop_note}) exceeds 5% stand-alone benign cutoff."
        )
    elif effective_af is not None and effective_af > bs1_cutoff:
        # Guard against penalizing well-established multi-submitter pathogenic founder alleles
        is_established_path_founder = (
            cv_found and not conflicting and star_rating >= 2
            and "pathogenic" in cv_class and "likely" not in cv_class
        )
        if not is_established_path_founder:
            if grpmax_af is not None and grpmax_pop and (global_af is None or grpmax_af > bs1_cutoff >= (global_af or 0.0)):
                add_criterion(
                    "BS1",
                    f"Ancestry-enriched frequency: {grpmax_pop} GrpMax={grpmax_af*100:.3f}% exceeds {bs1_cutoff*100:.2f}% "
                    f"(even though global AF={(global_af or 0)*100:.4f}% appears lower)."
                )
            else:
                add_criterion(
                    "BS1",
                    f"Allele frequency {effective_af*100:.3f}% exceeds gene-specific BS1 cutoff ({bs1_cutoff*100:.2f}%)."
                )

    # -----------------------------------------------------------------------
    # 2. PVS1 (with Canonical ±1,2 Splice Guard & 3' NMD-Escape Downgrade)
    # -----------------------------------------------------------------------
    if gene in LOF_GENES:
        is_intronic = splice_offset is not None or variant_type in ("splice", "intronic")
        if is_intronic:
            is_canonical_splice = (
                (splice_offset is not None and abs(splice_offset) <= 2)
                or bool(ensembl.get("is_canonical_splice"))
            )
            # Explicit >2bp offset must NOT trigger canonical PVS1 unless SpliceAI >= 0.8
            if splice_offset is not None and abs(splice_offset) > 2:
                is_canonical_splice = False

            if is_canonical_splice:
                if ensembl.get("nmd_escape"):
                    add_criterion(
                        "PVS1_Moderate",
                        f"Canonical splice variant ({hgvs_c}) in LOF gene {gene}, downgraded from PVS1 to Moderate (+2) "
                        f"due to 3' NMD-escape region ({ensembl.get('nmd_reason') or 'terminal exon'})."
                    )
                else:
                    add_criterion(
                        "PVS1",
                        f"Canonical splice site variant ({hgvs_c}, within ±1,2 bp) in LOF gene {gene} (OMIM confirmed)."
                    )
            elif spliceai is not None and spliceai >= SPLICEAI_PVS1_CUTOFF:
                add_criterion(
                    "PVS1_Strong",
                    f"Non-canonical splice variant ({hgvs_c}, offset {splice_offset:+d}) in LOF gene {gene} "
                    f"with high SpliceAI delta score ({spliceai:.2f} ≥ 0.80) — PVS1_Strong (+4)."
                )
        elif variant_type in TRUNCATION_TYPES:
            if ensembl.get("nmd_escape"):
                add_criterion(
                    "PVS1_Strong",
                    f"{variant_type.capitalize()} variant in LOF gene {gene} located in terminal/NMD-escape region "
                    f"({ensembl.get('nmd_reason') or 'terminal exon'}); downgraded from PVS1 (+8) to PVS1_Strong (+4)."
                )
            else:
                add_criterion(
                    "PVS1",
                    f"{variant_type.capitalize()} null variant in {gene}, a gene where loss-of-function is a well-established disease mechanism."
                )

    # -----------------------------------------------------------------------
    # 3. PS3 / PP5 — ClinVar Established Clinical Consensus
    # -----------------------------------------------------------------------
    if cv_found and not conflicting:
        if star_rating >= 2 and submitters >= 2:
            if "pathogenic" in cv_class and "likely" not in cv_class:
                add_criterion(
                    "PS3",
                    f"ClinVar classification: '{clinvar.get('classification')}' with {submitters} "
                    f"independent submitters and review status '{clinvar.get('review_status')}' ({star_rating}★)."
                )
            elif "likely pathogenic" in cv_class or "pathogenic" in cv_class:
                add_criterion(
                    "PP5",
                    f"ClinVar: '{clinvar.get('classification')}' ({submitters} submitters, {star_rating}★, no conflicts)."
                )
        elif star_rating >= 1 and ("pathogenic" in cv_class or "likely pathogenic" in cv_class):
            add_criterion(
                "PP5",
                f"ClinVar: '{clinvar.get('classification')}' ({submitters} submitters, {star_rating}★, no conflicts)."
            )

    # -----------------------------------------------------------------------
    # 4. PM2 — Absent or Ultra-Rare in Population (respecting GrpMax)
    # -----------------------------------------------------------------------
    if "BA1" not in points_map and "BS1" not in points_map:
        if not gnomad or not gnomad.get("found"):
            add_criterion(
                "PM2",
                "Variant absent from gnomAD v4 across all 7 ancestry cohorts. "
                "Absence from large population databases supports pathogenicity."
            )
        elif effective_af is not None and effective_af < AF_RARE_PM2:
            add_criterion(
                "PM2",
                f"Maximum ancestry allele frequency {effective_af:.6f} ({effective_af*100:.4f}%) in gnomAD v4 "
                "is ultra-rare (< 0.01% cutoff across all 7 populations)."
            )

    # -----------------------------------------------------------------------
    # 5. PM1 — Functional Protein Domain / Hotspot (UniProt / Ensembl)
    # -----------------------------------------------------------------------
    if (
        myvariant.get("in_functional_domain")
        and variant_type in ("substitution", "deletion", "insertion", "duplication", "indel")
        and not _is_synonymous(parsed, ensembl)
    ):
        domain_name = myvariant.get("matched_domain") or "annotated functional domain"
        add_criterion(
            "PM1",
            f"Variant lies inside annotated UniProt functional domain '{domain_name}' "
            f"(residue {protein_pos or '?'}, {myvariant.get('uniprot_id') or gene})."
        )

    # -----------------------------------------------------------------------
    # 6. PM4 — In-Frame Deletion / Insertion changing protein length
    # -----------------------------------------------------------------------
    if variant_type in ("deletion", "insertion", "duplication", "indel") and gene in LOF_GENES:
        if "PVS1" not in points_map and "PVS1_Strong" not in points_map:
            add_criterion(
                "PM4",
                f"In-frame protein length change ({variant_type}: {hgvs_c}) in established disease gene {gene}."
            )

    # -----------------------------------------------------------------------
    # 7. PP3 / BP4 — In-Silico Consensus (AlphaMissense, REVEL, SpliceAI)
    # -----------------------------------------------------------------------
    pp3_signals = []
    bp4_signals = []

    if am_score is not None:
        if am_score > AM_PATH_CUTOFF:
            pp3_signals.append(f"AlphaMissense={am_score:.3f} (>0.564)")
        elif am_score < AM_BENIGN_CUTOFF:
            bp4_signals.append(f"AlphaMissense={am_score:.3f} (<0.340)")

    if revel_score is not None:
        if revel_score >= REVEL_PATH_CUTOFF:
            pp3_signals.append(f"REVEL={revel_score:.3f} (≥0.644)")
        elif revel_score <= REVEL_BENIGN_CUTOFF:
            bp4_signals.append(f"REVEL={revel_score:.3f} (≤0.290)")

    if spliceai is not None:
        if spliceai >= SPLICEAI_PP3_CUTOFF and "PVS1" not in points_map and "PVS1_Strong" not in points_map:
            pp3_signals.append(f"SpliceAI={spliceai:.3f} (≥0.20)")
        elif spliceai < SPLICEAI_BENIGN_CUTOFF and (splice_offset is not None or _is_synonymous(parsed, ensembl)):
            bp4_signals.append(f"SpliceAI={spliceai:.3f} (<0.10)")

    if pp3_signals and not bp4_signals:
        add_criterion(
            "PP3",
            f"Multiple/calibrated computational predictors support deleterious impact: {', '.join(pp3_signals)}."
        )
    elif bp4_signals and not pp3_signals and "PVS1" not in points_map:
        add_criterion(
            "BP4",
            f"Computational predictors support benign/neutral impact: {', '.join(bp4_signals)}."
        )

    # -----------------------------------------------------------------------
    # 8. BP6 & BP7 — ClinVar Benign + Synonymous without Splice Impact
    # -----------------------------------------------------------------------
    if cv_found and not conflicting and star_rating >= 1:
        if cv_class in ("benign", "likely benign"):
            add_criterion(
                "BP6",
                f"ClinVar classification: '{clinvar.get('classification')}' — "
                f"reported as benign by {submitters} submitter(s) with no conflicting evidence."
            )

    if _is_synonymous(parsed, ensembl) and (spliceai is None or spliceai < SPLICEAI_BENIGN_CUTOFF):
        if "PVS1" not in points_map and "PP3" not in points_map:
            add_criterion(
                "BP7",
                "Synonymous (silent) coding change with no predicted splice impact (SpliceAI < 0.10)."
            )

    return triggered, details, points_map, in_silico_summary, domain_summary


def _compute_classification(
    points_map: dict[str, int],
    clinvar: Optional[dict],
) -> tuple[str, str, int, float]:
    """
    Apply Tavtigian / ClinGen Bayesian Point Scoring thresholds:
      BA1 override -> Benign (High)
      >= 10        -> Pathogenic (High)
      6 .. 9       -> Likely Pathogenic (Moderate / High if >= 8)
      0 .. 5       -> Variant of Uncertain Significance (Low)
      -1 .. -6     -> Likely Benign (Moderate)
      <= -7        -> Benign (High)
    """
    net_points = sum(points_map.values())
    posterior = _compute_bayesian_posterior(net_points)
    cv_class = (clinvar.get("classification") or "").lower() if clinvar else ""

    if "BA1" in points_map:
        return "Benign", "High", net_points, posterior

    if net_points >= 10:
        return "Pathogenic", "High", net_points, posterior

    if 6 <= net_points <= 9:
        conf = "High" if net_points >= 8 else "Moderate"
        return "Likely Pathogenic", conf, net_points, posterior

    if net_points <= -7:
        return "Benign", "High", net_points, posterior

    if -6 <= net_points <= -1:
        # Preserve ClinVar unanimous >=2★ Benign when multiple benign signals corroborate
        if "BP6" in points_map and "benign" in cv_class and "likely" not in cv_class and net_points <= -3:
            return "Benign", "Moderate", net_points, posterior
        return "Likely Benign", "Moderate", net_points, posterior

    return "Variant of Uncertain Significance", "Low", net_points, posterior


def _solve_vus_counterfactuals(
    classification: str,
    net_points: int,
    points_map: dict[str, int],
) -> list[dict]:
    """
    Algorithm 3: Counterfactual VUS Resolution Gap Solver (Zero-LLM).
    Computes minimal missing ACMG evidence paths needed to cross Likely Pathogenic (+6)
    or Likely Benign (-1).
    """
    if classification != "Variant of Uncertain Significance":
        return []

    paths: list[dict] = []
    gap_lp = max(1, 6 - net_points)
    gap_lb = max(1, net_points + 1)

    # Pathogenic-leaning counterfactual options
    if gap_lp <= 2:
        paths.append({
            "target": "Likely Pathogenic",
            "points_needed": gap_lp,
            "direction": "pathogenic",
            "options": [
                "PM1 (+2): Confirm location inside a well-established functional/hotspot domain",
                "PP3 (+1) + PP4 (+1): Computational consensus + highly specific patient phenotype",
                "PM5 (+2): Novel missense at residue with a known pathogenic amino acid change",
            ],
        })
    elif gap_lp <= 4:
        paths.append({
            "target": "Likely Pathogenic",
            "points_needed": gap_lp,
            "direction": "pathogenic",
            "options": [
                "PS2 (+4): Confirmed de novo occurrence in patient (with parental testing)",
                "PS3 (+4): Well-established functional assay demonstrating damaging effect",
                "PM1 (+2) + PP1 (+1) + PP4 (+1): Hotspot domain + familial co-segregation + phenotype match",
            ],
        })
    else:
        paths.append({
            "target": "Likely Pathogenic",
            "points_needed": gap_lp,
            "direction": "pathogenic",
            "options": [
                "PS2 (+4) + PM1 (+2): Confirmed de novo inheritance plus functional domain hotspot",
                "PS3 (+4) + PP1_Moderate (+2): Validated functional assay plus multi-family co-segregation",
            ],
        })

    # Benign-leaning counterfactual options
    if gap_lb <= 2:
        paths.append({
            "target": "Likely Benign",
            "points_needed": -gap_lb,
            "direction": "benign",
            "options": [
                "BS3 (-4): Functional assay showing normal protein function (immediately rules Benign)",
                "BP4 (-1) + BP2 (-1): Benign in-silico predictions + observed in trans with known pathogenic variant",
            ],
        })
    else:
        paths.append({
            "target": "Likely Benign",
            "points_needed": -gap_lb,
            "direction": "benign",
            "options": [
                "BS3 (-4): Normal protein activity in a validated functional study",
                "BS1 (-4) or BS2 (-4): Observed in healthy adult control cohort / ancestry population",
            ],
        })

    return paths


def classifier_node(state: GenomeGuideState) -> dict:
    """
    LangGraph node: deterministic ClinGen Bayesian ACMG rule engine.
    NO LLM involved — pure Python logic.
    """
    if state.get("parse_error") or not state.get("parsed"):
        return {"acmg_evidence": None}

    triggered, details, points_map, in_silico, domains = _evaluate_criteria(state)
    classification, confidence, net_points, posterior = _compute_classification(
        points_map,
        state.get("clinvar_result"),
    )
    vus_paths = _solve_vus_counterfactuals(classification, net_points, points_map)

    acmg_evidence = ACMGEvidence(
        triggered_criteria=triggered,
        criteria_details=details,
        classification=classification,
        confidence=confidence,
        bayesian_points=net_points,
        bayesian_posterior=posterior,
        criteria_points=points_map,
        vus_resolution_paths=vus_paths,
        in_silico_scores=in_silico,
        protein_domains=domains,
    )

    logger.info(
        f"[Classifier] Criteria: {triggered} | Points={net_points:+d} (P={posterior:.1%}) → "
        f"{classification} ({confidence})"
    )
    return {"acmg_evidence": acmg_evidence}
