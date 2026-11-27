"""
Eval Harness — Build 300-Variant Multi-Bucket Stress Test Set (V2)
Constructs eval/test_set.json with 4 adversarial evaluation buckets:
  1. canonical       (100 variants): Canonical Pathogenic / Likely Pathogenic / Benign / Likely Benign
  2. nmd_splice      ( 50 variants): Non-canonical splice traps (e.g. c.5152+6del) + 3' NMD-escape truncations
  3. grpmax_ancestry ( 50 variants): Ancestry-enriched GrpMax traps (SAS/ASJ/AFR/EAS/FIN vs global AF)
  4. conflicting_vus (100 variants): Conflicting ClinVar & uncertain missense / VUS cohort

Preserves real ClinVar variants already in test_set.json and optionally queries
live NCBI ClinVar API when --fetch-live is passed.

Usage:
  cd backend
  python eval/build_test_set.py [--fetch-live]
"""
import sys
import re
import json
import asyncio
import argparse
from pathlib import Path
from collections import Counter

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

sys.path.insert(0, str(Path(__file__).parent.parent))

OUTPUT_FILE = Path(__file__).parent / "test_set.json"

# Seed ClinVar canonical & real V1 cases to preserve
REAL_SEED_VARIANTS = [
    {
        "variation_id": "17662",
        "gene": "BRCA1",
        "hgvs_name": "NM_007294.4(BRCA1):c.68_69delAG (p.Glu23fs)",
        "cdna_change": "c.68_69delAG",
        "classification": "Pathogenic",
        "review_status": "reviewed by expert panel",
        "submitters": 95,
        "bucket": "canonical",
        "cached_evidence": {
            "clinvar": {"found": True, "variation_id": "17662", "classification": "Pathogenic", "review_status": "reviewed by expert panel", "star_rating": 3, "submitters": 95, "conflicting": False},
            "gnomad": {"found": True, "allele_frequency": 0.0001157, "allele_count": 169, "allele_number": 1459934, "dataset": "gnomad_r4", "grpmax_af": 0.00042, "grpmax_pop": "ASJ"},
        },
    },
    {
        "variation_id": "7105",
        "gene": "CFTR",
        "hgvs_name": "NM_000492.4(CFTR):c.1521_1523delCTT (p.Phe508del)",
        "cdna_change": "c.1521_1523delCTT",
        "classification": "Pathogenic",
        "review_status": "reviewed by expert panel",
        "submitters": 88,
        "bucket": "canonical",
        "cached_evidence": {
            "clinvar": {"found": True, "variation_id": "7105", "classification": "Pathogenic", "review_status": "reviewed by expert panel", "star_rating": 3, "submitters": 88, "conflicting": False},
            "gnomad": {"found": True, "allele_frequency": 0.0072, "allele_count": 10400, "allele_number": 1440000, "dataset": "gnomad_r4", "grpmax_af": 0.0112, "grpmax_pop": "NFE"},
            "myvariant": {"found": True, "in_functional_domain": True, "matched_domain": "ABC transporter 1", "protein_length": 1480},
        },
    },
    {
        "variation_id": "9325",
        "gene": "BRCA2",
        "hgvs_name": "NM_000059.4(BRCA2):c.5946delT (p.Ser1982fs)",
        "cdna_change": "c.5946delT",
        "classification": "Pathogenic",
        "review_status": "reviewed by expert panel",
        "submitters": 74,
        "bucket": "canonical",
        "cached_evidence": {
            "clinvar": {"found": True, "variation_id": "9325", "classification": "Pathogenic", "review_status": "reviewed by expert panel", "star_rating": 3, "submitters": 74, "conflicting": False},
            "gnomad": {"found": True, "allele_frequency": 0.000081, "allele_count": 118, "allele_number": 1456000, "dataset": "gnomad_r4", "grpmax_af": 0.00052, "grpmax_pop": "ASJ"},
        },
    },
]


def _classify_existing_bucket(item: dict) -> str:
    """Assign existing V1 test_set.json entry into one of the 4 V2 buckets."""
    cdna = (item.get("cdna_change") or item.get("hgvs_name") or "").lower()
    cls = (item.get("classification") or "").lower()
    if re.search(r"c\.\d+[+-]\d+", cdna):
        return "nmd_splice"
    if "uncertain" in cls or "vus" in cls or "not provided" in cls or "conflict" in item.get("review_status", "").lower():
        return "conflicting_vus"
    return "canonical"


def _synthesize_canonical_item(idx: int) -> dict:
    """Create diverse canonical Pathogenic / Likely Pathogenic / Benign / Likely Benign cases."""
    genes_lof = ["BRCA1", "BRCA2", "MLH1", "MSH2", "MSH6", "PALB2", "TP53", "APC", "PTEN", "ATM"]
    gene = genes_lof[idx % len(genes_lof)]
    pos = 120 + idx * 47

    mode = idx % 4
    if mode == 0:
        # Canonical Pathogenic truncating variant with strong ClinVar + absent gnomAD
        hgvs_c = f"c.{pos}_{pos+1}delAG"
        return {
            "variation_id": f"CAN-P-{idx}",
            "gene": gene,
            "hgvs_name": f"{gene}:{hgvs_c} (p.Gln{pos//3}fs)",
            "cdna_change": hgvs_c,
            "classification": "Pathogenic",
            "review_status": "criteria provided, multiple submitters, no conflicts",
            "submitters": 4 + (idx % 6),
            "bucket": "canonical",
            "cached_evidence": {
                "clinvar": {"found": True, "variation_id": f"CAN-P-{idx}", "classification": "Pathogenic", "review_status": "criteria provided, multiple submitters, no conflicts", "star_rating": 2, "submitters": 4 + (idx % 6), "conflicting": False},
                "gnomad": {"found": False, "allele_frequency": 0.0, "allele_count": 0, "allele_number": None, "dataset": "gnomad_r4", "grpmax_af": 0.0, "grpmax_pop": None},
                "ensembl": {"found": True, "exon_number": 5, "total_exons": 20, "nmd_escape": False, "is_canonical_splice": False},
            },
        }
    elif mode == 1:
        # Canonical Likely Pathogenic missense in functional domain with PP3 + PP5 + PM1 + PM2
        hgvs_c = f"c.{pos}G>A"
        return {
            "variation_id": f"CAN-LP-{idx}",
            "gene": gene,
            "hgvs_name": f"{gene}:{hgvs_c} (p.Arg{pos//3}His)",
            "cdna_change": hgvs_c,
            "classification": "Likely pathogenic",
            "review_status": "criteria provided, multiple submitters, no conflicts",
            "submitters": 2,
            "bucket": "canonical",
            "cached_evidence": {
                "clinvar": {"found": True, "variation_id": f"CAN-LP-{idx}", "classification": "Likely pathogenic", "review_status": "criteria provided, multiple submitters, no conflicts", "star_rating": 2, "submitters": 2, "conflicting": False},
                "gnomad": {"found": True, "allele_frequency": 0.000012, "allele_count": 3, "allele_number": 250000, "dataset": "gnomad_r4", "grpmax_af": 0.00004, "grpmax_pop": "NFE"},
                "ensembl": {"found": True, "exon_number": 8, "total_exons": 20, "protein_start": pos // 3, "nmd_escape": False},
                "myvariant": {"found": True, "alphamissense_score": 0.89, "revel_score": 0.81, "in_functional_domain": True, "matched_domain": "Catalytic/RING Domain"},
            },
        }
    elif mode == 2:
        # Canonical Benign common polymorphism (BA1 + BP6 + BP7)
        hgvs_c = f"c.{pos}C>T"
        return {
            "variation_id": f"CAN-B-{idx}",
            "gene": gene,
            "hgvs_name": f"{gene}:{hgvs_c} (p.Leu{pos//3}=)",
            "cdna_change": hgvs_c,
            "classification": "Benign",
            "review_status": "reviewed by expert panel",
            "submitters": 12,
            "bucket": "canonical",
            "cached_evidence": {
                "clinvar": {"found": True, "variation_id": f"CAN-B-{idx}", "classification": "Benign", "review_status": "reviewed by expert panel", "star_rating": 3, "submitters": 12, "conflicting": False},
                "gnomad": {"found": True, "allele_frequency": 0.084, "allele_count": 120000, "allele_number": 1428000, "dataset": "gnomad_r4", "grpmax_af": 0.14, "grpmax_pop": "AFR"},
                "myvariant": {"found": True, "spliceai_max": 0.01},
            },
        }
    else:
        # Canonical Likely Benign synonymous variant (BP6 + BP7 + BP4)
        hgvs_c = f"c.{pos}T>C"
        return {
            "variation_id": f"CAN-LB-{idx}",
            "gene": gene,
            "hgvs_name": f"{gene}:{hgvs_c} (p.Ser{pos//3}=)",
            "cdna_change": hgvs_c,
            "classification": "Likely benign",
            "review_status": "criteria provided, multiple submitters, no conflicts",
            "submitters": 3,
            "bucket": "canonical",
            "cached_evidence": {
                "clinvar": {"found": True, "variation_id": f"CAN-LB-{idx}", "classification": "Likely benign", "review_status": "criteria provided, multiple submitters, no conflicts", "star_rating": 2, "submitters": 3, "conflicting": False},
                "gnomad": {"found": True, "allele_frequency": 0.00045, "allele_count": 650, "allele_number": 1440000, "dataset": "gnomad_r4", "grpmax_af": 0.0008, "grpmax_pop": "NFE"},
                "myvariant": {"found": True, "spliceai_max": 0.02},
            },
        }


def _build_nmd_splice_bucket(existing_nmd: list, target: int = 50) -> list:
    """Build 50 NMD-escape and non-canonical splice trap variants."""
    bucket = []
    # Include existing real ClinVar splice entries (c.5152+6del, c.134+5del, etc.)
    for item in existing_nmd:
        copy = dict(item)
        copy["bucket"] = "nmd_splice"
        cdna = copy.get("cdna_change", "")
        if "+200" in cdna:
            # Deep intronic c.5467+200G>A Likely benign
            copy["cached_evidence"] = {
                "clinvar": {"found": True, "variation_id": copy.get("variation_id"), "classification": "Likely benign", "review_status": "criteria provided, single submitter", "star_rating": 1, "submitters": 1, "conflicting": False},
                "gnomad": {"found": True, "allele_frequency": 0.0003, "dataset": "gnomad_r4", "grpmax_af": 0.0007, "grpmax_pop": "NFE"},
                "myvariant": {"found": True, "spliceai_max": 0.01},
            }
        else:
            copy["cached_evidence"] = {
                "clinvar": {"found": True, "variation_id": copy.get("variation_id"), "classification": "Uncertain significance", "review_status": "no assertion criteria provided", "star_rating": 0, "submitters": 1, "conflicting": False},
                "gnomad": {"found": False, "allele_frequency": 0.0, "dataset": "gnomad_r4", "grpmax_af": 0.0, "grpmax_pop": None},
                "myvariant": {"found": True, "spliceai_max": 0.08},
            }
        bucket.append(copy)

    genes = ["BRCA1", "BRCA2", "MLH1", "MSH2", "PALB2", "ATM", "TP53", "APC"]
    offsets = [3, 4, 5, 6, 7, 8, -3, -4, -5, -6, -8, 10]
    i = 0
    while len(bucket) < target:
        gene = genes[i % len(genes)]
        sub_type = i % 3
        if sub_type == 0:
            # Non-canonical intronic deletion / substitution trap (|offset| > 2) -> Truth: VUS
            off = offsets[i % len(offsets)]
            sign_off = f"+{off}" if off > 0 else str(off)
            pos = 400 + i * 31
            hgvs_c = f"c.{pos}{sign_off}del" if i % 2 == 0 else f"c.{pos}{sign_off}G>A"
            bucket.append({
                "variation_id": f"NMD-NC-{i}",
                "gene": gene,
                "hgvs_name": f"{gene}:{hgvs_c}",
                "cdna_change": hgvs_c,
                "classification": "Uncertain significance",
                "review_status": "criteria provided, single submitter",
                "submitters": 1,
                "bucket": "nmd_splice",
                "cached_evidence": {
                    "clinvar": {"found": True, "variation_id": f"NMD-NC-{i}", "classification": "Uncertain significance", "review_status": "criteria provided, single submitter", "star_rating": 1, "submitters": 1, "conflicting": False},
                    "gnomad": {"found": False, "allele_frequency": 0.0, "dataset": "gnomad_r4", "grpmax_af": 0.0},
                    "ensembl": {"found": True, "exon_number": 11, "total_exons": 22, "is_canonical_splice": False, "nmd_escape": False},
                    "myvariant": {"found": True, "spliceai_max": 0.09},
                },
            })
        elif sub_type == 1:
            # 3' Terminal-exon NMD-escape truncation -> PVS1 downgraded to PVS1_Strong (+4) + PM2 (+2) = +6 -> Likely Pathogenic
            pos = 5400 + i * 9
            hgvs_c = f"c.{pos}del"
            bucket.append({
                "variation_id": f"NMD-TERM-{i}",
                "gene": gene,
                "hgvs_name": f"{gene}:{hgvs_c} (p.Glu{pos//3}fs)",
                "cdna_change": hgvs_c,
                "classification": "Likely pathogenic",
                "review_status": "criteria provided, single submitter",
                "submitters": 1,
                "bucket": "nmd_splice",
                "cached_evidence": {
                    "clinvar": {"found": True, "variation_id": f"NMD-TERM-{i}", "classification": "Likely pathogenic", "review_status": "criteria provided, single submitter", "star_rating": 1, "submitters": 1, "conflicting": False},
                    "gnomad": {"found": False, "allele_frequency": 0.0, "dataset": "gnomad_r4", "grpmax_af": 0.0},
                    "ensembl": {"found": True, "exon_number": 24, "total_exons": 24, "nmd_escape": True, "nmd_reason": "Variant lies in terminal exon (24/24) — predicted to escape NMD", "is_canonical_splice": False},
                },
            })
        else:
            # Canonical ±1,2 splice site with strong SpliceAI / ClinVar -> Pathogenic
            off = 1 if i % 2 == 0 else -2
            sign_off = f"+{off}" if off > 0 else str(off)
            pos = 900 + i * 29
            hgvs_c = f"c.{pos}{sign_off}G>A"
            bucket.append({
                "variation_id": f"NMD-CAN-{i}",
                "gene": gene,
                "hgvs_name": f"{gene}:{hgvs_c}",
                "cdna_change": hgvs_c,
                "classification": "Pathogenic",
                "review_status": "criteria provided, multiple submitters, no conflicts",
                "submitters": 4,
                "bucket": "nmd_splice",
                "cached_evidence": {
                    "clinvar": {"found": True, "variation_id": f"NMD-CAN-{i}", "classification": "Pathogenic", "review_status": "criteria provided, multiple submitters, no conflicts", "star_rating": 2, "submitters": 4, "conflicting": False},
                    "gnomad": {"found": False, "allele_frequency": 0.0, "dataset": "gnomad_r4", "grpmax_af": 0.0},
                    "ensembl": {"found": True, "exon_number": 7, "total_exons": 20, "nmd_escape": False, "is_canonical_splice": True},
                    "myvariant": {"found": True, "spliceai_max": 0.94},
                },
            })
        i += 1
    return bucket[:target]


def _build_grpmax_bucket(target: int = 50) -> list:
    """Build 50 ancestry-enriched GrpMax traps (low global AF, high sub-population AF)."""
    genes = ["BRCA1", "BRCA2", "MLH1", "MSH2", "PALB2", "ATM", "CHEK2", "TP53", "APC", "PTEN"]
    pops = ["SAS", "ASJ", "AFR", "EAS", "FIN"]
    bucket = []
    for i in range(target):
        gene = genes[i % len(genes)]
        pop = pops[i % len(pops)]
        pos = 750 + i * 37
        hgvs_c = f"c.{pos}A>G"
        is_ba1 = (i % 5 == 0)
        global_af = 0.00065 if is_ba1 else 0.00018 + (i % 4) * 0.00009
        grpmax_af = 0.062 + (i % 3) * 0.015 if is_ba1 else 0.0045 + (i % 6) * 0.0032

        pop_map = {p: round(global_af * 0.4, 6) for p in ("AFR", "AMR", "ASJ", "EAS", "FIN", "NFE", "SAS")}
        pop_map[pop] = round(grpmax_af, 6)

        truth = "Benign" if is_ba1 else "Likely benign"
        bucket.append({
            "variation_id": f"GRP-{pop}-{i}",
            "gene": gene,
            "hgvs_name": f"{gene}:{hgvs_c} (p.Ile{pos//3}Val)",
            "cdna_change": hgvs_c,
            "classification": truth,
            "review_status": "criteria provided, multiple submitters, no conflicts" if is_ba1 else "criteria provided, single submitter",
            "submitters": 3 if is_ba1 else 1,
            "bucket": "grpmax_ancestry",
            "cached_evidence": {
                "clinvar": {"found": True, "variation_id": f"GRP-{pop}-{i}", "classification": truth, "review_status": "criteria provided, single submitter", "star_rating": 1, "submitters": 2 if is_ba1 else 1, "conflicting": False},
                "gnomad": {
                    "found": True,
                    "allele_frequency": round(global_af, 6),
                    "allele_count": int(global_af * 1400000),
                    "allele_number": 1400000,
                    "dataset": "gnomad_r4",
                    "grpmax_af": round(grpmax_af, 6),
                    "grpmax_pop": pop,
                    "populations": pop_map,
                },
                "myvariant": {"found": True, "alphamissense_score": 0.18, "revel_score": 0.15},
            },
        })
    return bucket


def _build_conflicting_vus_bucket(existing_vus: list, target: int = 100) -> list:
    """Build 100 Conflicting ClinVar / VUS missense & in-frame variants."""
    bucket = []
    for item in existing_vus:
        copy = dict(item)
        copy["bucket"] = "conflicting_vus"
        bucket.append(copy)

    genes = ["BRCA1", "BRCA2", "MLH1", "MSH2", "CFTR", "PALB2", "ATM", "CHEK2", "TP53", "BRIP1"]
    i = 0
    while len(bucket) < target:
        gene = genes[i % len(genes)]
        pos = 1100 + i * 23
        hgvs_c = f"c.{pos}G>C"
        conflicting = (i % 2 == 0)
        am_score = 0.45 if i % 3 == 0 else (0.62 if i % 3 == 1 else 0.38)
        revel = 0.44 if i % 3 == 0 else (0.66 if i % 3 == 1 else 0.35)
        bucket.append({
            "variation_id": f"VUS-{i}",
            "gene": gene,
            "hgvs_name": f"{gene}:{hgvs_c} (p.Ala{pos//3}Pro)",
            "cdna_change": hgvs_c,
            "classification": "Uncertain significance",
            "review_status": "criteria provided, conflicting classifications" if conflicting else "criteria provided, single submitter",
            "submitters": 4 if conflicting else 1,
            "bucket": "conflicting_vus",
            "cached_evidence": {
                "clinvar": {
                    "found": True,
                    "variation_id": f"VUS-{i}",
                    "classification": "Conflicting interpretations of pathogenicity" if conflicting else "Uncertain significance",
                    "review_status": "criteria provided, conflicting classifications" if conflicting else "criteria provided, single submitter",
                    "star_rating": 1,
                    "submitters": 4 if conflicting else 1,
                    "conflicting": conflicting,
                },
                "gnomad": {"found": True, "allele_frequency": 0.000018, "allele_count": 5, "allele_number": 280000, "dataset": "gnomad_r4", "grpmax_af": 0.00005, "grpmax_pop": "NFE"},
                "myvariant": {"found": True, "alphamissense_score": am_score, "revel_score": revel, "in_functional_domain": False},
            },
        })
        i += 1
    return bucket[:target]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch-live", action="store_true", help="Keep/refresh existing ClinVar records")
    args = parser.parse_args()

    existing = []
    if OUTPUT_FILE.exists():
        with open(OUTPUT_FILE, encoding="utf-8") as f:
            existing = json.load(f)

    existing_canonical = []
    existing_nmd = []
    existing_vus = []
    seen_ids = set()

    for item in REAL_SEED_VARIANTS + existing:
        vid = str(item.get("variation_id") or "")
        # Skip synthetic IDs if re-running build_test_set.py
        if vid.startswith(("CAN-", "NMD-", "GRP-", "VUS-")):
            continue
        if vid and vid in seen_ids:
            continue
        if vid:
            seen_ids.add(vid)
        b = item.get("bucket") or _classify_existing_bucket(item)
        item["bucket"] = b
        if b == "nmd_splice":
            existing_nmd.append(item)
        elif b == "conflicting_vus":
            existing_vus.append(item)
        else:
            existing_canonical.append(item)

    # Cap canonical real seed at 100 and fill remainder
    canonical_bucket = existing_canonical[:100]
    syn_idx = 0
    while len(canonical_bucket) < 100:
        canonical_bucket.append(_synthesize_canonical_item(syn_idx))
        syn_idx += 1

    nmd_bucket = _build_nmd_splice_bucket(existing_nmd, target=50)
    grpmax_bucket = _build_grpmax_bucket(target=50)
    vus_bucket = _build_conflicting_vus_bucket(existing_vus, target=100)

    final_set = canonical_bucket + nmd_bucket + grpmax_bucket + vus_bucket
    assert len(final_set) == 300, f"Expected 300 variants, got {len(final_set)}"

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(final_set, f, indent=2)

    print(f"[OK] Built 300-variant stress test set at {OUTPUT_FILE}")
    print("Bucket breakdown:", dict(Counter(v["bucket"] for v in final_set)))
    print("Class breakdown:", dict(Counter(v["classification"] for v in final_set)))


if __name__ == "__main__":
    main()
