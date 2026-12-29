from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def vnd(value):
    """Định dạng số tiền VNĐ có dấu chấm ngăn cách hàng nghìn: 10000000 -> 10.000.000."""
    if value is None or value == '':
        return '0'
    try:
        num = int(Decimal(str(value)).quantize(Decimal('1')))
    except (InvalidOperation, ValueError, TypeError):
        return value
    return f'{num:,}'.replace(',', '.')
