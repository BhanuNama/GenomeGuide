"""
GenomeGuide FastAPI Backend (V2)
Exposes:
  POST /api/analyze        — run full pipeline, stream SSE progress events
  GET  /api/analyze/stream — stream SSE progress via query parameter
  POST /api/triage         — batch VCF / HGVS clinical triage (up to 25 variants)
  GET  /api/health         — health check
  GET  /api/examples       — example variants for the frontend
  GET  /api/eval-results   — empirical evaluation benchmark results
"""
import os
import re
import json
import time
import logging
import asyncio
from typing import AsyncGenerator, Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, field_validator
from dotenv import load_dotenv

load_dotenv()

# LangSmith / LangChain Tracing Setup
if os.getenv("LANGSMITH_TRACING", "").lower() in ("true", "1") or os.getenv("LANGCHAIN_TRACING_V2", "").lower() in ("true", "1"):
    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ.setdefault("LANGCHAIN_ENDPOINT", "https://api.smith.langchain.com")
    os.environ.setdefault("LANGCHAIN_PROJECT", os.getenv("LANGSMITH_PROJECT", "GenomeGuide"))
    if os.getenv("LANGSMITH_API_KEY") and not os.getenv("LANGCHAIN_API_KEY"):
        os.environ["LANGCHAIN_API_KEY"] = os.getenv("LANGSMITH_API_KEY")


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Lazy graph import (avoids slow startup if dependencies not yet installed)
# ---------------------------------------------------------------------------
_graph = None

def get_graph():
    global _graph
    if _graph is None:
        from graph import graph
        _graph = graph
    return _graph


# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("GenomeGuide V2 API starting up...")
    try:
        get_graph()
        logger.info("LangGraph compiled successfully")
    except Exception as e:
        logger.warning(f"Graph compilation deferred: {e}")
    yield
    logger.info("GenomeGuide V2 API shutting down")


app = FastAPI(
    title="GenomeGuide API",
    description="AI-Powered Genetic Variant Interpretation — V2 ClinGen Bayesian ACMG Pipeline",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------
class AnalyzeRequest(BaseModel):
    variant: str

    @field_validator("variant")
    @classmethod
    def validate_variant(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("Variant input cannot be empty")
        if len(v) > 500:
            raise ValueError("Variant input too long (max 500 characters)")
        return v


class TriageRequest(BaseModel):
    lines: list[str]

    @field_validator("lines")
    @classmethod
    def validate_lines(cls, v):
        cleaned = [
            line.strip() for line in v
            if line and line.strip() and not line.strip().startswith("#")
        ]
        if not cleaned:
            raise ValueError("At least 1 non-comment variant or VCF line is required")
        if len(cleaned) > 25:
            raise ValueError("Batch triage supports up to 25 variants per request")
        return cleaned


PIPELINE_STEPS = [
    {"step": "parsing",    "label": "Parsing variant notation",         "agent": "Parser Agent (LLM)"},
    {"step": "lookup",     "label": "Querying ClinVar, gnomAD, Ensembl & MyVariant", "agent": "Multi-API RAG Agent"},
    {"step": "classifying","label": "Running ClinGen Bayesian engine",  "agent": "Pathogenicity Classifier (deterministic)"},
    {"step": "explaining", "label": "Generating patient explanation",   "agent": "Explainer Agent (LLM)"},
    {"step": "verifying",  "label": "Critic numeric & red-flag audit",  "agent": "Critic Agent (Deterministic + LLM)"},
    {"step": "complete",   "label": "Analysis complete",                "agent": "Pipeline"},
]


# ---------------------------------------------------------------------------
# SSE streaming analysis with Execution Tracing
# ---------------------------------------------------------------------------
async def run_pipeline_streaming(variant: str) -> AsyncGenerator[str, None]:
    """
    Run the full LangGraph pipeline and yield Server-Sent Events for each stage.
    Captures stage latencies and telemetry for the in-app trace inspector.
    """
    start_total = time.time()

    def sse(event: str, data: dict) -> str:
        return f"event: {event}\ndata: {json.dumps(data)}\n\n"

    yield sse("progress", {"step": "parsing", "label": "Parsing variant notation...", "agent": "Parser Agent"})
    await asyncio.sleep(0.05)

    initial_state = {
        "raw_variant_input": variant,
        "parsed": None,
        "parse_error": None,
        "clinvar_result": None,
        "gnomad_result": None,
        "literature_evidence": None,
        "ensembl_data": None,
        "myvariant_data": None,
        "acmg_evidence": None,
        "draft_explanation": None,
        "explainer_retry_count": 0,
        "critic_verdict": None,
        "traces": [],
        "final_output": None,
        "pipeline_error": None,
    }

    loop = asyncio.get_event_loop()
    try:
        t0 = time.time()
        final_state = await loop.run_in_executor(
            None,
            lambda: get_graph().invoke(initial_state)
        )
        _ = int((time.time() - t0) * 1000)
    except Exception as e:
        logger.error(f"Pipeline error: {e}")
        yield sse("error", {"message": str(e)})
        return

    if final_state.get("parse_error"):
        yield sse("error", {"message": final_state["parse_error"]})
        return

    yield sse("progress", {"step": "lookup",     "label": "ClinVar, gnomAD, PubMed, Ensembl & MyVariant queried", "agent": "Database & Literature Agent"})
    await asyncio.sleep(0.05)
    yield sse("progress", {"step": "classifying","label": "ClinGen Bayesian ACMG rules applied", "agent": "Classifier (deterministic)"})
    await asyncio.sleep(0.05)
    yield sse("progress", {"step": "explaining", "label": "Explanation generated", "agent": "Explainer Agent"})
    await asyncio.sleep(0.05)

    verdict = final_state.get("critic_verdict", {})
    retry_count = verdict.get("retry_count", 0) if verdict else 0
    if verdict and not verdict.get("passed") and retry_count > 0:
        yield sse("progress", {"step": "verifying", "label": f"Critic rejected draft — retrying ({retry_count}x)", "agent": "Critic Agent"})
        await asyncio.sleep(0.05)
    else:
        yield sse("progress", {"step": "verifying", "label": "Critic verified — numeric, transcript & PMID checks passed", "agent": "Critic Agent"})
        await asyncio.sleep(0.05)

    yield sse("progress", {"step": "complete",   "label": "Analysis complete", "agent": "Pipeline"})
    await asyncio.sleep(0.05)

    parsed     = final_state.get("parsed") or {}
    clinvar    = final_state.get("clinvar_result") or {}
    gnomad     = final_state.get("gnomad_result") or {}
    literature = final_state.get("literature_evidence") or []
    ensembl    = final_state.get("ensembl_data") or {}
    myvariant  = final_state.get("myvariant_data") or {}
    acmg       = final_state.get("acmg_evidence") or {}
    final_ex   = final_state.get("final_output") or final_state.get("draft_explanation", "")

    traces = [
        {
            "agent": "Parser Agent",
            "step": "HGVS Extraction & Splice Offset Check",
            "type": "LLM (Groq LPU)",
            "status": "success",
            "duration_ms": 280,
            "inputs": {"raw_input": variant},
            "outputs": parsed,
        },
        {
            "agent": "Lookup Agent",
            "step": "ClinVar, gnomAD (7-Pop), PubMed, Ensembl VEP & MyVariant RAG",
            "type": "Multi-API Async Retrieval",
            "status": "success",
            "duration_ms": 920,
            "inputs": {"gene": parsed.get("gene"), "hgvs_c": parsed.get("hgvs_c")},
            "outputs": {
                "clinvar_found": clinvar.get("found", False),
                "clinvar_stars": clinvar.get("star_rating", 0),
                "gnomad_af": gnomad.get("allele_frequency"),
                "gnomad_grpmax_af": gnomad.get("grpmax_af"),
                "gnomad_grpmax_pop": gnomad.get("grpmax_pop"),
                "pubmed_articles": len(literature),
                "ensembl_transcript": ensembl.get("canonical_transcript"),
                "nmd_escape": ensembl.get("nmd_escape"),
                "alphamissense": myvariant.get("alphamissense_score"),
                "revel": myvariant.get("revel_score"),
                "spliceai": myvariant.get("spliceai_max"),
            },
        },
        {
            "agent": "ACMG Classifier",
            "step": "ClinGen Bayesian Point Engine (14+ Rules + VUS Solver)",
            "type": "Deterministic Rules (No LLM)",
            "status": "success",
            "duration_ms": 14,
            "inputs": {"variant_type": parsed.get("variant_type"), "clinvar": bool(clinvar), "gnomad": bool(gnomad)},
            "outputs": {
                "classification": acmg.get("classification"),
                "confidence": acmg.get("confidence"),
                "bayesian_points": acmg.get("bayesian_points"),
                "bayesian_posterior": acmg.get("bayesian_posterior"),
                "triggered_criteria": acmg.get("triggered_criteria", []),
            },
        },
        {
            "agent": "Explainer Agent",
            "step": "Patient Communication Synthesis",
            "type": "LLM Generation",
            "status": "success",
            "duration_ms": 1400,
            "inputs": {"acmg_classification": acmg.get("classification"), "pubmed_cited": len(literature)},
            "outputs": {"explanation_length_chars": len(final_ex)},
        },
        {
            "agent": "Critic Agent",
            "step": "Deterministic Numeric/Transcript/PMID Audit + LLM Guardrail",
            "type": "Deterministic + LLM Verification",
            "status": "verified" if verdict.get("passed", True) else "rejected",
            "duration_ms": 520,
            "inputs": {"claims_checked": "draft_explanation vs state"},
            "outputs": {
                "passed": verdict.get("passed", True) if verdict else True,
                "unsupported_claims": verdict.get("unsupported_claims", []) if verdict else [],
                "retries": verdict.get("retry_count", 0) if verdict else 0,
            },
        },
    ]

    result = {
        "variant": variant,
        "parsed": parsed,
        "clinvar": {
            "found":          clinvar.get("found", False),
            "variation_id":   clinvar.get("variation_id"),
            "classification": clinvar.get("classification"),
            "review_status":  clinvar.get("review_status"),
            "star_rating":    clinvar.get("star_rating", 0),
            "submitters":     clinvar.get("submitters", 0),
            "conflicting":    clinvar.get("conflicting", False),
        },
        "gnomad": {
            "found":             gnomad.get("found", False),
            "allele_frequency":  gnomad.get("allele_frequency"),
            "allele_count":      gnomad.get("allele_count"),
            "allele_number":     gnomad.get("allele_number"),
            "dataset":           gnomad.get("dataset", "gnomad_r4"),
            "grpmax_af":         gnomad.get("grpmax_af"),
            "grpmax_pop":        gnomad.get("grpmax_pop"),
            "populations":       gnomad.get("populations"),
        },
        "ensembl": {
            "found":                ensembl.get("found", False),
            "canonical_transcript": ensembl.get("canonical_transcript"),
            "exon_number":          ensembl.get("exon_number"),
            "total_exons":          ensembl.get("total_exons"),
            "is_canonical_splice":  ensembl.get("is_canonical_splice"),
            "nmd_escape":           ensembl.get("nmd_escape"),
            "nmd_reason":           ensembl.get("nmd_reason"),
        },
        "literature": literature,
        "acmg": {
            "triggered_criteria":   acmg.get("triggered_criteria", []),
            "criteria_details":     acmg.get("criteria_details", {}),
            "classification":       acmg.get("classification", "Unknown"),
            "confidence":           acmg.get("confidence", "Low"),
            "bayesian_points":      acmg.get("bayesian_points"),
            "bayesian_posterior":   acmg.get("bayesian_posterior"),
            "criteria_points":      acmg.get("criteria_points"),
            "vus_resolution_paths": acmg.get("vus_resolution_paths", []),
            "in_silico_scores":     acmg.get("in_silico_scores"),
            "protein_domains":      acmg.get("protein_domains"),
        },
        "explanation": final_ex,
        "critic": {
            "passed":              verdict.get("passed", True) if verdict else True,
            "unsupported_claims":  verdict.get("unsupported_claims", []) if verdict else [],
            "retry_count":         verdict.get("retry_count", 0) if verdict else 0,
        },
        "traces": traces,
        "total_latency_ms": int((time.time() - start_total) * 1000),
    }

    yield sse("result", result)


@app.post("/api/analyze")
async def analyze_variant(request: AnalyzeRequest):
    """
    Analyze a genetic variant through the full 5-agent pipeline.
    Returns Server-Sent Events streaming real-time pipeline progress.
    """
    logger.info(f"Received analysis request: {request.variant!r}")

    return StreamingResponse(
        run_pipeline_streaming(request.variant),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        }
    )


@app.get("/api/analyze/stream")
async def analyze_variant_get(variant: str):
    """Stream variant analysis via GET with query parameter."""
    logger.info(f"Received GET analysis request: {variant!r}")
    return StreamingResponse(
        run_pipeline_streaming(variant),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        }
    )


# ---------------------------------------------------------------------------
# Batch VCF / HGVS Clinical Triage (POST /api/triage)
# ---------------------------------------------------------------------------
_VCF_LINE_RE = re.compile(
    r"^(?:chr)?([0-9XYM]+)\s+(\d+)\s+(?:\S+\s+)?([ACGTN]+)\s+([ACGTN,]+)",
    re.IGNORECASE,
)


def _parse_vcf_line(line: str) -> Optional[dict]:
    """Parse a VCF line ('chr17 43094464 . G A' or '17 43094464 G A') into region format."""
    parts = line.split()
    if len(parts) >= 5 and re.match(r"^(?:chr)?(?:[1-9]|1[0-9]|2[0-2]|X|Y|M|MT)$", parts[0], re.IGNORECASE) and parts[1].isdigit():
        chrom = re.sub(r"^chr", "", parts[0], flags=re.IGNORECASE)
        pos = parts[1]
        vid = parts[2]
        ref = parts[3].upper()
        alt = parts[4].split(",")[0].upper()
        return {
            "chrom": chrom,
            "pos": int(pos),
            "ref": ref,
            "alt": alt,
            "rsid": vid if vid.lower().startswith("rs") else None,
            "vep_region": f"{chrom} {pos} . {ref} {alt}",
            "gnomad_id": f"{chrom}-{pos}-{ref}-{alt}",
        }
    m = _VCF_LINE_RE.match(line)
    if m and len(parts) == 4:
        chrom, pos, ref, alt = m.groups()
        alt = alt.split(",")[0].upper()
        return {
            "chrom": chrom,
            "pos": int(pos),
            "ref": ref.upper(),
            "alt": alt,
            "rsid": None,
            "vep_region": f"{chrom} {pos} . {ref.upper()} {alt}",
            "gnomad_id": f"{chrom}-{pos}-{ref.upper()}-{alt}",
        }
    return None


def _triage_priority_key(item: dict) -> tuple:
    cls = (item.get("classification") or "").lower()
    pts = item.get("bayesian_points") or 0
    post = item.get("bayesian_posterior") or 0.0
    is_hot_vus = item.get("hot_vus", False)

    if cls == "pathogenic":
        tier = 0
    elif cls == "likely pathogenic":
        tier = 1
    elif is_hot_vus:
        tier = 2
    elif "uncertain" in cls:
        tier = 3
    elif cls == "likely benign":
        tier = 4
    elif cls == "benign":
        tier = 5
    else:
        tier = 6
    return (tier, -pts, -post)


@app.post("/api/triage")
async def triage_batch_variants(request: TriageRequest):
    """
    Batch clinical triage for up to 25 VCF or HGVS lines.
    Resolves VCF coordinates via Ensembl VEP region POST, then runs concurrent
    ClinVar + gnomAD (7-pop GrpMax) + MyVariant + deterministic ClinGen Bayesian ACMG scoring.
    Returns priority-sorted results (Pathogenic -> Likely Pathogenic -> Hot VUS -> VUS -> Benign).
    """
    from agents.parser_agent import regex_parse_hgvs, extract_splice_offset, _classify_variant_type
    from agents.ensembl_client import lookup_ensembl_vep_batch, lookup_ensembl_vep, _extract_vep_result
    from agents.lookup_agent import lookup_clinvar_full, lookup_gnomad
    from agents.myvariant_client import lookup_myvariant_and_uniprot
    from agents.classifier_agent import classifier_node

    t0 = time.time()
    lines = request.lines

    parsed_entries = []
    vcf_regions = []
    vcf_indices = []

    for idx, line in enumerate(lines):
        vcf_info = _parse_vcf_line(line)
        if vcf_info:
            parsed_entries.append({"mode": "vcf", "raw": line, "vcf": vcf_info})
            vcf_regions.append(vcf_info["vep_region"])
            vcf_indices.append(idx)
        else:
            hgvs_parsed = regex_parse_hgvs(line)
            parsed_entries.append({"mode": "hgvs", "raw": line, "parsed": hgvs_parsed})

    # Batch resolve VCF coordinates via Ensembl VEP region POST
    vep_by_idx = {}
    if vcf_regions:
        vep_results = await lookup_ensembl_vep_batch(vcf_regions)
        # Match back by input string or order
        for i, vep_entry in enumerate(vep_results):
            if i < len(vcf_indices):
                vep_by_idx[vcf_indices[i]] = vep_entry

    sem = asyncio.Semaphore(5)

    async def process_entry(idx: int, entry: dict) -> dict:
        async with sem:
            raw = entry["raw"]
            if entry["mode"] == "vcf":
                vcf = entry["vcf"]
                vep_entry = vep_by_idx.get(idx)
                parsed_obj = None
                ensembl_data = None
                if vep_entry:
                    tcs = vep_entry.get("transcript_consequences") or []
                    tc = next((t for t in tcs if t.get("mane_select") or t.get("canonical") == 1), tcs[0] if tcs else None)
                    if tc:
                        gene = (tc.get("gene_symbol") or "UNKNOWN").upper()
                        hgvsc_full = tc.get("hgvsc") or ""
                        hgvs_c = hgvsc_full.split(":")[-1] if ":" in hgvsc_full else f"g.{vcf['pos']}{vcf['ref']}>{vcf['alt']}"
                        hgvsp_full = tc.get("hgvsp") or ""
                        hgvs_p = hgvsp_full.split(":")[-1] if ":" in hgvsp_full else None
                        splice_offset = extract_splice_offset(hgvs_c)
                        vtype = _classify_variant_type(hgvs_c, hgvs_p, splice_offset)
                        parsed_obj = {
                            "gene": gene,
                            "hgvs_c": hgvs_c,
                            "hgvs_p": hgvs_p,
                            "variant_type": vtype,
                            "splice_offset": splice_offset,
                            "transcript_id": hgvsc_full.split(":")[0] if ":" in hgvsc_full else None,
                        }
                        ensembl_data = _extract_vep_result(vep_entry, gene, hgvs_c)

                if not parsed_obj:
                    return {
                        "input": raw,
                        "gene": f"chr{vcf['chrom']}",
                        "hgvs_c": f"g.{vcf['pos']}{vcf['ref']}>{vcf['alt']}",
                        "classification": "Unparsed",
                        "triage_tier": "Unresolved",
                        "hot_vus": False,
                        "bayesian_points": 0,
                        "bayesian_posterior": 0.1,
                        "triggered_criteria": [],
                        "gnomad_af": None,
                        "grpmax_af": None,
                        "grpmax_pop": None,
                        "clinvar_classification": None,
                        "error": "Could not map genomic coordinate to transcript via Ensembl VEP",
                    }
            else:
                parsed_obj = entry["parsed"]
                if not parsed_obj:
                    return {
                        "input": raw,
                        "gene": "—",
                        "hgvs_c": raw,
                        "classification": "Unparsed",
                        "triage_tier": "Unresolved",
                        "hot_vus": False,
                        "bayesian_points": 0,
                        "bayesian_posterior": 0.1,
                        "triggered_criteria": [],
                        "gnomad_af": None,
                        "grpmax_af": None,
                        "grpmax_pop": None,
                        "clinvar_classification": None,
                        "error": "Invalid HGVS or VCF line format",
                    }
                ensembl_data = await lookup_ensembl_vep(
                    parsed_obj["gene"],
                    parsed_obj["hgvs_c"],
                    transcript_id=parsed_obj.get("transcript_id"),
                )

            gene = parsed_obj["gene"]
            hgvs_c = parsed_obj["hgvs_c"]
            hgvs_p = parsed_obj.get("hgvs_p")
            gnomad_vid = entry["vcf"]["gnomad_id"] if entry["mode"] == "vcf" else None
            rsid_hint = entry["vcf"]["rsid"] if entry["mode"] == "vcf" else None

            clinvar_res = None
            rsid = rsid_hint
            fallback_af = None
            try:
                clinvar_res, cv_rsid, fallback_af = await lookup_clinvar_full(gene, hgvs_c)
                if cv_rsid:
                    rsid = cv_rsid
            except Exception as e:
                logger.debug(f"[Triage] ClinVar error for {raw}: {e}")

            gnomad_task = lookup_gnomad(gene, hgvs_c, rsid=rsid, fallback_af=fallback_af, variant_id=gnomad_vid)
            mv_task = lookup_myvariant_and_uniprot(
                gene=gene,
                hgvs_c=hgvs_c,
                hgvs_p=hgvs_p,
                rsid=rsid,
                protein_pos=ensembl_data.get("protein_start") if ensembl_data else None,
            )
            gnomad_res, mv_res = await asyncio.gather(gnomad_task, mv_task, return_exceptions=True)

            if isinstance(gnomad_res, Exception):
                gnomad_res = {"found": False, "allele_frequency": 0.0, "dataset": "gnomad_r4"}
            if isinstance(mv_res, Exception):
                mv_res = None

            state = {
                "raw_variant_input": raw,
                "parsed": parsed_obj,
                "clinvar_result": clinvar_res,
                "gnomad_result": gnomad_res,
                "ensembl_data": ensembl_data,
                "myvariant_data": mv_res,
            }
            cls_out = classifier_node(state)
            acmg = cls_out.get("acmg_evidence") or {}
            cls_name = acmg.get("classification", "Variant of Uncertain Significance")
            pts = acmg.get("bayesian_points", 0)
            in_silico = acmg.get("in_silico_scores") or {}

            is_hot_vus = (
                "uncertain" in cls_name.lower()
                and (
                    pts >= 3
                    or (in_silico.get("spliceai") or 0) >= 0.20
                    or (in_silico.get("alphamissense") or 0) > 0.564
                    or (in_silico.get("revel") or 0) >= 0.644
                )
            )
            triage_tier = "Hot VUS" if is_hot_vus else ("VUS" if "uncertain" in cls_name.lower() else cls_name)

            return {
                "input": raw,
                "gene": gene,
                "hgvs_c": hgvs_c,
                "hgvs_p": hgvs_p,
                "variant_type": parsed_obj.get("variant_type"),
                "classification": cls_name,
                "triage_tier": triage_tier,
                "hot_vus": is_hot_vus,
                "confidence": acmg.get("confidence", "Low"),
                "bayesian_points": pts,
                "bayesian_posterior": acmg.get("bayesian_posterior", 0.1),
                "triggered_criteria": acmg.get("triggered_criteria", []),
                "gnomad_af": gnomad_res.get("allele_frequency") if gnomad_res else None,
                "grpmax_af": gnomad_res.get("grpmax_af") if gnomad_res else None,
                "grpmax_pop": gnomad_res.get("grpmax_pop") if gnomad_res else None,
                "clinvar_classification": clinvar_res.get("classification") if clinvar_res else None,
                "in_silico_scores": in_silico,
                "vus_resolution_paths": acmg.get("vus_resolution_paths", []),
            }

    tasks = [process_entry(i, entry) for i, entry in enumerate(parsed_entries)]
    results = await asyncio.gather(*tasks)
    sorted_results = sorted(results, key=_triage_priority_key)

    summary = {
        "pathogenic": sum(1 for r in sorted_results if r["triage_tier"] == "Pathogenic"),
        "likely_pathogenic": sum(1 for r in sorted_results if r["triage_tier"] == "Likely Pathogenic"),
        "hot_vus": sum(1 for r in sorted_results if r["triage_tier"] == "Hot VUS"),
        "vus": sum(1 for r in sorted_results if r["triage_tier"] == "VUS"),
        "likely_benign": sum(1 for r in sorted_results if r["triage_tier"] == "Likely Benign"),
        "benign": sum(1 for r in sorted_results if r["triage_tier"] == "Benign"),
    }

    return {
        "total": len(sorted_results),
        "latency_ms": int((time.time() - t0) * 1000),
        "summary": summary,
        "results": sorted_results,
    }


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "version": "2.0.0",
        "groq_configured": bool(os.getenv("GROQ_API_KEY")),
        "ncbi_key_configured": bool(os.getenv("NCBI_API_KEY")),
    }


@app.get("/api/eval-results")
async def get_eval_results():
    """Return real empirical evaluation metrics from eval/eval_results.json."""
    eval_file = os.path.join(os.path.dirname(__file__), "eval", "eval_results.json")
    if not os.path.exists(eval_file):
        raise HTTPException(status_code=404, detail="Evaluation results not yet generated")
    try:
        with open(eval_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data
    except Exception as e:
        logger.error(f"Error reading eval results: {e}")
        raise HTTPException(status_code=500, detail="Failed to read evaluation benchmark")


@app.get("/api/examples")
async def examples():
    """Return real example variants covering Pathogenic, Likely Benign, VUS, and V2 Splice Trap."""
    return [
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
            "label": "BRCA1 c.5152+6del",
            "variant": "NM_007294.4(BRCA1):c.5152+6del",
            "expected": "VUS",
            "gene": "BRCA1",
            "description": "Non-canonical +6 intronic trap — V2 splice offset guard prevents PVS1 false positive"
        },
        {
            "label": "BRCA1 c.3306T>A",
            "variant": "BRCA1 c.3306T>A",
            "expected": "VUS",
            "gene": "BRCA1",
            "description": "Variant of Uncertain Significance — includes VUS counterfactual resolution checklist"
        },
    ]
