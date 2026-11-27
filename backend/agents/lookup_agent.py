"""
Agent 2 — Database Lookup Agent (V2)
Concurrently queries ClinVar (NCBI E-utilities), gnomAD v4 (Global + 7 Populations),
PubMed Literature RAG, Ensembl VEP (canonical transcript + splice + NMD check),
and MyVariant.info + UniProt (AlphaMissense, REVEL, SpliceAI, protein domains).
NO LLM involved — pure async HTTP calls via httpx.
"""
import os
import logging
import asyncio
import httpx
from typing import Optional

from state import GenomeGuideState, ClinVarResult, GnomADResult
from agents.literature_agent import search_pubmed_literature
from agents.ensembl_client import lookup_ensembl_vep
from agents.myvariant_client import lookup_myvariant_and_uniprot

logger = logging.getLogger(__name__)

CLINVAR_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
GNOMAD_BASE  = "https://gnomad.broadinstitute.org/api"

TARGET_POPULATIONS = ("AFR", "AMR", "ASJ", "EAS", "FIN", "NFE", "SAS")

# Map review status strings to star ratings
REVIEW_STAR_MAP = {
    "practice guideline": 4,
    "reviewed by expert panel": 3,
    "criteria provided, multiple submitters, no conflicts": 2,
    "criteria provided, conflicting classifications": 1,
    "criteria provided, single submitter": 1,
    "no assertion criteria provided": 0,
    "no classification provided": 0,
    "no classifications from unflagged records": 0,
}


# ---------------------------------------------------------------------------
# ClinVar
# ---------------------------------------------------------------------------
async def _clinvar_search(gene: str, hgvs_c: str, client: httpx.AsyncClient) -> Optional[str]:
    """Search ClinVar for a variant, return variation_id or None."""
    ncbi_key = os.getenv("NCBI_API_KEY", "")
    params = {
        "db": "clinvar",
        "term": f"{gene}[gene] AND {hgvs_c}[variant name]",
        "retmode": "json",
        "retmax": "5",
    }
    if ncbi_key:
        params["api_key"] = ncbi_key

    try:
        r = await client.get(f"{CLINVAR_BASE}/esearch.fcgi", params=params, timeout=15.0)
        r.raise_for_status()
        data = r.json()
        ids = data.get("esearchresult", {}).get("idlist", [])
        if ids:
            return ids[0]

        params2 = {
            "db": "clinvar",
            "term": f"{gene}[gene] AND {hgvs_c}[All Fields]",
            "retmode": "json",
            "retmax": "5",
        }
        if ncbi_key:
            params2["api_key"] = ncbi_key
        r2 = await client.get(f"{CLINVAR_BASE}/esearch.fcgi", params=params2, timeout=15.0)
        r2.raise_for_status()
        data2 = r2.json()
        ids2 = data2.get("esearchresult", {}).get("idlist", [])
        return ids2[0] if ids2 else None

    except Exception as e:
        logger.warning(f"[Lookup] ClinVar search error: {e}")
        return None


async def _clinvar_summary(variation_id: str, client: httpx.AsyncClient):
    """Fetch esummary for a ClinVar variation_id and parse into (ClinVarResult, rsid, gnomad_af)."""
    ncbi_key = os.getenv("NCBI_API_KEY", "")
    params = {
        "db": "clinvar",
        "id": variation_id,
        "retmode": "json",
    }
    if ncbi_key:
        params["api_key"] = ncbi_key

    try:
        r = await client.get(f"{CLINVAR_BASE}/esummary.fcgi", params=params, timeout=15.0)
        r.raise_for_status()
        data = r.json()

        result = data.get("result", {})
        if not result or variation_id not in result:
            return None, None, None

        doc = result[variation_id]

        germline = doc.get("germline_classification", {})
        classification = (
            germline.get("description")
            or doc.get("clinical_significance", {}).get("description")
            or "Unknown"
        )

        review_status = (
            germline.get("review_status")
            or doc.get("clinical_significance", {}).get("review_status")
            or ""
        ).lower()
        star_rating = REVIEW_STAR_MAP.get(review_status, 0)

        submitters = 0
        supporting_submissions = doc.get("supporting_submissions", {})
        if supporting_submissions:
            scv_list = supporting_submissions.get("scv", [])
            submitters = len(scv_list) if isinstance(scv_list, list) else 0

        conflicting = "conflict" in review_status

        rsid = None
        gnomad_af = None
        variation_set = doc.get("variation_set", [{}])
        if variation_set:
            v0 = variation_set[0]
            for xref in v0.get("variation_xrefs", []):
                if xref.get("db_source") == "dbSNP":
                    rsid = f"rs{xref.get('db_id')}"
                    break
            for freq in v0.get("allele_freq_set", []):
                if "gnomAD" in freq.get("source", ""):
                    try:
                        gnomad_af = float(freq.get("value", 0))
                    except (ValueError, TypeError):
                        pass
                    break

        return ClinVarResult(
            found=True,
            variation_id=variation_id,
            classification=classification,
            review_status=review_status,
            star_rating=star_rating,
            submitters=submitters,
            conflicting=conflicting,
        ), rsid, gnomad_af

    except Exception as e:
        logger.warning(f"[Lookup] ClinVar summary error for {variation_id}: {e}")
        return None, None, None


async def lookup_clinvar_full(gene: str, hgvs_c: str):
    """Full ClinVar lookup returning (ClinVarResult, rsid, gnomad_af)."""
    async with httpx.AsyncClient() as client:
        variation_id = await _clinvar_search(gene, hgvs_c, client)
        if not variation_id:
            return ClinVarResult(
                found=False, variation_id=None, classification=None,
                review_status=None, star_rating=0, submitters=0, conflicting=False
            ), None, None

        await asyncio.sleep(0.35)  # NCBI rate-limit courtesy
        result, rsid, gnomad_af = await _clinvar_summary(variation_id, client)
        if result:
            return result, rsid, gnomad_af

        return ClinVarResult(
            found=True, variation_id=variation_id, classification=None,
            review_status=None, star_rating=0, submitters=0, conflicting=False
        ), None, None


async def lookup_clinvar(gene: str, hgvs_c: str) -> ClinVarResult:
    """Standard ClinVar lookup for backward compatibility."""
    result, _, _ = await lookup_clinvar_full(gene, hgvs_c)
    return result


# ---------------------------------------------------------------------------
# gnomAD Live GraphQL (Global + 7 Sub-Populations)
# ---------------------------------------------------------------------------
GNOMAD_QUERY_RSID = """
query getVariantByRsid($rsid: String!, $dataset: DatasetId!) {
  variant(rsid: $rsid, dataset: $dataset) {
    variantId
    exome {
      ac
      an
      populations {
        id
        ac
        an
      }
    }
    genome {
      ac
      an
      populations {
        id
        ac
        an
      }
    }
  }
}
"""

GNOMAD_QUERY_VID = """
query getVariantById($variantId: String!, $dataset: DatasetId!) {
  variant(variantId: $variantId, dataset: $dataset) {
    variantId
    exome {
      ac
      an
      populations {
        id
        ac
        an
      }
    }
    genome {
      ac
      an
      populations {
        id
        ac
        an
      }
    }
  }
}
"""


def _compute_population_stats(exome: dict, genome: dict) -> tuple[dict, Optional[float], Optional[str]]:
    """
    Aggregate population AC/AN across gnomAD v4 exome & genome for the 7 major ancestries
    (AFR, AMR, ASJ, EAS, FIN, NFE, SAS) and compute GrpMax AF + population.
    """
    pop_ac = {p: 0 for p in TARGET_POPULATIONS}
    pop_an = {p: 0 for p in TARGET_POPULATIONS}

    for source in (exome or {}, genome or {}):
        for entry in source.get("populations") or []:
            pid = (entry.get("id") or "").upper()
            if pid in pop_ac:
                pop_ac[pid] += int(entry.get("ac") or 0)
                pop_an[pid] += int(entry.get("an") or 0)

    populations = {}
    for pid in TARGET_POPULATIONS:
        an = pop_an[pid]
        if an > 0:
            populations[pid] = round(float(pop_ac[pid]) / float(an), 8)
        elif (exome or {}).get("populations") or (genome or {}).get("populations"):
            populations[pid] = 0.0

    if not populations:
        return {}, None, None

    grpmax_pop = max(populations, key=lambda k: populations[k])
    grpmax_af = populations[grpmax_pop]
    return populations, grpmax_af, grpmax_pop


async def lookup_gnomad(
    gene: str,
    hgvs_c: str,
    rsid: Optional[str] = None,
    fallback_af: Optional[float] = None,
    variant_id: Optional[str] = None,
) -> GnomADResult:
    """
    Query gnomAD v4 GraphQL API dynamically for global & 7-population allele frequencies.
    Uses rsID or variant_id if available, otherwise falls back to ClinVar-recorded AF,
    or reports absent (frequency = 0.0).
    """
    query_payload = None
    if rsid:
        query_payload = {
            "query": GNOMAD_QUERY_RSID,
            "variables": {"rsid": rsid, "dataset": "gnomad_r4"},
        }
    elif variant_id:
        query_payload = {
            "query": GNOMAD_QUERY_VID,
            "variables": {"variantId": variant_id, "dataset": "gnomad_r4"},
        }

    if query_payload:
        try:
            async with httpx.AsyncClient() as client:
                r = await client.post(
                    GNOMAD_BASE,
                    json=query_payload,
                    headers={"Content-Type": "application/json"},
                    timeout=15.0,
                )
                if r.status_code == 200:
                    data = r.json()
                    variant_data = (data.get("data") or {}).get("variant")
                    if variant_data:
                        exome  = variant_data.get("exome") or {}
                        genome = variant_data.get("genome") or {}

                        source = exome if (exome.get("an") or 0) > 0 else genome
                        ac = source.get("ac") or 0
                        an = source.get("an") or 0
                        af = (float(ac) / float(an)) if an > 0 else 0.0

                        populations, grpmax_af, grpmax_pop = _compute_population_stats(exome, genome)

                        logger.info(
                            f"[Lookup] gnomAD live hit ({rsid or variant_id}): "
                            f"af={af:.6f}, grpmax={grpmax_af} ({grpmax_pop})"
                        )
                        return GnomADResult(
                            found=True,
                            allele_frequency=float(af),
                            allele_count=int(ac),
                            allele_number=int(an),
                            dataset="gnomad_r4",
                            grpmax_af=grpmax_af,
                            grpmax_pop=grpmax_pop,
                            populations=populations or None,
                        )
        except Exception as e:
            logger.warning(f"[Lookup] gnomAD live query error for {rsid or variant_id}: {e}")

    if fallback_af is not None:
        logger.info(f"[Lookup] gnomAD using ClinVar-catalogued AF for {gene} {hgvs_c}: {fallback_af}")
        return GnomADResult(
            found=True,
            allele_frequency=float(fallback_af),
            allele_count=None,
            allele_number=None,
            dataset="gnomad_clinvar_record",
            grpmax_af=float(fallback_af),
            grpmax_pop=None,
            populations=None,
        )

    logger.info(f"[Lookup] gnomAD: variant {gene} {hgvs_c} is absent from population databases (PM2 rare/absent)")
    return GnomADResult(
        found=False,
        allele_frequency=0.0,
        allele_count=0,
        allele_number=None,
        dataset="gnomad_r4",
        grpmax_af=0.0,
        grpmax_pop=None,
        populations=None,
    )


# ---------------------------------------------------------------------------
# LangGraph node
# ---------------------------------------------------------------------------
async def lookup_node_async(state: GenomeGuideState) -> dict:
    """Async LangGraph node: concurrent ClinVar + gnomAD + PubMed + Ensembl + MyVariant lookup."""
    if state.get("parse_error") or not state.get("parsed"):
        return {
            "clinvar_result": None,
            "gnomad_result": None,
            "literature_evidence": None,
            "ensembl_data": None,
            "myvariant_data": None,
        }

    parsed = state["parsed"]
    gene   = parsed["gene"]
    hgvs_c = parsed["hgvs_c"]
    hgvs_p = parsed.get("hgvs_p")
    transcript_id = parsed.get("transcript_id")

    logger.info(f"[Lookup] Concurrent V2 RAG query for {gene} {hgvs_c}")

    # Phase 1: ClinVar + Ensembl VEP concurrently (ClinVar yields rsID & fallback AF)
    clinvar_task = lookup_clinvar_full(gene, hgvs_c)
    ensembl_task = lookup_ensembl_vep(gene, hgvs_c, transcript_id=transcript_id)
    phase1 = await asyncio.gather(clinvar_task, ensembl_task, return_exceptions=True)

    if isinstance(phase1[0], Exception):
        logger.warning(f"[Lookup] ClinVar phase1 exception: {phase1[0]}")
        clinvar_result = ClinVarResult(
            found=False, variation_id=None, classification=None,
            review_status=None, star_rating=0, submitters=0, conflicting=False
        )
        rsid, gnomad_af = None, None
    else:
        clinvar_result, rsid, gnomad_af = phase1[0]

    ensembl_data = None if isinstance(phase1[1], Exception) else phase1[1]
    protein_pos = ensembl_data.get("protein_start") if ensembl_data else None

    # Phase 2: gnomAD (global + 7 pops) + PubMed + MyVariant/UniProt concurrently
    gnomad_task = lookup_gnomad(gene, hgvs_c, rsid=rsid, fallback_af=gnomad_af)
    literature_task = search_pubmed_literature(gene, hgvs_c, rsid=rsid)
    myvariant_task = lookup_myvariant_and_uniprot(
        gene=gene,
        hgvs_c=hgvs_c,
        hgvs_p=hgvs_p,
        rsid=rsid,
        protein_pos=protein_pos,
    )

    gnomad_res, lit_res, mv_res = await asyncio.gather(
        gnomad_task,
        literature_task,
        myvariant_task,
        return_exceptions=True,
    )

    if isinstance(gnomad_res, Exception):
        logger.warning(f"[Lookup] gnomAD exception: {gnomad_res}")
        gnomad_result = GnomADResult(
            found=False, allele_frequency=0.0, allele_count=0,
            allele_number=None, dataset="gnomad_r4",
            grpmax_af=0.0, grpmax_pop=None, populations=None,
        )
    else:
        gnomad_result = gnomad_res

    literature_evidence = [] if isinstance(lit_res, Exception) else (lit_res or [])
    myvariant_data = None if isinstance(mv_res, Exception) else mv_res

    # Enrich Ensembl protein length if UniProt provided it
    if ensembl_data and myvariant_data and myvariant_data.get("protein_length"):
        ensembl_data["protein_length"] = myvariant_data["protein_length"]

    logger.info(
        f"[Lookup] ClinVar={clinvar_result.get('classification')} | "
        f"gnomAD AF={gnomad_result.get('allele_frequency')} (GrpMax={gnomad_result.get('grpmax_af')} {gnomad_result.get('grpmax_pop')}) | "
        f"PubMed={len(literature_evidence)} | Ensembl={bool(ensembl_data)} | MyVariant={bool(myvariant_data)}"
    )

    return {
        "clinvar_result": clinvar_result,
        "gnomad_result": gnomad_result,
        "literature_evidence": literature_evidence,
        "ensembl_data": ensembl_data,
        "myvariant_data": myvariant_data,
    }


def lookup_node(state: GenomeGuideState) -> dict:
    """Synchronous wrapper for the async lookup node (required by LangGraph sync graph)."""
    return asyncio.run(lookup_node_async(state))
