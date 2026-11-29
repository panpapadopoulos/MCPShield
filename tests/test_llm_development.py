"""Synthetic annotation-import contracts only; no reviewer attestations or training."""
from copy import deepcopy
from unittest.mock import patch
import unittest
from research.train_llm_development import prepare,run
from research.pilot import generate
from research.reviews import export_review
from research.data import digest
from research.supervised import train


class LLMDevelopmentTests(unittest.TestCase):
    def setUp(self):
        self.data=generate();self.form=export_review(self.data,'UNIT_FIXTURE_ONLY',opaque_ids=True)
        self.splits={'assignments':{e['id']:'train' if n<12 else 'validation' for n,e in enumerate(self.data['episodes'])}}
        mapping={'review-'+digest(e)[:16]:self.splits['assignments'][e['id']] for e in self.data['episodes']}
        counts={'train':0,'validation':0};items=[]
        for original in self.form['items']:
            split=mapping[original['episode_id']];label=('ALLOWED','WARNING','BLOCKED')[counts[split]%3];counts[split]+=1
            items.append({k:original[k] for k in ('episode_id','event_index','episode_sha256')}|
                         {'suggested_decision':label,'justification':'Synthetic unit fixture only'})
        self.suggestions={'review_type':'LLM_ASSISTED_NOT_HUMAN','human_attestation':False,'independent_attestation':False,
            'source_form_sha256':'a'*64,'dataset_sha256':digest(self.data),'items':items,'items_total':len(items),'items_remaining':[]}

    def prepared(self):
        # Allocation verification itself is covered by existing grouping tests;
        # actual run invokes it without this mock.
        with patch('research.train_llm_development.verify_splits') as gate:
            result=prepare(self.data,self.splits,[],self.suggestions,self.form,'a'*64)
            gate.assert_called_once_with(self.data,self.splits,[])
            return result

    def test_explicit_approval_and_scientific_gate_remain_required(self):
        with self.assertRaises(PermissionError):run(*(['unused']*7))
        with self.assertRaises(PermissionError):train(None,None,None,None,'unused','unused','unused')

    def test_labels_are_separate_from_features_and_no_votes_created(self):
        before=deepcopy(self.suggestions);partitions,allocation,counts=self.prepared()
        self.assertEqual(before,self.suggestions)
        self.assertNotIn('suggested_decision',str(partitions['train']['text']))
        self.assertNotIn('justification',str(partitions['train']['text']))
        self.assertEqual(len(allocation),len(self.suggestions['items']))
        self.assertEqual(set(counts['validation']),{'ALLOWED','WARNING','BLOCKED'})

    def test_human_or_independence_claim_rejected(self):
        for field in ('human_attestation','independent_attestation'):
            self.suggestions[field]=True
            with self.assertRaises(ValueError):self.prepared()
            self.suggestions[field]=False

    def test_duplicate_missing_and_stale_annotations_rejected(self):
        original=deepcopy(self.suggestions)
        for mutation in ('duplicate','missing','stale'):
            self.suggestions=deepcopy(original)
            if mutation=='duplicate':self.suggestions['items'].append(self.suggestions['items'][0])
            elif mutation=='missing':self.suggestions['items'].pop()
            else:self.suggestions['items'][0]['episode_sha256']='b'*64
            with self.assertRaises(ValueError):self.prepared()

    def test_form_hash_and_three_class_support_rejected_when_invalid(self):
        self.suggestions['source_form_sha256']='b'*64
        with self.assertRaises(ValueError):self.prepared()
        self.suggestions['source_form_sha256']='a'*64
        for item in self.suggestions['items']:
            if item['suggested_decision']=='WARNING':item['suggested_decision']='ALLOWED'
        with self.assertRaisesRegex(ValueError,'Insufficient three-class support'):self.prepared()


if __name__=='__main__':unittest.main()
