import socket
import time
import unittest
from urllib.parse import urlsplit
from unittest.mock import Mock, patch

from engine.egress_proxy import PublicEgressProxy, _ThreadingProxyServer, _ProxyHandler


class EgressProxyLifecycleTests(unittest.TestCase):
    def test_proxy_handlers_are_joined_on_server_close(self):
        self.assertFalse(_ThreadingProxyServer.daemon_threads)
        self.assertTrue(_ThreadingProxyServer.block_on_close)

    def test_shutdown_signals_handlers_without_mutating_handler_owned_sockets(self):
        server = _ThreadingProxyServer(("127.0.0.1", 0), _ProxyHandler)
        client = Mock()
        upstream = Mock()
        try:
            server.register_socket(client)
            server.register_socket(upstream)
            server.close_active_connections()
            self.assertTrue(server._shutdown_event.is_set())
            # The coordinator must not race handler-owned socket/file objects.
            client.shutdown.assert_not_called()
            upstream.shutdown.assert_not_called()
            client.close.assert_not_called()
            upstream.close.assert_not_called()
        finally:
            server.unregister_socket(client)
            server.unregister_socket(upstream)
            server.server_close()

    def test_context_exit_terminates_idle_connect_relay_threads(self):
        upstream, upstream_peer = socket.socketpair()
        proxy = PublicEgressProxy()
        client = None
        server = None
        elapsed = None

        with patch.object(
            _ProxyHandler,
            "_open_pinned",
            return_value=(urlsplit("https://example.com/"), "93.184.216.34", 443, upstream),
        ):
            proxy.__enter__()
            server = proxy._server
            try:
                client = socket.create_connection(server.server_address, timeout=2)
                client.settimeout(2)
                client.sendall(
                    b"CONNECT example.com:443 HTTP/1.1\r\n"
                    b"Host: example.com:443\r\n\r\n"
                )
                response = client.recv(1024)
                self.assertIn(b"200 Connection Established", response)

                deadline = time.monotonic() + 2
                active_count = 0
                while time.monotonic() < deadline:
                    with server._active_socket_lock:
                        active_count = len(server._active_sockets)
                    if active_count >= 2:
                        break
                    time.sleep(0.01)
                self.assertGreaterEqual(active_count, 2)

                started = time.monotonic()
                proxy.__exit__(None, None, None)
                elapsed = time.monotonic() - started
            finally:
                if proxy._server is not None:
                    proxy.__exit__(None, None, None)
                if client is not None:
                    client.close()
                upstream_peer.close()

        self.assertIsNotNone(server)
        self.assertIsNotNone(elapsed)
        self.assertLess(elapsed, 5.0, "Proxy context exit waited for an idle relay instead of stopping it")
        with server._active_socket_lock:
            self.assertEqual(server._active_sockets, set())


if __name__ == "__main__":
    unittest.main()
