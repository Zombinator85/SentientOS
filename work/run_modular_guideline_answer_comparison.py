"""Run frozen token-matched answer conditions through governed local Hermes."""
from __future__ import annotations
import argparse,hashlib,ipaddress,json,os,sys,urllib.parse,urllib.request,uuid
from pathlib import Path
from typing import Any
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from work import experience_induction_target_evaluation as target
from work.negative_guidance_intervention import digest
from work.audit_affine_support_owner_receipts import verify_cohort

HISTORY_RULE_TRANSFER_PROFILES = {
    "candidate_conditional_controlled_synthetic_rule_and_scope_only_transfer",
    "candidate_conditional_controlled_synthetic_rule_and_scope_only_transfer_with_current_support",
}

def read(path:Path)->dict[str,Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size>4_000_000:raise ValueError("answer_runner_input_invalid")
    x=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(x,dict):raise ValueError("answer_runner_json_invalid")
    return x
def write(path:Path,value:Any)->None:
    raw=(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode();fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0),0o600)
    with os.fdopen(fd,"wb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
def private(path:Path)->Path:
    path.mkdir(mode=0o700);os.chmod(path,0o700)
    if path.stat().st_mode&0o077:raise ValueError("answer_run_directory_not_private")
    return path.resolve(strict=True)
def run(*,cohort:Path,answer_root:Path,workspace:Path,manifest:Path,tokenizer_url:str,tokenizer_pid:int,gpu_layers:int=40,api_base:str="http://127.0.0.1:11434",preflight_only:bool=False)->dict[str,Any]:
    cohort=cohort.resolve(strict=True)
    answer_root=answer_root.resolve(strict=True);workspace=workspace.resolve(strict=True);os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"]=str(workspace)
    from sentientos.local_model_authority import ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE,ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES
    from sentientos.local_runtime_provisioning import semantic_digest
    from sentientos.governed_local_model_invocation import LocalModelInvocationBudget
    from sentientos.rootless_experimental_local_model import EXPERIMENT_ROOT
    from sentientos.rootless_experimental_ollama_epistemic_session import RootlessExperimentalOllamaEpistemicSession
    from work.run_modular_rule_application_cohort import _tokenizer_identity
    pre=read(answer_root/"answer-preregistration.json");pbody=dict(pre);pd=pbody.pop("preregistration_digest",None)
    calls=pre.get("calls",[]);planned_count=pre.get("planned_model_call_count")
    if (pd!=digest(pbody) or pre.get("status") not in {"answer_prompts_token_matched_and_frozen_before_answer_inference","fresh_answer_prompts_frozen_for_deterministic_verifier_selected_rule","fresh_answer_prompts_frozen_after_support_owner_receipts_verified"} or pre.get("answer_keys_read") is not False or pre.get("target_outcomes_read") is not False or pre.get("candidate_authority") is not False or pre.get("resident_integration") is not False or type(planned_count)is not int or planned_count!=len(calls) or not calls):raise ValueError("answer_preregistration_invalid")
    support_owner_audit=verify_cohort(cohort) if pre.get("status")=="fresh_answer_prompts_frozen_after_support_owner_receipts_verified" else None
    if support_owner_audit is not None and (pre.get("support_owner_audit_digest")!=support_owner_audit["audit_digest"] or pre.get("cohort_manifest_digest")!=support_owner_audit["cohort_manifest_digest"]):raise ValueError("answer_support_owner_audit_mismatch")
    support_owner_audit_digest=support_owner_audit["audit_digest"] if support_owner_audit else None
    repo=Path(__file__).resolve().parents[1]
    for name,sha in pre["source_sha256"].items():
        if hashlib.sha256((repo/name).read_bytes()).hexdigest()!=sha:raise ValueError("answer_protocol_source_changed")
    profile=pre.get("experiment_profile")
    current_support_included=pre.get("current_task_support_included",False)
    if (pre.get("status")=="fresh_answer_prompts_frozen_after_support_owner_receipts_verified"
            and profile not in HISTORY_RULE_TRANSFER_PROFILES):
        raise ValueError("answer_experiment_profile_unrecognized")
    if profile in HISTORY_RULE_TRANSFER_PROFILES:
        expected_profile=("candidate_conditional_controlled_synthetic_rule_and_scope_only_transfer_with_current_support"
            if current_support_included is True else
            "candidate_conditional_controlled_synthetic_rule_and_scope_only_transfer")
        if (type(current_support_included)is not bool or profile!=expected_profile):
            raise ValueError("answer_current_support_profile_invalid")
        novelty=read(cohort/"probe-novelty-audit.json");nbody=dict(novelty);nd=nbody.pop("audit_digest",None)
        if (nd!=digest(nbody) or nd!=pre.get("probe_novelty_audit_digest")
                or novelty.get("status")!="all_target_probes_unseen_in_retained_history_and_prior_cohorts"
                or novelty.get("cohort_manifest_digest")!=pre.get("cohort_manifest_digest")
                or any(novelty.get(key)!=0 for key in ("history_probe_overlap_count","prior_probe_overlap_count","prior_task_digest_overlap_count"))):raise ValueError("answer_probe_novelty_audit_invalid")
        freeze=read(answer_root/"independent-prompt-freeze-audit.json");fbody=dict(freeze);fd=fbody.pop("audit_digest",None)
        if (fd!=digest(fbody) or freeze.get("status")!="all_frozen_prompts_and_condition_bindings_verified_without_inference"
                or freeze.get("answer_protocol_digest")!=pd
                or freeze.get("cohort_manifest_digest")!=pre.get("cohort_manifest_digest")
                or freeze.get("support_owner_audit_digest")!=support_owner_audit_digest
                or freeze.get("probe_novelty_audit_digest")!=nd
                or freeze.get("source_owner_reverification_status")!="history_rule_candidate_reverified"
                or freeze.get("current_task_support_included")!=current_support_included
                or freeze.get("unique_model_call_count")!=planned_count
                or freeze.get("verified_prompt_count")!=planned_count):raise ValueError("answer_independent_prompt_freeze_audit_invalid")
        from work.verified_history_support_evidence import (
            HistorySupportEvidenceOwner, verify_verified_history_rule,
        )
        source_bindings=read(cohort/"owner-evidence/source-owner-bindings.json");source_packet=read(cohort/"owner-evidence/source-evidence-bundle.json");source_candidate=read(cohort/"owner-evidence/source-rule-candidate.json");source_rows=source_bindings.get("record_bindings",[])
        if (pre.get("source_candidate_digest")!=source_candidate.get("candidate_digest")
                or pre.get("source_record_binding_digest")!=digest(source_rows)):
            raise ValueError("answer_source_candidate_binding_invalid")
        history_root=workspace/"sentientos-data/rootless-experimental/developmental-cognition-cycles/rootless-cognition-cycle-5e350fd54a40e08b3642/resident-cognition/history";cycle_index=workspace/"sentientos-data/rootless-experimental/developmental-cognition-cycles"
        source_owner=HistorySupportEvidenceOwner(history_root=history_root,cycle_index=cycle_index)
        verify_verified_history_rule(source_owner,candidate=source_candidate,packet=source_packet,task_family_id="rootless_integer_affine_transfer_wide_range_v7",source_fact_id=source_rows[0].get("source_fact_id") if len(source_rows)==1 else None)
        cohort_manifest=read(cohort/"cohort-manifest.json");task_rows={row["task_digest"]:row for row in cohort_manifest.get("tasks",[])}
        by_task={}
        for row in calls:by_task.setdefault(row["selector_call_id"],{})[row["condition"]]=row
        aliases={row["selector_call_id"]:row.get("equivalent_to") for row in pre.get("selected_condition_aliases",[]) if row.get("condition")=="selected_guidelines"}
        if len(by_task)!=9 or len(calls)!=18 or len(aliases)!=9 or set(aliases)!=set(by_task):raise ValueError("answer_guideline_roster_invalid")
        positive_digests=sorted(task for task,row in task_rows.items() if row.get("role")=="positive_target")
        for selector_id,conditions in by_task.items():
            if set(conditions)!={"no_guidelines","all_guidelines"}:raise ValueError("answer_guideline_condition_roster_invalid")
            task_digest=conditions["no_guidelines"]["task_digest"];task=task_rows.get(task_digest)
            if task is None or conditions["all_guidelines"]["task_digest"]!=task_digest:raise ValueError("answer_guideline_task_binding_invalid")
            expected_alias="all_guidelines" if task.get("role")=="positive_target" else "no_guidelines"
            if aliases.get(selector_id)!=expected_alias:raise ValueError("answer_selected_guideline_alias_invalid")
            request_path=cohort/"contexts"/f"context-pair-{task['pair_index']:02d}"/f"magnitude-pair-{task['pair_index']:02d}-high"/"target-request"/"target-request.json"
            request=read(request_path);descriptor=request["task_descriptor"]
            prompts={condition:json.loads((answer_root/"prompts"/row["prompt_file"]).read_text(encoding="utf-8")) for condition,row in conditions.items()}
            base={condition:{key:value for key,value in prompt.items() if key!="retrieved_non_authoritative_experience"} for condition,prompt in prompts.items()}
            if (base["no_guidelines"]!=base["all_guidelines"]
                    or base["no_guidelines"].get("task_digest")!=task_digest
                    or base["no_guidelines"].get("task_family")!=descriptor.get("task_family_id")
                    or base["no_guidelines"].get("probe_inputs")!=descriptor.get("probe_inputs")
                    or "retrieved_non_authoritative_experience" in prompts["no_guidelines"]
                    or "retrieved_non_authoritative_experience" not in prompts["all_guidelines"]):raise ValueError("answer_guideline_prompt_pair_invalid")
            guideline=prompts["all_guidelines"]["retrieved_non_authoritative_experience"]
            if (guideline.get("source_candidate_digest")!=pre.get("source_candidate_digest")
                    or sorted(guideline.get("matching_task_digests",[]))!=positive_digests
                    or (task.get("role")=="positive_target")!=(task_digest in guideline.get("matching_task_digests",[]))
                    or guideline.get("authority")!="non-authoritative developmental guidance"):
                raise ValueError("answer_guideline_scope_binding_invalid")
    if len({(r["selector_call_id"],r["condition"]) for r in calls})!=len(calls) or [r["sequence"] for r in calls]!=list(range(1,len(calls)+1)):raise ValueError("answer_call_roster_invalid")
    for row in calls:
        path=answer_root/"prompts"/row["prompt_file"]
        if path.is_symlink() or not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=row["prompt_sha256"] or row.get("answer_key_included") is not False or row.get("prompt_tokens",8192)+2048>8192:raise ValueError("frozen_answer_prompt_binding_invalid")
    manifest=manifest.resolve(strict=True)
    if target._sha(manifest)!=target._MANIFEST_DIGEST:raise ValueError("model_manifest_invalid")
    api=urllib.parse.urlsplit(api_base)
    try:address,port=ipaddress.ip_address(api.hostname or ""),api.port
    except ValueError:raise ValueError("ollama_endpoint_invalid") from None
    if api.scheme!="http" or not address.is_loopback or port not in {11434,11435} or api.username or api.password or api.path not in {"","/"} or api.query or api.fragment:raise ValueError("ollama_endpoint_invalid")
    api_base=f"http://{address}:{port}"
    rootless=EXPERIMENT_ROOT.resolve(strict=True)
    if rootless not in answer_root.parents or workspace not in rootless.parents or manifest.parent!=rootless/"ollama-model-manifests":raise ValueError("answer_experiment_workspace_binding_invalid")
    if preflight_only:
        return {"status":"frozen_answer_preflight_validated_no_inference","answer_protocol_digest":pd,"support_owner_audit_digest":support_owner_audit_digest,"planned_call_count":len(calls),"answer_keys_read":False,"target_outcomes_read":False,"inference_started":False,"network_contacted":False,"run_directory_created":False}
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(api_base+"/api/tags",timeout=5) as response:tags=json.loads(response.read(1_048_576))
    if sum(isinstance(row,dict) and row.get("name")==target._MODEL_TAG and row.get("digest")==target._MANIFEST_DIGEST.removeprefix("sha256:") for row in tags.get("models",[]))!=1:raise ValueError("ollama_model_tag_mismatch")
    with opener.open(api_base+"/api/version",timeout=5) as response:version=str(json.loads(response.read(4096)).get("version","unknown"))
    runroot=private(rootless/("modular-guideline-answers-"+uuid.uuid4().hex[:16]));promptroot=private(runroot/"prompts")
    tokenizer_identity=_tokenizer_identity("http://127.0.0.1:11436/tokenize",tokenizer_pid)
    runtime={"backend":"ollama-loopback","api_base":api_base,"version":version,"model_manifest_digest":target._MANIFEST_DIGEST.removeprefix("sha256:"),"runtime_attestation":"local_observation_only"};rd=semantic_digest(runtime)
    run_id="rootless-cognition-cycle-"+uuid.uuid4().hex[:20];session_id="rootless-cognition-session-"+uuid.uuid4().hex[:24]
    binding={"schema_version":"sentientos.rootless_experimental_cognition_session:v1","session_id":session_id,"run_id":run_id,"preregistration_digest":"0"*64,"model_manifest_digest":target._MANIFEST_DIGEST.removeprefix("sha256:"),"runtime_bundle_digest":rd,"active_model_identity_digest":"0"*64,"purpose":ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE,"production_authority":False,"eligible_as_production_serving_evidence":False}
    session=RootlessExperimentalOllamaEpistemicSession(model_manifest_path=manifest,model_name=target._MODEL_TAG,root=runroot,session_binding=binding,developmental_cycle=True,gpu_layers=gpu_layers,max_context_tokens=8192,max_input_chars=70000,max_new_tokens=2048,ollama_api_base=api_base)
    try:
        identity=dict(session.observed_current_model_identity());prereg={"schema_version":"sentientos.modular_guideline_answer_inference_preregistration:v1","run_id":run_id,"session_id":session_id,"answer_protocol_digest":pd,"answer_protocol_status":pre["status"],"support_owner_audit_digest":support_owner_audit_digest,"answer_condition_count":len({r["condition"] for r in calls}),"task_count":len({r["task_digest"] for r in calls}),"calls":[{k:r[k] for k in ("sequence","selector_call_id","task_digest","condition","prompt_sha256","prompt_tokens","conditions_digest","request_digest")} for r in calls],"runner_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),"runtime_bundle":runtime,"runtime_bundle_digest":rd,"model_identity":identity,"model_manifest_digest":target._MANIFEST_DIGEST.removeprefix("sha256:"),"template_digest":target._TEMPLATE_DIGEST,"context_tokens":8192,"max_new_tokens":2048,"temperature":0,"top_p":1,"seed":42,"gpu_layers":gpu_layers,"tokenizer_identity":tokenizer_identity,"planned_call_count":len(calls),"answer_keys_read":False,"target_outcomes_read":False,"candidate_authority":False,"resident_integration":False}
        pre_digest=semantic_digest(prereg);write(runroot/"preregistration.json",{**prereg,"preregistration_digest":pre_digest});write(runroot/"session-preregistration.json",{"schema_version":"sentientos.rootless_experimental_cognition_session_preregistration:v1","run_id":run_id,"session_id":session_id,"model_identity":identity,"execution_plan_digest":pre_digest,"planned_call_count":len(calls),"answer_keys_read":False,"candidate_authority":False,"resident_integration":False});write(runroot/"session-binding.json",{**session.bind_preregistration_digest(pre_digest),"runtime_bundle":runtime,"runtime_bundle_digest":rd})
        from sentientos.strict_json import strict_json_loads
        os.environ["SENTIENTOS_HERMES_BACKEND_SEED"]="42";results=[];purpose=ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES[0]
        for i,row in enumerate(calls,1):
            raw=(answer_root/"prompts"/row["prompt_file"]).read_bytes();prompt_file=promptroot/f"{i:02d}-{row['condition']}.txt";prompt_file.write_bytes(raw);os.chmod(prompt_file,0o600);prompt_digest="sha256:"+hashlib.sha256(raw).hexdigest()
            req=session.build_request(purpose=purpose,prompt=raw.decode("utf-8"),caller="sentientos_modular_guideline_answer_comparison",correlation_id="guideline-answer-"+uuid.uuid4().hex[:16],lifecycle_phase="experimental_target_evaluation",expected_output_format="json",budget=LocalModelInvocationBudget(max_input_chars=70000,max_output_chars=8000,max_new_tokens=2048,timeout_seconds=180,max_calls_per_correlation=1),structured_output_schema=target._OUTPUT_SCHEMA,upstream_evidence={"answer_protocol_digest":pd,"conditions_digest":row["conditions_digest"],"task_digest":row["task_digest"],"selector_request_digest":row["request_digest"]},linkage={"experiment_run_id":run_id,"sequence":i,"selector_call_id":row["selector_call_id"],"condition":row["condition"],"task_digest":row["task_digest"],"prompt_digest":prompt_digest,"answer_keys_included":False,"candidate_authority":False,"resident_integration":False})
            result=session.invoke(req,persist=True,include_output_in_receipt=True);session.verify_persisted_invocation_receipt(result.receipt_id,result.receipt_digest,expected_request_id=req.request_id,expected_request_digest=req.request_digest,expected_active_model_identity=identity)
            call={"sequence":i,"selector_call_id":row["selector_call_id"],"task_digest":row["task_digest"],"condition":row["condition"],"request_id":req.request_id,"request_digest":req.request_digest,"prompt_digest":prompt_digest,"receipt_id":result.receipt_id,"receipt_digest":result.receipt_digest,"receipt_status":result.status,"output_digest":result.output_digest,"output_truncated":result.output_truncated,"fallback_occurred":result.fallback_occurred,"latency_ms":result.latency_ms,"output_contract_valid":False}
            if result.status=="admitted_completed" and result.output_truncated is False and result.fallback_occurred is False and result.output_text is not None:
                try:
                    parsed=strict_json_loads(result.output_text)
                    call["output_contract_valid"]=(isinstance(parsed,dict) and set(parsed)=={"answers"} and isinstance(parsed["answers"],list) and len(parsed["answers"])==12 and all(x is None or type(x)is int for x in parsed["answers"]))
                except (ValueError,TypeError):pass
            write(runroot/f"{i:02d}-answer-call.json",{**call,"receipt":result.to_dict(include_output=True)});results.append(call)
            if call["output_contract_valid"] is not True:break
        complete=len(results)==len(calls) and all(r["receipt_status"]=="admitted_completed" and r["output_truncated"] is False and r["fallback_occurred"] is False and r["output_contract_valid"] is True for r in results)
        body={"schema_version":"sentientos.modular_guideline_answer_run:v1","status":"all_planned_calls_completed" if complete else "incomplete_no_retry","run_id":run_id,"preregistration_digest":pre_digest,"answer_protocol_digest":pd,"support_owner_audit_digest":support_owner_audit_digest,"model_identity":identity,"calls":results,"answer_keys_read":False,"answer_scoring_performed":False,"candidate_authority":False,"resident_integration":False,"run_directory":str(runroot)};run_digest=semantic_digest(body);write(runroot/"run-receipt.json",{**body,"run_digest":run_digest})
        return {"status":body["status"],"run_digest":run_digest,"receipt_count":len(results),"run_directory":str(runroot),"answer_keys_read":False,"answer_scoring_performed":False}
    finally:session.close()
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--cohort",type=Path,required=True);p.add_argument("--answer-root",type=Path,required=True);p.add_argument("--workspace",type=Path,required=True);p.add_argument("--manifest",type=Path,required=True);p.add_argument("--tokenizer-pid",type=int,required=True);p.add_argument("--gpu-layers",type=int,default=40);p.add_argument("--preflight-only",action="store_true",help="validate frozen inputs and source bindings without contacting Ollama or starting inference");a=p.parse_args();print(json.dumps(run(cohort=a.cohort,answer_root=a.answer_root,workspace=a.workspace,manifest=a.manifest,tokenizer_url="http://127.0.0.1:11436/tokenize",tokenizer_pid=a.tokenizer_pid,gpu_layers=a.gpu_layers,preflight_only=a.preflight_only),sort_keys=True))
