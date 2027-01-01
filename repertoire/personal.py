"""Dati personali: ognuno vede e modifica soltanto i propri.

Il catalogo (aperture, linee, finali, puzzle e loro segnalazioni) è comune. È personale tutto il resto, in due modi:
- Owned: la riga intera è di una persona (tentativi, sessioni, errori, partite, tip...);
- Personal: l'oggetto è del catalogo ma ha progressi personali, in una tabella a parte. Nel codice si leggono e si
  scrivono come se fossero suoi campi (line.completamenti, puzzle.due_at): li aggiunge il manager, per chi sta usando l'app.
Chi sta usando l'app lo stabilisce AccessMiddleware. Senza nessuno (comandi, dati nati prima del login) il proprietario è vuoto.
"""
from contextlib import contextmanager
from contextvars import ContextVar

from django.core.exceptions import PermissionDenied
from django.db import models
from django.db.models import F, FilteredRelation, Q

_account = ContextVar('chesstrainer_account', default=None)


def current_account_id():
    return _account.get()


@contextmanager
def acting_as(account_id):
    token = _account.set(account_id)
    try:
        yield
    finally:
        _account.reset(token)


def mine(prefix=''):
    account_id = _account.get()
    return Q(**{prefix + 'owner__isnull': True}) if account_id is None else Q(**{prefix + 'owner': account_id})


class OwnedQuerySet(models.QuerySet):
    def bulk_create(self, objs, *args, **kwargs):
        objs = list(objs)
        for item in objs:
            item.owner_id = _account.get()
        return super().bulk_create(objs, *args, **kwargs)


class OwnedManager(models.Manager.from_queryset(OwnedQuerySet)):
    def get_queryset(self):
        return super().get_queryset().filter(mine())


class Owned(models.Model):
    owner = models.ForeignKey('repertoire.Account', null=True, blank=True, editable=False, on_delete=models.PROTECT, related_name='+')

    objects = OwnedManager()
    everyone = models.Manager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if self._state.adding:
            self.owner_id = _account.get()
        elif self.owner_id != _account.get():
            raise PermissionDenied('Questi dati appartengono a un altro utente.')
        super().save(*args, **kwargs)


class PersonalQuerySet(models.QuerySet):
    def attempted(self, **conditions):
        """Solo ciò che la persona ha già affrontato. Parte dai suoi progressi, che sono pochi rispetto al catalogo."""
        return self.filter(pk__in=self.model.progress_model().objects.filter(**conditions).values('item'))

    def update(self, **values):
        personal = {name: values.pop(name) for name in list(values) if name in self.model.PERSONAL}
        if not personal:
            return super().update(**values)
        ids = list(self.values_list('pk', flat=True))
        if values:
            super().update(**values)
        self.model.store_progress(ids, personal)
        return len(ids)

    def bulk_create(self, objs, *args, **kwargs):
        objs = super().bulk_create(objs, *args, **kwargs)
        for item in objs:
            if '_mine' in item.__dict__:
                item._store_mine(item.PERSONAL)
        return objs


class PersonalManager(models.Manager.from_queryset(PersonalQuerySet)):
    def get_queryset(self):
        # Le colonne di prima (old_*) hanno lo stesso nome nel database: non si leggono insieme ai progressi.
        return super().get_queryset().defer(*('old_' + name for name in self.model.PERSONAL)).annotate(
            mine=FilteredRelation('personal', condition=mine('personal__')),
        ).annotate(**{name: F('mine__' + name) for name in self.model.PERSONAL})


def personal_field(name, default):
    def read(self):
        values = self.__dict__.setdefault('_mine', {})
        if name not in values:
            row = None
            if self.pk and not self._state.adding:
                # Oggetti arrivati da un'altra tabella (attempt.puzzle): i progressi si leggono alla prima richiesta.
                row = self.progress_model().objects.filter(item_id=self.pk).values(*self.PERSONAL).first()
            for key, empty in self.PERSONAL.items():
                values.setdefault(key, row[key] if row else empty)
        return values[name]

    def write(self, value):
        self.__dict__.setdefault('_mine', {})[name] = default if value is None else value
    return property(read, write)


class Personal(models.Model):
    """Ogni modello indica in PERSONAL i progressi e il loro valore iniziale; la tabella ha related_name='personal'."""
    PERSONAL = {}

    objects = PersonalManager()

    class Meta:
        abstract = True

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        for name, default in cls.__dict__.get('PERSONAL', {}).items():
            setattr(cls, name, personal_field(name, default))

    @classmethod
    def progress_model(cls):
        return cls._meta.get_field('personal').related_model

    @classmethod
    def locked(cls, **lookup):
        """La riga bloccata fino alla fine della transazione, senza il collegamento ai progressi, riletti dopo il blocco."""
        return cls._base_manager.select_for_update().get(**lookup)

    @classmethod
    def store_progress(cls, ids, values):
        progress = cls.progress_model()
        for start in range(0, len(ids), 500):
            batch = ids[start:start + 500]
            rows = progress.objects.filter(item_id__in=batch)
            known = set(rows.values_list('item_id', flat=True))
            rows.update(**values)
            if any(value != cls.PERSONAL[name] for name, value in values.items()):
                progress.objects.bulk_create([progress(item_id=pk, **values) for pk in batch if pk not in known], batch_size=100)

    def _store_mine(self, names):
        values = self.__dict__.get('_mine', {})
        values = {name: values[name] for name in names if name in values}
        if values:
            self.store_progress([self.pk], values)

    def save(self, *args, **kwargs):
        fields = kwargs.get('update_fields')
        if fields is None:
            super().save(*args, **kwargs)
            self._store_mine(self.PERSONAL)
            return
        catalog = [name for name in fields if name not in self.PERSONAL]
        if catalog:
            super().save(*args, **{**kwargs, 'update_fields': catalog})
        self._store_mine([name for name in fields if name in self.PERSONAL])

    def refresh_from_db(self, using=None, fields=None, **kwargs):
        names = None if fields is None else [name for name in fields if name not in self.PERSONAL]
        if names is None or names:
            super().refresh_from_db(using=using, fields=names, **kwargs)
        self.__dict__.pop('_mine', None)
