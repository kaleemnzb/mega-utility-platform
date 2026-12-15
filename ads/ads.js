(function () {
  "use strict";

  if (window.__gyanGemAdsInitialized) return;
  window.__gyanGemAdsInitialized = true;

  function hasValidPublisherId(value) {
    return typeof value === "string" && /^ca-pub-\d{16}$/.test(value);
  }

  function hasValidUnitId(value) {
    return typeof value === "string" && /^\d{8,}$/.test(value);
  }

  function hasConsent(config) {
    if (!config.requireConsentSignal) return true;
    return !!(window.GyanGemConsent && window.GyanGemConsent.adsAllowed === true);
  }

  function hasEnoughContent(minimum) {
    var root = document.querySelector("main") ||
      document.querySelector(".wrap") ||
      document.querySelector(".container") ||
      document.body;
    var text = Array.prototype.map.call(
      root.querySelectorAll("h1, h2, h3, p, li"),
      function (element) { return element.textContent || ""; }
    ).join(" ").replace(/\s+/g, " ").trim();
    return text.length >= minimum;
  }

  function prepareSlot(slot, publisherId, unitId) {
    if (slot.dataset.ggAdInitialized || slot.dataset.ggAdProcessing) return null;

    var label = document.createElement("span");
    label.className = "gg-ad-label";
    label.textContent = "Advertisement";

    var ad = document.createElement("ins");
    ad.className = "adsbygoogle";
    ad.style.display = "block";
    ad.setAttribute("data-ad-client", publisherId);
    ad.setAttribute("data-ad-slot", unitId);
    ad.setAttribute("data-ad-format", "auto");
    ad.setAttribute("data-full-width-responsive", "true");

    slot.replaceChildren(label, ad);
    slot.hidden = false;
    slot.dataset.ggAdProcessing = "true";
    return slot;
  }

  function initializeAds() {
    var config = window.GyanGemAdsConfig;
    if (!config || config.enabled !== true) return;
    if (!hasValidPublisherId(config.publisherId) || !hasConsent(config)) return;
    if (!hasEnoughContent(Number(config.minimumContentCharacters) || 150)) return;

    var slots = Array.prototype.slice.call(
      document.querySelectorAll(".gg-ad-slot[data-gg-ad-slot]")
    );
    var ready = slots.map(function (slot) {
      var placement = slot.getAttribute("data-gg-ad-slot");
      var unitId = config.adUnitIds && config.adUnitIds[placement];
      if (!hasValidUnitId(unitId)) return null;
      return prepareSlot(slot, config.publisherId, unitId);
    }).filter(Boolean);

    if (!ready.length) return;

    var script = document.querySelector("script[data-gg-ads-loader]");
    if (!script) {
      script = document.createElement("script");
      script.async = true;
      script.crossOrigin = "anonymous";
      script.dataset.ggAdsLoader = "true";
      script.src = "https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=" +
        encodeURIComponent(config.publisherId);
      document.head.appendChild(script);
    }

    ready.forEach(function (slot) {
      try {
        window.adsbygoogle = window.adsbygoogle || [];
        window.adsbygoogle.push({});
        slot.dataset.ggAdInitialized = "true";
        delete slot.dataset.ggAdProcessing;
      } catch (error) {
        slot.hidden = true;
        slot.replaceChildren();
        delete slot.dataset.ggAdProcessing;
      }
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initializeAds, { once: true });
  } else {
    initializeAds();
  }
})();
