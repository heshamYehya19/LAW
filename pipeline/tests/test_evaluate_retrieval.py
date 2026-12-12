import unittest

from pipeline.evaluate_retrieval import evaluate, metrics


class EvaluationTests(unittest.TestCase):
    def test_metrics_do_not_reward_duplicate_results(self):
        result = metrics(['1', '1', '2'], ['1', '2'], 3)
        self.assertEqual(result['recall'], 1)
        self.assertAlmostEqual(result['precision'], 2 / 3)
        self.assertEqual(result['reciprocal_rank'], 1)
        self.assertLess(result['ndcg'], 1)

    def test_unreviewed_cases_have_no_fabricated_scores(self):
        cases = [{'id': 'a', 'question': 'example', 'reviewed': False, 'relevant_ids': ['1']},
                 {'id': 'b', 'question': 'no source', 'reviewed': True, 'no_evidence': True}]
        result = evaluate(cases, lambda q: ['1'] if q == 'example' else [], 'test', 'abc')
        self.assertEqual(result['judged_cases'], 0)
        self.assertIsNone(result['aggregate']['3'])
        self.assertEqual(result['no_evidence_empty_rate'], 1)

    def test_reviewed_results_are_scored(self):
        case = {'id': 'a', 'question': 'q', 'reviewed': True, 'relevant_ids': ['2']}
        result = evaluate([case], lambda _: ['1', '2'], 'test', 'abc')
        self.assertEqual(result['aggregate']['3']['recall'], 1)
        self.assertEqual(result['aggregate']['3']['reciprocal_rank'], 0.5)

    def test_scenario_group_cannot_leak_between_splits(self):
        cases = [{'id': 'a', 'question': 'q', 'group': 'scenario', 'split': 'train'},
                 {'id': 'b', 'question': 'q', 'group': 'scenario', 'split': 'test'}]
        with self.assertRaises(ValueError):
            evaluate(cases, lambda _: [], 'test', 'abc')

    def test_reviewed_labels_cannot_contradict_each_other(self):
        case = {'id': 'a', 'question': 'q', 'reviewed': True, 'no_evidence': True, 'relevant_ids': ['1']}
        with self.assertRaises(ValueError):
            evaluate([case], lambda _: [], 'test', 'abc')
