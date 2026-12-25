/* GyanGem monetisation: public configuration, never credentials.
 * Keep disabled until a separate reviewed activation. Missing entries are hidden.
 * See ads/README.md for the approval, consent and placement requirements.
 */
window.GyanGemAdsConfig = Object.freeze({
  enabled: false,
  providers: Object.freeze({
    affiliate: false,
    sponsored: false,
    adsense: false
  }),
  adsense: Object.freeze({
    publisherId: "",
    // Conservative candidates only. Review page content and policy before activation.
    allowedPlacements: Object.freeze(["study-end", "atlas-after-content"])
  }),
  // Each placement maps a page context to { mode, campaignId } or { mode, unitId }.
  // An exact page context takes precedence over its programme context.
  // No context entry (or { mode: "hidden" }) means no advertising.
  placements: Object.freeze({
    "home-intro": {},
    "home-after-content": {},
    "directory-intro": {},
    "directory-after-content": {},
    "dyeo-intro": {},
    "dyeo-after-navigation": {},
    "study-intro": {},
    "study-mid-content": {},
    "study-end": {},
    "syllabus-after-content": {},
    "atlas-after-content": {},
    "tool-after-interface": {},
    "brain-gym-after-content": {}
  }),
  // Only manually reviewed, authorised campaigns with approved HTTPS link hosts.
  // No automated link rewriting, remote images, scripts or tracking pixels.
  campaigns: Object.freeze({})
});
