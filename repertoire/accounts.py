"""Accesso con l'account di Apollo, come nelle altre app della suite (lì il file è SuiteAccounts.cs).

Utenti, password, livelli e abilitazioni stanno in Apollo. Qui ogni persona ha solo la riga di Account a cui appartengono
i suoi progressi, collegata con apollo_id. Gli utenti di Django sono un'altra cosa: /admin/ resta riservato al primo
livello e chiede in più il suo accesso.
"""
import json
import logging
import os
import re
import secrets
import threading
import time
import urllib.error
import urllib.request
from datetime import timedelta
from functools import wraps
from pathlib import Path
from urllib.parse import quote
from uuid import UUID, uuid4

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.db import connection, transaction
from django.http import HttpResponse, JsonResponse
from django.middleware.csrf import rotate_token
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.cache import patch_cache_control
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from .models import Account
from .personal import Owned, acting_as
from .remote_access import browser_apollo_url
from .suite_errors import error_page, wants_page

logger = logging.getLogger(__name__)
APP_ID = 'chess-repertoire'
MAX_FAILURES = 5
LOCK_TIME = timedelta(minutes=15)
CHECK_EVERY = 30
WAIT_SECONDS = 600
SESSION_KEY, STATE_KEY, WAITING_KEY = 'chesstrainer_account', 'apollo_accesso', 'apollo_attesa'
RENEW_SECONDS = 86400
OPEN_PATHS = {'/accedi', '/configura', '/collega', '/health', '/manifest.webmanifest', '/service-worker.js',
              '/account', '/utenti', '/apollo', '/account/apollo', '/account/collega', '/account/collega/mio', '/account/collega/nuovo'}
# Apollo riporta sempre a localhost: dal vecchio indirizzo ci si sposta prima di entrare, con le preferenze del browser (localhost.js).
OLD_HOST, NEW_ADDRESS = '127.0.0.1:5076', 'http://localhost:5076'
_dummy_hash = None
# Un accesso alla volta: niente utenti doppi e il limite dei tentativi vale anche con richieste contemporanee.
_gate = threading.Lock()


class AccountError(Exception):
    """Errore da mostrare così com'è."""


# --- Le domande ad Apollo -------------------------------------------------

class Apollo:
    """Parla con Apollo usando la chiave di quest'app, che Apollo crea al suo primo avvio."""
    def __init__(self):
        self.url = getattr(settings, 'APOLLO_URL', os.environ.get('APOLLO_URL', 'http://localhost:5050')).rstrip('/')
        self.internal_url = getattr(settings, 'APOLLO_INTERNAL_URL', os.environ.get('APOLLO_INTERNAL_URL', self.url)).rstrip('/')
        data = os.environ.get('LOCALAPPDATA') or os.environ.get('XDG_DATA_HOME') or Path.home() / '.local' / 'share'
        self.key_file = Path(os.environ.get('APOLLO_KEY_FILE') or Path(data) / 'Apollo' / 'accessi' / f'{APP_ID}.key')
        # Apollo è sullo stesso computer o sulla stessa rete: niente proxy.
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self._checks = {}

    def is_up(self):
        try:
            with self._opener.open(self.internal_url + '/api/accessi/stato', timeout=4):
                return True
        except OSError:
            return False

    def redeem(self, code):
        """L'identità dietro un codice, che vale una volta sola. None se il codice non è valido."""
        try:
            return self._send('codice', code=code)
        except (OSError, ValueError):
            return None

    def is_valid(self, session, apollo_id, is_admin):
        """Se l'accesso di Apollo vale ancora per questa app. Con Apollo spento chi è già dentro continua a lavorare."""
        now = time.monotonic()
        check = self._checks.get(session)
        if check is None or now - check[0] > CHECK_EVERY:
            try:
                reply = self._send('verifica', session=session)
                answer = (reply.get('id'), reply.get('isAdmin')) if reply.get('valid') else None
            except urllib.error.HTTPError as error:
                answer = (apollo_id, is_admin) if error.code >= 500 else None
            except (OSError, ValueError):
                logger.warning('Apollo non risponde: gli accessi già aperti restano validi.')
                answer = (apollo_id, is_admin)
            self._checks = {key: value for key, value in list(self._checks.items()) if now - value[0] < 3600}
            check = self._checks[session] = (now, answer)
        return check[1] == (apollo_id, is_admin)

    def forget(self, session):
        self._checks.pop(session, None)

    def _send(self, path, **body):
        # La chiave si rilegge ogni volta: Apollo può partire per la prima volta dopo quest'app.
        key = self.key_file.read_text(encoding='utf-8').strip() if self.key_file.exists() else ''
        if not key:
            logger.warning('Manca la chiave di Apollo: %s', self.key_file)
        request = urllib.request.Request(f'{self.internal_url}/api/accessi/{path}', data=json.dumps({'app': APP_ID, **body}).encode(),
                                         headers={'Content-Type': 'application/json', 'X-Apollo-Key': key})
        with self._opener.open(request, timeout=4) as response:
            return json.load(response)


apollo = Apollo()


# --- Ogni richiesta -------------------------------------------------------

def owned_models():
    from django.apps import apps
    return [model for model in apps.get_app_config('repertoire').get_models() if issubclass(model, Owned)]


def session_account(request):
    """L'account della sessione, se Apollo la considera ancora valida con lo stesso livello."""
    saved = request.session.get(SESSION_KEY)
    if not isinstance(saved, dict) or not saved.get('apollo'):
        return None
    if not apollo.is_valid(saved['session'], saved['apollo'], saved['admin']):
        return None
    return Account.objects.filter(pk=saved['id'], apollo_id=saved['apollo']).first()


class AccessMiddleware:
    """Ogni indirizzo richiede l'accesso, salvo OPEN_PATHS e i file statici; da qui dipende anche di chi sono i dati letti."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.account = None
        if not settings.CHESS_LOGIN:  # Solo nei test: vedi testing.py.
            return self.get_response(request)
        if request.get_host() == OLD_HOST and request.method == 'GET' and wants_page(request):
            return page(request, 'moved', address=NEW_ADDRESS + request.get_full_path())
        if request.path in OPEN_PATHS or request.path.startswith(settings.STATIC_URL):
            return self.get_response(request)
        account = session_account(request)
        if account is None:
            if request.method in ('GET', 'HEAD') and (request.path == '/' or wants_page(request)):
                back = request.get_full_path()
                return redirect('/accedi' + ('' if back == '/' else '?returnUrl=' + quote(back, safe='')))
            if wants_page(request):
                return redirect('/accedi')
            return JsonResponse({'ok': False, 'error': 'Accesso scaduto. Ricarica la pagina ed entra di nuovo.'}, status=401)
        if request.path.startswith('/admin/') and not account.is_admin:
            return error_page(request, 403)
        if time.time() - request.session.get('renewed', 0) > RENEW_SECONDS:
            request.session['renewed'] = time.time()  # Ogni giorno d'uso riparte il mese di validità.
        request.account = account
        with acting_as(account.pk):
            response = self.get_response(request)
        if not response.has_header('Cache-Control'):
            patch_cache_control(response, private=True, no_cache=True)
        return response


# --- Utenti ---------------------------------------------------------------

def free_name(accounts, own_id, name):
    """Il nome di Apollo, con un numero se qui lo usa già un'altra persona: serve solo a distinguere le righe."""
    used = {account.user_name.casefold() for account in accounts if account.pk != own_id}
    return next(candidate for candidate in (name if n == 1 else f'{name[:55]}-{n}' for n in range(1, len(accounts) + 2)) if candidate.casefold() not in used)


def create(who):
    """Un nuovo utente per questa identità di Apollo. Il primo in assoluto prende i dati nati prima del login."""
    with transaction.atomic():
        accounts = list(Account.objects.select_for_update())
        if not accounts and not who['isAdmin']:
            raise AccountError('La prima volta deve entrare un utente di primo livello.')
        account = Account.objects.create(apollo_id=UUID(who['id']), user_name=free_name(accounts, None, who['userName']), display_name=who['displayName'],
                                         password_hash='', is_admin=who['isAdmin'], stamp=uuid4().hex)
        if not accounts:
            for model in owned_models():
                model.everyone.filter(owner__isnull=True).update(owner=account)
    return account


def enter(request, account, who):
    """Allinea l'utente ad Apollo e apre l'accesso."""
    account.apollo_id, account.display_name, account.is_admin, account.is_active = UUID(who['id']), who['displayName'], who['isAdmin'], True
    account.user_name = free_name(list(Account.objects.all()), account.pk, who['userName'])
    account.password_hash, account.failed_count, account.locked_until, account.last_login = '', 0, None, timezone.now()
    account.save()
    apollo.forget(who['session'])
    request.session.flush()
    request.session[SESSION_KEY] = {'id': account.pk, 'apollo': who['id'], 'session': who['session'], 'admin': who['isAdmin']}
    request.session['renewed'] = time.time()
    rotate_token(request)


def link(user_name, password):
    """L'utente nato prima del collegamento, se la sua vecchia password è giusta."""
    global _dummy_hash
    _dummy_hash = _dummy_hash or make_password(uuid4().hex)
    account = next((item for item in Account.objects.filter(apollo_id__isnull=True) if item.user_name.casefold() == user_name.casefold()), None)
    # Anche con un nome inesistente si verifica un hash, così i tempi di risposta non rivelano gli account.
    valid = check_password(password, account.password_hash if account and account.password_hash else _dummy_hash)
    now = timezone.now()
    if account and not (account.locked_until and account.locked_until > now):
        if valid:
            return account
        account.failed_count += 1
        if account.failed_count >= MAX_FAILURES:
            account.failed_count, account.locked_until = 0, now + LOCK_TIME
        account.save(update_fields=['failed_count', 'locked_until'])
    raise AccountError('Nome utente o password non corretti. Dopo cinque tentativi errati bisogna aspettare 15 minuti.')


def old_admin(who):
    """L'amministratore di prima, che chi è di primo livello collega senza password: può averla dimenticata.
    Gli altri utenti vecchi no, perché i loro dati sono di qualcun altro; e nemmeno se gli amministratori sono più d'uno."""
    found = list(Account.objects.filter(apollo_id__isnull=True, is_admin=True)[:2]) if who['isAdmin'] else []
    return found[0] if len(found) == 1 else None


def local_address(url):
    return url if url.startswith('/') and url[1:2] not in ('/', '\\') and url.isprintable() and len(url) < 1000 else '/'


# --- Pagine ---------------------------------------------------------------

def page(request, name, status=200, **context):
    return render(request, f'repertoire/access/{name}.html', {'apollo_url': browser_apollo_url(request, apollo.url), 'error': request.GET.get('errore', ''), **context}, status=status)


def message(request, title, text, retry='', status=200):
    return page(request, 'message', status=status, title=title, text=text, retry=retry)


def waiting(request):
    """Chi è arrivato da Apollo e deve ancora dire se qui aveva già un utente."""
    saved = request.session.get(WAITING_KEY)
    return saved if isinstance(saved, dict) and saved.get('expires', 0) > time.time() else None


@require_GET
@never_cache
def login_page(request):
    back = local_address(request.GET.get('returnUrl', ''))
    if session_account(request):
        return redirect(back)
    if not apollo.is_up():
        return message(request, 'Apollo è spento', "L'accesso a ChessTrainer passa da Apollo, che ora non risponde. Avvialo e riprova.", '/accedi?returnUrl=' + quote(back, safe=''), 503)
    state = secrets.token_hex(16)
    request.session[STATE_KEY] = {'state': state, 'back': back}
    return redirect(f'{browser_apollo_url(request, apollo.url)}/entra?app={APP_ID}&state={state}')


@require_GET
@never_cache
def apollo_return(request):
    """Ritorno da Apollo. Il codice vale solo nel browser da cui è partito l'accesso."""
    saved, code = request.session.pop(STATE_KEY, None) or {}, request.GET.get('code', '')
    valid = re.fullmatch('[0-9a-f]{32}', request.GET.get('state', '')) and secrets.compare_digest(saved.get('state', ''), request.GET['state'])
    who = apollo.redeem(code) if valid and code else None
    if who is None:
        return message(request, 'Accesso non completato', 'È passato troppo tempo, oppure Apollo si è riavviato nel frattempo. Di solito basta riprovare.', '/accedi', 400)
    with _gate:
        account = Account.objects.filter(apollo_id=who['id']).first()
        # Con utenti già collegati e nessuno in sospeso non c'è niente da chiedere: si parte con dati vuoti.
        if account is None and Account.objects.exists() and not Account.objects.filter(apollo_id__isnull=True).exists():
            account = create(who)
        if account:
            enter(request, account, who)
            return redirect(saved['back'])
    request.session[WAITING_KEY] = {'who': who, 'back': saved['back'], 'expires': time.time() + WAIT_SECONDS}
    return redirect('/collega')


@require_GET
@never_cache
def link_page(request):
    """Solo la prima volta: a chi appartengono i dati nati prima del collegamento ad Apollo?"""
    saved = waiting(request)
    if saved is None:
        return redirect('/accedi')
    who = saved['who']
    if not Account.objects.exists():
        if not who['isAdmin']:
            return message(request, 'ChessTrainer non è ancora pronta', 'La prima volta deve entrare un utente di primo livello. Riprova dopo di lui.', status=403)
        return page(request, 'first', who=who)
    names = list(Account.objects.filter(apollo_id__isnull=True).values_list('user_name', flat=True))
    return page(request, 'link', old=old_admin(who), others=len(names) > 1, user_name=next((name for name in names if name.casefold() == who['userName'].casefold()), ''))


def form_action(action):
    """Esegue l'azione di un modulo di /collega e apre l'app."""
    @require_POST
    @never_cache
    @wraps(action)
    def view(request):
        saved = waiting(request)
        if saved is None:
            return redirect('/accedi')
        with _gate:
            try:
                account = Account.objects.filter(apollo_id=saved['who']['id']).first() or action(request, saved['who'])
                enter(request, account, saved['who'])
            except AccountError as error:
                return redirect('/collega?errore=' + quote(str(error)))
        return redirect(saved['back'])
    return view


@form_action
def link_account(request, who):
    return link(request.POST.get('userName', '').strip(), request.POST.get('password', ''))


@form_action
def link_own(request, who):
    account = old_admin(who)
    if account is None or request.POST.get('id') != str(account.pk):
        raise AccountError('Questo utente non si può più collegare così. Usa nome e password.')
    return account


@form_action
def start_empty(request, who):
    if Account.objects.exists() and 'conferma' not in request.POST:
        raise AccountError('Spunta la conferma per cominciare da zero.')
    return create(who)


# Password, utenti e uscita si gestiscono in Apollo.
@require_GET
def account_page(request):
    return redirect(browser_apollo_url(request, apollo.url) + '/account')


@require_GET
def users_page(request):
    return redirect(browser_apollo_url(request, apollo.url) + '/utenti')


@require_GET
def apollo_home(request):
    return redirect(browser_apollo_url(request, apollo.url))


@require_GET
def setup_page(request):
    return redirect('/accedi')


@require_GET
@never_cache
def health(request):
    try:
        connection.ensure_connection()
        Account.objects.exists()
    except Exception:  # Qualunque guasto del database vuol dire che l'app non è pronta.
        return HttpResponse('Database non disponibile.', status=503, content_type='text/plain; charset=utf-8')
    return JsonResponse({'status': 'ok', 'app': 'chesstrainer'})
