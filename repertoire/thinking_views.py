import json

from django import forms
from django.http import JsonResponse
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .models import ThinkingTip


class TipForm(forms.Form):
    text = forms.CharField(max_length=1000, strip=True, error_messages={
        'required': 'Scrivi un tip prima di salvarlo.',
        'max_length': 'Il tip può contenere al massimo 1000 caratteri.',
    })


def tip_payload(tip):
    return {'id': tip.pk, 'text': tip.text, 'url': reverse('thinking_tip', args=[tip.pk])}


def tip_text(request):
    try:
        data = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        return None, 'Richiesta non valida.'
    if not isinstance(data, dict) or not isinstance(data.get('text'), str):
        return None, 'Scrivi un tip prima di salvarlo.'
    form = TipForm(data)
    if not form.is_valid():
        return None, form.errors['text'][0]
    return form.cleaned_data['text'], None


@never_cache
@require_http_methods(['GET', 'POST'])
def tips(request):
    if request.method == 'GET':
        return JsonResponse({'ok': True, 'tips': [tip_payload(tip) for tip in ThinkingTip.objects.all()]})
    text, error = tip_text(request)
    if error:
        return JsonResponse({'ok': False, 'error': error}, status=400)
    tip = ThinkingTip.objects.create(text=text)
    return JsonResponse({'ok': True, 'tip': tip_payload(tip)}, status=201)


@require_http_methods(['POST', 'DELETE'])
def tip_detail(request, pk):
    tip = ThinkingTip.objects.filter(pk=pk).first()
    if tip is None:
        return JsonResponse({'ok': False, 'error': 'Questo tip non è più disponibile.'}, status=404)
    if request.method == 'DELETE':
        tip.delete()
        return JsonResponse({'ok': True})
    text, error = tip_text(request)
    if error:
        return JsonResponse({'ok': False, 'error': error}, status=400)
    tip.text = text
    tip.save(update_fields=['text', 'updated_at'])
    return JsonResponse({'ok': True, 'tip': tip_payload(tip)})
