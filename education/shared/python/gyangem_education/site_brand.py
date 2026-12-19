"""Shared static GyanGem header branding."""

TAGLINE = "Learn with clarity. Work with smart tools."
STYLESHEET = '<link rel="stylesheet" href="/assets/site-brand.css">\n'


def tagline_markup():
    return f'<span class="brand-tag">{TAGLINE}</span>'


def compact_brand_markup():
    return '<span class="gg-brand-name">GyanGem<span>.com</span></span>' + tagline_markup()


def utility_brand_markup():
    return ('<a class="gg-utility-brand" href="/" aria-label="GyanGem.com home">'
            + compact_brand_markup() + '</a>')
