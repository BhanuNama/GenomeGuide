"""
MyVariant.info + UniProt REST Client (V2)
Async httpx helper querying free https://myvariant.info/v1/query + UniProt REST
(<= 5s timeout) for AlphaMissense, REVEL, SpliceAI delta max, and functional
protein domain boundaries (PM1).
"""
import re
import asyncio
import logging
from typing import Optional
import httpx

from state import MyVariantResult

logger = logging.getLogger(__name__)

MYVARIANT_URL = "https://myvariant.info/v1/query"
UNIPROT_URL   = "https://rest.uniprot.org/uniprotkb/search"

TIMEOUT_SEC = 5.0

FUNCTIONAL_FEATURE_TYPES = {
    "Domain",
    "Active site",
    "Binding site",
    "Zinc finger",
    "Motif",
    "Region",
}


def _to_float_max(val) -> Optional[float]:
    """Extract float or max float from nested list/scalar."""
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, list):
        nums = [_to_float_max(x) for x in val]
        nums = [n for n in nums if n is not None]
        return max(nums) if nums else None
    if isinstance(val, str):
        try:
            return float(val)
        except ValueError:
            return None
    return None


def _first_str(val) -> Optional[str]:
    if isinstance(val, str):
        return val
    if isinstance(val, list) and val:
        return _first_str(val[0])
    return None


def _extract_protein_position(hgvs_p: Optional[str]) -> Optional[int]:
    """Extract numeric amino-acid position from p.Glu23fs / p.Asn1102Lys / p.Arg1699Trp."""
    if not hgvs_p:
        return None
    m = re.search(r"p\.\(?[A-Za-z*]+(\d+)", hgvs_p)
    if not m:
        return None
    try:
        return int(m.group(1))
    except ValueError:
        return None


async def _query_myvariant(
    gene: str,
    hgvs_c: str,
    rsid: Optional[str],
    client: httpx.AsyncClient,
) -> dict:
    """Query MyVariant.info for AlphaMissense, REVEL, and SpliceAI scores."""
    queries = []
    if rsid:
        queries.append(rsid)
    if gene and hgvs_c:
        clean_c = hgvs_c.split(":")[-1]
        queries.append(f'clinvar.gene.symbol:{gene} AND clinvar.hgvs.coding:"{clean_c}"')

    fields = "dbnsfp.alphamissense,dbnsfp.revel,spliceai,cadd.phred"
    for q in queries:
        try:
            r = await client.get(
                MYVARIANT_URL,
                params={"q": q, "fields": fields, "size": "1"},
                timeout=TIMEOUT_SEC,
            )
            if r.status_code != 200:
                continue
            hits = r.json().get("hits") or []
            if not hits:
                continue
            hit = hits[0]
            dbnsfp = hit.get("dbnsfp") or {}

            # AlphaMissense
            am = dbnsfp.get("alphamissense") or {}
            if isinstance(am, list) and am:
                am = am[0]
            am_score = _to_float_max(am.get("am_pathogenicity") if isinstance(am, dict) else None)
            am_class = _first_str(am.get("am_class") if isinstance(am, dict) else None)

            # REVEL
            revel = dbnsfp.get("revel") or {}
            if isinstance(revel, list) and revel:
                revel = revel[0]
            revel_score = _to_float_max(revel.get("score") if isinstance(revel, dict) else revel)

            # SpliceAI
            spliceai = hit.get("spliceai") or {}
            if isinstance(spliceai, list) and spliceai:
                spliceai = spliceai[0]
            splice_scores = {}
            spliceai_max = None
            if isinstance(spliceai, dict):
                for key in ("ds_ag", "ds_al", "ds_dg", "ds_dl"):
                    v = _to_float_max(spliceai.get(key))
                    if v is not None:
                        splice_scores[key] = v
                if splice_scores:
                    spliceai_max = max(splice_scores.values())

            return {
                "found": True,
                "alphamissense_score": round(am_score, 4) if am_score is not None else None,
                "alphamissense_class": am_class,
                "revel_score": round(revel_score, 4) if revel_score is not None else None,
                "spliceai_max": round(spliceai_max, 4) if spliceai_max is not None else None,
                "spliceai_details": splice_scores or None,
            }
        except Exception as e:
            logger.debug(f"[MyVariant] Query '{q}' failed: {e}")

    return {"found": False}


async def _query_uniprot(gene: str, client: httpx.AsyncClient) -> dict:
    """Query UniProt REST for reviewed human protein length and domain boundaries."""
    if not gene:
        return {}
    try:
        r = await client.get(
            UNIPROT_URL,
            params={
                "query": f"gene_exact:{gene} AND organism_id:9606 AND reviewed:true",
                "format": "json",
                "size": "1",
                "fields": "accession,length,ft_domain,ft_act_site,ft_binding,ft_zn_fing,ft_region,ft_motif",
            },
            timeout=TIMEOUT_SEC,
        )
        if r.status_code != 200:
            return {}
        results = r.json().get("results") or []
        if not results:
            return {}

        entry = results[0]
        uniprot_id = entry.get("primaryAccession")
        length = (entry.get("sequence") or {}).get("length")
        raw_features = entry.get("features") or []

        domains = []
        seen = set()
        for ft in raw_features:
            ftype = ft.get("type", "")
            if ftype not in FUNCTIONAL_FEATURE_TYPES:
                continue
            loc = ft.get("location") or {}
            start = (loc.get("start") or {}).get("value")
            end = (loc.get("end") or {}).get("value")
            if start is None or end is None:
                continue
            try:
                start_i, end_i = int(start), int(end)
            except (ValueError, TypeError):
                continue

            # Filter out overly broad regions (>60% of whole protein) to keep PM1 meaningful
            if ftype == "Region" and length and (end_i - start_i) > 0.55 * length:
                continue

            name = (ft.get("description") or ftype).split(";")[0].strip()
            if not name:
                name = ftype
            key = (name, start_i, end_i)
            if key in seen:
                continue
            seen.add(key)
            domains.append({
                "name": name,
                "type": ftype,
                "start": start_i,
                "end": end_i,
            })

        return {
            "uniprot_id": uniprot_id,
            "protein_length": length,
            "protein_domains": domains[:12],
        }
    except Exception as e:
        logger.debug(f"[UniProt] Query failed for {gene}: {e}")
        return {}


async def lookup_myvariant_and_uniprot(
    gene: str,
    hgvs_c: str,
    hgvs_p: Optional[str] = None,
    rsid: Optional[str] = None,
    protein_pos: Optional[int] = None,
    client: Optional[httpx.AsyncClient] = None,
) -> Optional[MyVariantResult]:
    """
    Concurrently query MyVariant.info (in-silico scores) and UniProt REST (protein domains).
    Returns MyVariantResult or None if both fail completely.
    """
    close_client = False
    if client is None:
        client = httpx.AsyncClient()
        close_client = True

    try:
        mv_res, up_res = await asyncio.gather(
            _query_myvariant(gene, hgvs_c, rsid, client),
            _query_uniprot(gene, client),
            return_exceptions=True,
        )
        if isinstance(mv_res, Exception):
            mv_res = {"found": False}
        if isinstance(up_res, Exception):
            up_res = {}

        if not mv_res.get("found") and not up_res:
            return None

        pos = protein_pos or _extract_protein_position(hgvs_p)
        domains = up_res.get("protein_domains") or []
        in_domain = False
        matched_domain = None

        if pos is not None and domains:
            for d in domains:
                if d["start"] <= pos <= d["end"]:
                    in_domain = True
                    matched_domain = d["name"]
                    break

        return MyVariantResult(
            found=bool(mv_res.get("found") or up_res),
            alphamissense_score=mv_res.get("alphamissense_score"),
            alphamissense_class=mv_res.get("alphamissense_class"),
            revel_score=mv_res.get("revel_score"),
            spliceai_max=mv_res.get("spliceai_max"),
            spliceai_details=mv_res.get("spliceai_details"),
            uniprot_id=up_res.get("uniprot_id"),
            protein_length=up_res.get("protein_length"),
            protein_domains=domains,
            in_functional_domain=in_domain,
            matched_domain=matched_domain,
        )
    except Exception as e:
        logger.warning(f"[MyVariant/UniProt] Error for {gene} {hgvs_c}: {e}")
        return None
    finally:
        if close_client:
            await client.aclose()
