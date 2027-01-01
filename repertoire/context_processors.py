"""Expose the version recorded by the Git release tag."""
from functools import lru_cache
from pathlib import Path
from django.conf import settings

@lru_cache(maxsize=1)
def _version():
    return (Path(settings.BASE_DIR) / 'VERSION').read_text(encoding='ascii').strip()

def app_version(request):
    return {'app_version': _version()}

def account(request):
    """Chi sta usando l'app. Nel browser i salvataggi in attesa sono separati per persona: il primo account tiene le chiavi di prima."""
    current = getattr(request, 'account', None)
    if current is None:
        return {'account': None, 'storage_suffix': ''}
    from .models import Account
    first = not Account.objects.filter(pk__lt=current.pk).exists()
    return {'account': current, 'storage_suffix': '' if first else f':{current.pk}'}
