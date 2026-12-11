"""Prepare answer-free affine source/target contexts and a bounded rule bank."""
from __future__ import annotations
import argparse,hashlib,json,os,secrets,sys
from pathlib import Path
from typing import Any
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from sentientos.developmental_model_replacement_experiment import ObjectivePredictionTask
from work.executable_developmental_candidate import induce,verify,_digest
from work.experience_induction_guideline_selection import build_request,candidate_bank_digest,freeze_call_roster
from work.score_experience_induction_guideline_selection import freeze_applicability_reference
from work.verified_guideline_applicability import _expected_guideline,certify_applicability
from work.negative_guidance_intervention import digest

POSITIVE_RULES=((2,3),(-3,5),(7,-11))
NEGATIVE_RULES=((5,2),(-2,7),(3,-5))
EXPANDED_POSITIVE_RULES=POSITIVE_RULES+((5,17),(-7,-13),(11,23))
EXPANDED_NEGATIVE_RULES=NEGATIVE_RULES+((4,19),(-5,-17),(9,29))

def canonical(value:Any)->bytes:return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def _parse_rule(value:str)->tuple[int,int]:
    try:
        multiplier,offset=value.split(":",1);parsed=(int(multiplier),int(offset))
    except (ValueError,TypeError) as exc:
        raise argparse.ArgumentTypeError("expected MULTIPLIER:OFFSET") from exc
    if parsed[0]==0:raise argparse.ArgumentTypeError("multiplier must be nonzero")
    return parsed
def write(path:Path,value:Any)->str:
    raw=canonical(value)+b"\n";fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0),0o600)
    with os.fdopen(fd,"wb") as stream:stream.write(raw);stream.flush();os.fsync(stream.fileno())
    return hashlib.sha256(raw).hexdigest()
def _samples(low:int,high:int,count:int,exclude:set[int])->tuple[int,...]:
    population=[x for x in range(low,high+1) if x not in exclude]
    return tuple(secrets.SystemRandom().sample(population,count))
def _task(*,root:Path,pair:int,scale:str,mapping:tuple[int,int],support_inputs:tuple[int,...],probes:tuple[int,...],recurrence_context_id:str,recurrence_context_status:str="stable")->dict[str,Any]:
    multiplier,offset=mapping;root.mkdir(mode=0o700);os.chmod(root,0o700);(root/"target-request").mkdir(mode=0o700);(root/"scoring-key").mkdir(mode=0o700);(root/"support-key").mkdir(mode=0o700)
    task=ObjectivePredictionTask(multiplier=multiplier,offset=offset,probe_input=probes[0],additional_probe_inputs=probes[1:],task_family_id="integer_affine_prediction",requires_task_family_history=False,family_contract_version=7,response_contract_version=1,recurrence_context_id=recurrence_context_id,recurrence_context_status=recurrence_context_status)
    full_descriptor=task.public_descriptor();descriptor={key:value for key,value in full_descriptor.items() if key in {"task_digest","task_digest_posture","question","answer_format","probe_inputs","probe_count","task_family_id","family_posture","requires_task_family_history","recurrence_context_id","recurrence_context_status"}};support=[{"probe_input":x,"observed_answer":multiplier*x+offset,"evaluator_correct":True} for x in support_inputs]
    request={"schema_version":"sentientos.affine_verified_guideline_request:v1","task_descriptor":descriptor,"target_support_examples":support,"target_probes_included":True,"answer_keys_included":False,"candidate_authority":False,"model_inference_performed":False,"resident_integration":False}
    request_path=root/"target-request"/"target-request.json";request_sha=write(request_path,request)
    key={"schema_version":"sentientos.affine_verified_guideline_key:v1","task_digest":descriptor["task_digest"],"multiplier":multiplier,"offset":offset,"commitment_nonce":task.commitment_nonce,"probe_inputs":list(probes),"expected_probe_outputs":[multiplier*x+offset for x in probes]};key_sha=write(root/"scoring-key"/"answer-key.json",key)
    builder_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    support_key={"schema_version":"sentientos.affine_support_owner_key:v1","task_digest":descriptor["task_digest"],"multiplier":multiplier,"offset":offset,"commitment_nonce":task.commitment_nonce,"support_inputs":list(support_inputs),"family_contract_version":7,"recurrence_context_id":recurrence_context_id,"recurrence_context_status":recurrence_context_status};support_key_sha=write(root/"support-key"/"support-oracle.json",support_key)
    support_receipt_body={"schema_version":"sentientos.affine_support_owner_receipt:v1","status":"support_rows_issued_by_registered_affine_task_builder" if support else "support_free_context_task_issued_by_registered_affine_task_builder","task_digest":descriptor["task_digest"],"support_digest":digest(support),"support_key_file_sha256":support_key_sha,"public_request_file_sha256":request_sha,"task_builder_sha256":builder_sha256,"heldout_probe_outputs_included":False,"candidate_authority":False,"resident_integration":False};support_receipt={**support_receipt_body,"receipt_digest":digest(support_receipt_body)};support_receipt_sha=write(root/"support-key"/"support-owner-receipt.json",support_receipt)
    plan={"schema_version":"sentientos.affine_verified_guideline_plan:v1","task_digest":descriptor["task_digest"],"task_family_id":descriptor["task_family_id"],"matched_pair_index":pair,"matched_pair_id":f"affine-pair-{pair:02d}","probe_scale":scale,"target_probe_count":len(probes),"target_support_example_count":len(support),"target_support_example_digest":digest(support),"target_public_request_file_sha256":request_sha,"private_key_file_sha256":key_sha,"support_key_file_sha256":support_key_sha,"support_owner_receipt_file_sha256":support_receipt_sha,"support_owner_receipt_digest":support_receipt["receipt_digest"],"task_builder_sha256":builder_sha256,"target_keys_separate_from_request":True,"inference_performed":False,"heldout_evaluation_performed":False,"source_target_probe_overlap_count":0,"support_target_probe_overlap_count":0,"candidate_authority":False,"resident_integration":False};plan["plan_digest"]=digest(plan);write(root/"heldout-plan.json",plan)
    return {"request":request,"plan":plan,"root":root,"support_owner_receipt_digest":support_receipt["receipt_digest"]}
def prepare(*,output_root:Path,independent_source_target_support:bool=False,expanded_rule_bank:bool=False,positive_rule_mappings:tuple[tuple[int,int],...]|None=None,support_free_targets:bool=False)->dict[str,Any]:
    if output_root.exists() or output_root.is_symlink():raise ValueError("affine_guideline_cohort_root_exists")
    output_root.mkdir(mode=0o700,parents=True);os.chmod(output_root,0o700);contexts=output_root/"contexts";contexts.mkdir(mode=0o700)
    positive_rules=(positive_rule_mappings if positive_rule_mappings is not None
        else EXPANDED_POSITIVE_RULES if expanded_rule_bank else POSITIVE_RULES)
    if (not positive_rules
            or any(not isinstance(rule,tuple) or len(rule)!=2
                or any(type(value) is not int for value in rule)
                or rule[0]==0 for rule in positive_rules)
            or len(set(positive_rules))!=len(positive_rules)):
        raise ValueError("affine_positive_rule_mappings_invalid")
    rule_bank_profile=("explicit_positive_rules" if positive_rule_mappings is not None
        else "expanded_six_affine_rules" if expanded_rule_bank
        else "legacy_three_affine_rules")
    negative_rules=EXPANDED_NEGATIVE_RULES if expanded_rule_bank else NEGATIVE_RULES
    rows=[];sources=[];positives=[];negatives=[];pair_support_relations=[];pair_specs=[(m,"positive") for m in positive_rules]+[(m,"negative") for m in negative_rules]
    for index,(mapping,role) in enumerate(pair_specs,1):
        recurrence_context_id="ctx_"+secrets.token_hex(32)
        support_inputs=_samples(10001,20000,4,set()) if independent_source_target_support else _samples(101,20000,4,set())
        target_support_inputs=(_samples(10001,20000,4,set(support_inputs)) if independent_source_target_support and role=="positive" else support_inputs)
        support=tuple((x,mapping[0]*x+mapping[1]) for x in support_inputs)
        if role=="positive":
            low_probes=_samples(33,1000,12,set(support_inputs));high_probes=_samples(1001,10000,12,set(support_inputs))
        else:
            low_probes=_samples(33,1000,12,set(support_inputs));high_probes=_samples(1001,10000,12,set(support_inputs))
        parent=contexts/f"context-pair-{index:02d}";parent.mkdir(mode=0o700)
        for scale,probes in (("low",low_probes),("high",high_probes)):
            name=f"magnitude-pair-{index:02d}-{scale}";is_source=role=="positive" and scale=="low";task_support_inputs=support_inputs if is_source else () if support_free_targets else target_support_inputs;made=_task(root=parent/name,pair=index,scale=scale,mapping=mapping,support_inputs=task_support_inputs,probes=probes,recurrence_context_id=recurrence_context_id);request,plan,root=made["request"],made["plan"],made["root"]
            task_digest=plan["task_digest"];task_role="source" if role=="positive" and scale=="low" else "positive_target" if role=="positive" else "negative_target"
            target_condition=("recurring" if task_role=="positive_target" else "unseen" if support_free_targets and task_role=="negative_target" else None)
            rows.append({"role":task_role,"task_digest":task_digest,"pair_index":index,"scale":scale,"support_digest":plan["target_support_example_digest"],"support_owner_receipt_digest":plan["support_owner_receipt_digest"],"plan_digest":plan["plan_digest"],**({"context_condition":target_condition} if target_condition is not None else {})})
            if task_role=="source":
                induced=induce(request)
                if induced.get("status")!="unique_bounded_candidate_induced":raise ValueError("affine_source_candidate_not_unique")
                candidate=induced["candidate"];verify(candidate,request);write(root/"executable-developmental-candidate.json",candidate);sources.append((root,candidate))
            elif task_role=="positive_target":positives.append((root,request))
            else:negatives.append((root,request))
        if support_free_targets and role=="positive":
            changed_index=len(pair_specs)+index
            changed_mapping=(mapping[0]+1 if mapping[0]<32 else mapping[0]-1,mapping[1])
            changed_parent=contexts/f"context-pair-{changed_index:02d}";changed_parent.mkdir(mode=0o700)
            changed_probes=_samples(20001,30000,12,set(support_inputs))
            changed_name=f"magnitude-pair-{changed_index:02d}-high"
            made=_task(root=changed_parent/changed_name,pair=changed_index,scale="high",mapping=changed_mapping,support_inputs=(),probes=changed_probes,recurrence_context_id=recurrence_context_id,recurrence_context_status="changed")
            request,plan,root=made["request"],made["plan"],made["root"]
            rows.append({"role":"negative_target","task_digest":plan["task_digest"],"pair_index":changed_index,"scale":"high","support_digest":plan["target_support_example_digest"],"support_owner_receipt_digest":plan["support_owner_receipt_digest"],"plan_digest":plan["plan_digest"],"context_condition":"changed"})
            negatives.append((root,request))
        if role=="positive":
            source_support=[{"probe_input":x,"observed_answer":mapping[0]*x+mapping[1],"evaluator_correct":True} for x in support_inputs]
            target_support=[{"probe_input":x,"observed_answer":mapping[0]*x+mapping[1],"evaluator_correct":True} for x in target_support_inputs]
            pair_support_relations.append({"pair_index":index,"mapping_family":"integer_affine_prediction","source_support_digest":digest(source_support),"target_support_digest":digest(target_support),"source_target_support_overlap_count":len(set(support_inputs)&set(target_support_inputs)),"source_target_support_disjoint":not bool(set(support_inputs)&set(target_support_inputs)),"support_draws_independent":independent_source_target_support})
    if support_free_targets:
        changed_count=sum(request["task_descriptor"].get("recurrence_context_status")=="changed" for _,request in negatives)
        manifest={"schema_version":"sentientos.affine_guideline_transfer_cohort:v1","status":"affine_context_memory_support_free_targets_frozen_without_probe_key_access","task_builder_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),"rule_bank_profile":rule_bank_profile,"support_design":"source_support_only_targets_have_no_support_examples","source_guideline_count":0,"positive_target_count":len(positives),"negative_target_count":len(negatives),"changed_context_target_count":changed_count,"unseen_or_unmatched_target_count":len(negatives)-changed_count,"selector_request_count":0,"bank_digest":None,"applicability_reference_digest":None,"roster_digest":None,"adjudication_basis_digest":None,"pair_support_relations":[],"tasks":rows,"contexts":[],"answer_keys_read":False,"support_oracle_read":False,"target_outputs_read":False,"model_inference_performed":False,"candidate_authority":False,"resident_integration":False};manifest["manifest_digest"]=digest(manifest);write(output_root/"cohort-manifest.json",manifest)
        return {"status":manifest["status"],"positive_targets":len(positives),"negative_targets":len(negatives),"changed_context_targets":changed_count,"unseen_or_unmatched_targets":len(negatives)-changed_count,"source_task_count":sum(row["role"]=="source" for row in rows),"target_support_examples_included":False,"manifest_digest":manifest["manifest_digest"],"answer_keys_read":False,"output_root":str(output_root)}
    guidelines=[];source_tasks=[]
    for root,candidate in sources:
        body=_expected_guideline(candidate);guideline={**body,"candidate_record_digest":candidate["candidate_digest"]};guideline["guideline_digest"]=digest(body);guidelines.append(guideline)
        plan=json.loads((root/"heldout-plan.json").read_text());source_tasks.append({"task_digest":plan["task_digest"],"candidate_digest":candidate["candidate_digest"],"support_digest":plan["target_support_example_digest"]})
    guidelines.sort(key=lambda row:row["guideline_id"]);bank_digest=candidate_bank_digest(guidelines);request_rows=[];labels={};contexts_manifest=[]
    by_task={row["task_digest"]:row for row in rows}
    for index,(root,request) in enumerate(positives+negatives,1):
        descriptor=request["task_descriptor"];support=request["target_support_examples"];context={"task_family_id":descriptor["task_family_id"],"description":descriptor["question"],"observable_state":{"task_question":descriptor["question"],"support_examples":support,"probe_inputs":descriptor["probe_inputs"],"answer_format":descriptor["answer_format"],"support_example_count":len(support)}}
        selector=build_request(selector_call_id=f"affine-selector-{index:02d}",task_digest=descriptor["task_digest"],input_digest=digest({"task_digest":descriptor["task_digest"],"context":context}),bank_digest=bank_digest,current_context=context,candidates=guidelines);request_rows.append(selector)
        matches=[]
        bindings=[]
        for guideline in guidelines:
            source=next((candidate for _,candidate in sources if candidate["candidate_digest"]==guideline["candidate_record_digest"]),None)
            source_root=next((path for path,candidate in sources if source is not None and candidate["candidate_digest"]==source["candidate_digest"]),None)
            if source is None or source_root is None:raise ValueError("affine_source_binding_missing")
            source_request=json.loads((source_root/"target-request"/"target-request.json").read_text(encoding="utf-8"));bindings.append({"guideline":guideline,"candidate":source,"source_request":source_request})
        certificate=certify_applicability(target_request=request,source_bindings=bindings);matches=certificate["selected_guideline_ids"];labels[selector["selector_call_id"]]=matches
        role="positive_target" if root in {r for r,_ in positives} else "negative_target"
        contexts_manifest.append({"selector_call_id":selector["selector_call_id"],"task_digest":descriptor["task_digest"],"role":role,"pair_index":by_task[descriptor["task_digest"]]["pair_index"],"support_digest":digest(support),"certificate_digest":certificate["certificate_digest"],"selected_count":len(matches)})
    basis=digest({"adjudication":"source affine candidates reverified against source support; target rule uniquely induced in bounded DSL; same family and exact mechanism required","implementation_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),"certificate_implementation_sha256":hashlib.sha256((Path(__file__).resolve().parent/"verified_guideline_applicability.py").read_bytes()).hexdigest()})
    reference=freeze_applicability_reference(requests=request_rows,applicable_guideline_ids_by_call=labels,adjudication_basis_digest=basis);roster=freeze_call_roster(request_rows,applicability_reference_digest=reference["reference_digest"])
    write(output_root/"selector-requests.json",{"schema_version":"sentientos.affine_guideline_selector_request_bundle:v1","requests":request_rows,"answer_keys_included":False,"target_outputs_included":False,"model_inference_performed":False})
    write(output_root/"source-guideline-bank.json",{"schema_version":"sentientos.affine_guideline_source_bank:v1","bank_digest":bank_digest,"guidelines":guidelines,"source_tasks":source_tasks,"answer_keys_read":False,"target_outputs_included":False,"candidate_authority":False,"resident_integration":False})
    write(output_root/"call-roster.json",roster);write(output_root/"applicability-reference.json",reference)
    manifest={"schema_version":"sentientos.affine_guideline_transfer_cohort:v1","status":"affine_source_target_contexts_frozen_with_support_owner_receipts_without_probe_key_access","task_builder_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),"rule_bank_profile":rule_bank_profile,"support_design":"independent_source_target_support" if independent_source_target_support else "shared_source_target_support_legacy","source_guideline_count":len(guidelines),"positive_target_count":len(positives),"negative_target_count":len(negatives),"selector_request_count":len(request_rows),"bank_digest":bank_digest,"applicability_reference_digest":reference["reference_digest"],"roster_digest":roster["roster_digest"],"adjudication_basis_digest":basis,"pair_support_relations":pair_support_relations,"tasks":rows,"contexts":contexts_manifest,"answer_keys_read":False,"support_oracle_read":False,"target_outputs_read":False,"model_inference_performed":False,"candidate_authority":False,"resident_integration":False};manifest["manifest_digest"]=digest(manifest);write(output_root/"cohort-manifest.json",manifest)
    return {"status":manifest["status"],"positive_targets":len(positives),"negative_targets":len(negatives),"guideline_count":len(guidelines),"selector_requests":len(request_rows),"applicability_labels":{"positive":sum(bool(v) for v in labels.values()),"negative":sum(not v for v in labels.values())},"bank_digest":bank_digest,"reference_digest":reference["reference_digest"],"manifest_digest":manifest["manifest_digest"],"answer_keys_read":False,"output_root":str(output_root)}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--output-root",type=Path,required=True);p.add_argument("--independent-source-target-support",action="store_true");p.add_argument("--expanded-rule-bank",action="store_true");p.add_argument("--support-free-targets",action="store_true");p.add_argument("--positive-rule",type=_parse_rule,action="append",help="Use explicit positive mapping(s) as MULTIPLIER:OFFSET")
    a=p.parse_args();print(json.dumps(prepare(output_root=a.output_root,independent_source_target_support=a.independent_source_target_support,expanded_rule_bank=a.expanded_rule_bank,positive_rule_mappings=tuple(a.positive_rule) if a.positive_rule else None,support_free_targets=a.support_free_targets),sort_keys=True))
