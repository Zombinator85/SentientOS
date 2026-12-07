"""Audit support-rule certificates against frozen answer-free applicability labels."""
from __future__ import annotations
import argparse,hashlib,json,os,sys
from pathlib import Path
from typing import Any
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from work.experience_induction_guideline_selection import candidate_bank_digest,verify_request
from work.score_experience_induction_guideline_selection import verify_frozen_selection_protocol
from work.negative_guidance_intervention import digest
from work.verified_guideline_applicability import certify_applicability,verify_certificate

def read(path:Path)->dict[str,Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size>2_000_000:raise ValueError("certificate_audit_input_invalid")
    value=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value,dict):raise ValueError("certificate_audit_json_invalid")
    return value
def write(path:Path,value:Any)->None:
    raw=(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode();fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0),0o600)
    with os.fdopen(fd,"wb") as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
def audit(*,cohort:Path,output_root:Path)->dict[str,Any]:
    cohort=cohort.resolve(strict=True)
    if output_root.exists() or output_root.is_symlink():raise ValueError("certificate_audit_output_exists")
    manifest=read(cohort/"cohort-manifest.json");mbody=dict(manifest);md=mbody.pop("manifest_digest",None)
    if md!=digest(mbody) or manifest.get("answer_keys_read") is not False or manifest.get("target_outputs_read") is not False:raise ValueError("certificate_context_manifest_invalid")
    bundle=read(cohort/"selector-requests.json");requests=bundle["requests"];roster=read(cohort/"call-roster.json");reference=read(cohort/"applicability-reference.json");bank=read(cohort/"source-guideline-bank.json")
    protocol=verify_frozen_selection_protocol(requests=requests,roster=roster,reference=reference)
    if candidate_bank_digest(bank.get("guidelines"))!=bank.get("bank_digest") or bank.get("bank_digest")!=protocol["bank_digest"] or bank.get("answer_keys_read") is not False:raise ValueError("certificate_source_bank_invalid")
    task_rows={row["task_digest"]:row for row in manifest["tasks"]};source_task_for_candidate={row["candidate_digest"]:row["task_digest"] for row in bank["source_tasks"]};source_bindings=[]
    for guideline in bank["guidelines"]:
        candidate_digest=guideline["candidate_record_digest"];source_digest=source_task_for_candidate.get(candidate_digest);source_row=task_rows.get(source_digest or "")
        if not source_row or source_row.get("role")!="source" or source_row.get("scale")!="low":raise ValueError("certificate_source_lineage_missing")
        root=cohort/"contexts"/f"context-pair-{source_row['pair_index']:02d}"/f"magnitude-pair-{source_row['pair_index']:02d}-low"
        source_request=read(root/"target-request"/"target-request.json");candidate=read(root/"executable-developmental-candidate.json")
        if candidate.get("candidate_digest")!=candidate_digest:raise ValueError("certificate_candidate_digest_binding_invalid")
        source_bindings.append({"guideline":guideline,"candidate":candidate,"source_request":source_request})
    label_map={row["selector_call_id"]:row["applicable_guideline_ids"] for row in reference["applicable_guideline_ids_by_call"]};certificates=[]
    for request in requests:
        verify_request(request);row=task_rows.get(request["task_digest"])
        if not row or row.get("role") not in {"positive_target","negative_target"}:raise ValueError("certificate_target_lineage_missing")
        root=cohort/"contexts"/f"context-pair-{row['pair_index']:02d}"/f"magnitude-pair-{row['pair_index']:02d}-{row['scale']}";target=read(root/"target-request"/"target-request.json")
        certificate=certify_applicability(target_request=target,source_bindings=source_bindings);verified=verify_certificate(certificate,target_request=target,source_bindings=source_bindings)
        if certificate["selected_guideline_ids"]!=label_map[request["selector_call_id"]] or verified["selected_guideline_ids"]!=label_map[request["selector_call_id"]]:raise ValueError("certificate_label_disagreement")
        certificates.append({"selector_call_id":request["selector_call_id"],"task_digest":request["task_digest"],"role":row["role"],"pair_index":row["pair_index"],"scale":row["scale"],"selected_guideline_ids":certificate["selected_guideline_ids"],"certificate":certificate})
    output_root.mkdir(mode=0o700,parents=True);os.chmod(output_root,0o700)
    source_path=Path(__file__).resolve().parents[1]/"work/verified_guideline_applicability.py";body={"schema_version":"sentientos.modular_guideline_applicability_certificate_audit:v1","status":"all_certificates_reverified_and_match_frozen_answer_free_reference","cohort_manifest_digest":md,"bank_digest":bank["bank_digest"],"reference_digest":reference["reference_digest"],"protocol_roster_digest":protocol["roster_digest"],"verifier_source_sha256":hashlib.sha256(source_path.read_bytes()).hexdigest(),"context_count":len(certificates),"selected_positive_count":sum(bool(row["selected_guideline_ids"]) for row in certificates if row["role"]=="positive_target"),"withheld_negative_count":sum(not row["selected_guideline_ids"] for row in certificates if row["role"]=="negative_target"),"certificates":certificates,"answer_keys_read":False,"target_outcomes_read":False,"candidate_authority":False,"execution_authority":False,"resident_integration":False};body["audit_digest"]=digest(body);write(output_root/"applicability-certificates.json",body)
    return {"status":body["status"],"context_count":len(certificates),"selected_positive_count":body["selected_positive_count"],"withheld_negative_count":body["withheld_negative_count"],"answer_keys_read":False,"audit_digest":body["audit_digest"],"output_root":str(output_root)}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--cohort",type=Path,required=True);p.add_argument("--output-root",type=Path,required=True);a=p.parse_args();print(json.dumps(audit(cohort=a.cohort,output_root=a.output_root),sort_keys=True))
