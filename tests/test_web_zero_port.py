import unittest
from unittest.mock import patch
from n_core.web import target
from n_core.router import Unavailable

class TestZeroPort(unittest.TestCase):
    def test_zero_port_rejected_before_dns(self):
        for url in ('https://example.com:0', 'http://example.com:0'):
            with patch('n_core.web.socket.getaddrinfo') as dns:
                with self.assertRaises(Unavailable):
                    target(url)
                self.assertFalse(dns.called, 'DNS should not be called for port 0')

if __name__ == '__main__':
    unittest.main()
