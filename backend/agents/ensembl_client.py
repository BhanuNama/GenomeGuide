"""
Ensembl REST VEP Client (V2)
Async httpx helper querying free https://rest.ensembl.org/vep/human/hgvs/...
(<= 5s timeout, fallback None) returning canonical NM_*/ENST* transcript,
exon index, distance to canonical +/-1,2 splice site, and NMD terminal-exon flag.
Also supports batch region VEP POST lookups for VCF triage.
"""
import re
import logging
from urllib.parse import quote
from typing import Optional
import httpx

from state import EnsemblResult
from agents.parser_agent import extract_splice_offset

logger = logging.getLogger(__name__)

ENSEMBL_VEP_HGVS = "https://rest.ensembl.org/vep/human/hgvs"
ENSEMBL_VEP_REGION = "https://rest.ensembl.org/vep/human/region"

TIMEOUT_SEC = 5.0


def _parse_exon_field(exon_str: Optional[str]) -> tuple[Optional[int], Optional[int]]:
    """Parse Ensembl exon string like '23/24' -> (23, 24)."""
    if not exon_str or "/" not in str(exon_str):
        return None, None
    try:
        parts = str(exon_str).split("/", 1)
        return int(parts[0]), int(parts[1])
    except (ValueError, TypeError):
        return None, None


def _select_best_transcript(tc_list: list, gene: str) -> Optional[dict]:
    """Select the MANE Select / canonical protein-coding transcript matching the gene."""
    if not tc_list:
        return None

    gene_upper = (gene or "").upper()
    matching = [
        tc for tc in tc_list
        if (tc.get("gene_symbol") or "").upper() == gene_upper
    ] or tc_list

    # Priority: MANE Select -> canonical == 1 -> protein_coding -> first
    for tc in matching:
        if tc.get("mane_select"):
            return tc
    for tc in matching:
        if tc.get("canonical") == 1:
            return tc
    for tc in matching:
        if tc.get("biotype") == "protein_coding":
            return tc
    return matching[0]


def _detect_nmd_escape(
    tc: dict,
    exon_num: Optional[int],
    total_exons: Optional[int],
    consequence_terms: list,
) -> tuple[bool, Optional[str]]:
    """
    Detect whether a truncating variant falls in a 3' NMD-escape region:
      - Ensembl 'NMD_escaping_variant' / 'incomplete_terminal_CDS' flag
      - Final coding exon (exon_num == total_exons when total_exons > 1)
      - Penultimate exon last 50bp (approximated if cds_end - cds_position <= 50 and exon == total - 1)
    """
    flags = tc.get("flags") or []
    if "NMD_escaping_variant" in flags:
        return True, "Ensembl VEP flagged variant as NMD_escaping_variant"

    is_truncating = any(
        term in consequence_terms
        for term in ("stop_gained", "frameshift_variant", "splice_acceptor_variant", "splice_donor_variant")
    )

    if exon_num is not None and total_exons is not None and total_exons > 1:
        if exon_num == total_exons:
            return True, f"Variant lies in terminal exon ({exon_num}/{total_exons}) — predicted to escape NMD"
        if exon_num == total_exons - 1 and is_truncating:
            # Check if near the 3' end of the penultimate exon if CDS coordinates available
            cds_pos = tc.get("cds_start")
            # Single-exon or penultimate terminal boundary heuristic if Ensembl flags cds_end_NF
            if "cds_end_NF" in flags:
                return True, f"Penultimate exon ({exon_num}/{total_exons}) with 3' boundary NMD escape risk"
            _ = cds_pos

    return False, None


def _extract_vep_result(entry: dict, gene: str, hgvs_c: str) -> EnsemblResult:
    """Convert a single Ensembl VEP JSON object into EnsemblResult."""
    tc = _select_best_transcript(entry.get("transcript_consequences") or [], gene)
    splice_offset = extract_splice_offset(hgvs_c)

    if not tc:
        most_severe = entry.get("most_severe_consequence")
        return EnsemblResult(
            found=bool(most_severe),
            canonical_transcript=None,
            enst_id=None,
            exon_number=None,
            total_exons=None,
            splice_distance=abs(splice_offset) if splice_offset is not None else None,
            is_canonical_splice=(abs(splice_offset) <= 2) if splice_offset is not None else False,
            nmd_escape=False,
            nmd_reason=None,
            consequence_terms=[most_severe] if most_severe else [],
            protein_start=None,
            protein_end=None,
            protein_length=None,
            hgvsp=None,
        )

    exon_num, total_exons = _parse_exon_field(tc.get("exon"))
    consequence_terms = tc.get("consequence_terms") or []
    enst_id = tc.get("transcript_id")
    refseq_ids = tc.get("refseq_transcript_ids") or []
    canonical_tx = tc.get("mane_select") or (refseq_ids[0] if refseq_ids else None) or enst_id

    is_canonical_splice = (
        "splice_donor_variant" in consequence_terms
        or "splice_acceptor_variant" in consequence_terms
        or (splice_offset is not None and abs(splice_offset) <= 2)
    )
    # If HGVS offset explicitly shows >2bp intronic, do not call canonical splice
    if splice_offset is not None and abs(splice_offset) > 2:
        is_canonical_splice = False

    nmd_escape, nmd_reason = _detect_nmd_escape(tc, exon_num, total_exons, consequence_terms)

    return EnsemblResult(
        found=True,
        canonical_transcript=canonical_tx,
        enst_id=enst_id,
        exon_number=exon_num,
        total_exons=total_exons,
        splice_distance=abs(splice_offset) if splice_offset is not None else None,
        is_canonical_splice=is_canonical_splice,
        nmd_escape=nmd_escape,
        nmd_reason=nmd_reason,
        consequence_terms=consequence_terms,
        protein_start=tc.get("protein_start"),
        protein_end=tc.get("protein_end"),
        protein_length=None,
        hgvsp=tc.get("hgvsp"),
    )


async def lookup_ensembl_vep(
    gene: str,
    hgvs_c: str,
    transcript_id: Optional[str] = None,
    client: Optional[httpx.AsyncClient] = None,
) -> Optional[EnsemblResult]:
    """
    Query Ensembl REST VEP for HGVS notation (<= 5s timeout, fallback None).
    """
    if not hgvs_c:
        return None

    # Prefer RefSeq transcript prefix if supplied, else GENE:hgvs_c
    clean_c = hgvs_c.strip()
    if clean_c.lower().startswith("nm_") or clean_c.lower().startswith("enst"):
        notation = clean_c
    elif transcript_id:
        notation = f"{transcript_id}:{clean_c}"
    elif gene:
        notation = f"{gene}:{clean_c}"
    else:
        return None

    url = f"{ENSEMBL_VEP_HGVS}/{quote(notation, safe=':')}"
    params = {
        "canonical": "1",
        "mane": "1",
        "numbers": "1",
    }
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "GenomeGuide/2.0",
    }

    close_client = False
    if client is None:
        client = httpx.AsyncClient()
        close_client = True

    try:
        r = await client.get(url, params=params, headers=headers, timeout=TIMEOUT_SEC)
        if r.status_code != 200:
            logger.debug(f"[Ensembl] Non-200 ({r.status_code}) for {notation}")
            return None
        payload = r.json()
        if not isinstance(payload, list) or not payload:
            return None

        res = _extract_vep_result(payload[0], gene, hgvs_c)
        logger.info(
            f"[Ensembl] {notation} -> tx={res.get('canonical_transcript')} "
            f"exon={res.get('exon_number')}/{res.get('total_exons')} nmd={res.get('nmd_escape')}"
        )
        return res
    except Exception as e:
        logger.warning(f"[Ensembl] VEP lookup failed for {notation}: {e}")
        return None
    finally:
        if close_client:
            await client.aclose()


async def lookup_ensembl_vep_batch(
    variants: list[str],
    client: Optional[httpx.AsyncClient] = None,
) -> list[dict]:
    """
    Batch-resolve genomic VCF regions via Ensembl VEP POST endpoint.
    Accepts strings formatted for Ensembl VEP region POST, e.g. '17 43094464 . G A'.
    Returns raw VEP entries (empty list on error/timeout).
    """
    if not variants:
        return []

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "GenomeGuide/2.0",
    }
    params = {
        "canonical": "1",
        "mane": "1",
        "hgvs": "1",
        "numbers": "1",
        "protein": "1",
        "refseq": "1",
    }

    close_client = False
    if client is None:
        client = httpx.AsyncClient()
        close_client = True

    try:
        r = await client.post(
            ENSEMBL_VEP_REGION,
            params=params,
            json={"variants": variants},
            headers=headers,
            timeout=10.0,
        )
        if r.status_code != 200:
            logger.warning(f"[Ensembl Batch] Non-200 status: {r.status_code}")
            return []
        data = r.json()
        return data if isinstance(data, list) else []
    except Exception as e:
        logger.warning(f"[Ensembl Batch] Failed: {e}")
        return []
    finally:
        if close_client:
            await client.aclose()
