import unittest
from unittest.mock import patch
from n_core.web import target
from n_core.router import Unavailable

class TestWebInputs(unittest.TestCase):
    def test_invalid_ipv6(self):
        url='https://['
        with patch('n_core.web.socket.getaddrinfo') as dns:
            with self.assertRaises(Unavailable):
                target(url)
            self.assertFalse(dns.called)
    def test_invalid_hostname(self):
        url='https://'+chr(0xd800)+'.example'
        with patch('n_core.web.socket.getaddrinfo') as dns:
            with self.assertRaises(Unavailable):
                target(url)
            self.assertFalse(dns.called)

if __name__=='__main__':
    unittest.main()
