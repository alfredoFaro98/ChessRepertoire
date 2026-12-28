"""Expose the version recorded by the Git release tag."""
from functools import lru_cache
from pathlib import Path
from django.conf import settings

@lru_cache(maxsize=1)
def _version():
    return (Path(settings.BASE_DIR) / 'VERSION').read_text(encoding='ascii').strip()

def app_version(request):
    return {'app_version': _version()}
