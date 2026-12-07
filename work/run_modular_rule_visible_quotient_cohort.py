"""Receipt-bound paired study: answer-level self-check vs visible quotient/remainder work."""
from __future__ import annotations
import argparse, hashlib, ipaddress, json, os, stat, sys, urllib.parse, urllib.request, uuid
from pathlib import Path
from typing import Any
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from work import experience_induction_target_evaluation as target

ARMS = ("apply_rule_with_answer_check", "apply_rule_with_visible_quotient")
FAMILY = "integer_modular_residue_classification"
OUTPUT_SCHEMAS = {
    "apply_rule_with_answer_check": target._OUTPUT_SCHEMA,
    "apply_rule_with_visible_quotient": {
        "type": "object",
        "properties": {
            "answers": {"type": "array", "minItems": 12, "maxItems": 12,
                "items": {"anyOf": [{"type": "integer"}, {"type": "null"}]}},
            "quotients": {"type": "array", "minItems": 12, "maxItems": 12,
                "items": {"type": "integer"}},
        },
        "required": ["answers", "quotients"],
        "additionalProperties": False,
    },
}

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
    modulus=candidate["prescriptive_rule"]["modulus"]
    common=("CURRENT TASK\n"+d["question"]+"\n\nVERIFIED SUPPORT EXAMPLES\n"+support+
        "\n\nPROBE INPUTS\n"+probes+"\n\nAn independent verifier established that each answer is x modulo "+str(modulus)+". Apply this verified rule separately to every probe. Do not abstain.")
    control=(common+"\n\nBefore returning each answer r, independently check it: there must be an integer q with x = q * "+str(modulus)+" + r, and 0 <= r < "+str(modulus)+". Check that (x - r) is divisible by "+str(modulus)+". Do not copy the input x as the answer unless it itself satisfies the remainder range and congruence. If a proposed answer fails either check, correct it before returning the vector. Return one integer answer per probe, in order; no explanation.")
    treatment=(common+"\n\nFor every probe x, compute both integers q and r such that x = q * "+str(modulus)+" + r and 0 <= r < "+str(modulus)+". Verify the equality and range before returning. The answer is r; do not copy x unless it satisfies the remainder range. Keep q and r aligned with each probe in the original order.")
    control_suffix='\n\nANSWER CONTRACT\nReturn exactly one JSON object of the form {"answers":[integer,...]} with exactly 12 integer answers and no other fields.'
    treatment_suffix='\n\nANSWER CONTRACT\nReturn exactly one JSON object of the form {"answers":[integer,...],"quotients":[integer,...]} with exactly 12 integer answers and 12 integer quotients in matching order, and no other fields.'
    return {ARMS[0]:(control+control_suffix).encode(),ARMS[1]:(treatment+treatment_suffix).encode()}

def _validate_matched_pairs(fixtures):
    if len(fixtures)<2 or len(fixtures)%2: raise ValueError("magnitude_cohort_task_count_invalid")
    groups={}
    for root,plan,request,candidate in fixtures:
        idx=plan.get("matched_pair_index"); pid=plan.get("matched_pair_id"); scale=plan.get("probe_scale")
        if type(idx)is not int or not 1<=idx<=12 or pid!=f"magnitude-pair-{idx:02d}" or scale not in {"low","high"}: raise ValueError("magnitude_pair_binding_invalid")
        d=request["task_descriptor"]; probes=d.get("probe_inputs",[])
        if scale=="low" and any(type(x)is not int or not 33<=x<=1000 for x in probes): raise ValueError("low_probe_range_invalid")
        if scale=="high" and any(type(x)is not int or not 100001<=x<=1000000 for x in probes): raise ValueError("high_probe_range_invalid")
        groups.setdefault(idx,[]).append((scale,plan,request,candidate))
    if not groups or not set(groups)<=set(range(1,13)): raise ValueError("magnitude_pair_roster_invalid")
    for idx,rows in groups.items():
        if len(rows)!=2 or {row[0] for row in rows}!={"low","high"}: raise ValueError("magnitude_pair_members_invalid")
        low,high=(next(row for row in rows if row[0]==scale) for scale in ("low","high"))
        if (low[1]["target_support_example_digest"]!=high[1]["target_support_example_digest"]
                or low[3]["prescriptive_rule"]!=high[3]["prescriptive_rule"]): raise ValueError("magnitude_pair_support_or_rule_mismatch")
    return True
def _cohort_manifest(fixtures):
    parents={row[0].parent for row in fixtures}
    if len(parents)!=1: raise ValueError("cohort_manifest_parent_mismatch")
    path=next(iter(parents))/"cohort-manifest.json"; manifest=read(path)
    body=dict(manifest); recorded=body.pop("manifest_digest",None)
    expected=[{"pair_index":f[1]["matched_pair_index"],"scale":f[1]["probe_scale"],"task_digest":f[1]["task_digest"],"support_digest":f[1]["target_support_example_digest"]} for f in fixtures]
    sortkey=lambda row:(row["pair_index"],row["scale"])
    selected={row["task_digest"] for row in expected}; actual=[{k:row[k] for k in ("pair_index","scale","task_digest","support_digest")} for row in manifest.get("rows",[]) if row["task_digest"] in selected]
    if (recorded!=digest(body) or manifest.get("status")!="matched_tasks_prepared_without_inference_or_key_access" or manifest.get("answer_keys_read") is not False or manifest.get("model_inference_performed") is not False or manifest.get("task_count")<len(fixtures) or sorted(actual,key=sortkey)!=sorted(expected,key=sortkey)):
        raise ValueError("cohort_manifest_binding_invalid")
    return manifest
def _source_hashes():
    repo=Path(__file__).resolve().parents[1]
    files=[Path(__file__),Path(target.__file__),repo/"work/audit_token_matched_representation_prompts.py",repo/"work/verified_support_rule_application.py",repo/"work/prepare_modular_residue_magnitude_cohort.py",repo/"sentientos/rootless_experimental_ollama_epistemic_session.py",repo/"sentientos/governed_local_model_invocation.py",repo/"sentientos/local_model_authority.py",repo/"sentientos/local_runtime_provisioning.py",repo/"sentientos/developmental_model_replacement_experiment.py"]
    return {p.resolve().relative_to(repo).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files}

def _tokenizer_identity(endpoint,pid):
    if endpoint is None or type(pid) is not int or pid<=0: raise ValueError("tokenizer_process_identity_required")
    parsed=urllib.parse.urlsplit(endpoint)
    if parsed.scheme!="http" or parsed.hostname!="127.0.0.1" or parsed.path!="/tokenize" or parsed.port is None or parsed.query or parsed.fragment: raise ValueError("tokenizer_endpoint_identity_invalid")
    proc=Path("/proc")/str(pid)
    if not proc.is_dir(): raise ValueError("tokenizer_process_missing")
    cmd=(proc/"cmdline").read_bytes(); argv=[x.decode("utf-8","replace") for x in cmd.split(bytes([0])) if x]
    def arg(name):
        try: return argv[argv.index(name)+1]
        except (ValueError,IndexError): return None
    if (arg("--host")!="127.0.0.1" or arg("--port")!=str(parsed.port) or arg("--n-gpu-layers")!="0" or arg("--threads")!="1" or not any("7ad9be1e446e3da0c149fdf55284c90be666d3e13c6e2581587853f4f9538073" in x for x in argv)):
        raise ValueError("tokenizer_process_configuration_invalid")
    executable=(proc/"exe").resolve(strict=True)
    return {"pid":pid,"endpoint":endpoint,"runtime":"Ollama-bundled-llama-server-v0.40.16","executable_sha256":hashlib.sha256(executable.read_bytes()).hexdigest(),"command_line_sha256":hashlib.sha256(cmd).hexdigest(),"model_sha256":"7ad9be1e446e3da0c149fdf55284c90be666d3e13c6e2581587853f4f9538073","host":"127.0.0.1","port":parsed.port,"gpu_layers":0,"cpu_threads":1}
def run(*,fixture_roots,workspace,manifest,tokenizer,model,api_base="http://127.0.0.1:11434",gpu_layers=40,tokenizer_url=None,tokenizer_pid=None):
    if len(fixture_roots)<2 or not 0<=gpu_layers<=128: raise ValueError("pair_roster_invalid")
    fixtures=[fixture(p) for p in fixture_roots]
    if len({f[1]["task_digest"] for f in fixtures})!=len(fixtures): raise ValueError("tasks_not_distinct")
    _validate_matched_pairs(fixtures)
    cohort_manifest=_cohort_manifest(fixtures)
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
    source_hashes=_source_hashes(); token_identity=_tokenizer_identity(tokenizer_url,tokenizer_pid); protocol={"schema_version":"sentientos.modular_rule_visible_quotient_cohort_protocol:v1","family":FAMILY,"comparison":"answer_level_self_check_x_visible_quotient_remainder","cohort_manifest_digest":cohort_manifest["manifest_digest"],"tasks":[{"task_digest":f[1]["task_digest"],"matched_pair_index":f[1]["matched_pair_index"],"matched_pair_id":f[1]["matched_pair_id"],"probe_scale":f[1]["probe_scale"],"support_digest":f[1]["target_support_example_digest"],"plan_digest":f[1]["plan_digest"],"request_sha256":hashlib.sha256((f[0]/"target-request"/"target-request.json").read_bytes()).hexdigest(),"candidate_digest":f[3]["candidate_digest"]} for f in fixtures],"calls_per_task":2,"tokenizer_backend":"llama.cpp_server_tokenize_endpoint" if tokenizer_url else "llama-tokenize_cli","tokenizer_identity":token_identity,"source_sha256":source_hashes,"output_schema_digests":{a:digest(OUTPUT_SCHEMAS[a]) for a in ARMS},"answer_key_read":False,"candidate_authority":False,"resident_integration":False}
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
        prereg={"schema_version":"sentientos.modular_rule_application_cohort_preregistration:v1","run_id":runid,"session_id":sid,"protocol":protocol,"protocol_digest":pd,"runtime_bundle":runtime,"runtime_bundle_digest":rd,"model_identity":identity,"model_manifest_digest":target._MANIFEST_DIGEST.removeprefix("sha256:"),"template_digest":target._TEMPLATE_DIGEST,"context_tokens":target._CONTEXT,"max_new_tokens":target._NEW_TOKENS,"temperature":0,"top_p":1,"seed":42,"gpu_layers":gpu_layers,"token_audits":audits,"planned_call_count":2*len(fixtures),"answer_key_read":False,"candidate_authority":False,"resident_integration":False}
        if token_identity!=_tokenizer_identity(tokenizer_url,tokenizer_pid): raise ValueError("tokenizer_identity_changed_during_preflight")
        pre=semantic_digest(prereg); target._write(runroot/"preregistration.json",{**prereg,"preregistration_digest":pre})
        target._write(runroot/"session-preregistration.json",{"schema_version":"sentientos.rootless_experimental_cognition_session_preregistration:v1","run_id":runid,"session_id":sid,"model_identity":identity,"execution_plan_digest":pre,"planned_call_count":2*len(fixtures),"answer_keys_read":False,"candidate_authority":False,"resident_integration":False})
        bound=session.bind_preregistration_digest(pre); target._write(runroot/"session-binding.json",{**bound,"runtime_bundle":runtime,"runtime_bundle_digest":rd})
        os.environ["SENTIENTOS_HERMES_BACKEND_SEED"]="42"; calls=[]; purpose=ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES[0]
        # Counterbalance order across the two tasks.

        for ti,eq in enumerate(frozen):
            pair_plan=fixtures[ti][1]; treatment_first=(pair_plan["probe_scale"]=="low")==bool(pair_plan["matched_pair_index"]%2)
            for arm in (tuple(reversed(ARMS)) if treatment_first else ARMS):
                raw=eq[arm]; digest_prompt="sha256:"+hashlib.sha256(raw).hexdigest(); n=len(calls)+1
                path=promptroot/f"task-{ti}-{arm}.txt"; path.write_bytes(raw); os.chmod(path,0o600)
                req=session.build_request(purpose=purpose,prompt=raw.decode(),caller="sentientos_modular_rule_visible_quotient_cohort",correlation_id="mod-rule-"+uuid.uuid4().hex[:18],lifecycle_phase="experimental_target_evaluation",expected_output_format="json",budget=LocalModelInvocationBudget(max_input_chars=70000,max_output_chars=8000,max_new_tokens=target._NEW_TOKENS,timeout_seconds=180,max_calls_per_correlation=1),structured_output_schema=OUTPUT_SCHEMAS[arm],upstream_evidence={"protocol_digest":pd,"task_digest":fixtures[ti][1]["task_digest"]},linkage={"experiment_run_id":runid,"sequence":n,"arm":arm,"task_index":ti,"protocol_digest":pd,"target_task_digest":fixtures[ti][1]["task_digest"],"prompt_digest":digest_prompt,"answer_keys_included":False,"candidate_authority":False,"resident_integration":False})
                result=session.invoke(req,persist=True,include_output_in_receipt=True)
                session.verify_persisted_invocation_receipt(result.receipt_id,result.receipt_digest,expected_request_id=req.request_id,expected_request_digest=req.request_digest,expected_active_model_identity=identity)
                row={"sequence":n,"task_index":ti,"arm":arm,"task_digest":fixtures[ti][1]["task_digest"],"prompt_digest":digest_prompt,"request_id":req.request_id,"request_digest":req.request_digest,"receipt_id":result.receipt_id,"receipt_digest":result.receipt_digest,"receipt_status":result.status,"output_digest":result.output_digest,"output_truncated":result.output_truncated,"fallback_occurred":result.fallback_occurred,"latency_ms":result.latency_ms}
                target._write(runroot/f"{n:02d}-{arm}-task{ti}-call.json",{**row,"receipt":result.to_dict(include_output=True)}); calls.append(row)
                if result.status!="admitted_completed" or result.output_truncated or result.fallback_occurred: break
            if len(calls)!=(ti+1)*2: break
        complete=len(calls)==2*len(fixtures) and all(c["receipt_status"]=="admitted_completed" and c["output_truncated"] is False and c["fallback_occurred"] is False for c in calls)
        body={"schema_version":"sentientos.modular_rule_application_cohort_run:v1","status":"all_planned_calls_completed" if complete else "incomplete_no_retry","run_id":runid,"preregistration_digest":pre,"protocol_digest":pd,"model_identity":identity,"calls":calls,"answer_key_read":False,"scoring_performed":False,"candidate_authority":False,"resident_integration":False,"run_directory":str(runroot)}
        rdig=semantic_digest(body); target._write(runroot/"run-receipt.json",{**body,"run_digest":rdig})
        return {"status":body["status"],"run_digest":rdig,"receipt_count":len(calls),"run_directory":str(runroot),"answer_key_read":False,"scoring_performed":False}
    finally: session.close()

def answers(text, *, arm=None):
    from sentientos.strict_json import strict_json_loads
    v=strict_json_loads(text) if isinstance(text,str) else None
    if not isinstance(v,dict): raise ValueError("answer_contract_invalid")
    if arm=="apply_rule_with_visible_quotient":
        if set(v)!={"answers","quotients"} or not isinstance(v["quotients"],list) or len(v["quotients"])!=12 or any(type(x)is not int for x in v["quotients"]): raise ValueError("visible_quotient_contract_invalid")
    elif set(v)!={"answers"}:
        raise ValueError("answer_contract_invalid")
    if not isinstance(v.get("answers"),list) or len(v["answers"])!=12 or any(x is not None and type(x)is not int for x in v["answers"]): raise ValueError("answer_contract_invalid")
    return v["answers"]

def score(*,fixture_roots,run_root,workspace):
    runroot=existing_private(run_root); fixtures=[fixture(p) for p in fixture_roots]; _validate_matched_pairs(fixtures); cohort_manifest=_cohort_manifest(fixtures)
    from sentientos.local_runtime_provisioning import semantic_digest
    from sentientos.rootless_experimental_local_model import EXPERIMENT_ROOT
    from sentientos.rootless_experimental_ollama_epistemic_session import verify_rootless_historical_invocation_receipt
    runroot.relative_to(EXPERIMENT_ROOT.resolve(strict=True)); receipt=read(runroot/"run-receipt.json"); body=dict(receipt); recorded=body.pop("run_digest",None)
    prereg=read(runroot/"preregistration.json"); prebody=dict(prereg); pre=prebody.pop("preregistration_digest",None)
    expected_tasks=[{"task_digest":f[1]["task_digest"],"matched_pair_index":f[1]["matched_pair_index"],"matched_pair_id":f[1]["matched_pair_id"],"probe_scale":f[1]["probe_scale"],"support_digest":f[1]["target_support_example_digest"],"plan_digest":f[1]["plan_digest"],"request_sha256":hashlib.sha256((f[0]/"target-request"/"target-request.json").read_bytes()).hexdigest(),"candidate_digest":f[3]["candidate_digest"]} for f in fixtures];
    if recorded!=semantic_digest(body) or receipt.get("status")!="all_planned_calls_completed" or len(receipt.get("calls",[]))!=2*len(fixtures) or receipt.get("answer_key_read") is not False or receipt.get("scoring_performed") is not False or pre!=semantic_digest(prebody) or pre!=receipt.get("preregistration_digest") or prereg.get("protocol_digest")!=receipt.get("protocol_digest") or prereg.get("protocol",{}).get("tasks")!=expected_tasks or prereg.get("protocol",{}).get("cohort_manifest_digest")!=cohort_manifest.get("manifest_digest") or prereg.get("protocol",{}).get("source_sha256")!=_source_hashes() or prereg.get("protocol",{}).get("output_schema_digests")!={a:digest(OUTPUT_SCHEMAS[a]) for a in ARMS}: raise ValueError("run_receipt_invalid")
    verified={}; seen=set()
    for n,row in enumerate(receipt["calls"],1):
        ti,arm=row.get("task_index"),row.get("arm"); key=(ti,arm)
        if (type(ti) is not int or ti<0 or ti>=len(fixtures) or arm not in ARMS or key in seen or row.get("sequence")!=n or row.get("task_digest")!=fixtures[ti][1]["task_digest"] or row.get("receipt_status")!="admitted_completed" or row.get("output_truncated") is not False or row.get("fallback_occurred") is not False): raise ValueError("call_roster_invalid")
        call=read(runroot/f"{n:02d}-{arm}-task{ti}-call.json")
        hist=verify_rootless_historical_invocation_receipt(cycle_root=runroot,receipt_id=row["receipt_id"],receipt_digest=row["receipt_digest"],expected_request_id=row["request_id"],expected_request_digest=row["request_digest"],expected_active_model_identity=receipt["model_identity"])
        link=hist.get("request",{}).get("linkage",{})
        if call.get("receipt_id")!=row["receipt_id"] or call.get("receipt_digest")!=row["receipt_digest"] or call.get("output_digest")!=row["output_digest"] or hist.get("output_digest")!=row["output_digest"] or hist.get("request",{}).get("structured_output_schema")!=OUTPUT_SCHEMAS[arm] or link.get("experiment_run_id")!=receipt.get("run_id") or link.get("arm")!=arm or link.get("task_index")!=ti or link.get("protocol_digest")!=receipt.get("protocol_digest") or link.get("prompt_digest")!=row.get("prompt_digest") or link.get("target_task_digest")!=row.get("task_digest") or link.get("answer_keys_included") is not False or link.get("candidate_authority") is not False or link.get("resident_integration") is not False: raise ValueError("historical_receipt_binding_invalid")
        verified[key]=hist; seen.add(key); answers(hist.get("output_text"),arm=arm)
    if seen!={(i,a) for i in range(len(fixtures)) for a in ARMS}: raise ValueError("incomplete_roster")
    summaries=[]
    for ti,(root,plan,request,candidate) in enumerate(fixtures):
        keypath=root/"scoring-key"/"answer-key.json"
        if hashlib.sha256(keypath.read_bytes()).hexdigest()!=plan.get("private_key_file_sha256"): raise ValueError("key_digest_invalid")
        keydata=read(keypath)
        if keydata.get("task_digest")!=plan.get("task_digest"): raise ValueError("key_task_invalid")
        expected=keydata["expected_probe_outputs"]; vectors={a:answers(verified[(ti,a)]["output_text"],arm=a) for a in ARMS}
        rows=[]
        for arm in ARMS:
            vec=vectors[arm]; rows.append({"arm":arm,"correct_count":sum(x is not None and x==y for x,y in zip(vec,expected)),"answered_count":sum(x is not None for x in vec),"abstained_count":sum(x is None for x in vec),"answer_digest":digest(vec)})
        summaries.append({"task_index":ti,"task_digest":plan["task_digest"],"arms":rows,"paired_same_answer_count":sum(x==y for x,y in zip(vectors[ARMS[0]],vectors[ARMS[1]])),"probe_count":12})
    scored={"schema_version":"sentientos.modular_rule_application_cohort_score:v1","status":"task_cohort_scored_after_historical_receipt_verification","run_digest":recorded,"tasks":summaries,"answer_keys_opened_after_all_receipts_verified":True,"candidate_authority":False,"resident_integration":False,"heldout_blocks_consumed":len(fixtures)}
    scored["score_digest"]=semantic_digest(scored); target._write(runroot/"score.json",scored)
    return {"status":scored["status"],"score_digest":scored["score_digest"],"tasks":[{"task_index":x["task_index"],"task_digest":x["task_digest"],"arms":[{k:v for k,v in arm.items() if k!="answer_digest"} for arm in x["arms"]],"paired_same_answer_count":x["paired_same_answer_count"]} for x in summaries],"candidate_authority":False,"resident_integration":False}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest="action",required=True)
    r=sub.add_parser("run"); r.add_argument("--fixture-root",type=Path,action="append",required=True); r.add_argument("--workspace",type=Path,required=True); r.add_argument("--manifest",type=Path,required=True); r.add_argument("--tokenizer",type=Path,required=True); r.add_argument("--model",type=Path,required=True); r.add_argument("--api-base",default="http://127.0.0.1:11434"); r.add_argument("--gpu-layers",type=int,default=40); r.add_argument("--tokenizer-url"); r.add_argument("--tokenizer-pid",type=int,required=True)
    s=sub.add_parser("score"); s.add_argument("--fixture-root",type=Path,action="append",required=True); s.add_argument("--run-root",type=Path,required=True); s.add_argument("--workspace",type=Path,required=True)
    a=p.parse_args()
    result=run(fixture_roots=a.fixture_root,workspace=a.workspace,manifest=a.manifest,tokenizer=a.tokenizer,model=a.model,api_base=a.api_base,gpu_layers=a.gpu_layers,tokenizer_url=a.tokenizer_url,tokenizer_pid=a.tokenizer_pid) if a.action=="run" else score(fixture_roots=a.fixture_root,run_root=a.run_root,workspace=a.workspace)
    print(json.dumps(result,sort_keys=True))
