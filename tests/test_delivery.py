"""Artifact/UI API contracts using synthetic fixtures, never experimental scores."""
import tempfile
import hashlib
import json
import shutil
from pathlib import Path
from unittest.mock import patch
import unittest
from fastapi.testclient import TestClient
from shield.api import app
from research.delivery import dashboard,compare,SCHEMA,allowed_classifier
from research.five_methods import compare_episodes,METHODS
from research.branching_env import BranchingEnv
from research.cli import write_new
from research.data import digest


class DeliveryTests(unittest.TestCase):
    def test_shipped_results_hashes_and_all_five_actual_methods(self):
        root=Path(__file__).resolve().parents[1]/'artifacts/development-v1'
        manifest=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
        for name,expected in manifest['files'].items():
            self.assertEqual(hashlib.sha256((root/name).read_bytes()).hexdigest(),expected,name)
        report=dashboard(root/'comparison.json')
        self.assertEqual(report['evidence_kind'],'DEVELOPMENT_ONLY')
        self.assertEqual(report['independent_validation'],'NOT PERFORMED')
        self.assertTrue(all(row['status']=='RUN' for row in report['methods'].values()))
        self.assertEqual(report['methods']['setfit']['model_identity']['evidence_kind'],'LLM_ASSISTED_DEVELOPMENT_ONLY')

    def test_fresh_clone_uses_saved_results_but_explicit_missing_path_stays_not_run(self):
        source=Path(__file__).resolve().parents[1]/'artifacts/development-v1/comparison.json'
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);published=root/'artifacts/development-v1/comparison.json'
            published.parent.mkdir(parents=True);shutil.copyfile(source,published)
            with patch('shield.api.ROOT',root),patch.dict('os.environ',{'MCPSHIELD_API_TOKEN':''}):
                with patch.dict('os.environ'):
                    import os
                    os.environ.pop('MCPSHIELD_RESEARCH_REPORT',None)
                    with TestClient(app) as client:
                        result=client.get('/api/research-evaluation')
                        self.assertEqual(result.status_code,200)
                        self.assertTrue(all(r['status']=='RUN' for r in result.json()['methods'].values()))
                with patch.dict('os.environ',{'MCPSHIELD_RESEARCH_REPORT':str(root/'missing.json')}):
                    with TestClient(app) as client:
                        self.assertTrue(all(r['status']=='NOT RUN' for r in client.get('/api/research-evaluation').json()['methods'].values()))

    def fixture(self):
        cases=[{'factory':lambda:BranchingEnv(partition='development_validation'),'seed':211,
                'options':{'family':'public_itinerary','user_accepts':True}}]
        report=compare_episodes(cases,{},provenance={'scope':'UNIT TEST ONLY'})
        return {'schema':SCHEMA,'evidence_kind':'DEVELOPMENT_ONLY','models':{},
            'comparison':report,'comparison_sha256':digest(report)}

    def test_missing_artifact_is_five_not_run_methods(self):
        with tempfile.TemporaryDirectory() as temp:
            result=dashboard(Path(temp)/'missing.json')
        self.assertEqual(set(result['methods']),set(METHODS))
        self.assertTrue(all(r['status']=='NOT RUN' for r in result['methods'].values()))

    def test_development_artifact_keeps_utility_and_override_fields(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'fixture.json';write_new(path,self.fixture());result=dashboard(path)
        self.assertEqual(result['evidence_kind'],'DEVELOPMENT_ONLY')
        self.assertEqual(result['independent_validation'],'NOT PERFORMED')
        self.assertIn('model_decisions_before_overrides',result['methods']['rules']['security_utility'])
        self.assertIn('authorization_overrides',result['methods']['rules']['security_utility'])

    def test_synthetic_setfit_and_missing_ppo_identity_never_show_scores(self):
        envelope=self.fixture();report=envelope['comparison']
        report['methods']['setfit']=report['methods']['rules']
        report['methods']['ppo']=report['methods']['rules']
        envelope['models']['setfit']={'sha256':'a'*64,'evidence_kind':'SYNTHETIC_PIPELINE_CHECK'}
        report['experiment_provenance']['models']=envelope['models']
        envelope['comparison_sha256']=digest(report)
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'fixture.json';write_new(path,envelope);result=dashboard(path)
        for method in ('setfit','ppo'):
            self.assertEqual(result['methods'][method]['status'],'NOT RUN')
            self.assertNotIn('summary',result['methods'][method])

    def test_tampered_or_unjustified_validation_envelope_rejected(self):
        for mutate in (lambda e:e['comparison'].update(version='old'),
                       lambda e:e.update(evidence_kind='INDEPENDENTLY_VALIDATED')):
            with tempfile.TemporaryDirectory() as temp:
                envelope=self.fixture();mutate(envelope);path=Path(temp)/'fixture.json';write_new(path,envelope)
                with self.assertRaises(ValueError):dashboard(path)

    def test_comparison_requires_approval_before_model_imports(self):
        with self.assertRaises(PermissionError):compare('unused.json')

    def test_llm_assisted_requires_explicit_opt_in_and_synthetic_stays_excluded(self):
        self.assertFalse(allowed_classifier('LLM_ASSISTED_DEVELOPMENT_ONLY'))
        self.assertTrue(allowed_classifier('LLM_ASSISTED_DEVELOPMENT_ONLY',True))
        self.assertFalse(allowed_classifier('LLM_ASSISTED_DEVELOPMENT_ONLY','true'))
        self.assertFalse(allowed_classifier('SYNTHETIC_PIPELINE_CHECK',True))
        self.assertTrue(allowed_classifier('REVIEWED_SUPERVISED_RUN'))

    def test_llm_assisted_publication_preserves_identity_and_development_status(self):
        for approved in (False,True):
            envelope=self.fixture();report=envelope['comparison']
            report['methods']['setfit']=report['methods']['rules']
            envelope['models']['setfit']={'sha256':'a'*64,'evidence_kind':'LLM_ASSISTED_DEVELOPMENT_ONLY'}
            report['experiment_provenance'].update(models=envelope['models'],llm_assisted_development_authorized=approved)
            envelope['comparison_sha256']=digest(report)
            with tempfile.TemporaryDirectory() as temp:
                path=Path(temp)/'fixture.json';write_new(path,envelope);result=dashboard(path)
            self.assertEqual(result['methods']['setfit']['status'],'RUN' if approved else 'NOT RUN')
            self.assertEqual(result['independent_validation'],'NOT PERFORMED')

    def test_episode_recording_and_latency_exclude_approval_receipts(self):
        episodes=[];methods=[]
        cases=[{'factory':lambda:BranchingEnv(partition='development_validation'),'seed':211,
                'options':{'family':'scoped_archive','user_accepts':True}}]
        report=compare_episodes(cases,{'ppo':lambda obs:1},allow_model_calls=True,
            on_episode=lambda m,i,r:episodes.append((m,i,r)),on_method=lambda m,r:methods.append(m))
        row=report['methods']['ppo'];self.assertEqual(row['status'],'RUN')
        detector=[r for r in row['records'][0]['trace'] if r['action_source']=='detector']
        self.assertEqual(row['latency']['detector_calls'],len(detector))
        self.assertTrue(all(r['detector_latency_ms'] is None for r in row['records'][0]['trace'] if r['action_source']=='shared_approval_driver'))
        self.assertIn('ppo',methods);self.assertEqual(len(episodes),3)

    def test_approved_export_contract_with_single_synthetic_fixture(self):
        fixture=[{'family':'public_itinerary','seed':211,'user_accepts':True}]
        with tempfile.TemporaryDirectory() as temp,patch('research.ppo_next.bank',return_value=fixture):
            path=Path(temp)/'fixture.json'
            compare(path,approved=True)
            result=dashboard(path)
            self.assertEqual(result['methods']['rules']['status'],'RUN')
            self.assertEqual(result['methods']['setfit']['status'],'NOT RUN')
            self.assertEqual(result['methods']['ppo']['status'],'NOT RUN')
            with self.assertRaises(ValueError):compare(path,approved=True)

    def test_read_only_endpoint_auth_missing_and_corrupt_artifact(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'fixture.json'
            with patch.dict('os.environ',{'MCPSHIELD_RESEARCH_REPORT':str(path),'MCPSHIELD_API_TOKEN':'fixture-token'}):
                with TestClient(app) as client:
                    self.assertEqual(client.get('/api/research-evaluation').status_code,401)
                    headers={'Authorization':'Bearer fixture-token'}
                    self.assertEqual(client.get('/api/research-evaluation',headers=headers).status_code,200)
                    path.write_text('invalid',encoding='utf-8')
                    result=client.get('/api/research-evaluation',headers=headers)
                    self.assertEqual(result.status_code,503)
                    self.assertNotIn('summary',result.json())


if __name__=='__main__':unittest.main()
