import unittest
from evaluate import percentile, task_body, TERMINAL

class HelpersTest(unittest.TestCase):
    def test_percentile(self):
        self.assertEqual(percentile([5,1,2,3,4],.95),5)
        self.assertIsNone(percentile([], .95))
    def test_task_limits(self):
        b=task_body('read heading')
        self.assertEqual(b['environment']['type'],'browser')
        self.assertEqual(b['limits']['max_cost_usd'],.15)
        self.assertEqual(b['limits']['max_runtime_seconds'],120)
    def test_terminal(self):
        self.assertNotIn('running',TERMINAL)
        self.assertIn('completed',TERMINAL)
