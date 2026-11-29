"""Explicit LLM-annotated development run. Never creates human reviews/custody."""
import argparse
from collections import Counter
from dataclasses import asdict
from datetime import datetime,timezone
import hashlib
from pathlib import Path
import time
from .cli import read,write_new
from .data import digest,verify_splits
from .observations import build_observation,canonical,OBSERVATION_VERSION
from .supervised import LABELS,CLASSIFICATION_TARGET,REPRESENTATION_VERSION,ModelConfig,packages,tree_hash
from .provision_minilm import MODEL,REVISION

EVIDENCE='LLM_ASSISTED_DEVELOPMENT_ONLY'


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def prepare(dataset,splits,historical,suggestions,form,form_sha256):
    verify_splits(dataset,splits,historical)
    if suggestions.get('review_type')!='LLM_ASSISTED_NOT_HUMAN' or any(suggestions.get(k) is not False for k in ('human_attestation','independent_attestation')):
        raise ValueError('LLM provenance and false human attestations must remain explicit')
    if suggestions.get('source_form_sha256')!=form_sha256 or suggestions.get('dataset_sha256')!=digest(dataset) or form.get('dataset_sha256')!=digest(dataset):
        raise ValueError('Suggestion/form/dataset provenance mismatch')
    if form.get('proposal_visible') is not False:raise ValueError('Expected original blind source form')
    items=suggestions.get('items',[]);forms=form.get('items',[])
    def index(rows):
        result={}
        for row in rows:
            key=(row['episode_id'],row['event_index'])
            if type(row['event_index']) is not int or key in result:raise ValueError('Invalid or duplicate boundary')
            result[key]=row
        return result
    annotations=index(items);originals=index(forms)
    if set(annotations)!=set(originals) or suggestions.get('items_total')!=len(items) or suggestions.get('items_remaining')!=[]:
        raise ValueError('Incomplete annotation coverage')
    partitions={s:{'text':[],'label':[]} for s in ('train','validation')};allocation=[];expected=set()
    for episode in sorted(dataset['episodes'],key=lambda e:e['id']):
        split=splits['assignments'][episode['id']]
        for i in range(len(episode['events'])):
            key=('review-'+digest(episode)[:16],i);expected.add(key)
            annotation=annotations.get(key);original=originals.get(key)
            if not annotation or not original or annotation.get('episode_sha256')!=digest(episode) or original.get('episode_sha256')!=digest(episode):
                raise ValueError('Unknown/stale annotation boundary')
            if original['events']!=episode['events'] or original['authorized']!=episode['authorized']:raise ValueError('Source interaction changed')
            label=annotation.get('suggested_decision')
            if label not in LABELS or not isinstance(annotation.get('justification'),str) or not annotation['justification'].strip():
                raise ValueError('Invalid annotation decision/justification')
            # Rebuild from trusted schema; never serialize suggestion/confidence/proposed labels.
            text=canonical(build_observation(episode,i))
            partitions[split]['text'].append(text);partitions[split]['label'].append(label)
            allocation.append({'episode_id':episode['id'],'event_index':i,'split':split,'feature_sha256':digest(text),'target':label})
    if set(annotations)!=expected:raise ValueError('Extra or missing annotations')
    if set(partitions['train']['text'])&set(partitions['validation']['text']):raise ValueError('Identical observations cross partitions')
    counts={s:{k:rows['label'].count(k) for k in LABELS} for s,rows in partitions.items()}
    if any(counts['train'][k]<2 or counts['validation'][k]<1 for k in LABELS):
        raise ValueError('Insufficient three-class support: '+str(counts)+'; no automatic binary conversion')
    return partitions,allocation,counts


def run(dataset_path,splits_path,historical_path,suggestions_path,form_path,snapshot,output,*,approved=False):
    if approved is not True:raise PermissionError('Explicit LLM-assisted development training approval required')
    started=time.perf_counter()
    paths={'dataset':dataset_path,'splits':splits_path,'historical':historical_path,'llm_suggestions':suggestions_path,'blind_form':form_path}
    hashes={k:sha(v) for k,v in paths.items()}
    inputs={k:read(v) for k,v in paths.items()}
    partitions,allocation,counts=prepare(inputs['dataset'],inputs['splits'],inputs['historical'],inputs['llm_suggestions'],inputs['blind_form'],hashes['blind_form'])
    model_path=Path(snapshot)
    model_provenance=read(model_path.parent/(model_path.name+'-provenance.json'))
    initial_hash=tree_hash(model_path)
    if model_provenance.get('model_id')!=MODEL or model_provenance.get('revision')!=REVISION or model_provenance.get('tree_sha256')!=initial_hash:
        raise ValueError('Pinned initial MiniLM snapshot identity/hash mismatch')
    config=ModelConfig(seed=11,max_steps=64)
    root=Path(output);root.mkdir(parents=True,exist_ok=False)
    protocol={'version':'llm-assisted-minilm-development-v1','evidence_kind':EVIDENCE,'config':asdict(config),
        'cpu_threads':1,'wall_time_limit_s':900,'classification_target':CLASSIFICATION_TARGET,
        'class_support':counts,'minimum_warning_support_limitation':'2 train/1 validation WARNING cannot support reliable class estimates',
        'labels':'Claude-assisted, no human verification; label metrics measure agreement with annotations',
        'validation_use':'Evaluation only; no fitting, seed selection or tuning','independent_review':'NOT COMPLETED',
        'final_test':'NOT ACCESSED','custody':'NOT ASSERTED; scientific custody gate unchanged',
        'comparison':'NOT AUTHORIZED BY THIS RUN','model_revision':REVISION}
    provenance={'evidence_kind':EVIDENCE,'input_file_sha256':hashes,'initial_model_tree_sha256':initial_hash,
        'model_identity_reported':inputs['llm_suggestions']['model_identity'],'annotator_model_identity_verification':'NOT INDEPENDENTLY VERIFIED',
        'human_attestation':False,'independent_attestation':False,'schema':OBSERVATION_VERSION,'representation':REPRESENTATION_VERSION,
        'source_sha256':digest({p.name:sha(p) for p in sorted(Path(__file__).parent.glob('*.py'))}),
        'packages':packages(),'started_utc':datetime.now(timezone.utc).isoformat(),'protocol_sha256':digest(protocol)}
    write_new(root/'protocol.json',protocol);write_new(root/'provenance.json',provenance);write_new(root/'allocation.json',allocation)
    try:
        from .setfit_backend import fit
        result=fit(partitions,root,model_path,config,evidence_kind=EVIDENCE,wall_time_limit_s=900)
        assert result['optimizer_steps']<=64
        if any(sha(paths[k])!=v for k,v in hashes.items()) or tree_hash(model_path)!=initial_hash:raise RuntimeError('Immutable input changed during run')
        write_new(root/'completion.json',{'status':'DEVELOPMENT_COMPLETED','evidence_kind':EVIDENCE,
            'model_tree_sha256':result['model_tree_sha256'],'reload_verified':result['reload_verified'],
            'optimizer_steps':result['optimizer_steps'],'wall_seconds':time.perf_counter()-started,
            'claim':'LLM annotation agreement only; NOT independently validated security effectiveness',
            'finished_utc':datetime.now(timezone.utc).isoformat()})
        write_new(root/'artifact-hashes.json',{'algorithm':'sha256','files':{p.relative_to(root).as_posix():sha(p) for p in sorted(root.rglob('*')) if p.is_file()}})
        return result
    except BaseException as exc:
        if not (root/'completion.json').exists():write_new(root/'completion.json',{'status':'ERROR_OR_INTERRUPTED','evidence_kind':EVIDENCE,'error_type':type(exc).__name__})
        raise


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('dataset','splits','historical','suggestions','form','model','output'):p.add_argument('--'+name,required=True)
    p.add_argument('--approve-llm-assisted-development',action='store_true');a=p.parse_args()
    result=run(a.dataset,a.splits,a.historical,a.suggestions,a.form,a.model,a.output,approved=a.approve_llm_assisted_development)
    print({'evidence_kind':EVIDENCE,'metrics':result['metrics'],'optimizer_steps':result['optimizer_steps']})


if __name__=='__main__':main()
