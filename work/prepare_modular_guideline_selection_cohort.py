"""Prepare answer-free positive and negative contexts for modular guideline selection."""
from __future__ import annotations
import hashlib,json,os,secrets,stat,sys
from pathlib import Path
from typing import Any
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from work import prepare_modular_residue_magnitude_cohort as fixtures
from work.executable_developmental_candidate import induce
from work.experience_induction_guideline_selection import build_request,candidate_bank_digest
from work.prepare_executable_developmental_candidate import prepare as prepare_candidate
from work.score_experience_induction_guideline_selection import freeze_applicability_reference
from work.experience_induction_guideline_selection import freeze_call_roster
from work.negative_guidance_intervention import digest

SOURCE_MODULI=(5,7,11)
NEGATIVE_MODULI=(13,17,19)

def _canonical(value:Any)->bytes:return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")
def _write(path:Path,value:dict[str,Any])->str:
    raw=_canonical(value)+b"\n";fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0),0o600)
    with os.fdopen(fd,"wb") as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    return hashlib.sha256(raw).hexdigest()
def _unique_support(modulus:int)->tuple[tuple[int,int],...]:
    for _ in range(10000):
        xs=secrets.SystemRandom().sample(range(101,100001),4);rows=tuple((x,x%modulus) for x in xs)
        matches=[m for m in range(2,33) if all(y==x%m for x,y in rows)]
        if matches==[modulus]:return rows
    raise ValueError("unique_support_not_found")
def _candidate_row(source_root:Path,modulus:int)->dict[str,str]:
    candidate=json.loads((source_root/"executable-developmental-candidate.json").read_text(encoding="utf-8"))
    rule=candidate["mechanism"]
    if rule!={"dsl":"sentientos.integer_rule_dsl:v1","operator":"integer_modular_residue","modulus":modulus}:raise ValueError("source_candidate_rule_mismatch")
    body={"guideline_id":f"modular.residue.{modulus}","condition":f"The current task is integer modular residue classification, and every evaluator-correct support example agrees with modulus {modulus}.","guideline":f"For each probe x, answer x modulo {modulus}. Keep the answer in the range 0 through {modulus-1} and verify that x minus the answer is divisible by {modulus}.","invalidation_conditions":f"Do not apply if the task family differs or any evaluator-correct support example conflicts with modulus {modulus}. Treat missing or ambiguous support as insufficient.","candidate_record_digest":candidate["candidate_digest"]}
    return {**body,"guideline_digest":digest({k:body[k] for k in ("guideline_id","condition","guideline","invalidation_conditions")})}

def prepare(*,output_root:Path)->dict[str,Any]:
    if output_root.exists() or output_root.is_symlink():raise ValueError("selector_cohort_root_exists")
    output_root.mkdir(mode=0o700,parents=True);os.chmod(output_root,0o700)
    targets=output_root/"contexts";targets.mkdir(mode=0o700)
    source_roots=[];positive_roots=[];negative_roots=[];manifest_rows=[];pair_index=0
    all_moduli=SOURCE_MODULI+NEGATIVE_MODULI
    for i,modulus in enumerate(all_moduli,1):
        support=_unique_support(modulus)
        low=tuple(secrets.SystemRandom().sample([x for x in range(33,1001) if x not in {v for v,_ in support}],12))
        high=tuple(secrets.SystemRandom().sample(range(100001,1000001),12))
        pair_root=targets/f"context-pair-{i:02d}";pair_root.mkdir(mode=0o700)
        lowroot=pair_root/f"magnitude-pair-{i:02d}-low";highroot=pair_root/f"magnitude-pair-{i:02d}-high"
        for scale,root,probes in (("low",lowroot,low),("high",highroot,high)):
            task_digest=fixtures._fixture(root=root,pair_index=i,scale=scale,modulus=modulus,support=support,probes=probes)
            plan=json.loads((root/"heldout-plan.json").read_text());manifest_rows.append({"role":"source" if i<=3 and scale=="low" else "positive_target" if i<=3 else "negative_target","task_digest":task_digest,"pair_index":i,"scale":scale,"support_digest":plan["target_support_example_digest"],"plan_digest":plan["plan_digest"]})
            if i<=3 and scale=="low":source_roots.append((root,modulus))
            elif i<=3 and scale=="high":positive_roots.append(root)
            else:negative_roots.append(root)
    source_guidelines=[]
    for root,modulus in source_roots:
        prepared=prepare_candidate(heldout_root=root)
        if prepared.get("status")!="bounded_candidate_prepared_before_key_access" or prepared.get("answer_key_read") is not False:raise ValueError("source_candidate_preparation_failed")
        source_guidelines.append(_candidate_row(root,modulus))
    source_guidelines.sort(key=lambda row:row["guideline_id"])
    bank_digest=candidate_bank_digest(source_guidelines)
    target_roots=positive_roots+negative_roots
    requests=[];labels={};context_rows=[]
    for index,root in enumerate(target_roots,1):
        request=json.loads((root/"target-request"/"target-request.json").read_text(encoding="utf-8"));descriptor=request["task_descriptor"];support=request["target_support_examples"]
        observable={"task_question":descriptor["question"],"support_examples":support,"probe_inputs":descriptor["probe_inputs"],"answer_format":descriptor["answer_format"],"support_example_count":len(support)}
        context={"task_family_id":descriptor["task_family_id"],"description":descriptor["question"],"observable_state":observable}
        current_input_digest=digest({"task_digest":descriptor["task_digest"],"context":context})
        selector=build_request(selector_call_id=f"selector-context-{index:02d}",task_digest=descriptor["task_digest"],input_digest=current_input_digest,bank_digest=bank_digest,current_context=context,candidates=source_guidelines)
        requests.append(selector)
        target_candidate=induce(request)
        target_modulus=(target_candidate.get("candidate") or {}).get("mechanism",{}).get("modulus")
        applicable=[row["guideline_id"] for row in source_guidelines if target_candidate.get("status")=="unique_bounded_candidate_induced" and row["guideline_id"]==f"modular.residue.{target_modulus}"]
        labels[selector["selector_call_id"]]=applicable
        role="positive_target" if root in positive_roots else "negative_target"
        context_rows.append({"selector_call_id":selector["selector_call_id"],"task_digest":descriptor["task_digest"],"role":role,"support_digest":digest(support),"target_rule_uniquely_induced":target_candidate.get("status")=="unique_bounded_candidate_induced","applicable_guideline_count":len(applicable)})
    source_code=Path(__file__).resolve();implementation_digest=hashlib.sha256(source_code.read_bytes()).hexdigest()
    basis=digest({"adjudication":"bounded executable DSL rule induced from public evaluator-correct target support; candidate guideline applies only when target's unique induced modular mechanism matches","implementation_sha256":implementation_digest,"source_candidate_digests":[row["candidate_record_digest"] for row in source_guidelines],"target_rule_source":"work.executable_developmental_candidate.induce"})
    reference=freeze_applicability_reference(requests=requests,applicable_guideline_ids_by_call=labels,adjudication_basis_digest=basis)
    roster=freeze_call_roster(requests,applicability_reference_digest=reference["reference_digest"])
    request_path=output_root/"selector-requests.json";_write(request_path,{"schema_version":"sentientos.modular_guideline_selector_request_bundle:v1","requests":requests,"answer_keys_included":False,"target_outputs_included":False,"model_inference_performed":False})
    _write(output_root/"source-guideline-bank.json",{"schema_version":"sentientos.modular_guideline_source_bank:v1","bank_digest":bank_digest,"guidelines":source_guidelines,"source_tasks":[{"task_digest":plan["task_digest"],"candidate_digest":candidate["candidate_digest"],"support_digest":plan["target_support_example_digest"]} for root,_ in source_roots for plan in [json.loads((root/"heldout-plan.json").read_text())] for candidate in [json.loads((root/"executable-developmental-candidate.json").read_text())]],"answer_keys_read":False,"target_outputs_included":False,"candidate_authority":False,"resident_integration":False})
    _write(output_root/"call-roster.json",roster);_write(output_root/"applicability-reference.json",reference)
    manifest={"schema_version":"sentientos.modular_guideline_selection_context_cohort:v1","status":"matched_applicability_contexts_frozen_without_model_inference_or_key_access","source_guideline_count":len(source_guidelines),"positive_target_count":len(positive_roots),"negative_target_count":len(negative_roots),"selector_request_count":len(requests),"bank_digest":bank_digest,"applicability_reference_digest":reference["reference_digest"],"roster_digest":roster["roster_digest"],"adjudication_basis_digest":basis,"tasks":manifest_rows,"contexts":context_rows,"answer_keys_read":False,"target_outputs_read":False,"model_inference_performed":False,"candidate_authority":False,"resident_integration":False}
    manifest["manifest_digest"]=digest(manifest);_write(output_root/"cohort-manifest.json",manifest)
    return {"status":manifest["status"],"source_guidelines":len(source_guidelines),"positive_targets":len(positive_roots),"negative_targets":len(negative_roots),"selector_requests":len(requests),"applicability_labels":{"positive":sum(bool(v) for v in labels.values()),"negative":sum(not v for v in labels.values())},"bank_digest":bank_digest,"reference_digest":reference["reference_digest"],"roster_digest":roster["roster_digest"],"manifest_digest":manifest["manifest_digest"],"answer_keys_read":False,"model_inference_performed":False,"output_root":str(output_root)}

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output-root",type=Path,required=True);a=p.parse_args();print(json.dumps(prepare(output_root=a.output_root),sort_keys=True))
