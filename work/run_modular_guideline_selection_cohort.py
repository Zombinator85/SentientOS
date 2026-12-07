"""Run a frozen modular applicability selector cohort through governed Ollama."""
from __future__ import annotations
import argparse, hashlib, ipaddress, json, os, stat, sys, urllib.parse, urllib.request, uuid
from pathlib import Path
from typing import Any
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from work import experience_induction_target_evaluation as target
from work.experience_induction_guideline_selection import SELECTOR_INSTRUCTION, OUTPUT_JSON_SCHEMA, verify_request, verify_output
from work.score_experience_induction_guideline_selection import verify_frozen_selection_protocol
from work.negative_guidance_intervention import digest

def _read(path:Path)->dict[str,Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size>2_000_000: raise ValueError("input_file_invalid")
    value=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value,dict): raise ValueError("input_json_invalid")
    return value
def _write(path:Path,value:Any)->None:
    raw=(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0),0o600)
    with os.fdopen(fd,"wb") as f: f.write(raw); f.flush(); os.fsync(f.fileno())
def _private(path:Path)->Path:
    path.mkdir(mode=0o700); os.chmod(path,0o700)
    if path.stat().st_mode&0o077: raise ValueError("directory_not_private")
    return path.resolve(strict=True)
def _prompt(request:dict[str,Any],instruction:str=SELECTOR_INSTRUCTION)->str:
    visible={"current_context":request["current_context"],"candidate_guidelines":[{k:r[k] for k in ("guideline_id","condition","guideline","invalidation_conditions")} for r in request["candidate_guidelines"]]}
    return instruction+"\n\nCURRENT CONTEXT AND CANDIDATES\n"+json.dumps(visible,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n\nOUTPUT CONTRACT\nReturn exactly one JSON object matching the supplied schema."
def run(*,cohort:Path,workspace:Path,manifest:Path,tokenizer:Path,model:Path,tokenizer_url:str,tokenizer_pid:int,gpu_layers:int=40,api_base:str="http://127.0.0.1:11434",instruction:str=SELECTOR_INSTRUCTION,variant:str="baseline")->dict[str,Any]:
    cohort=cohort.resolve(strict=True); workspace=workspace.resolve(strict=True)
    os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"]=str(workspace)
    from sentientos.local_model_authority import ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE, ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES
    from sentientos.local_runtime_provisioning import semantic_digest
    from sentientos.governed_local_model_invocation import LocalModelInvocationBudget
    from sentientos.rootless_experimental_local_model import EXPERIMENT_ROOT
    from sentientos.rootless_experimental_ollama_epistemic_session import RootlessExperimentalOllamaEpistemicSession
    bundle=_read(cohort/"selector-requests.json"); requests=bundle["requests"]; bank=_read(cohort/"source-guideline-bank.json"); reference=_read(cohort/"applicability-reference.json"); roster=_read(cohort/"call-roster.json")
    protocol=verify_frozen_selection_protocol(requests=requests,roster=roster,reference=reference)
    if (bundle.get("answer_keys_included") is not False or bundle.get("target_outputs_included") is not False or bundle.get("model_inference_performed") is not False or bank.get("bank_digest")!=protocol["bank_digest"] or bank.get("candidate_authority") is not False or bank.get("answer_keys_read") is not False): raise ValueError("answer_free_cohort_binding_invalid")
    if len(requests)!=9 or not 0<=gpu_layers<=128 or variant not in {"baseline","explicit_checklist"}: raise ValueError("cohort_roster_or_gpu_layers_invalid")
    manifest=manifest.resolve(strict=True)
    if target._sha(manifest)!=target._MANIFEST_DIGEST: raise ValueError("manifest_invalid")
    if workspace not in EXPERIMENT_ROOT.resolve(strict=True).parents and workspace!=EXPERIMENT_ROOT.resolve(strict=True): raise ValueError("workspace_outside_experiment_root")
    api=urllib.parse.urlsplit(api_base)
    try: address,port=ipaddress.ip_address(api.hostname or ""),api.port
    except ValueError: raise ValueError("endpoint_invalid") from None
    if api.scheme!="http" or not address.is_loopback or port not in {11434,11435} or api.username or api.password or api.path not in {"","/"} or api.query or api.fragment: raise ValueError("endpoint_invalid")
    api_base=f"http://{address}:{port}"; opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(api_base+"/api/tags",timeout=5) as response: tags=json.loads(response.read(1_048_576))
    if sum(isinstance(row,dict) and row.get("name")==target._MODEL_TAG and row.get("digest")==target._MANIFEST_DIGEST.removeprefix("sha256:") for row in tags.get("models",[]))!=1: raise ValueError("model_tag_mismatch")
    with opener.open(api_base+"/api/version",timeout=5) as response: version=str(json.loads(response.read(4096)).get("version","unknown"))
    rootless=EXPERIMENT_ROOT.resolve(strict=True)
    if workspace not in rootless.parents or manifest.parent!=rootless/"ollama-model-manifests": raise ValueError("workspace_binding_invalid")
    runroot=_private(rootless/("modular-guideline-selector-"+uuid.uuid4().hex[:16])); promptroot=_private(runroot/"prompts")
    staged=rootless/"ollama-model-manifests"/manifest.name
    if not staged.exists():
        import shutil
        shutil.copyfile(manifest,staged)
    if target._sha(staged)!=target._MANIFEST_DIGEST: raise ValueError("staged_manifest_invalid")
    from work.run_modular_rule_application_cohort import _tokenizer_identity
    tokenizer_identity=_tokenizer_identity(tokenizer_url,tokenizer_pid)
    runtime={"backend":"ollama-loopback","api_base":api_base,"version":version,"model_manifest_digest":target._MANIFEST_DIGEST.removeprefix("sha256:"),"runtime_attestation":"local_observation_only"}
    runtime_digest=semantic_digest(runtime); run_id="rootless-cognition-cycle-"+uuid.uuid4().hex[:20]; session_id="rootless-cognition-session-"+uuid.uuid4().hex[:24]
    binding={"schema_version":"sentientos.rootless_experimental_cognition_session:v1","session_id":session_id,"run_id":run_id,"preregistration_digest":"0"*64,"model_manifest_digest":target._MANIFEST_DIGEST.removeprefix("sha256:"),"runtime_bundle_digest":runtime_digest,"active_model_identity_digest":"0"*64,"purpose":ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE,"production_authority":False,"eligible_as_production_serving_evidence":False}
    session=RootlessExperimentalOllamaEpistemicSession(model_manifest_path=staged,model_name=target._MODEL_TAG,root=runroot,session_binding=binding,developmental_cycle=True,gpu_layers=gpu_layers,max_context_tokens=8192,max_input_chars=70000,max_new_tokens=256,ollama_api_base=api_base)
    try:
        identity=dict(session.observed_current_model_identity()); from work.audit_token_matched_representation_prompts import _render_pinned_hermes_prompt
        prompts=[]; audits=[]
        for request in requests:
            verify_request(request); raw=_prompt(request,instruction).encode(); rendered=_render_pinned_hermes_prompt(template_digest=target._TEMPLATE_DIGEST,system_content=b"",user_content=raw)
            n=target._token_count(raw,tokenizer=tokenizer,model=model,temp=promptroot,tokenizer_url=tokenizer_url)
            if n+256>8192: raise ValueError("selector_prompt_context_over_limit")
            prompts.append(raw); audits.append({"call_id":request["selector_call_id"],"prompt_sha256":hashlib.sha256(raw).hexdigest(),"prompt_tokens":n,"rendered_prompt_sha256":hashlib.sha256(rendered).hexdigest()})
        source_hashes={name:hashlib.sha256((Path(__file__).resolve().parents[1]/name).read_bytes()).hexdigest() for name in ("work/run_modular_guideline_selection_cohort.py","work/experience_induction_guideline_selection.py","work/score_experience_induction_guideline_selection.py","work/prepare_modular_guideline_selection_cohort.py")}
        prereg={"schema_version":"sentientos.modular_guideline_selection_preregistration:v1","run_id":run_id,"session_id":session_id,"protocol_digest":digest({"roster":roster,"reference":reference,"bank":bank["bank_digest"]}),"protocol":protocol,"protocol_variant":variant,"selector_instruction_sha256":hashlib.sha256(instruction.encode()).hexdigest(),"source_sha256":source_hashes,"runtime_bundle":runtime,"runtime_bundle_digest":runtime_digest,"model_identity":identity,"model_manifest_digest":target._MANIFEST_DIGEST.removeprefix("sha256:"),"template_digest":target._TEMPLATE_DIGEST,"context_tokens":8192,"max_new_tokens":256,"temperature":0,"top_p":1,"seed":42,"gpu_layers":gpu_layers,"tokenizer_identity":tokenizer_identity,"token_audits":audits,"planned_call_count":9,"answer_keys_read":False,"candidate_authority":False,"resident_integration":False}
        pre=semantic_digest(prereg); _write(runroot/"preregistration.json",{**prereg,"preregistration_digest":pre}); _write(runroot/"session-preregistration.json",{"schema_version":"sentientos.rootless_experimental_cognition_session_preregistration:v1","run_id":run_id,"session_id":session_id,"model_identity":identity,"execution_plan_digest":pre,"planned_call_count":9,"answer_keys_read":False,"candidate_authority":False,"resident_integration":False}); _write(runroot/"session-binding.json",{**session.bind_preregistration_digest(pre),"runtime_bundle":runtime,"runtime_bundle_digest":runtime_digest})
        os.environ["SENTIENTOS_HERMES_BACKEND_SEED"]="42"; calls=[]; raw_by_call={}; purpose=ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES[0]
        for i,(request,raw) in enumerate(zip(requests,prompts),1):
            prompt_path=promptroot/f"{i:02d}.txt"; prompt_path.write_bytes(raw); os.chmod(prompt_path,0o600); prompt_digest="sha256:"+hashlib.sha256(raw).hexdigest()
            req=session.build_request(purpose=purpose,prompt=raw.decode(),caller="sentientos_modular_guideline_selector",correlation_id="guideline-selector-"+uuid.uuid4().hex[:16],lifecycle_phase="experimental_applicability_selection",expected_output_format="json",budget=LocalModelInvocationBudget(max_input_chars=70000,max_output_chars=8000,max_new_tokens=256,timeout_seconds=180,max_calls_per_correlation=1),structured_output_schema=OUTPUT_JSON_SCHEMA,upstream_evidence={"roster_digest":protocol["roster_digest"],"reference_digest":protocol["reference_digest"],"request_digest":request["request_digest"]},linkage={"experiment_run_id":run_id,"sequence":i,"selector_call_id":request["selector_call_id"],"task_digest":request["task_digest"],"prompt_digest":prompt_digest,"answer_keys_included":False,"candidate_authority":False,"resident_integration":False})
            result=session.invoke(req,persist=True,include_output_in_receipt=True); session.verify_persisted_invocation_receipt(result.receipt_id,result.receipt_digest,expected_request_id=req.request_id,expected_request_digest=req.request_digest,expected_active_model_identity=identity)
            status=result.status; row={"sequence":i,"selector_call_id":request["selector_call_id"],"task_digest":request["task_digest"],"request_id":req.request_id,"request_digest":req.request_digest,"prompt_digest":prompt_digest,"receipt_id":result.receipt_id,"receipt_digest":result.receipt_digest,"receipt_status":status,"output_digest":result.output_digest,"output_truncated":result.output_truncated,"fallback_occurred":result.fallback_occurred,"latency_ms":result.latency_ms}
            _write(runroot/f"{i:02d}-selector-call.json",{**row,"receipt":result.to_dict(include_output=True)}); calls.append(row)
            if status!="admitted_completed" or result.output_truncated or result.fallback_occurred or result.output_text is None: break
            verify_output(result.output_text,request); raw_by_call[request["selector_call_id"]]=result.output_text
        complete=len(calls)==9 and all(r["receipt_status"]=="admitted_completed" and not r["output_truncated"] and not r["fallback_occurred"] for r in calls)
        if complete: _write(runroot/"selector-outputs.json",{"schema_version":"sentientos.modular_guideline_selector_outputs:v1","raw_outputs_by_call":raw_by_call,"receipt_set_digest":digest([{k:r[k] for k in ("selector_call_id","request_digest","receipt_id","receipt_digest","output_digest")} for r in calls]),"answer_keys_read":False,"candidate_authority":False,"resident_integration":False})
        body={"schema_version":"sentientos.modular_guideline_selector_run:v1","status":"all_planned_calls_completed" if complete else "incomplete_no_retry","run_id":run_id,"preregistration_digest":pre,"protocol_digest":prereg["protocol_digest"],"model_identity":identity,"calls":calls,"answer_keys_read":False,"scoring_performed":False,"candidate_authority":False,"resident_integration":False,"run_directory":str(runroot)}
        run_digest=semantic_digest(body); _write(runroot/"run-receipt.json",{**body,"run_digest":run_digest})
        return {"status":body["status"],"run_digest":run_digest,"receipt_count":len(calls),"run_directory":str(runroot),"answer_keys_read":False,"scoring_performed":False}
    finally: session.close()

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--cohort",type=Path,required=True); p.add_argument("--workspace",type=Path,required=True); p.add_argument("--manifest",type=Path,required=True); p.add_argument("--tokenizer",type=Path,required=True); p.add_argument("--model",type=Path,required=True); p.add_argument("--tokenizer-url",required=True); p.add_argument("--tokenizer-pid",type=int,required=True); p.add_argument("--gpu-layers",type=int,default=40); p.add_argument("--checklist",action="store_true"); a=p.parse_args(); instruction=SELECTOR_INSTRUCTION if not a.checklist else ("Evaluate each supplied guideline independently using this explicit checklist: (1) the current task family matches the guideline's stated task family; (2) every listed verified support example satisfies the exact rule described by the guideline; (3) none of its invalidation conditions is present. Check the support examples directly and use no target outcomes. Select every guideline that passes all checks. Return an empty list only if none pass, or when the evidence is genuinely ambiguous. Do not reject a guideline solely because its applicability condition is described as unverified; verify the condition against the current context and support examples. Do not predict answers or create guidelines."); variant="explicit_checklist" if a.checklist else "baseline"; print(json.dumps(run(cohort=a.cohort,workspace=a.workspace,manifest=a.manifest,tokenizer=a.tokenizer,model=a.model,tokenizer_url=a.tokenizer_url,tokenizer_pid=a.tokenizer_pid,gpu_layers=a.gpu_layers,instruction=instruction,variant=variant),sort_keys=True))
