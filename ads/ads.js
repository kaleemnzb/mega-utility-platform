(function () {
  "use strict";

  if (window.__gyanGemAdsInitialized) return;
  window.__gyanGemAdsInitialized = true;

  var SLOT = ".gg-ad-slot[data-gg-ad-slot]";
  var studyPlacement = /^study-(intro|mid-content|end)$/;
  var adsenseState = "idle";
  var adsenseStopped = false;

  function own(object, key) {
    return object && Object.prototype.hasOwnProperty.call(object, key)
      ? object[key] : undefined;
  }

  function eligible() {
    return document.body &&
      document.body.getAttribute("data-gg-ads-eligible") === "true";
  }

  // The user's browser-local display preference is not advertising consent.
  function promotionsHidden() {
    try { return window.localStorage.getItem("gyangem.contextual-promotions") === "hide"; }
    catch (_) { return false; }
  }

  // Only the public URL path is used for contextual selection.
  function contexts() {
    var path = location.pathname.replace(/\/(?:index\.html)?$/, "").replace(/^\//, "");
    if (!path || path === "index.html") return ["home"];
    var programme = path.match(/^education\/[a-z0-9-]+(?:\/|$)/);
    if (programme) {
      var parent = programme[0].replace(/\/$/, "");
      return path === parent ? [parent] : [path, parent];
    }
    if (path === "utility-tools.html") return ["utility-directory"];
    if (path === "brain-gym.html") return ["brain-gym"];
    if (/^[a-z0-9-]+\.html$/.test(path)) return ["utility/" + path.slice(0, -5)];
    return [];
  }

  function placementFor(config, key, pageContexts) {
    var rules = own(config.placements, key);
    for (var i = 0; i < pageContexts.length; i++) {
      var rule = own(rules, pageContexts[i]);
      if (rule !== undefined) return rule;
    }
    return null;
  }

  // Existing and future approved day pages use the same shared renderer/intro
  // marker. Append an inert end placement outside all questions and sections.
  // This avoids rewriting 115 generated HTML files or any source notes.
  function prepareLessonEnd() {
    if (!/^education\/[a-z0-9-]+\/day-\d+$/.test(contexts()[0] || "")) return;
    var article = document.querySelector("main > article");
    if (!article || !article.querySelector(':scope > .gg-ad-slot[data-gg-ad-slot="study-intro"]') ||
        !article.querySelector(":scope > section.source-part")) return;
    if (article.querySelector(':scope > .gg-ad-slot[data-gg-ad-slot="study-end"]')) return;
    var end = document.createElement("div");
    end.className = "gg-ad-slot";
    end.dataset.ggAdSlot = "study-end";
    end.setAttribute("role", "complementary");
    end.setAttribute("aria-label", "Advertisement");
    end.hidden = true;
    article.appendChild(end);
  }

  function text(value, limit) {
    return typeof value === "string" && value.trim() && value.length <= limit;
  }

  function approvedCampaign(config, rule, mode) {
    var campaign = own(config.campaigns, rule.campaignId);
    if (!campaign || campaign.approved !== true || campaign.mode !== mode ||
        !text(campaign.title, 160) || !text(campaign.description, 400) ||
        !text(campaign.linkLabel, 80) || !Array.isArray(campaign.allowedHosts)) return null;
    try {
      var url = new URL(campaign.url);
      if (url.protocol !== "https:" || url.username || url.password || url.port ||
          !campaign.allowedHosts.includes(url.hostname)) return null;
      return { campaign: campaign, href: url.href };
    } catch (_) { return null; }
  }

  function label(content) {
    var element = document.createElement("span");
    element.className = "gg-ad-label";
    element.textContent = content;
    return element;
  }

  function showPromotion(slot, mode, approved) {
    var campaign = approved.campaign;
    var panel = document.createElement("div");
    panel.className = "gg-ad-promotion";
    var heading = document.createElement("strong");
    heading.textContent = campaign.title;
    var description = document.createElement("p");
    description.textContent = campaign.description;
    var link = document.createElement("a");
    link.className = "gg-ad-link";
    link.href = approved.href;
    link.target = "_blank";
    link.rel = "sponsored noopener noreferrer";
    link.textContent = campaign.linkLabel;
    var disclosure = document.createElement("p");
    disclosure.className = "gg-ad-disclosure";
    disclosure.textContent = mode === "affiliate"
      ? "GyanGem may earn a commission if you buy through this link."
      : "Paid promotion.";
    if (text(campaign.disclosure, 400)) disclosure.textContent += " " + campaign.disclosure;
    var name = mode === "affiliate" ? "Affiliate recommendation" : "Sponsored promotion";
    var copy = document.createElement("div");
    copy.className = "gg-ad-copy";
    copy.append(label(name), heading, description, disclosure);
    var preferences = document.createElement("a");
    preferences.href = "/privacy-policy.html#privacy-choices";
    preferences.textContent = "Privacy choices";
    preferences.className = "gg-ad-disclosure";
    copy.appendChild(preferences);
    panel.append(copy, link);
    slot.replaceChildren(panel);
    slot.setAttribute("aria-label", name);
    slot.dataset.ggAdMode = mode;
    slot.hidden = false;
  }

  function consentGranted() {
    // A genuine, separately reviewed CMP must supply this signal.
    // There is intentionally no option to bypass consent.
    return window.GyanGemConsent && window.GyanGemConsent.adsAllowed === true;
  }

  function validAdsense(config, key, rule) {
    var settings = config.adsense;
    return settings && Array.isArray(settings.allowedPlacements) &&
      settings.allowedPlacements.includes(key) &&
      typeof settings.publisherId === "string" && /^ca-pub-\d{16}$/.test(settings.publisherId) &&
      typeof rule.unitId === "string" && /^\d{8,}$/.test(rule.unitId) &&
      consentGranted() && !adsenseStopped && adsenseState !== "failed";
  }

  function hide(slot) {
    slot.hidden = true;
    slot.replaceChildren();
    delete slot.dataset.ggAdMode;
    slot.setAttribute("aria-label", "Advertisement");
  }

  function revokeAdsense() {
    if (adsenseState !== "idle") adsenseStopped = true;
    document.querySelectorAll(SLOT + '[data-gg-ad-mode="adsense"]').forEach(hide);
    // Removing ads cannot undo a request already made. The future CMP must
    // handle Google consent withdrawal, including reload as appropriate.
    // Never request another unit on this document following withdrawal.
  }

  function loadAdsense(publisherId) {
    if (adsenseState !== "idle") return;
    adsenseState = "loading";
    var script = document.createElement("script");
    script.async = true;
    script.crossOrigin = "anonymous";
    script.dataset.ggAdsLoader = "true";
    script.src = "https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=" +
      encodeURIComponent(publisherId);
    script.addEventListener("load", function () {
      adsenseState = "ready";
      initialize();
    }, { once: true });
    script.addEventListener("error", function () {
      adsenseState = "failed";
    }, { once: true });
    document.head.appendChild(script);
  }

  function showAdsense(slot, publisherId, unitId) {
    if (slot.dataset.ggAdAttempted) return;
    slot.dataset.ggAdAttempted = "true";
    var ad = document.createElement("ins");
    ad.className = "adsbygoogle";
    ad.setAttribute("data-ad-client", publisherId);
    ad.setAttribute("data-ad-slot", unitId);
    ad.setAttribute("data-ad-format", "auto");
    ad.setAttribute("data-full-width-responsive", "true");
    slot.replaceChildren(label("Advertisement"), ad);
    slot.dataset.ggAdMode = "adsense";
    slot.hidden = false;
    // Collapse only an explicitly unfilled slot, not a filled Google ad.
    var observer = new MutationObserver(function () {
      if (ad.getAttribute("data-ad-status") === "unfilled") {
        observer.disconnect();
        hide(slot);
      } else if (!ad.isConnected) observer.disconnect();
    });
    observer.observe(ad, { attributes: true, attributeFilter: ["data-ad-status"] });
    try {
      window.adsbygoogle = window.adsbygoogle || [];
      window.adsbygoogle.push({});
    } catch (_) {
      observer.disconnect();
      hide(slot);
    }
  }

  function initialize() {
    if (!consentGranted()) revokeAdsense();
    if (!eligible()) return;
    prepareLessonEnd();
    var config = window.GyanGemAdsConfig;
    if (!config || config.enabled !== true) return;
    var pageContexts = contexts();
    if (promotionsHidden()) {
      document.querySelectorAll(SLOT + '[data-gg-ad-mode="affiliate"], ' + SLOT + '[data-gg-ad-mode="sponsored"]').forEach(hide);
    }
    var slots = Array.from(document.querySelectorAll(SLOT));
    var isLesson = /^education\/[a-z0-9-]+\/day-\d+$/.test(pageContexts[0] || "");
    var maximum = isLesson ? 2 : 1; // Deliberately conservative, not an ad quota.
    var active = slots.filter(function (slot) { return !slot.hidden && slot.dataset.ggAdMode; }).length;
    var seen = new Set();
    // Prefer the least disruptive, end-of-content placements.
    slots.sort(function (a, b) {
      function priority(slot) { return /(?:end|after-content|after-interface|after-navigation)$/.test(slot.dataset.ggAdSlot) ? 0 : 1; }
      return priority(a) - priority(b);
    });
    slots.forEach(function (slot) {
      var key = slot.dataset.ggAdSlot;
      // Never fill a legacy study-end slot nested inside a question/notes block.
      if (key === "study-end" && !slot.matches("main > article > .gg-ad-slot")) return;
      if (studyPlacement.test(key) && (!isLesson || slot.parentElement.tagName !== "ARTICLE")) return;
      if (seen.has(key)) return;
      seen.add(key);
      if (active >= maximum || slot.dataset.ggAdMode || slot.dataset.ggAdAttempted) return;
      var rule = placementFor(config, key, pageContexts);
      if (!rule || own(config.providers, rule.mode) !== true) return;
      if (rule.mode === "affiliate" || rule.mode === "sponsored") {
        if (promotionsHidden()) return;
        var campaign = approvedCampaign(config, rule, rule.mode);
        if (!campaign) return;
        showPromotion(slot, rule.mode, campaign);
        active++;
      } else if (rule.mode === "adsense" && validAdsense(config, key, rule)) {
        if (adsenseState === "ready") {
          showAdsense(slot, config.adsense.publisherId, rule.unitId);
          if (!slot.hidden) active++;
        } else {
          loadAdsense(config.adsense.publisherId);
          // Reserve capacity until the one loader has completed.
          active++;
        }
      }
    });
  }

  document.addEventListener("gyangem:consentchange", initialize);
  window.addEventListener("storage", function (event) {
    if (event.key === "gyangem.contextual-promotions" || event.key === null) initialize();
  });
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initialize, { once: true });
  } else {
    initialize();
  }
})();
