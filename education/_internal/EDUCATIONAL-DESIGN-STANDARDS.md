# GyanGem educational typography standard

Use these typography tokens for all student-facing educational pages and study tools, including future subject sections and DyEO Days 2–70.

## Typography tokens

| Token | Standard size | Line height | Use |
|---|---:|---:|---|
| `--education-body-size` | 18px | 1.72 | Full study pages: explanations, definitions, lists, questions, answers, and revision content |
| `--education-table-size` | 16px | 1.55 | Tables and table cell content in full study pages |
| `--education-compact-body-size` | 16px | 1.75 | Narrow interactive dashboard reading panels |
| `--education-compact-table-size` | 15px | 1.55 | Tables inside compact dashboard reading panels |

The line-height tokens are `--education-body-line`, `--education-table-line`, `--education-compact-body-line`, and `--education-compact-table-line`. Declare the tokens on the page's `:root` and apply them only to educational reading regions.

## Application rules

- Paragraphs, definition text, lists, questions, options, answers, explanations, and revision points inherit the applicable reading-region body token.
- Table contents use the corresponding table token.
- Keep existing H1–H6 sizing and hierarchy. Do not scale navigation, buttons, badges, or other interface controls with reading-content styles.
- Wrap tables in a container with `max-width: 100%; overflow: auto` so larger text remains usable on narrow screens without forcing page-wide horizontal scrolling.
- Retain clear contrast and comfortable line spacing. Verify long cells and question options on mobile.
- For generated pages, update the shared generator and regenerate published static HTML; do not hand-edit generated HTML independently.
- Keep the compact dashboard scale distinct from full-page notes so content remains readable inside the dashboard layout while each view is roughly 2px larger than its previous body/table text.

## Current DyEO implementation

The static day-page generator applies the full-page tokens. The dashboard reading panel applies the compact tokens. Both use the same token names and preserve explicit sizes for interface controls.
