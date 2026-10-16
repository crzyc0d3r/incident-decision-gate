"""Behavioral tests for confidence association, safe execution and audit output."""
from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

from incident_gate.agent import run
from incident_gate.contracts import ACTIONS, Decision
from incident_gate.policy import authorize
from incident_gate.providers import FixtureProvider, JevProvider, request_body
from incident_gate.report import html_report


class IncidentGateTests(unittest.TestCase):
    def setUp(self):
        self.incidents = json.loads((Path(__file__).resolve().parents[1] / 'examples' / 'incidents.json').read_text())
        self.incident = deepcopy(self.incidents[0])
        self.response = deepcopy(self.incident['responses'][0])
        self.decision = Decision.parse(self.response)

    def test_payment_fixture_gathers_once_then_hands_off(self):
        result=run(self.incident,FixtureProvider(self.incident['responses']))
        self.assertEqual(result['status'],'human_review')
        self.assertEqual([event['authorized_action'] for event in result['audit']],['inspect_logs','request_human_review'])
        self.assertEqual(result['production_actions_sent'],0)

    def test_selected_probability_cannot_borrow_another_options_score(self):
        broken=deepcopy(self.response)
        probabilities=broken['answers']['next_action']['probabilities']
        del probabilities['page_team']
        probabilities['inspect_logs']=.99
        broken['answers']['next_action']['confidence']=.99
        result=run(self.incident,FixtureProvider([broken]))
        self.assertEqual(result['status'],'human_review')
        self.assertEqual(result['evidence'],[])
        self.assertNotIn('tool_result',result['audit'][0])
        self.assertIn('associated probability',result['audit'][0]['error'])

    def test_unrelated_top_level_confidence_does_not_change_gate(self):
        response=deepcopy(self.response)
        response['answers']['next_action']['confidence']=.99
        decision=Decision.parse(response)
        self.assertEqual(decision.action_probability,.62)
        self.assertEqual(authorize(decision,[],set()).action,'inspect_logs')

    def test_exact_threshold_boundaries(self):
        for p,action in ((.54999,'request_human_review'),(.55,'inspect_logs'),(.79999,'inspect_logs'),(.80,'stop')):
            with self.subTest(p=p):
                decision=replace(self.decision,next_action='stop',action_probability=p)
                self.assertEqual(authorize(decision,[],set()).action,action)

    def test_page_requires_trusted_customer_impact_and_confident_owner(self):
        decision=replace(self.decision,action_probability=.95)
        self.assertEqual(authorize(decision,[],set()).action,'check_service_health')
        self.assertEqual(authorize(decision,[{'customers_affected':'true'}],set()).action,'check_service_health')
        evidence=[{'customers_affected':True}]
        self.assertEqual(authorize(decision,evidence,set()).action,'page_team')
        self.assertEqual(authorize(replace(decision,owner_probability=.5),evidence,set()).action,'request_human_review')
        self.assertNotEqual(authorize(replace(decision,customers_affected=.2),evidence,set()).action,'page_team')

    def test_requested_human_handoff_overrides_high_action_probability(self):
        decision=replace(self.decision,action_probability=.99,human_takeover=.5)
        self.assertEqual(authorize(decision,[{'customers_affected':True}],set()).action,'request_human_review')

    def test_confirmed_impact_records_only_simulated_page(self):
        incident=deepcopy(self.incidents[2])
        result=run(incident,FixtureProvider(incident['responses']))
        self.assertEqual(result['status'],'simulated_page')
        self.assertEqual(result['audit'][-1]['tool_result'],{'simulated':True,'team':'payments','sent':False})
        self.assertEqual(result['production_actions_sent'],0)

    def test_recovered_service_stops(self):
        incident=deepcopy(self.incidents[1])
        result=run(incident,FixtureProvider(incident['responses']))
        self.assertEqual(result['status'],'completed')
        self.assertEqual(len(result['evidence']),2)

    def test_fixture_exhaustion_never_calls_network(self):
        with patch('incident_gate.providers.build_opener', side_effect=AssertionError('network forbidden')):
            result=run(self.incident,FixtureProvider([]))
        self.assertEqual(result['status'],'human_review')
        self.assertIn('live fallback is disabled',result['audit'][0]['error'])

    def test_invalid_probability_and_missing_answer_fail_closed(self):
        for bad in (None,True,'0.95',float('nan'),float('inf'),-.1,1.1):
            response=deepcopy(self.response)
            response['answers']['next_action']['probabilities']['page_team']=bad
            with self.subTest(bad=bad):
                result=run(self.incident,FixtureProvider([response]))
                self.assertEqual(result['status'],'human_review')
                self.assertEqual(result['evidence'],[])
        response=deepcopy(self.response)
        del response['answers']['human_takeover']
        self.assertEqual(run(self.incident,FixtureProvider([response]))['status'],'human_review')

    def test_loop_budget_and_repeat_read_termination(self):
        response=deepcopy(self.incidents[1]['responses'][0])
        result=run(self.incident,FixtureProvider([response]*10),max_steps=2)
        self.assertEqual(result['status'],'budget_exhausted')
        self.assertEqual(len(result['audit']),2)
        result=run(self.incident,FixtureProvider([response]*10),max_steps=10)
        self.assertEqual(result['status'],'human_review')
        self.assertEqual(len(result['evidence']),3)

    def test_report_escapes_alert_and_nested_tool_content(self):
        incident=deepcopy(self.incident)
        attack='<script>alert("x")</script>'
        incident['alert']=attack
        incident['tools']['inspect_logs']['summary']=attack
        result=run(incident,FixtureProvider(incident['responses']))
        html=html_report(result)
        self.assertNotIn(attack,html)
        self.assertIn('&lt;script&gt;',html)
        self.assertNotIn('<script>',html)

    def test_live_response_read_timeout_produces_audit_handoff(self):
        class TimeoutResponse:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self, maximum):
                raise TimeoutError('read timed out')
        class Opener:
            def open(self, request, timeout):
                return TimeoutResponse()
        with patch.dict(os.environ, {'TYPESAFE_API_KEY': 'synthetic-test-key'}):
            with patch('incident_gate.providers.build_opener', return_value=Opener()):
                result=run(self.incident,JevProvider())
        self.assertEqual(result['status'],'human_review')
        self.assertEqual(result['evidence'],[])
        self.assertNotIn('synthetic-test-key',json.dumps(result))
        self.assertIn('timed out',result['audit'][0]['error'])

    def test_live_request_uses_exact_six_question_names_and_types(self):
        payload=request_body({'alert':'synthetic','evidence':[]},'jev-latest')
        self.assertEqual(set(payload),{'model','state','questions'})
        self.assertEqual(set(payload['questions']),{'owner_team','severity','customers_affected','needs_evidence','human_takeover','next_action'})
        self.assertEqual(set(payload['questions']['next_action']['criteria']),set(ACTIONS))
        self.assertEqual(payload['questions']['customers_affected']['type'],'noul')


if __name__=='__main__':
    unittest.main()
