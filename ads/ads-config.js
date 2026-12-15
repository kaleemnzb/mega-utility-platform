/* Central GyanGem AdSense settings.
 * Ads are deliberately disabled. Do not enable until the real publisher and
 * unit IDs are supplied, the privacy notice is published, and the consent
 * provider exposes the approved GyanGemConsent.adsAllowed signal.
 */
window.GyanGemAdsConfig = Object.freeze({
  enabled: false,
  publisherId: "ca-pub-REPLACE_WITH_PUBLISHER_ID",
  adUnitIds: Object.freeze({
    "home-intro": "REPLACE_WITH_AD_UNIT_ID",
    "home-after-content": "REPLACE_WITH_AD_UNIT_ID",
    "directory-intro": "REPLACE_WITH_AD_UNIT_ID",
    "directory-after-content": "REPLACE_WITH_AD_UNIT_ID",
    "dyeo-intro": "REPLACE_WITH_AD_UNIT_ID",
    "dyeo-after-navigation": "REPLACE_WITH_AD_UNIT_ID",
    "study-intro": "REPLACE_WITH_AD_UNIT_ID",
    "study-mid-content": "REPLACE_WITH_AD_UNIT_ID",
    "study-end": "REPLACE_WITH_AD_UNIT_ID",
    "tool-intro": "REPLACE_WITH_AD_UNIT_ID",
    "tool-after-output": "REPLACE_WITH_AD_UNIT_ID"
  }),
  minimumContentCharacters: 150,
  requireConsentSignal: true
});
