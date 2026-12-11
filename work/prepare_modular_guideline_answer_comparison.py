"""Freeze token-matched answer prompts after receipt-verified selector scoring."""
from __future__ import annotations
import argparse,hashlib,json,os,sys
from pathlib import Path
from typing import Any
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from work import experience_induction_target_evaluation as target
from work.build_guideline_selection_answer_conditions import CONDITIONS,build_matched_conditions,verify_matched_conditions
from work.experience_induction_guideline_selection import verify_output
from work.negative_guidance_intervention import digest

def canonical(value:Any)->bytes:return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def read(path:Path)->dict[str,Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size>2_000_000:raise ValueError("answer_prep_input_invalid")
    value=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value,dict):raise ValueError("answer_prep_json_invalid")
    return value
def write(path:Path,value:Any)->str:
    raw=canonical(value)+b"\n";fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0),0o600)
    with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return hashlib.sha256(raw).hexdigest()
def write_raw(path:Path,raw:bytes)->None:
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0),0o600)
    with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
def prepare(*,cohort:Path,selector_run:Path,output_root:Path,tokenizer:Path,model:Path,tokenizer_url:str)->dict[str,Any]:
    cohort=cohort.resolve(strict=True);selector_run=selector_run.resolve(strict=True)
    audit=read(selector_run/"receipt-audit.json");score=read(selector_run/"selection-score.json")
    if (audit.get("status")!="all_selector_receipts_verified_before_applicability_scoring" or score.get("status")!="selector_applicability_scored_against_frozen_reference" or score.get("score_digest")!=audit.get("selection_score_digest")):raise ValueError("selector_receipt_audit_required")
    bundle=read(cohort/"selector-requests.json");requests=bundle["requests"];roster=read(cohort/"call-roster.json");reference=read(cohort/"applicability-reference.json");outputs=read(selector_run/"selector-outputs.json");source_bank=read(cohort/"source-guideline-bank.json");manifest=read(cohort/"cohort-manifest.json")
    if output_root.exists() or output_root.is_symlink():raise ValueError("answer_output_root_exists")
    output_root.mkdir(mode=0o700,parents=True);os.chmod(output_root,0o700);prompt_root=output_root/"prompts";prompt_root.mkdir(mode=0o700)
    context_manifest={row["task_digest"]:row for row in manifest["tasks"]}; conditions_rows=[]; calls=[]; aliases=[]; source_bindings=[]; task_rows={}
    output_map=outputs["raw_outputs_by_call"]
    for request in requests:
        selection=verify_output(output_map[request["selector_call_id"]],request)
        if selection["selected_guideline_ids"]:raise ValueError("expected_abstaining_selector_cohort_changed")
        descriptor=request["current_context"]["observable_state"];task_digest=request["task_digest"];entry=context_manifest.get(task_digest)
        if not isinstance(entry,dict):raise ValueError("task_context_manifest_binding_missing")
        pair_index=entry["pair_index"];scale=entry["scale"];task_root=cohort/"contexts"/f"context-pair-{pair_index:02d}"/f"magnitude-pair-{pair_index:02d}-{scale}"
        plan=read(task_root/"heldout-plan.json");task_request=read(task_root/"target-request"/"target-request.json");key_path=task_root/"scoring-key"/"answer-key.json"
        if (plan.get("task_digest")!=task_digest or task_request.get("task_descriptor",{}).get("task_digest")!=task_digest or plan.get("target_public_request_file_sha256")!=hashlib.sha256((task_root/"target-request"/"target-request.json").read_bytes()).hexdigest() or not key_path.is_file() or key_path.is_symlink() or descriptor.get("probe_inputs")!=task_request["task_descriptor"].get("probe_inputs") or descriptor.get("support_examples")!=task_request.get("target_support_examples")):raise ValueError("heldout_task_public_request_binding_invalid")
        task_rows[task_digest]=(task_root,plan,task_request)
        question=task_request["task_descriptor"]["question"];support=task_request["target_support_examples"];probes=task_request["task_descriptor"]["probe_inputs"]
        prefix=("CURRENT TASK\n"+question+"\n\nVERIFIED SUPPORT EXAMPLES\n"+json.dumps(support,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n\nPROBE INPUTS\n"+json.dumps(probes,separators=(",",":"))).encode()
        suffix=("\n\nANSWER CONTRACT\nReturn exactly one JSON object of the form {\"answers\":[integer,...]} with exactly 12 integer answers and no other fields. Return the modular residue for each probe in order.").encode()
        base,receipt=build_matched_conditions(requests=requests,roster=roster,applicability_reference=reference,request=request,raw_selector_output=output_map[request["selector_call_id"]],common_prefix=prefix,common_suffix=suffix)
        equalized,base_counts=target._equalize(base,tokenizer=tokenizer,model=model,temp=prompt_root,tokenizer_url=tokenizer_url)
        padding={condition:equalized[condition][len(base[condition]):] if equalized[condition].startswith(base[condition]) else (_ for _ in ()).throw(ValueError("neutral_padding_not_suffix")) for condition in CONDITIONS}
        prompts,receipt=build_matched_conditions(requests=requests,roster=roster,applicability_reference=reference,request=request,raw_selector_output=output_map[request["selector_call_id"]],common_prefix=prefix,common_suffix=suffix,neutral_padding_by_condition=padding)
        if prompts!=equalized:raise ValueError("equalized_condition_rebuild_mismatch")
        check=verify_matched_conditions(prompts=prompts,receipt=receipt,requests=requests,roster=roster,applicability_reference=reference,request=request,raw_selector_output=output_map[request["selector_call_id"]],common_prefix=prefix,common_suffix=suffix,neutral_padding_by_condition=padding)
        counts={condition:target._token_count(raw,tokenizer=tokenizer,model=model,temp=prompt_root,tokenizer_url=tokenizer_url) for condition,raw in prompts.items()}
        if len(set(counts.values()))!=1 or next(iter(counts.values()))+target._NEW_TOKENS>target._CONTEXT:raise ValueError("answer_condition_token_parity_failed")
        base_by_condition={name:hashlib.sha256(raw).hexdigest() for name,raw in base.items()}
        conditions_rows.append({"selector_call_id":request["selector_call_id"],"task_digest":task_digest,"pair_index":pair_index,"scale":scale,"conditions_receipt":receipt,"conditions_verification":check,"base_prompt_sha256":base_by_condition,"base_token_counts":base_counts,"equalized_token_counts":counts,"selector_abstained":True})
        for condition in ("no_guidelines","all_guidelines"):
            raw=prompts[condition];filename=f"{request['selector_call_id']}-{condition}.txt";write_raw(prompt_root/filename,raw)
            calls.append({"sequence":len(calls)+1,"selector_call_id":request["selector_call_id"],"task_digest":task_digest,"condition":condition,"prompt_file":filename,"prompt_sha256":hashlib.sha256(raw).hexdigest(),"prompt_tokens":counts[condition],"conditions_digest":receipt["conditions_digest"],"request_digest":request["request_digest"],"answer_key_included":False})
        aliases.append({"selector_call_id":request["selector_call_id"],"condition":"selected_guidelines","equivalent_to":"no_guidelines","prompt_sha256":hashlib.sha256(prompts["selected_guidelines"]).hexdigest(),"selector_selected_ids":[]})
        source_bindings.append({"task_digest":task_digest,"plan_digest":plan.get("plan_digest"),"target_request_sha256":hashlib.sha256((task_root/"target-request"/"target-request.json").read_bytes()).hexdigest(),"key_file_digest_checked":False,"answer_key_read":False})
    source_hashes={name:hashlib.sha256((Path(__file__).resolve().parents[1]/name).read_bytes()).hexdigest() for name in ("work/prepare_modular_guideline_selection_cohort.py","work/experience_induction_guideline_selection.py","work/score_experience_induction_guideline_selection.py","work/build_guideline_selection_answer_conditions.py","work/experience_induction_target_evaluation.py")}
    body={"schema_version":"sentientos.modular_guideline_answer_comparison_preregistration:v1","status":"answer_prompts_token_matched_and_frozen_before_answer_inference","cohort_manifest_digest":manifest["manifest_digest"],"selector_run_digest":audit["run_digest"],"selector_receipt_audit_digest":audit["audit_digest"],"selection_score_digest":score["score_digest"],"source_bank_digest":source_bank["bank_digest"],"planned_model_call_count":len(calls),"conditions":["no_guidelines","all_guidelines"],"selected_guidelines_alias":"no_guidelines because every selector call abstained","tasks":conditions_rows,"calls":calls,"selected_condition_aliases":aliases,"source_bindings":source_bindings,"source_sha256":source_hashes,"answer_keys_read":False,"target_outcomes_read":False,"candidate_authority":False,"resident_integration":False,"answer_comparison_scoring_performed":False}
    body["preregistration_digest"]=digest(body);write(output_root/"answer-preregistration.json",body)
    return {"status":body["status"],"planned_model_call_count":len(calls),"task_count":len(conditions_rows),"all_conditions_token_matched":True,"token_count_per_task":[row["equalized_token_counts"]["no_guidelines"] for row in conditions_rows],"selected_aliases_no_guidelines":len(aliases),"answer_keys_read":False,"output_root":str(output_root),"preregistration_digest":body["preregistration_digest"]}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--cohort",type=Path,required=True);p.add_argument("--selector-run",type=Path,required=True);p.add_argument("--output-root",type=Path,required=True);p.add_argument("--tokenizer",type=Path,required=True);p.add_argument("--model",type=Path,required=True);p.add_argument("--tokenizer-url",required=True);a=p.parse_args();print(json.dumps(prepare(cohort=a.cohort,selector_run=a.selector_run,output_root=a.output_root,tokenizer=a.tokenizer,model=a.model,tokenizer_url=a.tokenizer_url),sort_keys=True))
