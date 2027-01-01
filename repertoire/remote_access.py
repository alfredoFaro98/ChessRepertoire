"""Private Tailscale ingress. Forwarded headers alone never enable HTTPS or access."""
import ipaddress
import json
from urllib.parse import urlsplit


def load_configuration(path):
    if not path.exists():
        return {}
    value = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(value, dict):
        raise ValueError('La configurazione remota deve essere un oggetto JSON.')
    return value


def https_origin(value):
    if not value:
        return ''
    origin = urlsplit(value)
    if (origin.scheme != 'https' or not origin.hostname or origin.username or origin.password
            or origin.path not in ('', '/') or origin.query or origin.fragment):
        raise ValueError('L’indirizzo remoto deve essere un’origine HTTPS senza percorso.')
    _ = origin.port  # Valida anche la porta.
    return value.rstrip('/')


def matches_origin(host, origin):
    if not origin:
        return False
    try:
        expected, actual = urlsplit(origin), urlsplit('http://' + host)
        return (not actual.username and not actual.password and actual.path in ('', '/')
                and not actual.query and not actual.fragment and actual.hostname == expected.hostname
                and (actual.port or 443) == (expected.port or 443))
    except ValueError:
        return False


def is_loopback(address):
    try:
        parsed = ipaddress.ip_address(address)
        return parsed.is_loopback or bool(getattr(parsed, 'ipv4_mapped', None) and parsed.ipv4_mapped.is_loopback)
    except ValueError:
        return False


def browser_apollo_url(request, local_url):
    from django.conf import settings
    remote = getattr(settings, 'APOLLO_REMOTE_URL', '')
    return remote if remote and matches_origin(request.get_host(), getattr(settings, 'CHESS_REMOTE_ORIGIN', '')) else local_url


class TrustedProxyMiddleware:
    def __init__(self, get_response):
        from django.conf import settings
        self.get_response = get_response
        self.origin = getattr(settings, 'CHESS_REMOTE_ORIGIN', '')

    def __call__(self, request):
        from django.conf import settings
        from django.http import HttpResponseForbidden
        remote = matches_origin(request.META.get('HTTP_HOST', ''), self.origin)
        if remote:
            if not is_loopback(request.META.get('REMOTE_ADDR', '')) or not request.META.get('HTTP_TAILSCALE_USER_LOGIN', '').strip():
                return HttpResponseForbidden('Accesso disponibile tramite la rete Tailscale autorizzata.')
            request.META['wsgi.url_scheme'] = 'https'
            request.META['SERVER_PORT'] = str(urlsplit(self.origin).port or 443)
        response = self.get_response(request)
        if remote:
            for name in (settings.SESSION_COOKIE_NAME, settings.CSRF_COOKIE_NAME):
                if name in response.cookies:
                    response.cookies[name]['secure'] = True
        return response
