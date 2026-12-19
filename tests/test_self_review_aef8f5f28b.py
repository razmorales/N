import unittest
from n_core.activity import visible

class TestVisibleEdgeCase(unittest.TestCase):
    def test_missing_status_key(self):
        # Tarea sin 'status' ni 'live' debe manejarse sin excepción
        task = {
            'id': 't1',
            # No 'status' key
            # No 'live' key
        }
        # La función debe devolver una tupla (state, detail, model) sin lanzar
        state, detail, model = visible(task)
        # Se espera que el estado caiga al valor por defecto de task['status'] que falta,
        # por lo que la función debería manejarlo y devolver None o una cadena vacía.
        # Verificamos que no sea una excepción y que los valores sean strings.
        self.assertIsInstance(state, str)
        self.assertIsInstance(detail, str)
        self.assertIsInstance(model, str)

if __name__ == '__main__':
    unittest.main()
