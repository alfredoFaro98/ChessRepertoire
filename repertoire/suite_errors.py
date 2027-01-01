"""Pagine di errore comuni della suite (400, 403, 404, 500...).

La versione .NET è in Apollo, ui-kit/dotnet/SuiteErrors.cs: testi e aspetto sono gli stessi.
Risponde solo a chi apre una pagina: le chiamate JavaScript ricevono la risposta originale.
"""
import logging
from html import escape

from django.conf import settings
from django.core.exceptions import PermissionDenied, SuspiciousOperation
from django.http import Http404, HttpResponse
from django.template.loader import get_template
from django.utils import timezone

logger = logging.getLogger('django.request')

MESSAGES = {
    400: ('Richiesta non valida',
          'I dati inviati non sono completi, oppure la pagina era aperta da troppo tempo. Torna indietro, ricaricala e riprova.'),
    401: ("Serve l'accesso",
          'Per aprire questa pagina devi prima entrare con il tuo account.'),
    403: ('Accesso non consentito',
          'Non puoi aprire questa pagina. Le app si aprono solo dal computer su cui sono installate e, dove ci sono gli account, ognuno vede le sue cose.'),
    404: ('Pagina non trovata',
          "L'indirizzo è sbagliato, oppure quello che cercavi è stato spostato o eliminato."),
    405: ('Azione non disponibile',
          'Questo indirizzo esiste, ma non si può aprire in questo modo.'),
    408: ('Tempo scaduto',
          'La richiesta ci ha messo troppo. Riprova.'),
    409: ('Dati cambiati nel frattempo',
          'Qualcosa è stato modificato mentre lavoravi. Ricarica la pagina e riprova.'),
    413: ('File troppo grande',
          'Il file supera la dimensione accettata. Scegline uno più piccolo.'),
    415: ('Formato non accettato',
          'Questo tipo di file non si può usare qui.'),
    429: ('Troppe richieste',
          'Aspetta qualche secondo e riprova.'),
    502: ('Servizio che non risponde',
          'Un servizio usato da questa app non ha risposto. Riprova tra poco.'),
    504: ('Servizio che non risponde',
          'Un servizio usato da questa app non ha risposto. Riprova tra poco.'),
    503: ('App non ancora pronta',
          'Si sta avviando, oppure il suo database non risponde. Aspetta qualche secondo e riprova.'),
    500: ('Qualcosa non ha funzionato',
          "L'errore è nell'app, non in quello che hai fatto. Riprova; se succede ancora, riavviala da Apollo."),
}
DEFAULT_CLIENT = ('Non è stato possibile aprire la pagina', 'Torna indietro e riprova.')
DEFAULT_SERVER = ('Qualcosa non ha funzionato',
                  "L'errore è nell'app, non in quello che hai fatto. Riprova; se succede ancora, riavviala da Apollo.")


def wants_page(request):
    return 'text/html' in request.headers.get('Accept', '')


def error_page(request, status, text='', error=None):
    title, message = MESSAGES.get(status) or (DEFAULT_SERVER if status >= 500 else DEFAULT_CLIENT)
    address = request.get_full_path()
    # Senza request non girano i context processor: la pagina si vede anche se il database non risponde.
    html = get_template('repertoire/error_page.html').render({
        'status': status, 'title': title, 'text': text or message, 'path': request.path,
        # Un indirizzo che comincia con due barre porterebbe a un altro sito.
        'retry': address if request.method == 'GET' and status not in (403, 404, 405) and not address.startswith('//') else '',
        'server_error': status >= 500, 'now': timezone.localtime() if settings.USE_TZ else timezone.now(),
        'error': f'{type(error).__name__}: {error}' if error is not None and settings.DEBUG else '',
    })
    response = HttpResponse(html, status=status)
    response['Cache-Control'] = 'no-store'
    return response


def csrf_failure(request, reason=''):
    return error_page(request, 403, 'La pagina era aperta da troppo tempo. Torna indietro, ricaricala e riprova.') if wants_page(request) \
        else HttpResponse(escape(reason), status=403, content_type='text/plain; charset=utf-8')


class SuiteErrorsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if response.status_code < 400 or getattr(response, 'streaming', False) or getattr(response, 'suite_error', False) or not wants_page(request):
            return response
        if not response.get('Content-Type', '').startswith('text/html'):
            return response
        content = response.content.decode(response.charset, 'replace').strip()
        if request.resolver_match is None and response.status_code == 404:
            content = ''  # Indirizzo inesistente: con DEBUG attivo Django elenca gli URL dell'app.
        elif '<' in content:
            return response
        page = error_page(request, response.status_code, content)
        page.cookies = response.cookies
        return page

    def process_exception(self, request, exception):
        if not wants_page(request):
            return None
        status = 404 if isinstance(exception, Http404) else 403 if isinstance(exception, PermissionDenied) else 400 if isinstance(exception, SuspiciousOperation) else 500
        if status == 500:
            logger.error('Errore non gestito su %s %s', request.method, request.path, exc_info=exception)
        response = error_page(request, status, error=exception if status == 500 else None)
        response.suite_error = True
        return response
