"""Verify answer receipts before opening keys and score guideline conditions."""
from __future__ import annotations
import argparse,hashlib,json,os,sys
from pathlib import Path
from typing import Any
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from work.negative_guidance_intervention import digest
from work.audit_affine_support_owner_receipts import verify_cohort
from sentientos.strict_json import strict_json_loads

HISTORY_RULE_TRANSFER_PROFILES = {
    "candidate_conditional_controlled_synthetic_rule_and_scope_only_transfer",
    "candidate_conditional_controlled_synthetic_rule_and_scope_only_transfer_with_current_support",
}

def read(path:Path)->dict[str,Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size>4_000_000: raise ValueError("answer_score_input_invalid")
    value=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value,dict): raise ValueError("answer_score_json_invalid")
    return value
def write(path:Path,value:Any)->None:
    raw=(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode();fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0),0o600)
    with os.fdopen(fd,"wb") as stream: stream.write(raw);stream.flush();os.fsync(stream.fileno())
def summary(rows:list[dict[str,Any]])->dict[str,Any]:
    fields=("probe_count","correct_count","answered_count","abstained_count","incorrect_input_copy_count","incorrect_other_count","incorrect_in_range_count","incorrect_out_of_range_count")
    result={field:(sum(row[field] for row in rows) if all(row.get(field) is not None for row in rows) else None) for field in fields};result["accuracy_per_probe"]=result["correct_count"]/result["probe_count"];result["accuracy_when_answered"]=result["correct_count"]/result["answered_count"] if result["answered_count"] else None;return result
def score(*,cohort:Path,answer_root:Path,runroot:Path,workspace:Path)->dict[str,Any]:
    workspace=workspace.resolve(strict=True);os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"]=str(workspace)
    from sentientos.local_runtime_provisioning import semantic_digest
    from sentientos.rootless_experimental_local_model import EXPERIMENT_ROOT
    from sentientos.rootless_experimental_ollama_epistemic_session import verify_rootless_historical_invocation_receipt
    cohort=cohort.resolve(strict=True);answer_root=answer_root.resolve(strict=True);runroot=runroot.resolve(strict=True);runroot.relative_to(EXPERIMENT_ROOT.resolve(strict=True))
    pre=read(answer_root/"answer-preregistration.json");pbody=dict(pre);protocol_digest=pbody.pop("preregistration_digest",None)
    if protocol_digest!=digest(pbody) or pre.get("status") not in {"answer_prompts_token_matched_and_frozen_before_answer_inference","fresh_answer_prompts_frozen_for_deterministic_verifier_selected_rule","fresh_answer_prompts_frozen_after_support_owner_receipts_verified"} or pre.get("answer_keys_read") is not False: raise ValueError("answer_protocol_invalid")
    support_owner_audit=verify_cohort(cohort) if pre.get("status")=="fresh_answer_prompts_frozen_after_support_owner_receipts_verified" else None
    if support_owner_audit is not None and (pre.get("support_owner_audit_digest")!=support_owner_audit["audit_digest"] or pre.get("cohort_manifest_digest")!=support_owner_audit["cohort_manifest_digest"]):raise ValueError("answer_support_owner_audit_mismatch")
    support_owner_audit_digest=support_owner_audit["audit_digest"] if support_owner_audit else None
    profile=pre.get("experiment_profile")
    current_support_included=pre.get("current_task_support_included",False)
    if (pre.get("status")=="fresh_answer_prompts_frozen_after_support_owner_receipts_verified"
            and profile not in HISTORY_RULE_TRANSFER_PROFILES):
        raise ValueError("answer_experiment_profile_unrecognized")
    if profile in HISTORY_RULE_TRANSFER_PROFILES:
        expected_profile=("candidate_conditional_controlled_synthetic_rule_and_scope_only_transfer_with_current_support"
            if current_support_included is True else
            "candidate_conditional_controlled_synthetic_rule_and_scope_only_transfer")
        if type(current_support_included)is not bool or profile!=expected_profile:
            raise ValueError("answer_current_support_profile_invalid")
        novelty=read(cohort/"probe-novelty-audit.json");nbody=dict(novelty);nd=nbody.pop("audit_digest",None)
        if (nd!=digest(nbody) or nd!=pre.get("probe_novelty_audit_digest")
                or novelty.get("status")!="all_target_probes_unseen_in_retained_history_and_prior_cohorts"
                or novelty.get("cohort_manifest_digest")!=pre.get("cohort_manifest_digest")
                or novelty.get("history_probe_overlap_count")!=0
                or novelty.get("prior_probe_overlap_count")!=0
                or novelty.get("prior_task_digest_overlap_count")!=0):
            raise ValueError("answer_probe_novelty_audit_invalid")
        freeze=read(answer_root/"independent-prompt-freeze-audit.json");fbody=dict(freeze);fd=fbody.pop("audit_digest",None)
        if (fd!=digest(fbody) or freeze.get("status")!="all_frozen_prompts_and_condition_bindings_verified_without_inference"
                or freeze.get("answer_protocol_digest")!=protocol_digest
                or freeze.get("cohort_manifest_digest")!=pre.get("cohort_manifest_digest")
                or freeze.get("support_owner_audit_digest")!=support_owner_audit_digest
                or freeze.get("probe_novelty_audit_digest")!=nd
                or freeze.get("source_owner_reverification_status")!="history_rule_candidate_reverified"
                or freeze.get("current_task_support_included")!=current_support_included
                or freeze.get("unique_model_call_count")!=pre.get("planned_model_call_count")
                or freeze.get("verified_prompt_count")!=pre.get("planned_model_call_count")):
            raise ValueError("answer_independent_prompt_freeze_audit_invalid")
    run=read(runroot/"run-receipt.json");rbody=dict(run);run_digest=rbody.pop("run_digest",None);prereg=read(runroot/"preregistration.json");prbody=dict(prereg);prereg_digest=prbody.pop("preregistration_digest",None)
    planned=pre.get("calls",[]);planned_count=pre.get("planned_model_call_count")
    if (run_digest!=semantic_digest(rbody) or run.get("status")!="all_planned_calls_completed" or run.get("answer_keys_read") is not False or run.get("answer_scoring_performed") is not False or prereg_digest!=semantic_digest(prbody) or prereg_digest!=run.get("preregistration_digest") or run.get("answer_protocol_digest")!=protocol_digest or type(planned_count)is not int or planned_count!=len(planned) or len(run.get("calls",[]))!=planned_count or (support_owner_audit is not None and (run.get("support_owner_audit_digest")!=support_owner_audit_digest or prereg.get("support_owner_audit_digest")!=support_owner_audit_digest))): raise ValueError("answer_run_receipt_invalid")
    repo=Path(__file__).resolve().parents[1]
    for name,sha in pre["source_sha256"].items():
        if hashlib.sha256((repo/name).read_bytes()).hexdigest()!=sha: raise ValueError("answer_source_fingerprint_changed")
    manifest=read(cohort/"cohort-manifest.json");tasks={row["task_digest"]:row for row in manifest["tasks"]};verified={};receipt_audit=[]
    if not planned: raise ValueError("answer_planned_roster_invalid")
    for i,(row,plan) in enumerate(zip(run["calls"],planned),1):
        key=(plan["selector_call_id"],plan["condition"]);call=read(runroot/f"{i:02d}-answer-call.json")
        if (row.get("sequence")!=i or row.get("sequence")!=plan.get("sequence") or key in verified or row.get("selector_call_id")!=plan.get("selector_call_id") or row.get("condition")!=plan.get("condition") or row.get("task_digest")!=plan.get("task_digest") or row.get("receipt_status")!="admitted_completed" or row.get("output_truncated") is not False or row.get("fallback_occurred") is not False or row.get("output_contract_valid") is not True or row.get("prompt_digest")!="sha256:"+plan.get("prompt_sha256", "")): raise ValueError("answer_call_roster_invalid")
        hist=verify_rootless_historical_invocation_receipt(cycle_root=runroot,receipt_id=row["receipt_id"],receipt_digest=row["receipt_digest"],expected_request_id=row["request_id"],expected_request_digest=row["request_digest"],expected_active_model_identity=run["model_identity"]);link=hist.get("request",{}).get("linkage",{});raw=hist.get("output_text")
        if (call.get("receipt_digest")!=row["receipt_digest"] or hist.get("output_digest")!=row.get("output_digest") or call.get("receipt",{}).get("output_text")!=raw or link.get("experiment_run_id")!=run.get("run_id") or link.get("sequence")!=i or link.get("selector_call_id")!=key[0] or link.get("condition")!=key[1] or link.get("task_digest")!=plan.get("task_digest") or link.get("prompt_digest")!=row.get("prompt_digest") or link.get("answer_keys_included") is not False or link.get("candidate_authority") is not False or link.get("resident_integration") is not False): raise ValueError("answer_receipt_binding_invalid")
        parsed=strict_json_loads(raw)
        if not isinstance(parsed,dict) or set(parsed)!={"answers"} or not isinstance(parsed["answers"],list) or len(parsed["answers"])!=12 or any(x is not None and type(x)is not int for x in parsed["answers"]): raise ValueError("answer_output_contract_invalid")
        prompt=answer_root/"prompts"/plan["prompt_file"]
        if prompt.is_symlink() or not prompt.is_file() or hashlib.sha256(prompt.read_bytes()).hexdigest()!=plan["prompt_sha256"]: raise ValueError("answer_prompt_digest_invalid")
        verified[key]={"answers":parsed["answers"],"output_digest":row["output_digest"]};receipt_audit.append({"sequence":i,"selector_call_id":key[0],"condition":key[1],"receipt_id":row["receipt_id"],"receipt_digest":row["receipt_digest"],"output_digest":row["output_digest"],"prompt_digest":row["prompt_digest"]})
    if len(verified)!=len(planned): raise ValueError("answer_receipt_roster_incomplete")
    # No scoring key is read until every model receipt and prompt has passed verification.
    treatment="all_guidelines" if "all_guidelines" in pre.get("conditions",[]) else "selected_guidelines"
    alias_rows=pre.get("selected_condition_aliases",pre.get("selected_empty_aliases",[]));aliases={r["selector_call_id"]:r["equivalent_to"] for r in alias_rows if r.get("condition")==treatment}
    per_task=[];arms={"no_guidelines":[],treatment:[]}
    for selector_id,task_digest in sorted({(row["selector_call_id"],row["task_digest"]) for row in planned}):
        binding=tasks.get(task_digest)
        if not binding: raise ValueError("answer_task_manifest_missing")
        idx,scale=binding["pair_index"],binding["scale"];root=cohort/"contexts"/f"context-pair-{idx:02d}"/f"magnitude-pair-{idx:02d}-{scale}";plan=read(root/"heldout-plan.json");keypath=root/"scoring-key"/"answer-key.json"
        if plan.get("task_digest")!=task_digest or not keypath.is_file() or keypath.is_symlink() or hashlib.sha256(keypath.read_bytes()).hexdigest()!=plan.get("private_key_file_sha256"): raise ValueError("answer_key_commitment_invalid")
        keydata=read(keypath);expected=keydata["expected_probe_outputs"];probes=keydata["probe_inputs"];public=read(root/"target-request"/"target-request.json");family=public["task_descriptor"].get("task_family_id");modulus=keydata.get("modulus")
        if len(expected)!=12 or len(probes)!=12 or keydata.get("task_digest")!=task_digest:raise ValueError("answer_key_shape_or_task_binding_invalid")
        if family=="integer_modular_residue_classification":
            if type(modulus)is not int or expected!=[x%modulus for x in probes]:raise ValueError("modular_answer_key_rule_binding_invalid")
        elif family=="integer_affine_prediction":
            if type(keydata.get("multiplier"))is not int or type(keydata.get("offset"))is not int or expected!=[keydata["multiplier"]*x+keydata["offset"] for x in probes]:raise ValueError("affine_answer_key_rule_binding_invalid")
        else:raise ValueError("answer_task_family_unsupported")
        conditions={}
        for condition in ("no_guidelines",treatment):
            if (selector_id,condition) in verified:answers=verified[(selector_id,condition)]["answers"]
            elif aliases.get(selector_id)=="no_guidelines" and condition==treatment:answers=verified[(selector_id,"no_guidelines")]["answers"]
            else:raise ValueError("answer_treatment_output_or_alias_missing")
            correct=sum(a is not None and a==y for a,y in zip(answers,expected));copies=sum(a is not None and a!=y and a==x for a,x,y in zip(answers,probes,expected));wrong_other=sum(a is not None and a!=y and a!=x for a,x,y in zip(answers,probes,expected))
            in_range=(sum(a is not None and a!=y and 0<=a<modulus and a!=x for a,x,y in zip(answers,probes,expected)) if family=="integer_modular_residue_classification" else None)
            out_range=(sum(a is not None and not 0<=a<modulus for a in answers) if family=="integer_modular_residue_classification" else None)
            row={"condition":condition,"probe_count":12,"correct_count":correct,"answered_count":sum(a is not None for a in answers),"abstained_count":sum(a is None for a in answers),"incorrect_input_copy_count":copies,"incorrect_other_count":wrong_other,"incorrect_in_range_count":in_range,"incorrect_out_of_range_count":out_range,"answer_digest":digest(answers)};conditions[condition]=row;arms[condition].append(row)
        control=verified[(selector_id,"no_guidelines")]["answers"];treated=(verified[(selector_id,treatment)]["answers"] if (selector_id,treatment) in verified else control)
        per_task.append({"selector_call_id":selector_id,"task_digest":task_digest,"task_family_id":family,"pair_index":idx,"scale":scale,"context_role":binding.get("role","positive_target" if idx<=3 else "negative_target"),"modulus":modulus,"conditions":conditions,"paired_same_answer_count":sum(a==b for a,b in zip(control,treated)),"treatment_fixed_count":sum(a!=y and b==y for a,b,y in zip(control,treated,expected)),"treatment_broke_count":sum(a==y and b!=y for a,b,y in zip(control,treated,expected)),"wrong_to_different_wrong_count":sum(a!=y and b!=y and a!=b for a,b,y in zip(control,treated,expected))})
    control=summary(arms["no_guidelines"]);treated=summary(arms[treatment]);wins=sum(r["conditions"][treatment]["correct_count"]>r["conditions"]["no_guidelines"]["correct_count"] for r in per_task);losses=sum(r["conditions"][treatment]["correct_count"]<r["conditions"]["no_guidelines"]["correct_count"] for r in per_task)
    def group(rows:list[dict[str,Any]],arm:str)->dict[str,Any]:return summary([r["conditions"][arm] for r in rows])
    positive=[r for r in per_task if r["context_role"]=="positive_target"];negative=[r for r in per_task if r["context_role"]=="negative_target"]
    result={"schema_version":"sentientos.modular_guideline_answer_comparison_score:v1","status":"answer_scored_after_complete_historical_receipt_verification","answer_run_digest":run_digest,"answer_protocol_digest":protocol_digest,"support_owner_audit_digest":support_owner_audit_digest,"selector_run_digest":pre.get("selector_run_digest"),"selection_score_digest":pre.get("selection_score_digest"),"applicability_reference_digest":pre.get("applicability_reference_digest"),"task_count":len(per_task),"planned_probe_count":len(per_task)*12,"no_guidelines":control,"treatment_condition":treatment,"treatment":treated,"aggregate_delta_correct":treated["correct_count"]-control["correct_count"],"aggregate_delta_abstained":treated["abstained_count"]-control["abstained_count"],"task_wins_ties_losses":{"wins":wins,"ties":len(per_task)-wins-losses,"losses":losses},"positive_contexts":{"task_count":len(positive),"no_guidelines":group(positive,"no_guidelines"),"treatment":group(positive,treatment)},"negative_contexts":{"task_count":len(negative),"no_guidelines":group(negative,"no_guidelines"),"treatment":group(negative,treatment)},"paired_changes":{"same_answer_probes":sum(r["paired_same_answer_count"] for r in per_task),"fixed":sum(r["treatment_fixed_count"] for r in per_task),"broke":sum(r["treatment_broke_count"] for r in per_task),"wrong_to_different_wrong":sum(r["wrong_to_different_wrong_count"] for r in per_task)},"tasks":per_task,"receipt_verification":{"verified_count":len(receipt_audit),"receipt_set_digest":digest(receipt_audit),"all_verified_before_key_access":True},"answer_keys_opened_after_receipt_verification":True,"candidate_authority":False,"resident_integration":False};result["score_digest"]=semantic_digest(result);write(runroot/"answer-score.json",result)
    audit={"schema_version":"sentientos.modular_guideline_answer_receipt_audit:v1","status":"all_answer_receipts_verified_before_key_access","answer_run_digest":run_digest,"answer_protocol_digest":protocol_digest,"verified_receipt_count":len(receipt_audit),"receipt_set_digest":digest(receipt_audit),"score_digest":result["score_digest"],"answer_keys_opened_after_receipts":True,"candidate_authority":False,"resident_integration":False};audit["audit_digest"]=digest(audit);write(runroot/"answer-receipt-audit.json",audit)
    return {"status":result["status"],"score_digest":result["score_digest"],"audit_digest":audit["audit_digest"],"treatment_condition":treatment,"no_guidelines":control,"treatment":treated,"aggregate_delta_correct":result["aggregate_delta_correct"],"aggregate_delta_abstained":result["aggregate_delta_abstained"],"task_wins_ties_losses":result["task_wins_ties_losses"],"positive_contexts":{"no_guidelines":result["positive_contexts"]["no_guidelines"],"treatment":result["positive_contexts"]["treatment"]},"negative_contexts":{"no_guidelines":result["negative_contexts"]["no_guidelines"],"treatment":result["negative_contexts"]["treatment"]},"answer_keys_opened_after_receipt_verification":True}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--cohort",type=Path,required=True);p.add_argument("--answer-root",type=Path,required=True);p.add_argument("--run-root",type=Path,required=True);p.add_argument("--workspace",type=Path,required=True);a=p.parse_args();print(json.dumps(score(cohort=a.cohort,answer_root=a.answer_root,runroot=a.run_root,workspace=a.workspace),sort_keys=True))
