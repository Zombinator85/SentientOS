"""Prepare matched low/high magnitude modular rule-application tasks."""
from __future__ import annotations
import hashlib, json, os, secrets, stat, sys
from pathlib import Path
from typing import Any
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sentientos.developmental_model_replacement_experiment import ModularResiduePredictionTask, MODULAR_RESIDUE_TASK_FAMILY
from work.verified_support_rule_application import _canonical,_digest,_private_directory,derive_candidate,verify_candidate

def _write(path:Path,value:dict[str,Any])->str:
    raw=_canonical(value)+b"\n"; fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0),0o600)
    with os.fdopen(fd,"wb") as stream: stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    return hashlib.sha256(raw).hexdigest()

def _make_task(*,modulus:int,support:tuple[tuple[int,int],...],probes:tuple[int,...]):
    return ModularResiduePredictionTask(modulus=modulus,training_examples=support,probe_inputs=probes)

def _fixture(*,root:Path,pair_index:int,scale:str,modulus:int,support:tuple[tuple[int,int],...],probes:tuple[int,...]):
    root.mkdir(mode=0o700); os.chmod(root,0o700); _private_directory(root)
    (root/"target-request").mkdir(mode=0o700); (root/"scoring-key").mkdir(mode=0o700)
    task=_make_task(modulus=modulus,support=support,probes=probes); descriptor=task.public_descriptor()
    support_rows=[{"probe_input":x,"observed_answer":y,"evaluator_correct":True} for x,y in support]
    request={"schema_version":"sentientos.modular_residue_rule_fixture_request:v1","task_descriptor":descriptor,"target_support_examples":support_rows,"target_probes_included":True,"answer_keys_included":False,"candidate_authority":False,"resident_integration":False,"model_inference_performed":False}
    reqpath=root/"target-request"/"target-request.json"; request_sha=_write(reqpath,request)
    candidate=derive_candidate(request); verify_candidate(candidate,request)
    _write(root/"support-rule-application-candidate.json",candidate)
    key={"schema_version":"sentientos.modular_residue_magnitude_key:v1","task_digest":descriptor["task_digest"],"modulus":modulus,"commitment_nonce":task.commitment_nonce,"probe_inputs":list(probes),"expected_probe_outputs":[x%modulus for x in probes]}
    key_sha=_write(root/"scoring-key"/"answer-key.json",key)
    plan={"schema_version":"sentientos.modular_residue_magnitude_plan:v1","task_digest":descriptor["task_digest"],"task_family_id":MODULAR_RESIDUE_TASK_FAMILY,"matched_pair_index":pair_index,"matched_pair_id":f"magnitude-pair-{pair_index:02d}","probe_scale":scale,"target_probe_count":len(probes),"target_support_example_count":len(support_rows),"target_support_example_digest":_digest(support_rows),"target_public_request_file_sha256":request_sha,"private_key_file_sha256":key_sha,"target_keys_separate_from_request":True,"target_request_exposed_to_candidate_induction":False,"source_target_probe_overlap_count":0,"support_target_probe_overlap_count":0,"inference_performed":False,"heldout_evaluation_performed":False,"candidate_authority":False,"resident_integration":False}
    _write(root/"heldout-plan.json",{**plan,"plan_digest":_digest(plan)})
    return descriptor["task_digest"]

def prepare(*,output_root:Path,pair_count:int=12)->dict[str,Any]:
    if output_root.exists() or output_root.is_symlink() or type(pair_count)is not int or not 2<=pair_count<=32: raise ValueError("magnitude_cohort_root_or_size_invalid")
    output_root.mkdir(mode=0o700,parents=True); os.chmod(output_root,0o700); _private_directory(output_root)
    rng=secrets.SystemRandom(); rows=[]; moduli=[]
    for pair_index in range(1,pair_count+1):
        # Four positive rows must uniquely identify the modulus in [2, 32].
        modulus=None; support=None
        for _ in range(5000):
            candidate_modulus=rng.randrange(2,33)
            values=rng.sample(range(101,100001),4)
            pairs=tuple((x,x%candidate_modulus) for x in values)
            matches=[m for m in range(2,33) if all(y==x%m for x,y in pairs)]
            if matches==[candidate_modulus]: modulus=candidate_modulus; support=pairs; break
        if modulus is None or support is None: raise ValueError("identifying_support_unavailable")
        low_values=[x for x in range(33,1001) if x not in {row[0] for row in support}]
        low=tuple(rng.sample(low_values,12)); high=tuple(rng.sample(range(100001,1000001),12))
        if pair_index%2:
            order=(("low",low),("high",high))
        else:
            order=(("high",high),("low",low))
        for scale,probes in order:
            name=f"magnitude-pair-{pair_index:02d}-{scale}"
            digest=_fixture(root=output_root/name,pair_index=pair_index,scale=scale,modulus=modulus,support=support,probes=probes)
            rows.append({"pair_index":pair_index,"scale":scale,"task_digest":digest,"support_digest":_digest([{"probe_input":x,"observed_answer":y,"evaluator_correct":True} for x,y in support])})
        moduli.append(modulus)
    if len({row["task_digest"] for row in rows})!=2*pair_count: raise ValueError("magnitude_task_commitment_collision")
    body={"schema_version":"sentientos.modular_residue_magnitude_cohort_manifest:v1","status":"matched_tasks_prepared_without_inference_or_key_access","pair_count":pair_count,"task_count":len(rows),"rows":rows,"unique_modulus_count":len(set(moduli)),"answer_keys_read":False,"model_inference_performed":False,"candidate_authority":False,"resident_integration":False}
    body["manifest_digest"]=_digest(body); _write(output_root/"cohort-manifest.json",body)
    return {"status":body["status"],"pair_count":pair_count,"task_count":len(rows),"unique_modulus_count":len(set(moduli)),"unique_task_digests":len({x["task_digest"] for x in rows}),"answer_keys_read":False,"model_inference_performed":False,"output_root":str(output_root)}

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--output-root",type=Path,required=True); p.add_argument("--pair-count",type=int,default=12); a=p.parse_args(); print(json.dumps(prepare(output_root=a.output_root,pair_count=a.pair_count),sort_keys=True))
