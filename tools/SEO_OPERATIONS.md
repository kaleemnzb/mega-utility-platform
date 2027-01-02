# GyanGem SEO operations

This repository's public HTML is the source of truth. The sitemap generator
includes canonical, crawlable, published pages; excludes redirects, drafts,
noindex and duplicate aliases; preserves the existing exclusion of the three
linked legal pages; and checks for broken internal links and orphan pages.
It does not manufacture last-modified dates, request indexing, or transmit
visitor data. The utility catalogue has a crawlable static view generated
from the existing JavaScript data. Day-based publication requires the active
programme and the publishedDays gate (including the Telugu language gate).

## One-time Pages activation

1. Merge the reviewed PR. Confirm the SEO PR check and build pass.
2. In repository Settings > Pages > Build and deployment, choose **GitHub
   Actions** as Source. Keep the existing custom domain, HTTPS setting and
   Search Console verification tag. Do not add a separate starter workflow.
3. In Actions, select **Sitemap, SEO checks and Pages deployment**, run it
   on main, and verify the successful deployment. If there is a build or
   deployment failure, investigate before retrying; the previous deployed
   artifact remains available. The owner can revert to the previous branch
   source if necessary.
4. Check https://www.gyangem.com/sitemap.xml and the Search Console sitemap
   report. Do not delete or resubmit the property on every new publication.

Every main push after activation rebuilds the directory and sitemap from
the actual site before deployment. The checked-in sitemap is a snapshot;
the deployed artifact is authoritative. When publishing manually with
branch source, run the same generators and commit their results first:
```
python3 tools/render_utility_directory.py
python3 tools/site_seo.py generate
python3 tools/site_seo.py check
```
PRs run validation and build without deploying. Jekyll excludes repository instructions, the education architecture README and this operations guide so they cannot become unintended indexable website pages. A weekly scheduled audit
reports technical issues in the Actions summary and JSON report, without
deploying or changing main. For Search Console: review Pages indexing,
Sitemaps, and Performance reports (queries, landing pages, impressions,
clicks, CTR and average position). Actual Google indexing and ranking are
not inferred from sitemap eligibility. The property owner must connect
read access or supply exports for analysis. Compare comparable periods
and prioritise relevant low-CTR/high-impression pages and valid index errors.

## Monetisation readiness

Contextual owner-approved Amazon recommendations remain labelled and
optional; visitors can hide them locally. The display preference is not a
CMP, advertising consent or a tracking identifier. AdSense and sponsorship
stay disabled. Before applying/activating: verify policy accuracy,
responsible operator identity and an appropriate privacy-rights request
channel, review child-directed surfaces and current advertiser policies,
obtain genuine publisher/site approval and IDs, implement required CMP
and regional consent choices, verify ads.txt and test withdrawal. No live
Google ad requests, invented IDs or placeholder contacts.

## On-site search

The homepage search opens `/search.html`; the existing utility directory
keeps its own focused filter. The shared study navigation includes a global
search link and a lesson-scoped link. Every non-scheduled Pages build extracts
searchable text from the validated sitemap, including actual stable academic
section IDs, and generates a local Pagefind index. The temporary full records
are never published. Only Pagefind's bundled static index and a title
suggestion catalogue are deployed. No hosted search service, API keys, query
telemetry or visitor account permissions are needed.

The index covers the approved public HTML only; no drafts, private resources,
noindex pages or unpublished JSON content. Search results are noindex and
link to existing canonical URLs and real sections. Cross-language search
uses one index with separate verified language/medium filters, exact native
script matching, curated transliteration aliases and bounded Latin-script
title spelling suggestions. It does not claim full multilingual stemming,
arbitrary translation, or AI semantic answers. Mixed question sets are
labelled question practice, not authenticated PYQs; difficulty isn't inferred.
Class and subject filters are derived from actual published routes. Newly
published study sections, classes and utility/game catalogue entries are
incorporated automatically on main deployments.

The CI browser check verifies representative real searches, deep links,
mobile layout, safe rendering, and no external search requests before
the Pages artifact is uploaded. A failing search build/test stops deployment;
the previous production artifact remains available. Search is distinct from
Google Search Console: the on-site index does not guarantee Google ranking.
