from django.conf import settings
from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, override_settings

from .remote_access import TrustedProxyMiddleware, browser_apollo_url, https_origin, matches_origin


@override_settings(CHESS_REMOTE_ORIGIN='https://apollo.example.ts.net:8450',
                   APOLLO_REMOTE_URL='https://apollo.example.ts.net',
                   ALLOWED_HOSTS=['localhost', '127.0.0.1', '[::1]', 'testserver', 'apollo.example.ts.net'])
class RemoteAccessTests(SimpleTestCase):
    def request(self, host='apollo.example.ts.net:8450', ip='127.0.0.1', identity=True):
        headers = {'HTTP_HOST': host, 'REMOTE_ADDR': ip, 'HTTP_X_FORWARDED_PROTO': 'https'}
        if identity:
            headers['HTTP_TAILSCALE_USER_LOGIN'] = 'person@example.com'
        return RequestFactory().get('/accedi', **headers)

    def test_browser_url_uses_only_the_configured_remote_origin(self):
        for host in ('localhost:5076', '127.0.0.1:5076', '[::1]:5076', 'testserver', 'apollo.example.ts.net:9999'):
            self.assertEqual(browser_apollo_url(self.request(host), 'http://localhost:5050'), 'http://localhost:5050')
        self.assertEqual(browser_apollo_url(self.request(), 'http://localhost:5050'), 'https://apollo.example.ts.net')

    def test_only_the_local_authenticated_proxy_marks_https_and_secure_cookies(self):
        def answer(request):
            self.assertTrue(request.is_secure())
            response = HttpResponse('ok')
            response.set_cookie(settings.SESSION_COOKIE_NAME, 'session')
            response.set_cookie(settings.CSRF_COOKIE_NAME, 'csrf')
            return response
        for ip in ('127.0.0.1', '::1', '::ffff:127.0.0.1'):
            request = self.request(ip=ip)
            response = TrustedProxyMiddleware(answer)(request)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.cookies[settings.SESSION_COOKIE_NAME]['secure'])
            self.assertTrue(response.cookies[settings.CSRF_COOKIE_NAME]['secure'])
            self.assertEqual(request.META['SERVER_PORT'], '8450')

    def test_forged_remote_headers_or_missing_tailscale_identity_are_refused(self):
        def no_request(_):
            self.fail('La richiesta non deve arrivare all’app.')
        middleware = TrustedProxyMiddleware(no_request)
        self.assertEqual(middleware(self.request(ip='192.168.1.50')).status_code, 403)
        self.assertEqual(middleware(self.request(identity=False)).status_code, 403)

    def test_local_http_remains_local_even_with_forwarded_proto_header(self):
        request = self.request(host='localhost:5076', identity=False)
        response = TrustedProxyMiddleware(lambda request: HttpResponse(str(request.is_secure())))(request)
        self.assertEqual(response.content, b'False')

    def test_origin_validation_rejects_non_https_and_embedded_redirects(self):
        for value in ('http://apollo.example.ts.net', 'https://user:pass@apollo.example.ts.net',
                      'https://apollo.example.ts.net/path', 'https://apollo.example.ts.net?next=other'):
            with self.assertRaises(ValueError):
                https_origin(value)
        self.assertEqual(https_origin('https://apollo.example.ts.net/'), 'https://apollo.example.ts.net')
        self.assertFalse(matches_origin('user@apollo.example.ts.net:8450', 'https://apollo.example.ts.net:8450'))
