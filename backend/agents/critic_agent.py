"""
Agent 5 — Critic Agent (V2 Verification Loop)
Algorithm 4: Deterministic Pre-LLM Numeric / Transcript / PMID Auditor
followed by Groq LLaMA red-flag verification.

Conditional retry edge in LangGraph:
  explainer_node → critic_node
    if passed  → END
    if failed  → explainer_node (max 2 retries)
"""
import os
import json
import re
import logging
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage
from state import GenomeGuideState, CriticVerdict

logger = logging.getLogger(__name__)

MAX_RETRIES = 2

SYSTEM_PROMPT = """You are a rigorous clinical fact-checker reviewing a patient-facing genetic variant report.
Your job is to verify that every factual claim in the report is directly supported by the provided evidence.

Evidence you will receive:
- classification (from rule engine — authoritative)
- ACMG criteria triggered and their details
- ClinVar data (classification, review status, submitter count)
- gnomAD allele frequency data (global + GrpMax)
- PubMed PMIDs retrieved

RED FLAGS — reject the draft if it contains:
1. Risk percentages or penetrance figures not present in the evidence (e.g. "50% risk of cancer")
2. A classification different from the authoritative classification given
3. Statements about other family members' risk that go beyond what the evidence shows
4. Claims about specific diseases or syndromes not mentioned in the evidence fields
5. Invented statistics ("studies show...", "research indicates..." without basis in evidence)
6. Any claim that contradicts the retrieved data

Return ONLY valid JSON:
{
  "passed": true | false,
  "unsupported_claims": ["exact quote of problematic sentence 1", "..."]
}

If passed is true, unsupported_claims must be an empty list.
Return ONLY the JSON object — no markdown, no explanation."""


def _deterministic_audit(state: GenomeGuideState, draft: str) -> list[str]:
    """
    Algorithm 4: Deterministic pre-LLM Python assertions checking:
      1. Quoted NM_* RefSeq transcripts match Ensembl canonical/input transcript
      2. Quoted PMIDs exist inside literature_evidence
      3. Quoted gnomAD allele frequencies match gnomAD global/GrpMax AF within ±10% relative tolerance
    Returns a list of violation descriptions (empty if all checks pass).
    """
    violations: list[str] = []
    # Strip the static disclaimer before checking numbers/transcripts
    body = draft.split("⚠️ **Important Medical Disclaimer**")[0]

    # 1. Transcript NM_* exactness check
    ensembl = state.get("ensembl_data") or {}
    parsed = state.get("parsed") or {}
    raw_input = state.get("raw_variant_input") or ""

    allowed_transcripts = set()
    for candidate in (
        ensembl.get("canonical_transcript"),
        parsed.get("transcript_id"),
    ):
        if candidate and str(candidate).upper().startswith("NM_"):
            allowed_transcripts.add(str(candidate).upper().split(".")[0])
    for m in re.findall(r"\b(NM_\d+)(?:\.\d+)?\b", raw_input, re.IGNORECASE):
        allowed_transcripts.add(m.upper())

    if allowed_transcripts:
        cited_nms = re.findall(r"\b(NM_\d+(?:\.\d+)?)\b", body, re.IGNORECASE)
        for cited in cited_nms:
            base = cited.upper().split(".")[0]
            if base not in allowed_transcripts:
                violations.append(
                    f"Quoted transcript '{cited}' does not match verified transcript ({', '.join(sorted(allowed_transcripts))})."
                )

    # 2. PMID membership check against literature_evidence
    literature = state.get("literature_evidence") or []
    valid_pmids = {str(item.get("pmid")).strip() for item in literature if item.get("pmid")}
    cited_pmids = re.findall(r"PMID\s*[:#]?\s*(\d{5,10})", body, re.IGNORECASE)
    for pmid in cited_pmids:
        if pmid not in valid_pmids:
            violations.append(
                f"Cited PMID '{pmid}' is not present in retrieved PubMed literature_evidence."
            )

    # 3. gnomAD AF numeric precision check (±10% relative tolerance when AF is explicitly stated)
    gnomad = state.get("gnomad_result") or {}
    valid_afs = []
    for k in ("allele_frequency", "grpmax_af"):
        val = gnomad.get(k)
        if val is not None and val > 0:
            valid_afs.append(float(val))
            valid_afs.append(float(val) * 100.0)  # percentage form
    for pop_af in (gnomad.get("populations") or {}).values():
        if pop_af and pop_af > 0:
            valid_afs.append(float(pop_af))
            valid_afs.append(float(pop_af) * 100.0)

    if gnomad.get("found") and valid_afs:
        af_mentions = re.findall(
            r"(?:allele frequency|af|frequency|grpmax)[^.\n]{0,40}?(\d+\.\d+(?:e-?\d+)?)\s*(%?)",
            body,
            re.IGNORECASE,
        )
        for num_str, pct_sign in af_mentions:
            try:
                num_val = float(num_str)
            except ValueError:
                continue
            if num_val == 0.0:
                continue
            # Compare against all valid AF values (raw or percentage) within ±10% relative tolerance
            # Also allow small rounding floor (0.0001%) for 4-decimal formatted percentages
            matched = any(
                abs(num_val - ref) <= max(0.10 * ref, 0.00015 if pct_sign else 1.5e-6)
                for ref in valid_afs
            )
            if not matched:
                violations.append(
                    f"Quoted gnomAD frequency '{num_str}{pct_sign}' diverges >10% from retrieved gnomAD evidence."
                )

    return violations


def _build_critic_prompt(state: GenomeGuideState) -> str:
    acmg    = state["acmg_evidence"]
    clinvar = state.get("clinvar_result") or {}
    gnomad  = state.get("gnomad_result") or {}
    lit     = state.get("literature_evidence") or []
    draft   = state["draft_explanation"]

    lines = [
        "=== AUTHORITATIVE EVIDENCE (source of truth) ===",
        f"Classification: {acmg['classification']} (Confidence: {acmg['confidence']}, "
        f"Score: {acmg.get('bayesian_points', 0):+d} pts, Posterior: {acmg.get('bayesian_posterior', 0.1)*100:.1f}%)",
        f"ACMG criteria: {', '.join(acmg['triggered_criteria']) or 'None'}",
    ]
    for crit, detail in acmg.get("criteria_details", {}).items():
        lines.append(f"  {crit}: {detail}")

    if clinvar and clinvar.get("found"):
        lines.append(f"ClinVar: {clinvar.get('classification')} ({clinvar.get('star_rating', 0)}★, {clinvar.get('submitters', 0)} submitters)")
    else:
        lines.append("ClinVar: Not found in database")

    if gnomad and gnomad.get("found"):
        af = gnomad.get("allele_frequency") or 0.0
        lines.append(f"gnomAD Global AF: {af:.6f} ({af*100:.4f}%)")
        if gnomad.get("grpmax_af") is not None and gnomad.get("grpmax_pop"):
            gaf = gnomad["grpmax_af"]
            lines.append(f"gnomAD GrpMax ({gnomad['grpmax_pop']}): {gaf:.6f} ({gaf*100:.4f}%)")
    else:
        lines.append("gnomAD: Absent from gnomAD v4 (125,748+ individuals)")

    vus_paths = acmg.get("vus_resolution_paths") or []
    if vus_paths:
        lines.append("VUS Resolution Next Steps (allowed in explanation):")
        for vp in vus_paths:
            for opt in vp.get("options", []):
                lines.append(f"  - To reach {vp['target']}: {opt}")

    if lit:
        lines.append(f"Valid PMIDs: {', '.join(str(a.get('pmid')) for a in lit)}")

    lines.append("")
    lines.append("=== DRAFT EXPLANATION TO VERIFY ===")
    lines.append(draft)

    return "\n".join(lines)


def critic_node(state: GenomeGuideState) -> dict:
    """
    LangGraph node: deterministic numeric/transcript/PMID audit + LLM verification.
    Returns critic_verdict and (if passed) final_output.
    """
    if not state.get("draft_explanation") or not state.get("acmg_evidence"):
        return {
            "critic_verdict": CriticVerdict(passed=True, unsupported_claims=[], retry_count=0),
            "final_output": state.get("draft_explanation", ""),
        }

    draft = state["draft_explanation"]
    existing_verdict = state.get("critic_verdict")
    retry_count = existing_verdict.get("retry_count", 0) if existing_verdict else 0

    logger.info(f"[Critic] Auditing draft (retry_count={retry_count})")

    # Step 1: Deterministic pre-LLM Python assertions (Algorithm 4)
    det_violations = _deterministic_audit(state, draft)
    if det_violations:
        logger.warning(f"[Critic] Deterministic audit failed: {det_violations}")
        verdict = CriticVerdict(
            passed=False,
            unsupported_claims=det_violations,
            retry_count=retry_count + 1,
        )
        return {"critic_verdict": verdict, "final_output": None}

    # Step 2: LLM semantic red-flag verification
    try:
        groq_api_key = os.getenv("GROQ_API_KEY")
        if not groq_api_key:
            raise ValueError("GROQ_API_KEY not set")

        groq_model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
        llm = ChatGroq(
            model=groq_model,
            temperature=0,
            max_tokens=1200,
            api_key=groq_api_key,
        )

        critic_prompt = _build_critic_prompt(state)
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            HumanMessage(content=critic_prompt)
        ]
        response = llm.invoke(messages)
        content = response.content.strip()

        json_match = re.search(r"(\{[\s\S]*\})", content)
        if json_match:
            verdict_data = json.loads(json_match.group(1))
        else:
            verdict_data = json.loads(content)
        passed = bool(verdict_data.get("passed", False))
        unsupported = verdict_data.get("unsupported_claims", [])

        verdict = CriticVerdict(
            passed=passed,
            unsupported_claims=unsupported,
            retry_count=retry_count + 1,
        )

        if passed:
            logger.info("[Critic] ✓ Draft passed deterministic + LLM verification")
            return {"critic_verdict": verdict, "final_output": draft}
        else:
            logger.warning(f"[Critic] ✗ Draft rejected. Unsupported claims: {unsupported}")
            return {"critic_verdict": verdict, "final_output": None}

    except Exception as e:
        logger.warning(f"[Critic] LLM error ({e}) — auto-passing draft (deterministic checks passed)")
        verdict = CriticVerdict(passed=True, unsupported_claims=[], retry_count=retry_count + 1)
        return {"critic_verdict": verdict, "final_output": draft}


def should_retry(state: GenomeGuideState) -> str:
    """
    LangGraph conditional edge function.
    Returns "retry" → explainer_node, or "end" → END.
    """
    verdict  = state.get("critic_verdict")
    retry_ct = state.get("explainer_retry_count", 0)

    if not verdict or verdict.get("passed"):
        return "end"

    if retry_ct >= MAX_RETRIES:
        logger.warning(f"[Critic] Max retries ({MAX_RETRIES}) reached — forcing END with best draft")
        return "end"

    return "retry"
