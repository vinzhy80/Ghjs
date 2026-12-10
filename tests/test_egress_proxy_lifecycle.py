import socket
import unittest
from unittest.mock import Mock

from engine.egress_proxy import _ThreadingProxyServer, _ProxyHandler


class EgressProxyLifecycleTests(unittest.TestCase):
    def test_proxy_handlers_are_joined_on_server_close(self):
        self.assertFalse(_ThreadingProxyServer.daemon_threads)
        self.assertTrue(_ThreadingProxyServer.block_on_close)

    def test_shutdown_closes_registered_client_and_upstream_sockets(self):
        server = _ThreadingProxyServer(("127.0.0.1", 0), _ProxyHandler)
        client = Mock()
        upstream = Mock()
        try:
            server.register_socket(client)
            server.register_socket(upstream)
            server.close_active_connections()
            client.shutdown.assert_called_once_with(socket.SHUT_RDWR)
            upstream.shutdown.assert_called_once_with(socket.SHUT_RDWR)
            client.close.assert_called_once()
            upstream.close.assert_called_once()
        finally:
            server.server_close()


if __name__ == "__main__":
    unittest.main()
