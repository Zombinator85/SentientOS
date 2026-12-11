"""Freeze fresh answer calls using a bounded support-rule applicability verifier."""
from __future__ import annotations
import argparse,hashlib,json,os,sys
from pathlib import Path
from typing import Any
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from work import experience_induction_target_evaluation as target
from work.build_guideline_selection_answer_conditions import CONDITIONS,build_matched_conditions,verify_matched_conditions
from work.experience_induction_guideline_selection import verify_output
from work.negative_guidance_intervention import digest
from work.audit_affine_support_owner_receipts import verify_cohort
from work.verified_guideline_applicability import verify_certificate

def canonical(v:Any)->bytes:return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def read(p:Path)->dict[str,Any]:
    if p.is_symlink() or not p.is_file() or p.stat().st_size>2_000_000:raise ValueError("verified_answer_input_invalid")
    x=json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(x,dict):raise ValueError("verified_answer_json_invalid")
    return x
def write(p:Path,data:bytes)->None:
    fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0),0o600)
    with os.fdopen(fd,"wb") as f:f.write(data);f.flush();os.fsync(f.fileno())
def write_json(p:Path,value:Any)->None:write(p,canonical(value)+b"\n")
def prepare(*,cohort:Path,certificate_audit:Path,output_root:Path,tokenizer:Path,model:Path,tokenizer_url:str)->dict[str,Any]:
    cohort=cohort.resolve(strict=True);support_owner_audit=verify_cohort(cohort);manifest=read(cohort/"cohort-manifest.json");bundle=read(cohort/"selector-requests.json");requests=bundle["requests"];reference=read(cohort/"applicability-reference.json");roster=read(cohort/"call-roster.json");bank=read(cohort/"source-guideline-bank.json")
    cert_bundle=read(certificate_audit.resolve(strict=True)/"applicability-certificates.json");cert_body=dict(cert_bundle);cert_audit_digest=cert_body.pop("audit_digest",None)
    if (cert_audit_digest!=digest(cert_body) or cert_bundle.get("status")!="all_certificates_reverified_and_match_frozen_answer_free_reference" or cert_bundle.get("cohort_manifest_digest")!=manifest.get("manifest_digest") or cert_bundle.get("bank_digest")!=bank.get("bank_digest") or cert_bundle.get("reference_digest")!=reference.get("reference_digest")):raise ValueError("applicability_certificate_audit_invalid")
    certificate_by_call={row["selector_call_id"]:row["certificate"] for row in cert_bundle.get("certificates",[])}
    task_manifest={row["task_digest"]:row for row in manifest["tasks"]};source_task_for_candidate={row["candidate_digest"]:row["task_digest"] for row in bank["source_tasks"]};source_bindings=[]
    for guideline in bank["guidelines"]:
        source_digest=source_task_for_candidate.get(guideline["candidate_record_digest"]);source_row=task_manifest.get(source_digest or "")
        if not source_row or source_row.get("role")!="source":raise ValueError("applicability_certificate_source_missing")
        source_root=cohort/"contexts"/f"context-pair-{source_row['pair_index']:02d}"/f"magnitude-pair-{source_row['pair_index']:02d}-low"
        source_bindings.append({"guideline":guideline,"candidate":read(source_root/"executable-developmental-candidate.json"),"source_request":read(source_root/"target-request"/"target-request.json")})
    if set(certificate_by_call)!={row["selector_call_id"] for row in requests}:raise ValueError("applicability_certificate_roster_invalid")
    if output_root.exists() or output_root.is_symlink():raise ValueError("verified_answer_root_exists")
    output_root.mkdir(mode=0o700,parents=True);os.chmod(output_root,0o700);prompt_root=output_root/"prompts";prompt_root.mkdir(mode=0o700)
    labels={row["selector_call_id"]:row["applicable_guideline_ids"] for row in reference["applicable_guideline_ids_by_call"]};call_rows=[];task_rows=[];aliases=[]
    for request in requests:
        sid=request["selector_call_id"];entry=task_manifest[request["task_digest"]];idx,scale=entry["pair_index"],entry["scale"];task_root=cohort/"contexts"/f"context-pair-{idx:02d}"/f"magnitude-pair-{idx:02d}-{scale}";public=read(task_root/"target-request"/"target-request.json")
        certificate=certificate_by_call[sid];verification=verify_certificate(certificate,target_request=public,source_bindings=source_bindings);selected=verification["selected_guideline_ids"]
        if selected!=labels[sid]:raise ValueError("applicability_certificate_frozen_label_mismatch")
        synthetic_output=json.dumps({"selected_guideline_ids":selected},separators=(",",":"));checked=verify_output(synthetic_output,request)
        if checked["selected_guideline_ids"]!=selected:raise ValueError("deterministic_selection_reference_mismatch")
        evidence=request["current_context"]["observable_state"];task_digest=request["task_digest"];plan=read(task_root/"heldout-plan.json");key=task_root/"scoring-key"/"answer-key.json"
        if (plan.get("task_digest")!=task_digest or public["task_descriptor"].get("task_digest")!=task_digest or not key.is_file() or key.is_symlink() or evidence.get("support_examples")!=public.get("target_support_examples") or evidence.get("probe_inputs")!=public["task_descriptor"].get("probe_inputs")):raise ValueError("verified_answer_task_binding_invalid")
        question=public["task_descriptor"]["question"];support=public["target_support_examples"];probes=public["task_descriptor"]["probe_inputs"]
        prefix=("CURRENT TASK\n"+question+"\n\nVERIFIED SUPPORT EXAMPLES\n"+json.dumps(support,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n\nPROBE INPUTS\n"+json.dumps(probes,separators=(",",":"))).encode()
        answer_format=public["task_descriptor"]["answer_format"]
        suffix=("\n\nANSWER CONTRACT\n"+answer_format+" Return exactly one answer for each of the 12 probes, in order, using the task question and verified support examples. Return no other fields.").encode()
        prompts,condition_receipt=build_matched_conditions(requests=requests,roster=roster,applicability_reference=reference,request=request,raw_selector_output=synthetic_output,common_prefix=prefix,common_suffix=suffix)
        bases={condition:prompts[condition] for condition in ("no_guidelines","selected_guidelines")};equalized,base_counts=target._equalize(bases,tokenizer=tokenizer,model=model,temp=prompt_root,tokenizer_url=tokenizer_url)
        padding={condition:equalized[condition][len(bases[condition]):] if equalized[condition].startswith(bases[condition]) else (_ for _ in ()).throw(ValueError("verified_answer_padding_not_suffix")) for condition in bases};padding["all_guidelines"]=b""
        prompts,condition_receipt=build_matched_conditions(requests=requests,roster=roster,applicability_reference=reference,request=request,raw_selector_output=synthetic_output,common_prefix=prefix,common_suffix=suffix,neutral_padding_by_condition=padding)
        if any(prompts[name]!=equalized[name] for name in bases):raise ValueError("verified_answer_prompt_rebuild_mismatch")
        verify_matched_conditions(prompts=prompts,receipt=condition_receipt,requests=requests,roster=roster,applicability_reference=reference,request=request,raw_selector_output=synthetic_output,common_prefix=prefix,common_suffix=suffix,neutral_padding_by_condition=padding)
        token_counts={name:target._token_count(prompts[name],tokenizer=tokenizer,model=model,temp=prompt_root,tokenizer_url=tokenizer_url) for name in bases}
        if len(set(token_counts.values()))!=1 or next(iter(token_counts.values()))+2048>8192:raise ValueError("verified_answer_token_parity_failed")
        task_rows.append({"selector_call_id":sid,"task_digest":task_digest,"pair_index":idx,"scale":scale,"context_role":entry["role"],"deterministic_selected_ids":selected,"applicability_certificate_digest":certificate["certificate_digest"],"selection_basis":"source candidate reverified; target support uniquely reinduced in bounded DSL; exact family and mechanism match; no target key read","conditions_digest":condition_receipt["conditions_digest"],"token_counts":token_counts,"base_token_counts":base_counts,"prompt_digests":{name:hashlib.sha256(prompts[name]).hexdigest() for name in bases}})
        for condition in ("no_guidelines","selected_guidelines"):
            if condition=="selected_guidelines" and not selected:
                aliases.append({"selector_call_id":sid,"condition":condition,"equivalent_to":"no_guidelines","prompt_sha256":hashlib.sha256(prompts[condition]).hexdigest(),"selected_ids":[]});continue
            filename=f"{sid}-{condition}.txt";write(prompt_root/filename,prompts[condition]);call_rows.append({"sequence":len(call_rows)+1,"selector_call_id":sid,"task_digest":task_digest,"condition":condition,"prompt_file":filename,"prompt_sha256":hashlib.sha256(prompts[condition]).hexdigest(),"prompt_tokens":token_counts[condition],"conditions_digest":condition_receipt["conditions_digest"],"request_digest":request["request_digest"],"answer_key_included":False})
    source_names=("work/prepare_verified_guideline_answer_cohort.py","work/prepare_modular_guideline_selection_cohort.py","work/prepare_affine_verified_guideline_cohort.py","work/audit_affine_support_owner_receipts.py","work/run_modular_guideline_answer_comparison.py","work/score_modular_guideline_answer_comparison.py","work/build_guideline_selection_answer_conditions.py","work/experience_induction_guideline_selection.py","work/experience_induction_target_evaluation.py","work/executable_developmental_candidate.py","work/verified_guideline_applicability.py")
    sources={name:hashlib.sha256((Path(__file__).resolve().parents[1]/name).read_bytes()).hexdigest() for name in source_names}
    body={"schema_version":"sentientos.verified_guideline_answer_cohort_preregistration:v1","status":"fresh_answer_prompts_frozen_after_support_owner_receipts_verified","cohort_manifest_digest":manifest["manifest_digest"],"support_owner_audit_digest":support_owner_audit["audit_digest"],"source_bank_digest":bank["bank_digest"],"applicability_reference_digest":reference["reference_digest"],"applicability_certificate_audit_digest":cert_audit_digest,"selector_method":"independent_bounded_support_rule_verifier","conditions":["no_guidelines","selected_guidelines"],"planned_model_call_count":len(call_rows),"tasks":task_rows,"calls":call_rows,"selected_empty_aliases":aliases,"source_sha256":sources,"answer_keys_read":False,"support_oracle_read":True,"probe_scoring_keys_opened":False,"target_outcomes_read":False,"model_inference_performed":False,"candidate_authority":False,"resident_integration":False}
    body["preregistration_digest"]=digest(body);write_json(output_root/"answer-preregistration.json",body)
    return {"status":body["status"],"task_count":len(task_rows),"call_count":len(call_rows),"selected_guideline_contexts":sum(bool(r["deterministic_selected_ids"]) for r in task_rows),"empty_selection_aliases":len(aliases),"token_parity_verified":True,"support_owner_audit_digest":support_owner_audit["audit_digest"],"answer_keys_read":False,"support_oracle_read":True,"probe_scoring_keys_opened":False,"output_root":str(output_root),"preregistration_digest":body["preregistration_digest"]}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--cohort",type=Path,required=True);p.add_argument("--certificate-audit",type=Path,required=True);p.add_argument("--output-root",type=Path,required=True);p.add_argument("--tokenizer",type=Path,required=True);p.add_argument("--model",type=Path,required=True);p.add_argument("--tokenizer-url",required=True);a=p.parse_args();print(json.dumps(prepare(cohort=a.cohort,certificate_audit=a.certificate_audit,output_root=a.output_root,tokenizer=a.tokenizer,model=a.model,tokenizer_url=a.tokenizer_url),sort_keys=True))
