"""Shared reading styles and opt-out navigation controls for day-wise programmes."""

# Existing DyEO opts in explicitly; every new programme inherits the controls.
def enhanced_navigation(config):
    return config.get("enhancedNavigation", config["id"] != "dyeo") is True


def navigation_head(config):
    # Reading layout is shared even for programmes that opt out of navigation.
    stylesheet = '<link rel="stylesheet" href="/education/shared/assets/study-navigation.css">\n'
    if not enhanced_navigation(config):
        return stylesheet + '<script src="/education/shared/assets/study-assertion-rules.js" defer></script>\n'
    return stylesheet + '<script src="/education/shared/assets/study-navigation.js" defer></script>\n'


def back_to_top_button(config):
    if not enhanced_navigation(config):
        return ""
    return ('<button type="button" id="gg-back-to-top" class="gg-back-to-top" '
            'aria-label="Go to top" hidden><span aria-hidden="true">↑</span> Top</button>\n')


SIDEBAR_TOGGLE = (
    '<div class="gg-study-toolbar"><button type="button" id="gg-sidebar-toggle" '
    'class="gg-sidebar-toggle" aria-controls="gg-days-panel" aria-expanded="true" '
    'hidden>Hide study days</button></div>\n '
)
