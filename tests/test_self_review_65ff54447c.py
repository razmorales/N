import unittest, time
from n_core.activity import recovered

class TestRecoveredMissingStatus(unittest.TestCase):
    def test_recovered_handles_tasks_without_status(self):
        job = {
            'id': 'job1',
            'status': 'Trabajando',
            'activity_seq': 0,
            'tasks': [
                {'id': 't1', 'live': {'seq': 1, 'state': 'En espera'}},
                {'id': 't2', 'live': {'seq': 2, 'state': 'En espera'}, 'status': 'Completada'}
            ]
        }
        # Should not raise and should return a job with updated statuses
        result = recovered(job)
        self.assertEqual(result['status'], 'Pausado')
        for task in result['tasks']:
            self.assertIn('status', task)
            if task.get('status') != 'Completada':
                self.assertEqual(task['status'], 'Pausada')

if __name__ == '__main__':
    unittest.main()