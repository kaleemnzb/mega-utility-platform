"""Opt-out shared navigation enhancements for configured day-wise programmes."""

# Keep the published DyEO reference byte-for-byte intact until its programme is
# explicitly opted in and regenerated. Every new programme inherits the feature.
def enhanced_navigation(config):
    return config.get("enhancedNavigation", config["id"] != "dyeo") is True


def navigation_head(config):
    if not enhanced_navigation(config):
        return ""
    return ('<link rel="stylesheet" href="/education/shared/assets/study-navigation.css">\n'
            '<script src="/education/shared/assets/study-navigation.js" defer></script>\n')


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
