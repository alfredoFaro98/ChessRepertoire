"""Root-scoped online PWA assets, also usable when Django static files are served separately."""
from pathlib import Path
from django.http import HttpResponse

ASSET_ROOT = Path(__file__).resolve().parent / 'static' / 'repertoire' / 'pwa'

def _asset(filename, content_type):
    response = HttpResponse((ASSET_ROOT / filename).read_bytes(), content_type=content_type)
    response['Cache-Control'] = 'no-cache'
    response['X-Content-Type-Options'] = 'nosniff'
    return response

def manifest(request):
    return _asset('manifest.webmanifest', 'application/manifest+json')

def service_worker(request):
    return _asset('service-worker.js', 'text/javascript; charset=utf-8')
