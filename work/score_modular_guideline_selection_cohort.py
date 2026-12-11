"""Verify selector inference receipts, then score frozen guideline applicability."""
from __future__ import annotations
import argparse,hashlib,json,os,sys
from pathlib import Path
from typing import Any
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from work.experience_induction_guideline_selection import verify_output
from work.score_experience_induction_guideline_selection import score_guideline_selections,verify_frozen_selection_protocol
from work.negative_guidance_intervention import digest

def read(path:Path)->dict[str,Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size>3_000_000: raise ValueError("score_input_invalid")
    value=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value,dict): raise ValueError("score_input_json_invalid")
    return value
def write(path:Path,value:Any)->None:
    raw=(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode();fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0),0o600)
    with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
def score(*,cohort:Path,runroot:Path,workspace:Path)->dict[str,Any]:
    cohort=cohort.resolve(strict=True);runroot=runroot.resolve(strict=True);os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"]=str(workspace.resolve(strict=True))
    from sentientos.local_runtime_provisioning import semantic_digest
    from sentientos.rootless_experimental_local_model import EXPERIMENT_ROOT
    from sentientos.rootless_experimental_ollama_epistemic_session import verify_rootless_historical_invocation_receipt
    runroot.relative_to(EXPERIMENT_ROOT.resolve(strict=True))
    bundle=read(cohort/"selector-requests.json");requests=bundle["requests"];roster=read(cohort/"call-roster.json");reference=read(cohort/"applicability-reference.json");manifest=read(cohort/"cohort-manifest.json");outputs=read(runroot/"selector-outputs.json");run=read(runroot/"run-receipt.json");pre=read(runroot/"preregistration.json")
    protocol=verify_frozen_selection_protocol(requests=requests,roster=roster,reference=reference)
    mbody=dict(manifest);md=mbody.pop("manifest_digest",None)
    if md!=digest(mbody) or manifest.get("answer_keys_read") is not False or manifest.get("model_inference_performed") is not False:raise ValueError("cohort_manifest_invalid")
    rbody=dict(run);rd=rbody.pop("run_digest",None);pbody=dict(pre);pd=pbody.pop("preregistration_digest",None)
    if (rd!=semantic_digest(rbody) or run.get("status")!="all_planned_calls_completed" or run.get("answer_keys_read") is not False or run.get("scoring_performed") is not False or pd!=semantic_digest(pbody) or pd!=run.get("preregistration_digest") or run.get("protocol_digest")!=pre.get("protocol_digest") or pre.get("protocol",{}).get("roster_digest")!=protocol["roster_digest"] or len(run.get("calls",[]))!=9):raise ValueError("selector_run_receipt_invalid")
    rows=run["calls"]; raw_by_call=outputs.get("raw_outputs_by_call")
    if outputs.get("answer_keys_read") is not False or outputs.get("candidate_authority") is not False or set(raw_by_call or {})!={r["selector_call_id"] for r in requests}:raise ValueError("selector_output_roster_invalid")
    verified=[]
    for i,row in enumerate(rows,1):
        if row.get("sequence")!=i or row.get("selector_call_id")!=requests[i-1]["selector_call_id"] or row.get("receipt_status")!="admitted_completed" or row.get("output_truncated") is not False or row.get("fallback_occurred") is not False:raise ValueError("selector_call_roster_invalid")
        historical=verify_rootless_historical_invocation_receipt(cycle_root=runroot,receipt_id=row["receipt_id"],receipt_digest=row["receipt_digest"],expected_request_id=row["request_id"],expected_request_digest=row["request_digest"],expected_active_model_identity=run["model_identity"])
        output=raw_by_call[row["selector_call_id"]];checked=verify_output(output,requests[i-1]);link=historical.get("request",{}).get("linkage",{})
        if (historical.get("output_text")!=output or historical.get("output_digest")!=row.get("output_digest") or link.get("experiment_run_id")!=run.get("run_id") or link.get("selector_call_id")!=row.get("selector_call_id") or link.get("answer_keys_included") is not False or link.get("candidate_authority") is not False or link.get("resident_integration") is not False):raise ValueError("selector_historical_receipt_binding_invalid")
        verified.append({"selector_call_id":row["selector_call_id"],"receipt_id":row["receipt_id"],"receipt_digest":row["receipt_digest"],"output_digest":row["output_digest"]})
    score=score_guideline_selections(requests=requests,roster=roster,reference=reference,raw_outputs_by_call=raw_by_call)
    audit={"schema_version":"sentientos.modular_guideline_selection_receipt_audit:v1","status":"all_selector_receipts_verified_before_applicability_scoring","run_digest":rd,"preregistration_digest":pd,"cohort_manifest_digest":md,"request_set_digest":protocol["request_set_digest"],"verified_receipts":verified,"selection_score_digest":score["score_digest"],"answer_keys_opened":False,"target_outcomes_opened":False,"candidate_authority":False,"resident_integration":False}
    audit["audit_digest"]=digest(audit);write(runroot/"selection-score.json",score);write(runroot/"receipt-audit.json",audit)
    labels={r["selector_call_id"]:v for r,v in zip(reference["applicable_guideline_ids_by_call"],raw_by_call)}
    choices={}
    for request in requests:choices[request["selector_call_id"]]=verify_output(raw_by_call[request["selector_call_id"]],request)["selected_guideline_ids"]
    return {"status":score["status"],"selection_score_digest":score["score_digest"],"receipt_audit_digest":audit["audit_digest"],"selection_metrics":{k:score[k] for k in ("planned_call_count","selected_call_count","abstained_call_count","exact_set_match_count","true_positive_count","false_positive_count","false_negative_count","true_negative_count","precision","recall","specificity","exact_set_match_rate","f1")},"context_selections":choices,"answer_keys_opened":False}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--cohort",type=Path,required=True);p.add_argument("--run-root",type=Path,required=True);p.add_argument("--workspace",type=Path,required=True);a=p.parse_args();print(json.dumps(score(cohort=a.cohort,runroot=a.run_root,workspace=a.workspace),sort_keys=True))
