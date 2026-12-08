from django import template

from repertoire.thinking import QUESTION_GROUPS, QUICK_CHECKS


register = template.Library()


@register.inclusion_tag('repertoire/includes/thinking_modal.html')
def thinking_modal():
    return {'quick_checks': QUICK_CHECKS, 'question_groups': QUESTION_GROUPS}
