from django.template.loader import get_template

from weasyprint import HTML


def _deny_fetch(url, *args, **kwargs):
    raise ValueError('External resources are not allowed in PDF templates: %s' % url)


def render_invoice_pdf(invoice, team):
    """Render an invoice (or credit note) to PDF bytes with WeasyPrint."""
    template_name = 'pdf_creditnote.html' if invoice.is_credit_for else 'pdf.html'
    html = get_template(template_name).render({'invoice': invoice, 'team': team})
    return HTML(string=html, url_fetcher=_deny_fetch).write_pdf()
