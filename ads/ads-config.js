/* GyanGem monetisation: public configuration, never credentials.
 * Phase 3: compact, reviewed contextual Amazon.in recommendation cards.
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
  var csExam = affiliate("cs-exam-guide");
  var csAlgorithms = affiliate("cs-algorithms");
  var csDatabase = affiliate("cs-database");
  var csMachineLearning = affiliate("cs-machine-learning");
  var headphones = affiliate("media-headphones");

  // Exact published day routes only. No automatic campaigns on future days.
  // Single compact card after the lesson heading; never inside study content.
  var studyIntro = {};
  function addDays(programme, first, last, rule) {
    for (var day = first; day <= last; day++) {
      studyIntro["education/" + programme + "/day-" + String(day).padStart(2, "0")] = rule;
    }
  }
  addDays("dyeo", 1, 15, foundations);
  addDays("dyeo", 21, 40, foundations);
  addDays("telangana-history-geography", 1, 45, telangana);
  addDays("computer-science", 1, 14, csExam);
  addDays("computer-science", 15, 20, csAlgorithms);
  addDays("computer-science", 21, 25, csDatabase);
  addDays("computer-science", 26, 32, csExam);
  addDays("computer-science", 41, 43, csExam);
  addDays("computer-science", 46, 50, csExam);
  addDays("computer-science", 51, 53, csMachineLearning);
  addDays("computer-science", 60, 60, csExam);
  // Java, Python, web and newer specialist units remain promotion-free until
  // a genuinely relevant reference for those topics has been reviewed.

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
      "dyeo-intro": Object.freeze({
        "education/dyeo": foundations,
        "education/telangana-history-geography": telangana,
        "education/computer-science": csExam
      }),
      "dyeo-after-navigation": {},
      "study-intro": Object.freeze(studyIntro),
      "study-mid-content": {},
      "study-end": {},
      "syllabus-after-content": Object.freeze({
        "education/dyeo/syllabus": foundations,
        "education/computer-science/syllabus": csExam
      }),
      "atlas-after-content": Object.freeze({ "education/telangana-history-geography/maps/districts": telangana }),
      "tool-after-interface": Object.freeze({
        "utility/typing-speed-test": keyboard,
        "utility/audio-cutter": headphones,
        "utility/video-cutter": headphones
      }),
      "brain-gym-after-content": {}
    }),
    campaigns: Object.freeze({
      "dyeo-foundations": campaign(
        "Psychological, Philosophical and Sociological Foundations of Education — J. C. Aggarwal",
        "Optional reference for the education psychology, philosophy and sociology units.",
        "8175418265"
      ),
      "telangana-gk": campaign(
        "Arihant Know Your State: Telangana (English, 2026 edition)",
        "Optional Telangana history, geography, statehood and general knowledge reference. Verify changing facts with official sources.",
        "9378166326"
      ),
      "typing-keyboard": campaign(
        "HP K120 wired USB keyboard",
        "An optional physical keyboard for typing practice on a compatible computer.",
        "B0DXPHG886"
      ),
      "cs-exam-guide": campaign(
        "Arihant NTA UGC NET/JRF/SET Paper 2: Computer Science & Applications",
        "Optional practice for overlapping Computer Science exam topics. Compare with your own examination syllabus; this is not a Degree Lecturer-specific guide.",
        "9364377648"
      ),
      "cs-algorithms": campaign(
        "Data Structures and Algorithms Made Easy — Narasimha Karumanchi",
        "Supplementary examples and problem-solving practice for data structures and algorithm design.",
        "8193245288"
      ),
      "cs-database": campaign(
        "Database System Concepts, 7th edition — Silberschatz, Korth & Sudarshan",
        "Optional textbook for relational databases, SQL, database design and transaction management.",
        "9390727502"
      ),
      "cs-machine-learning": campaign(
        "Machine Learning: For Business Applications — Banerjee, Mishra & Chari",
        "Optional applied examples of supervised and unsupervised learning, decision trees and neural networks using Python and Orange.",
        "9364443535"
      ),
      "media-headphones": campaign(
        "Sony MDR-ZX110AP wired headphones (white)",
        "An optional listening accessory for checking audio or video sound on a compatible device with a 3.5 mm headphone jack.",
        "B00JMEEURO"
      )
    })
  });
})();
