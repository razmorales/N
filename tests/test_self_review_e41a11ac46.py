import unittest
from n_core.activity import apply_event

class TestApplyEventMissingSeq(unittest.TestCase):
    def test_missing_seq_key(self):
        """Debe devolver False sin lanzar excepción si falta 'seq'"""
        job = {
            'id': 1,
            'tasks': [
                {'id': 10, 'live': {'seq': 5}, 'activity': []}
            ]
        }
        # Evento válido en job_id y task_id, pero sin 'seq'
        event = {
            'job_id': 1,
            'task_id': 10,
            'time': 1234567890,
            'state': 'Trabajando',
            'detail': 'Procesando',
            'model': 'gpt-4'
        }
        
        # Debe devolver False, no lanzar KeyError
        result = apply_event(job, event)
        self.assertFalse(result)
        
        # El estado del job no debe haber cambiado
        self.assertEqual(job['tasks'][0]['live']['seq'], 5)
        self.assertEqual(len(job['tasks'][0]['activity']), 0)

if __name__ == '__main__':
    unittest.main()