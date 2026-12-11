"""Receipt-bound paired study: infer a modular rule from examples vs apply it explicitly."""
from __future__ import annotations
import argparse, hashlib, ipaddress, json, os, stat, sys, urllib.parse, urllib.request, uuid
from pathlib import Path
from typing import Any
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from work import experience_induction_target_evaluation as target

ARMS = ("derive_from_examples", "apply_verified_rule")
FAMILY = "integer_modular_residue_classification"

def digest(value: Any) -> str: return target._digest(value)
def private(path: Path) -> Path:
    path.mkdir(mode=0o700); os.chmod(path, 0o700)
    if path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO): raise ValueError("directory_not_private")
    return path.resolve(strict=True)
def existing_private(path: Path) -> Path:
    if path.is_symlink(): raise ValueError("private_path_invalid")
    path=path.resolve(strict=True)
    if not path.is_dir() or path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO): raise ValueError("private_path_invalid")
    return path
def read(path: Path) -> dict[str,Any]: return target._read(path, maximum=2_000_000)

def fixture(path: Path):
    root=existing_private(path); plan=read(root/"heldout-plan.json")
    reqpath=root/"target-request"/"target-request.json"; request=read(reqpath)
    candidate=read(root/"support-rule-application-candidate.json")
    from work.verified_support_rule_application import verify_candidate
    verify_candidate(candidate,request)
    d=request.get("task_descriptor"); support=request.get("target_support_examples")
    if (plan.get("plan_digest") != digest({k:v for k,v in plan.items() if k!="plan_digest"})
        or plan.get("task_family_id") != FAMILY or not isinstance(d,dict)
        or d.get("task_family_id") != FAMILY or d.get("task_digest") != plan.get("task_digest")
        or plan.get("target_probe_count") != 12 or plan.get("target_support_example_count") != 4
        or plan.get("target_public_request_file_sha256") != hashlib.sha256(reqpath.read_bytes()).hexdigest()
        or plan.get("inference_performed") is not False or plan.get("heldout_evaluation_performed") is not False
        or plan.get("candidate_authority") is not False or plan.get("resident_integration") is not False
        or request.get("answer_keys_included") is not False or request.get("model_inference_performed") is not False
        or candidate.get("candidate_authority") is not False or candidate.get("resident_integration") is not False
        or not isinstance(support,list) or len(support)!=4
        or plan.get("target_support_example_digest") != digest(support)
        or len(d.get("probe_inputs",[]))!=12 or set(d["probe_inputs"]).intersection(r["probe_input"] for r in support)):
        raise ValueError("modular_fixture_preflight_failed")
    # Key existence is checked without opening it. Its bytes are not read until scoring.
    key=root/"scoring-key"/"answer-key.json"
    if key.is_symlink() or not key.is_file(): raise ValueError("private_key_path_invalid")
    return root,plan,request,candidate

def prompts(request,candidate):
    d=request["task_descriptor"]
    support=json.dumps(request["target_support_examples"],sort_keys=True,separators=(",",":"))
    probes=json.dumps(d["probe_inputs"],separators=(",",":"))
    common=("CURRENT TASK\n"+d["question"]+"\n\nVERIFIED SUPPORT EXAMPLES\n"+support+
        "\n\nPROBE INPUTS\n"+probes+"\n\nReturn one integer answer per probe, in order. The answer is the task's modular residue. Do not return explanations.\n")
    control=common+"Infer the rule from the task and verified examples, then calculate every probe answer."
    modulus=candidate["prescriptive_rule"]["modulus"]
    treatment=(common+"An independent verifier has identified the unique rule supported by all four examples: output x modulo "+str(modulus)+". Apply this verified rule separately to every probe and return the complete answer vector.")
    suffix='\n\nANSWER CONTRACT\nReturn exactly one JSON object of the form {"answers":[integer,...]} with exactly 12 integer answers and no other fields.'
    return {ARMS[0]:(control+suffix).encode(),ARMS[1]:(treatment+suffix).encode()}

def run(*,fixture_roots,workspace,manifest,tokenizer,model,api_base="http://127.0.0.1:11434",gpu_layers=40,tokenizer_url=None):
    if len(fixture_roots)!=2 or not 0<=gpu_layers<=128: raise ValueError("pair_roster_invalid")
    fixtures=[fixture(p) for p in fixture_roots]
    if len({f[1]["task_digest"] for f in fixtures})!=2: raise ValueError("tasks_not_distinct")
    workspace=workspace.resolve(strict=True); os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"]=str(workspace)
    from sentientos.local_model_authority import ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE, ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES
    from sentientos.local_runtime_provisioning import semantic_digest
    from sentientos.governed_local_model_invocation import LocalModelInvocationBudget
    from sentientos.rootless_experimental_local_model import EXPERIMENT_ROOT
    from sentientos.rootless_experimental_ollama_epistemic_session import RootlessExperimentalOllamaEpistemicSession
    if manifest.is_symlink() or not manifest.is_file() or target._sha(manifest)!=target._MANIFEST_DIGEST: raise ValueError("manifest_invalid")
    u=urllib.parse.urlsplit(api_base)
    try: address,port=ipaddress.ip_address(u.hostname or ""),u.port
    except ValueError: raise ValueError("endpoint_invalid") from None
    if u.scheme!="http" or not address.is_loopback or port not in {11434,11435} or u.username or u.password or u.path not in {"","/"} or u.query or u.fragment: raise ValueError("endpoint_invalid")
    api_base=f"http://{address}:{port}"; opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(api_base+"/api/tags",timeout=5) as response: tags=json.loads(response.read(1_048_576).decode())
    if sum(isinstance(x,dict) and x.get("name")==target._MODEL_TAG and x.get("digest")==target._MANIFEST_DIGEST.removeprefix("sha256:") for x in tags.get("models",[]))!=1: raise ValueError("model_tag_mismatch")
    with opener.open(api_base+"/api/version",timeout=5) as response: version=str(json.loads(response.read(4096).decode()).get("version","unknown"))
    rootless=EXPERIMENT_ROOT.resolve(strict=True)
    if workspace not in rootless.parents or manifest.resolve(strict=True).parent!=rootless/"ollama-model-manifests": raise ValueError("workspace_binding_invalid")
    runroot=private(rootless/("modular-rule-application-pair-"+uuid.uuid4().hex[:16])); promptroot=private(runroot/"prompts")
    runtime={"backend":"ollama-loopback","api_base":api_base,"version":version,"model_manifest_digest":target._MANIFEST_DIGEST.removeprefix("sha256:"),"runtime_attestation":"local_observation_only"}
    rd=semantic_digest(runtime); runid="rootless-cognition-cycle-"+uuid.uuid4().hex[:20]; sid="rootless-cognition-session-"+uuid.uuid4().hex[:24]
    protocol={"schema_version":"sentientos.modular_rule_application_pair_protocol:v1","family":FAMILY,"comparison":"same_support_and_probes_with_or_without_explicit_verified_rule","tasks":[f[1]["task_digest"] for f in fixtures],"calls_per_task":2,"tokenizer_backend":"llama.cpp_server_tokenize_endpoint" if tokenizer_url else "llama-tokenize_cli","keys_read":False,"candidate_authority":False,"resident_integration":False}
    pd=digest(protocol)
    binding={"schema_version":"sentientos.rootless_experimental_cognition_session:v1","session_id":sid,"run_id":runid,"preregistration_digest":"0"*64,"model_manifest_digest":target._MANIFEST_DIGEST.removeprefix("sha256:"),"runtime_bundle_digest":rd,"active_model_identity_digest":"0"*64,"purpose":ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE,"production_authority":False,"eligible_as_production_serving_evidence":False}
    session=RootlessExperimentalOllamaEpistemicSession(model_manifest_path=manifest.resolve(strict=True),model_name=target._MODEL_TAG,root=runroot,session_binding=binding,developmental_cycle=True,gpu_layers=gpu_layers,max_context_tokens=target._CONTEXT,max_input_chars=70000,max_new_tokens=target._NEW_TOKENS,ollama_api_base=api_base)
    try:
        identity=dict(session.observed_current_model_identity()); frozen=[]; audits=[]
        for i,f in enumerate(fixtures):
            eq,base=target._equalize(prompts(f[2],f[3]),tokenizer=tokenizer,model=model,temp=promptroot,tokenizer_url=tokenizer_url)
            counts={a:target._token_count(b,tokenizer=tokenizer,model=model,temp=promptroot,tokenizer_url=tokenizer_url) for a,b in eq.items()}
            if len(set(counts.values()))!=1 or next(iter(counts.values()))+target._NEW_TOKENS>target._CONTEXT: raise ValueError("prompt_parity_failed")
            frozen.append(eq); audits.append({"task_index":i,"base_token_counts":base,"token_counts":counts,"prompt_digests":{a:"sha256:"+hashlib.sha256(b).hexdigest() for a,b in eq.items()}})
        prereg={"schema_version":"sentientos.modular_rule_application_pair_preregistration:v1","run_id":runid,"session_id":sid,"protocol":protocol,"protocol_digest":pd,"runtime_bundle":runtime,"runtime_bundle_digest":rd,"model_identity":identity,"model_manifest_digest":target._MANIFEST_DIGEST.removeprefix("sha256:"),"template_digest":target._TEMPLATE_DIGEST,"context_tokens":target._CONTEXT,"max_new_tokens":target._NEW_TOKENS,"temperature":0,"top_p":1,"seed":42,"gpu_layers":gpu_layers,"token_audits":audits,"planned_call_count":4,"answer_key_read":False,"candidate_authority":False,"resident_integration":False}
        pre=semantic_digest(prereg); target._write(runroot/"preregistration.json",{**prereg,"preregistration_digest":pre})
        target._write(runroot/"session-preregistration.json",{"schema_version":"sentientos.rootless_experimental_cognition_session_preregistration:v1","run_id":runid,"session_id":sid,"model_identity":identity,"execution_plan_digest":pre,"planned_call_count":4,"answer_keys_read":False,"candidate_authority":False,"resident_integration":False})
        bound=session.bind_preregistration_digest(pre); target._write(runroot/"session-binding.json",{**bound,"runtime_bundle":runtime,"runtime_bundle_digest":rd})
        os.environ["SENTIENTOS_HERMES_BACKEND_SEED"]="42"; calls=[]; purpose=ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES[0]
        # Counterbalance order across the two tasks.
        orders=(tuple(reversed(ARMS)),ARMS)
        for ti,eq in enumerate(frozen):
            for arm in orders[ti]:
                raw=eq[arm]; digest_prompt="sha256:"+hashlib.sha256(raw).hexdigest(); n=len(calls)+1
                path=promptroot/f"task-{ti}-{arm}.txt"; path.write_bytes(raw); os.chmod(path,0o600)
                req=session.build_request(purpose=purpose,prompt=raw.decode(),caller="sentientos_modular_rule_application_pair",correlation_id="mod-rule-"+uuid.uuid4().hex[:18],lifecycle_phase="experimental_target_evaluation",expected_output_format="json",budget=LocalModelInvocationBudget(max_input_chars=70000,max_output_chars=8000,max_new_tokens=target._NEW_TOKENS,timeout_seconds=180,max_calls_per_correlation=1),structured_output_schema=target._OUTPUT_SCHEMA,upstream_evidence={"protocol_digest":pd,"task_digest":fixtures[ti][1]["task_digest"]},linkage={"experiment_run_id":runid,"sequence":n,"arm":arm,"task_index":ti,"target_task_digest":fixtures[ti][1]["task_digest"],"prompt_digest":digest_prompt,"answer_keys_included":False,"candidate_authority":False,"resident_integration":False})
                result=session.invoke(req,persist=True,include_output_in_receipt=True)
                session.verify_persisted_invocation_receipt(result.receipt_id,result.receipt_digest,expected_request_id=req.request_id,expected_request_digest=req.request_digest,expected_active_model_identity=identity)
                row={"sequence":n,"task_index":ti,"arm":arm,"task_digest":fixtures[ti][1]["task_digest"],"prompt_digest":digest_prompt,"request_id":req.request_id,"request_digest":req.request_digest,"receipt_id":result.receipt_id,"receipt_digest":result.receipt_digest,"receipt_status":result.status,"output_digest":result.output_digest,"output_truncated":result.output_truncated,"fallback_occurred":result.fallback_occurred,"latency_ms":result.latency_ms}
                target._write(runroot/f"{n:02d}-{arm}-task{ti}-call.json",{**row,"receipt":result.to_dict(include_output=True)}); calls.append(row)
                if result.status!="admitted_completed" or result.output_truncated or result.fallback_occurred: break
            if len(calls)!=(ti+1)*2: break
        complete=len(calls)==4 and all(c["receipt_status"]=="admitted_completed" and c["output_truncated"] is False and c["fallback_occurred"] is False for c in calls)
        body={"schema_version":"sentientos.modular_rule_application_pair_run:v1","status":"all_four_calls_completed" if complete else "incomplete_no_retry","run_id":runid,"preregistration_digest":pre,"protocol_digest":pd,"model_identity":identity,"calls":calls,"answer_key_read":False,"scoring_performed":False,"candidate_authority":False,"resident_integration":False,"run_directory":str(runroot)}
        rdig=semantic_digest(body); target._write(runroot/"run-receipt.json",{**body,"run_digest":rdig})
        return {"status":body["status"],"run_digest":rdig,"receipt_count":len(calls),"run_directory":str(runroot),"answer_key_read":False,"scoring_performed":False}
    finally: session.close()

def answers(text):
    from sentientos.strict_json import strict_json_loads
    v=strict_json_loads(text) if isinstance(text,str) else None
    if not isinstance(v,dict) or set(v)!={"answers"} or not isinstance(v["answers"],list) or len(v["answers"])!=12 or any(x is not None and type(x) is not int for x in v["answers"]): raise ValueError("answer_contract_invalid")
    return v["answers"]

def score(*,fixture_roots,run_root,workspace):
    runroot=existing_private(run_root); fixtures=[fixture(p) for p in fixture_roots]
    from sentientos.local_runtime_provisioning import semantic_digest
    from sentientos.rootless_experimental_local_model import EXPERIMENT_ROOT
    from sentientos.rootless_experimental_ollama_epistemic_session import verify_rootless_historical_invocation_receipt
    runroot.relative_to(EXPERIMENT_ROOT.resolve(strict=True)); receipt=read(runroot/"run-receipt.json"); body=dict(receipt); recorded=body.pop("run_digest",None)
    prereg=read(runroot/"preregistration.json"); prebody=dict(prereg); pre=prebody.pop("preregistration_digest",None)
    if recorded!=semantic_digest(body) or receipt.get("status")!="all_four_calls_completed" or len(receipt.get("calls",[]))!=4 or receipt.get("answer_key_read") is not False or receipt.get("scoring_performed") is not False or pre!=semantic_digest(prebody) or pre!=receipt.get("preregistration_digest"): raise ValueError("run_receipt_invalid")
    verified={}; seen=set()
    for n,row in enumerate(receipt["calls"],1):
        ti,arm=row.get("task_index"),row.get("arm"); key=(ti,arm)
        if (ti not in (0,1) or arm not in ARMS or key in seen or row.get("sequence")!=n or row.get("task_digest")!=fixtures[ti][1]["task_digest"] or row.get("receipt_status")!="admitted_completed" or row.get("output_truncated") is not False or row.get("fallback_occurred") is not False): raise ValueError("call_roster_invalid")
        call=read(runroot/f"{n:02d}-{arm}-task{ti}-call.json")
        hist=verify_rootless_historical_invocation_receipt(cycle_root=runroot,receipt_id=row["receipt_id"],receipt_digest=row["receipt_digest"],expected_request_id=row["request_id"],expected_request_digest=row["request_digest"],expected_active_model_identity=receipt["model_identity"])
        link=hist.get("request",{}).get("linkage",{})
        if call.get("receipt_id")!=row["receipt_id"] or call.get("receipt_digest")!=row["receipt_digest"] or hist.get("output_digest")!=row["output_digest"] or link.get("experiment_run_id")!=receipt.get("run_id") or link.get("arm")!=arm or link.get("task_index")!=ti or link.get("target_task_digest")!=row.get("task_digest") or link.get("answer_keys_included") is not False or link.get("candidate_authority") is not False or link.get("resident_integration") is not False: raise ValueError("historical_receipt_binding_invalid")
        verified[key]=hist; seen.add(key); answers(hist.get("output_text"))
    if seen!={(i,a) for i in range(2) for a in ARMS}: raise ValueError("incomplete_roster")
    summaries=[]
    for ti,(root,plan,request,candidate) in enumerate(fixtures):
        keypath=root/"scoring-key"/"answer-key.json"
        if hashlib.sha256(keypath.read_bytes()).hexdigest()!=plan.get("private_key_file_sha256"): raise ValueError("key_digest_invalid")
        keydata=read(keypath)
        if keydata.get("task_digest")!=plan.get("task_digest"): raise ValueError("key_task_invalid")
        expected=keydata["expected_probe_outputs"]; vectors={a:answers(verified[(ti,a)]["output_text"]) for a in ARMS}
        rows=[]
        for arm in ARMS:
            vec=vectors[arm]; rows.append({"arm":arm,"correct_count":sum(x is not None and x==y for x,y in zip(vec,expected)),"answered_count":sum(x is not None for x in vec),"abstained_count":sum(x is None for x in vec),"answer_digest":digest(vec)})
        summaries.append({"task_index":ti,"task_digest":plan["task_digest"],"arms":rows,"paired_same_answer_count":sum(x==y for x,y in zip(vectors[ARMS[0]],vectors[ARMS[1]])),"probe_count":12})
    scored={"schema_version":"sentientos.modular_rule_application_pair_score:v1","status":"two_task_pair_scored_after_historical_receipt_verification","run_digest":recorded,"tasks":summaries,"answer_keys_opened_after_all_receipts_verified":True,"candidate_authority":False,"resident_integration":False,"heldout_blocks_consumed":2}
    scored["score_digest"]=semantic_digest(scored); target._write(runroot/"score.json",scored)
    return {"status":scored["status"],"score_digest":scored["score_digest"],"tasks":[{"task_index":x["task_index"],"task_digest":x["task_digest"],"arms":[{k:v for k,v in arm.items() if k!="answer_digest"} for arm in x["arms"]],"paired_same_answer_count":x["paired_same_answer_count"]} for x in summaries],"candidate_authority":False,"resident_integration":False}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest="action",required=True)
    r=sub.add_parser("run"); r.add_argument("--fixture-root",type=Path,action="append",required=True); r.add_argument("--workspace",type=Path,required=True); r.add_argument("--manifest",type=Path,required=True); r.add_argument("--tokenizer",type=Path,required=True); r.add_argument("--model",type=Path,required=True); r.add_argument("--api-base",default="http://127.0.0.1:11434"); r.add_argument("--gpu-layers",type=int,default=40); r.add_argument("--tokenizer-url")
    s=sub.add_parser("score"); s.add_argument("--fixture-root",type=Path,action="append",required=True); s.add_argument("--run-root",type=Path,required=True); s.add_argument("--workspace",type=Path,required=True)
    a=p.parse_args()
    result=run(fixture_roots=a.fixture_root,workspace=a.workspace,manifest=a.manifest,tokenizer=a.tokenizer,model=a.model,api_base=a.api_base,gpu_layers=a.gpu_layers,tokenizer_url=a.tokenizer_url) if a.action=="run" else score(fixture_roots=a.fixture_root,run_root=a.run_root,workspace=a.workspace)
    print(json.dumps(result,sort_keys=True))
