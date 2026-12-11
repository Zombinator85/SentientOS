"""Run and score receipt-bound verifier-feedback repair for modular answers."""
from __future__ import annotations
import argparse, hashlib, ipaddress, json, os, stat, sys, urllib.parse, urllib.request, uuid
from pathlib import Path
from typing import Any
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from work import experience_induction_target_evaluation as target
from work import run_modular_rule_copy_check_cohort as base

ARMS = ("apply_verified_rule", "apply_rule_with_answer_check")
REPAIR_ARM = "external_verifier_repair"
FAMILY = base.FAMILY

def digest(value: Any) -> str: return base.digest(value)
def read(path: Path) -> dict[str, Any]: return base.read(path)
def private(path: Path) -> Path: return base.private(path)
def existing_private(path: Path) -> Path: return base.existing_private(path)

def _source_hashes() -> dict[str, str]:
    repo=Path(__file__).resolve().parents[1]
    result=dict(base._source_hashes())
    result[Path(__file__).resolve().relative_to(repo).as_posix()]=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    return result

def _expected_tasks(fixtures):
    return [{"task_digest":f[1]["task_digest"],"matched_pair_index":f[1]["matched_pair_index"],"matched_pair_id":f[1]["matched_pair_id"],"probe_scale":f[1]["probe_scale"],"support_digest":f[1]["target_support_example_digest"],"plan_digest":f[1]["plan_digest"],"request_sha256":hashlib.sha256((f[0]/"target-request"/"target-request.json").read_bytes()).hexdigest(),"candidate_digest":f[3]["candidate_digest"]} for f in fixtures]

def _verify_source_run(fixtures, run_root):
    from sentientos.local_runtime_provisioning import semantic_digest
    from sentientos.rootless_experimental_local_model import EXPERIMENT_ROOT
    from sentientos.rootless_experimental_ollama_epistemic_session import verify_rootless_historical_invocation_receipt
    root=existing_private(run_root); root.relative_to(EXPERIMENT_ROOT.resolve(strict=True))
    receipt=read(root/"run-receipt.json"); body=dict(receipt); recorded=body.pop("run_digest",None)
    prereg=read(root/"preregistration.json"); pb=dict(prereg); pre=pb.pop("preregistration_digest",None)
    tasks=_expected_tasks(fixtures)
    if (recorded!=semantic_digest(body) or receipt.get("status")!="all_planned_calls_completed" or len(receipt.get("calls",[]))!=2*len(fixtures) or receipt.get("answer_key_read") is not False or receipt.get("scoring_performed") is not False or pre!=semantic_digest(pb) or pre!=receipt.get("preregistration_digest") or prereg.get("protocol_digest")!=receipt.get("protocol_digest") or prereg.get("protocol",{}).get("tasks")!=tasks or prereg.get("protocol",{}).get("cohort_manifest_digest")!=base._cohort_manifest(fixtures).get("manifest_digest") or prereg.get("protocol",{}).get("source_sha256")!=base._source_hashes()): raise ValueError("source_run_receipt_invalid")
    verified={}; seen=set()
    for n,row in enumerate(receipt["calls"],1):
        ti,arm=row.get("task_index"),row.get("arm"); key=(ti,arm)
        if type(ti)is not int or not 0<=ti<len(fixtures) or arm not in base.ARMS or key in seen or row.get("sequence")!=n or row.get("task_digest")!=fixtures[ti][1]["task_digest"] or row.get("receipt_status")!="admitted_completed" or row.get("output_truncated") is not False or row.get("fallback_occurred") is not False: raise ValueError("source_call_roster_invalid")
        call=read(root/f"{n:02d}-{arm}-task{ti}-call.json")
        hist=verify_rootless_historical_invocation_receipt(cycle_root=root,receipt_id=row["receipt_id"],receipt_digest=row["receipt_digest"],expected_request_id=row["request_id"],expected_request_digest=row["request_digest"],expected_active_model_identity=receipt["model_identity"])
        link=hist.get("request",{}).get("linkage",{})
        if call.get("receipt_id")!=row["receipt_id"] or call.get("receipt_digest")!=row["receipt_digest"] or call.get("output_digest")!=row["output_digest"] or hist.get("output_digest")!=row["output_digest"] or link.get("experiment_run_id")!=receipt.get("run_id") or link.get("arm")!=arm or link.get("task_index")!=ti or link.get("protocol_digest")!=receipt.get("protocol_digest") or link.get("prompt_digest")!=row.get("prompt_digest") or link.get("target_task_digest")!=row.get("task_digest") or link.get("answer_keys_included") is not False or link.get("candidate_authority") is not False or link.get("resident_integration") is not False: raise ValueError("source_historical_receipt_binding_invalid")
        verified[key]=hist; seen.add(key); base.answers(hist.get("output_text"))
    if seen!={(i,a) for i in range(len(fixtures)) for a in base.ARMS}: raise ValueError("source_call_set_incomplete")
    return root,receipt,prereg,verified

def checker_feedback(*, plan, request, candidate, initial_answers, initial_output_digest):
    modulus=candidate["prescriptive_rule"]["modulus"]
    probes=request["task_descriptor"]["probe_inputs"]
    invalid=[]
    for i,(x,r) in enumerate(zip(probes,initial_answers),1):
        if r is None or not (0<=r<modulus and (x-r)%modulus==0): invalid.append(i)
    body={"schema_version":"sentientos.modular_answer_verifier_feedback:v1","task_digest":plan["task_digest"],"candidate_digest":candidate["candidate_digest"],"modulus":modulus,"initial_output_digest":initial_output_digest,"checked_answer_count":len(probes),"invalid_positions":invalid,"invalid_count":len(invalid),"failed_conditions":["remainder_range","rule_congruence"],"answer_keys_read":False,"target_outputs_read":False}
    return {**body,"feedback_digest":digest(body)}

def repair_prompt(*, request, candidate, initial_answers, feedback):
    modulus=candidate["prescriptive_rule"]["modulus"]
    probes=request["task_descriptor"]["probe_inputs"]
    invalid=feedback["invalid_positions"]
    feedback_text=("No positions failed the verifier." if not invalid else "The deterministic verifier flagged 1-based positions "+json.dumps(invalid,separators=(",",":"))+". It did not provide replacement answers.")
    text=("CURRENT TASK\n"+request["task_descriptor"]["question"]+
        "\n\nVERIFIED SUPPORT EXAMPLES\n"+json.dumps(request["target_support_examples"],sort_keys=True,separators=(",",":"))+
        "\n\nPROBE INPUTS\n"+json.dumps(probes,separators=(",",":"))+
        "\n\nVERIFIED RULE\nFor each probe x, the answer is x modulo "+str(modulus)+".\n\nINITIAL ANSWERS\n"+json.dumps(initial_answers,separators=(",",":"))+
        "\n\nINDEPENDENT CHECKER FEEDBACK\n"+feedback_text+
        " The verifier requires 0 <= r < "+str(modulus)+" and (x-r) divisible by "+str(modulus)+". These checks identify invalid positions but do not reveal the correct answers.\n\nRevise only flagged positions; preserve all unflagged answers exactly. If none were flagged, return the initial vector unchanged. Do not abstain. Return exactly one JSON object of the form {\"answers\":[integer,...]} with exactly 12 integer answers and no other fields.")
    return text.encode("utf-8")

def run(*, fixture_roots, source_run_root:Path, workspace:Path, manifest:Path, tokenizer:Path, model:Path, api_base="http://127.0.0.1:11434", gpu_layers=40, tokenizer_url=None, tokenizer_pid=None):
    if not 2<=len(fixture_roots)<=10 or len(fixture_roots)%2 or not 0<=gpu_layers<=128: raise ValueError("repair_roster_or_gpu_invalid")
    workspace=workspace.resolve(strict=True);os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"]=str(workspace)
    fixtures=[base.fixture(p) for p in fixture_roots]
    if len({f[1]["task_digest"] for f in fixtures})!=len(fixtures): raise ValueError("repair_tasks_not_distinct")
    base._validate_matched_pairs(fixtures); cohort=base._cohort_manifest(fixtures)
    source_root,source_receipt,source_prereg,source_calls=_verify_source_run(fixtures,source_run_root)
    initial={}; frozen=[]; feedbacks=[]
    for i,(root,plan,request,candidate) in enumerate(fixtures):
        hist=source_calls[(i,"apply_rule_with_answer_check")]
        prior=base.answers(hist.get("output_text")); fb=checker_feedback(plan=plan,request=request,candidate=candidate,initial_answers=prior,initial_output_digest=hist["output_digest"])
        raw=repair_prompt(request=request,candidate=candidate,initial_answers=prior,feedback=fb)
        initial[i]={"answers":prior,"hist":hist,"feedback":fb}
        feedbacks.append(fb);frozen.append(raw)
    workspace=workspace.resolve(strict=True);os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"]=str(workspace)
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
    runroot=private(rootless/("modular-verifier-feedback-repair-"+uuid.uuid4().hex[:16]));promptroot=private(runroot/"prompts")
    runtime={"backend":"ollama-loopback","api_base":api_base,"version":version,"model_manifest_digest":target._MANIFEST_DIGEST.removeprefix("sha256:"),"runtime_attestation":"local_observation_only"};rd=semantic_digest(runtime)
    runid="rootless-cognition-cycle-"+uuid.uuid4().hex[:20];sid="rootless-cognition-session-"+uuid.uuid4().hex[:24]
    source_hashes=_source_hashes();token_identity=base._tokenizer_identity(tokenizer_url,tokenizer_pid)
    source_refs=[];token_audits=[]
    for i,fb in enumerate(feedbacks):
        prior=initial[i]["hist"];source_refs.append({"task_digest":fixtures[i][1]["task_digest"],"feedback_digest":fb["feedback_digest"],"initial_receipt_id":prior["receipt_id"],"initial_receipt_digest":prior["receipt_digest"],"initial_output_digest":prior["output_digest"]})
        count=target._token_count(frozen[i],tokenizer=tokenizer,model=model,temp=promptroot,tokenizer_url=tokenizer_url)
        if count+target._NEW_TOKENS>target._CONTEXT: raise ValueError("repair_prompt_context_budget_exceeded")
        token_audits.append({"task_index":i,"token_count":count,"prompt_digest":"sha256:"+hashlib.sha256(frozen[i]).hexdigest()})
    protocol={"schema_version":"sentientos.modular_verifier_feedback_repair_protocol:v1","family":FAMILY,"comparison":"answer_check_once_x_answer_check_plus_external_invalid_position_feedback","cohort_manifest_digest":cohort["manifest_digest"],"source_run_digest":source_receipt["run_digest"],"source_preregistration_digest":source_prereg["preregistration_digest"],"source_refs":source_refs,"tasks":_expected_tasks(fixtures),"repair_call_count":len(fixtures),"tokenizer_identity":token_identity,"source_sha256":source_hashes,"answer_key_read":False,"target_outputs_read":False,"candidate_authority":False,"resident_integration":False}
    pd=digest(protocol); binding={"schema_version":"sentientos.rootless_experimental_cognition_session:v1","session_id":sid,"run_id":runid,"preregistration_digest":"0"*64,"model_manifest_digest":target._MANIFEST_DIGEST.removeprefix("sha256:"),"runtime_bundle_digest":rd,"active_model_identity_digest":"0"*64,"purpose":ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE,"production_authority":False,"eligible_as_production_serving_evidence":False}
    session=RootlessExperimentalOllamaEpistemicSession(model_manifest_path=manifest.resolve(strict=True),model_name=target._MODEL_TAG,root=runroot,session_binding=binding,developmental_cycle=True,gpu_layers=gpu_layers,max_context_tokens=target._CONTEXT,max_input_chars=70000,max_new_tokens=target._NEW_TOKENS,ollama_api_base=api_base)
    try:
        identity=dict(session.observed_current_model_identity())
        if identity!=source_receipt["model_identity"]: raise ValueError("repair_model_identity_differs_from_initial_call")
        prereg={"schema_version":"sentientos.modular_verifier_feedback_repair_preregistration:v1","run_id":runid,"session_id":sid,"protocol":protocol,"protocol_digest":pd,"runtime_bundle":runtime,"runtime_bundle_digest":rd,"model_identity":identity,"model_manifest_digest":target._MANIFEST_DIGEST.removeprefix("sha256:"),"template_digest":target._TEMPLATE_DIGEST,"context_tokens":target._CONTEXT,"max_new_tokens":target._NEW_TOKENS,"temperature":0,"top_p":1,"seed":42,"gpu_layers":gpu_layers,"token_audits":token_audits,"planned_call_count":len(fixtures),"answer_key_read":False,"candidate_authority":False,"resident_integration":False}
        if token_identity!=base._tokenizer_identity(tokenizer_url,tokenizer_pid): raise ValueError("tokenizer_identity_changed_during_preflight")
        pre=semantic_digest(prereg);target._write(runroot/"preregistration.json",{**prereg,"preregistration_digest":pre});target._write(runroot/"session-preregistration.json",{"schema_version":"sentientos.rootless_experimental_cognition_session_preregistration:v1","run_id":runid,"session_id":sid,"model_identity":identity,"execution_plan_digest":pre,"planned_call_count":len(fixtures),"answer_keys_read":False,"candidate_authority":False,"resident_integration":False});bound=session.bind_preregistration_digest(pre);target._write(runroot/"session-binding.json",{**bound,"runtime_bundle":runtime,"runtime_bundle_digest":rd})
        os.environ["SENTIENTOS_HERMES_BACKEND_SEED"]="42";calls=[];purpose=ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES[0]
        for i,(fixture_row,raw,fb) in enumerate(zip(fixtures,frozen,feedbacks)):
            froot,plan,request,candidate=fixture_row; prior=initial[i]["hist"]; seq=i+1; prompt_digest="sha256:"+hashlib.sha256(raw).hexdigest();(promptroot/f"task-{i}-repair.txt").write_bytes(raw);os.chmod(promptroot/f"task-{i}-repair.txt",0o600)
            req=session.build_request(purpose=purpose,prompt=raw.decode(),caller="sentientos_modular_verifier_feedback_repair",correlation_id="mod-repair-"+uuid.uuid4().hex[:18],lifecycle_phase="experimental_target_evaluation",expected_output_format="json",budget=LocalModelInvocationBudget(max_input_chars=70000,max_output_chars=8000,max_new_tokens=target._NEW_TOKENS,timeout_seconds=180,max_calls_per_correlation=1),structured_output_schema=target._OUTPUT_SCHEMA,upstream_evidence={"protocol_digest":pd,"task_digest":plan["task_digest"],"source_run_digest":source_receipt["run_digest"],"initial_receipt_digest":prior["receipt_digest"],"feedback_digest":fb["feedback_digest"]},linkage={"experiment_run_id":runid,"sequence":seq,"arm":REPAIR_ARM,"task_index":i,"protocol_digest":pd,"target_task_digest":plan["task_digest"],"prompt_digest":prompt_digest,"source_run_digest":source_receipt["run_digest"],"initial_receipt_id":prior["receipt_id"],"initial_receipt_digest":prior["receipt_digest"],"initial_output_digest":prior["output_digest"],"feedback_digest":fb["feedback_digest"],"answer_keys_included":False,"candidate_authority":False,"resident_integration":False})
            result=session.invoke(req,persist=True,include_output_in_receipt=True);session.verify_persisted_invocation_receipt(result.receipt_id,result.receipt_digest,expected_request_id=req.request_id,expected_request_digest=req.request_digest,expected_active_model_identity=identity)
            row={"sequence":seq,"task_index":i,"arm":REPAIR_ARM,"task_digest":plan["task_digest"],"prompt_digest":prompt_digest,"request_id":req.request_id,"request_digest":req.request_digest,"receipt_id":result.receipt_id,"receipt_digest":result.receipt_digest,"receipt_status":result.status,"output_digest":result.output_digest,"output_truncated":result.output_truncated,"fallback_occurred":result.fallback_occurred,"latency_ms":result.latency_ms,"source_run_digest":source_receipt["run_digest"],"initial_receipt_id":prior["receipt_id"],"initial_receipt_digest":prior["receipt_digest"],"initial_output_digest":prior["output_digest"],"feedback_digest":fb["feedback_digest"]}
            target._write(runroot/f"{seq:02d}-{REPAIR_ARM}-task{i}-call.json",{**row,"receipt":result.to_dict(include_output=True)});calls.append(row)
            if result.status!="admitted_completed" or result.output_truncated or result.fallback_occurred: break
            base.answers(result.output_text)
        complete=len(calls)==len(fixtures) and all(c["receipt_status"]=="admitted_completed" and c["output_truncated"] is False and c["fallback_occurred"] is False for c in calls)
        body={"schema_version":"sentientos.modular_verifier_feedback_repair_run:v1","status":"all_repair_calls_completed" if complete else "incomplete_no_retry","run_id":runid,"preregistration_digest":pre,"protocol_digest":pd,"model_identity":identity,"source_run_digest":source_receipt["run_digest"],"calls":calls,"answer_key_read":False,"scoring_performed":False,"candidate_authority":False,"resident_integration":False,"run_directory":str(runroot)};rdig=semantic_digest(body);target._write(runroot/"run-receipt.json",{**body,"run_digest":rdig})
        return {"status":body["status"],"run_digest":rdig,"receipt_count":len(calls),"run_directory":str(runroot),"source_run_digest":source_receipt["run_digest"],"answer_key_read":False,"scoring_performed":False}
    finally: session.close()

def score(*, fixture_roots, source_run_root:Path, repair_run_root:Path, workspace:Path):
    workspace=workspace.resolve(strict=True);os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"]=str(workspace)
    fixtures=[base.fixture(p) for p in fixture_roots];base._validate_matched_pairs(fixtures);cohort=base._cohort_manifest(fixtures)
    source_root,source_receipt,source_prereg,source_calls=_verify_source_run(fixtures,source_run_root)
    repair_root=existing_private(repair_run_root)
    from sentientos.local_runtime_provisioning import semantic_digest
    from sentientos.rootless_experimental_local_model import EXPERIMENT_ROOT
    from sentientos.rootless_experimental_ollama_epistemic_session import verify_rootless_historical_invocation_receipt
    repair_root.relative_to(EXPERIMENT_ROOT.resolve(strict=True));receipt=read(repair_root/"run-receipt.json");body=dict(receipt);recorded=body.pop("run_digest",None);prereg=read(repair_root/"preregistration.json");pb=dict(prereg);pre=pb.pop("preregistration_digest",None)
    if (recorded!=semantic_digest(body) or receipt.get("status")!="all_repair_calls_completed" or len(receipt.get("calls",[]))!=len(fixtures) or receipt.get("answer_key_read") is not False or receipt.get("scoring_performed") is not False or receipt.get("source_run_digest")!=source_receipt["run_digest"] or pre!=semantic_digest(pb) or pre!=receipt.get("preregistration_digest") or prereg.get("protocol_digest")!=receipt.get("protocol_digest") or prereg.get("protocol",{}).get("source_run_digest")!=source_receipt["run_digest"] or prereg.get("protocol",{}).get("cohort_manifest_digest")!=cohort["manifest_digest"] or prereg.get("protocol",{}).get("tasks")!=_expected_tasks(fixtures) or prereg.get("protocol",{}).get("source_sha256")!=_source_hashes()): raise ValueError("repair_run_receipt_invalid")
    repair_calls={}; seen=set()
    for n,row in enumerate(receipt["calls"],1):
        ti=row.get("task_index");key=(ti,row.get("arm"))
        if type(ti)is not int or not 0<=ti<len(fixtures) or row.get("arm")!=REPAIR_ARM or key in seen or row.get("sequence")!=n or row.get("task_digest")!=fixtures[ti][1]["task_digest"] or row.get("receipt_status")!="admitted_completed" or row.get("output_truncated") is not False or row.get("fallback_occurred") is not False: raise ValueError("repair_call_roster_invalid")
        call=read(repair_root/f"{n:02d}-{REPAIR_ARM}-task{ti}-call.json");hist=verify_rootless_historical_invocation_receipt(cycle_root=repair_root,receipt_id=row["receipt_id"],receipt_digest=row["receipt_digest"],expected_request_id=row["request_id"],expected_request_digest=row["request_digest"],expected_active_model_identity=receipt["model_identity"]);link=hist.get("request",{}).get("linkage",{})
        if (call.get("receipt_id")!=row["receipt_id"] or call.get("receipt_digest")!=row["receipt_digest"] or call.get("output_digest")!=row["output_digest"] or hist.get("output_digest")!=row["output_digest"] or link.get("experiment_run_id")!=receipt.get("run_id") or link.get("arm")!=REPAIR_ARM or link.get("task_index")!=ti or link.get("protocol_digest")!=receipt.get("protocol_digest") or link.get("prompt_digest")!=row.get("prompt_digest") or link.get("target_task_digest")!=row.get("task_digest") or link.get("source_run_digest")!=source_receipt["run_digest"] or link.get("initial_receipt_id")!=row.get("initial_receipt_id") or link.get("initial_receipt_digest")!=row.get("initial_receipt_digest") or link.get("initial_output_digest")!=row.get("initial_output_digest") or link.get("feedback_digest")!=row.get("feedback_digest") or link.get("answer_keys_included") is not False or link.get("candidate_authority") is not False or link.get("resident_integration") is not False): raise ValueError("repair_historical_receipt_binding_invalid")
        repair_calls[ti]=hist;seen.add(key);base.answers(hist.get("output_text"))
    if seen!={(i,REPAIR_ARM) for i in range(len(fixtures))}: raise ValueError("repair_call_set_incomplete")
    initial_answers={};feedbacks={};final_answers={}
    for i,(root,plan,request,candidate) in enumerate(fixtures):
        prior_hist=source_calls[(i,"apply_rule_with_answer_check")];prior=base.answers(prior_hist.get("output_text"));fb=checker_feedback(plan=plan,request=request,candidate=candidate,initial_answers=prior,initial_output_digest=prior_hist["output_digest"]);raw=repair_prompt(request=request,candidate=candidate,initial_answers=prior,feedback=fb)
        row=receipt["calls"][i]; hist=repair_calls[i];link=hist.get("request",{}).get("linkage",{});call=read(repair_root/f"{i+1:02d}-{REPAIR_ARM}-task{i}-call.json")
        if (fb["feedback_digest"]!=row.get("feedback_digest") or fb["feedback_digest"]!=link.get("feedback_digest") or fb["feedback_digest"]!=prereg["protocol"]["source_refs"][i]["feedback_digest"] or source_receipt["run_digest"]!=row.get("source_run_digest") or prior_hist["receipt_id"]!=row.get("initial_receipt_id") or prior_hist["receipt_digest"]!=row.get("initial_receipt_digest") or prior_hist["output_digest"]!=row.get("initial_output_digest") or hashlib.sha256(raw).hexdigest()!=row.get("prompt_digest","").removeprefix("sha256:") or call.get("prompt_digest")!=row.get("prompt_digest")): raise ValueError("repair_feedback_reconstruction_invalid")
        initial_answers[i]=prior;feedbacks[i]=fb;final_answers[i]=base.answers(hist.get("output_text"))
    if receipt.get("model_identity")!=source_receipt.get("model_identity"): raise ValueError("repair_model_identity_mismatch")
    # All original and repair receipts are verified before scoring opens any target key.
    initial_score=base.score(fixture_roots=fixture_roots,run_root=source_root,workspace=workspace)
    task_rows=[];totals={"apply_verified_rule":{"correct":0,"copies":0},"apply_rule_with_answer_check":{"correct":0,"copies":0},"external_verifier_repair":{"correct":0,"copies":0}}
    for i,(root,plan,request,candidate) in enumerate(fixtures):
        keypath=root/"scoring-key"/"answer-key.json"
        if hashlib.sha256(keypath.read_bytes()).hexdigest()!=plan.get("private_key_file_sha256"): raise ValueError("repair_score_key_digest_invalid")
        keydata=read(keypath)
        if keydata.get("task_digest")!=plan.get("task_digest"): raise ValueError("repair_score_key_task_invalid")
        probes=keydata["probe_inputs"];expected=keydata["expected_probe_outputs"];vectors={"apply_verified_rule":base.answers(source_calls[(i,"apply_verified_rule")].get("output_text")),"apply_rule_with_answer_check":initial_answers[i],REPAIR_ARM:final_answers[i]};row={"task_index":i,"task_digest":plan["task_digest"],"scale":plan["probe_scale"],"checker_invalid_before":len(feedbacks[i]["invalid_positions"])}
        for arm,vec in vectors.items():
            correct=sum(a is not None and a==y for a,y in zip(vec,expected));copies=sum(a is not None and a==x for a,x in zip(vec,probes));totals[arm]["correct"]+=correct;totals[arm]["copies"]+=copies;row[arm+"_correct"]=correct;row[arm+"_copies"]=copies
        mod=candidate["prescriptive_rule"]["modulus"];invalid_after=[j+1 for j,(x,a) in enumerate(zip(probes,final_answers[i])) if a is None or not(0<=a<mod and (x-a)%mod==0)]
        initial_bad=set(feedbacks[i]["invalid_positions"]);final_bad=set(invalid_after);row.update({"checker_invalid_after":len(invalid_after),"invalid_fixed_count":len(initial_bad-final_bad),"invalid_persisted_count":len(initial_bad&final_bad),"newly_invalid_count":len(final_bad-initial_bad),"valid_answers_changed_count":sum(1 for j,(a,b) in enumerate(zip(initial_answers[i],final_answers[i]),1) if j not in initial_bad and a!=b)})
        task_rows.append(row)
    scored={"schema_version":"sentientos.modular_verifier_feedback_repair_score:v1","status":"source_and_repair_receipts_verified_then_keys_scored","source_run_digest":source_receipt["run_digest"],"source_score_digest":initial_score["score_digest"],"repair_run_digest":recorded,"repair_score_digest":None,"cohort_manifest_digest":cohort["manifest_digest"],"task_count":len(fixtures),"probe_count":12*len(fixtures),"totals":totals,"tasks":task_rows,"answer_keys_opened_after_all_receipts_verified":True,"candidate_authority":False,"resident_integration":False}
    scored["repair_score_digest"]=semantic_digest({k:v for k,v in scored.items() if k!="repair_score_digest"});target._write(repair_root/"combined-repair-score.json",scored)
    return {"status":scored["status"],"score_digest":scored["repair_score_digest"],"source_score_digest":initial_score["score_digest"],"repair_run_digest":recorded,"totals":totals,"task_outcomes":{"repair_better":sum(r[REPAIR_ARM+"_correct"]>r["apply_rule_with_answer_check_correct"] for r in task_rows),"tied":sum(r[REPAIR_ARM+"_correct"]==r["apply_rule_with_answer_check_correct"] for r in task_rows),"repair_worse":sum(r[REPAIR_ARM+"_correct"]<r["apply_rule_with_answer_check_correct"] for r in task_rows)},"invalid_fixed":sum(x["invalid_fixed_count"] for x in task_rows),"invalid_persisted":sum(x["invalid_persisted_count"] for x in task_rows),"newly_invalid":sum(x["newly_invalid_count"] for x in task_rows),"candidate_authority":False,"resident_integration":False}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="action",required=True)
    r=sub.add_parser("run");r.add_argument("--fixture-root",type=Path,action="append",required=True);r.add_argument("--source-run-root",type=Path,required=True);r.add_argument("--workspace",type=Path,required=True);r.add_argument("--manifest",type=Path,required=True);r.add_argument("--tokenizer",type=Path,required=True);r.add_argument("--model",type=Path,required=True);r.add_argument("--api-base",default="http://127.0.0.1:11434");r.add_argument("--gpu-layers",type=int,default=40);r.add_argument("--tokenizer-url");r.add_argument("--tokenizer-pid",type=int,required=True)
    s=sub.add_parser("score");s.add_argument("--fixture-root",type=Path,action="append",required=True);s.add_argument("--source-run-root",type=Path,required=True);s.add_argument("--repair-run-root",type=Path,required=True);s.add_argument("--workspace",type=Path,required=True)
    a=p.parse_args();result=run(fixture_roots=a.fixture_root,source_run_root=a.source_run_root,workspace=a.workspace,manifest=a.manifest,tokenizer=a.tokenizer,model=a.model,api_base=a.api_base,gpu_layers=a.gpu_layers,tokenizer_url=a.tokenizer_url,tokenizer_pid=a.tokenizer_pid) if a.action=="run" else score(fixture_roots=a.fixture_root,source_run_root=a.source_run_root,repair_run_root=a.repair_run_root,workspace=a.workspace);print(json.dumps(result,sort_keys=True))
