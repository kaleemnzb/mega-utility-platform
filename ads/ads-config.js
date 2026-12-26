/* GyanGem monetisation: public configuration, never credentials.
 * Phase 2: reviewed contextual Amazon.in text links only.
 * Unconfigured placements and all other providers remain disabled.
 */
(function () {
  "use strict";
  var disclosure = "As an Amazon Associate I earn from qualifying purchases.";
  function campaign(title, description, asin) {
    return Object.freeze({
      approved: true,
      mode: "affiliate",
      title: title,
      description: description,
      linkLabel: "View on Amazon.in (paid link)",
      url: "https://www.amazon.in/dp/" + asin + "?tag=gyangem-21",
      allowedHosts: Object.freeze(["www.amazon.in"]),
      disclosure: disclosure
    });
  }
  function affiliate(campaignId) {
    return Object.freeze({ mode: "affiliate", campaignId: campaignId });
  }
  var foundations = affiliate("dyeo-foundations");
  var telangana = affiliate("telangana-gk");
  var keyboard = affiliate("typing-keyboard");

  // Exact published day routes only. No automatic campaigns on new subjects
  // or future days. DyEO units V, III and IV match the foundations reference.
  var studyEnd = {};
  function addDays(programme, first, last, rule) {
    for (var day = first; day <= last; day++) {
      studyEnd["education/" + programme + "/day-" + String(day).padStart(2, "0")] = rule;
    }
  }
  addDays("dyeo", 1, 15, foundations);
  addDays("dyeo", 21, 40, foundations);
  addDays("telangana-history-geography", 1, 45, telangana);

  window.GyanGemAdsConfig = Object.freeze({
    enabled: true,
    providers: Object.freeze({ affiliate: true, sponsored: false, adsense: false }),
    adsense: Object.freeze({
      publisherId: "",
      allowedPlacements: Object.freeze(["study-end", "atlas-after-content"])
    }),
    placements: Object.freeze({
      "home-intro": {},
      "home-after-content": {},
      "directory-intro": {},
      "directory-after-content": {},
      "dyeo-intro": {},
      "dyeo-after-navigation": Object.freeze({
        "education/dyeo": foundations,
        "education/telangana-history-geography": telangana
      }),
      "study-intro": {},
      "study-mid-content": {},
      "study-end": Object.freeze(studyEnd),
      "syllabus-after-content": Object.freeze({ "education/dyeo/syllabus": foundations }),
      "atlas-after-content": Object.freeze({ "education/telangana-history-geography/maps/districts": telangana }),
      "tool-after-interface": Object.freeze({ "utility/typing-speed-test": keyboard }),
      "brain-gym-after-content": {}
    }),
    campaigns: Object.freeze({
      "dyeo-foundations": campaign(
        "Psychological, Philosophical and Sociological Foundations of Education — J. C. Aggarwal",
        "An optional supplementary reference for the education psychology, philosophy and sociology topics in DyEO preparation. The GyanGem study material remains free and can be used without this book.",
        "8175418265"
      ),
      "telangana-gk": campaign(
        "Arihant Know Your State: Telangana (English, 2026 edition)",
        "An optional reference for Telangana history, geography, statehood movement and general knowledge. Cross-check facts that change over time against official sources.",
        "9378166326"
      ),
      "typing-keyboard": campaign(
        "HP K120 wired USB keyboard",
        "If you need a physical keyboard for regular typing practice, this is one option for a compatible computer. No purchase is required to use the free typing test.",
        "B0DXPHG886"
      )
    })
  });
})();
