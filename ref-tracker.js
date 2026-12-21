(function () {
  const DEFAULT_TAG = "techverglei00-21";
  const REF_MAP = {
    social: "tv24-social-21"
    // Später hier einfach weitere Partner ergänzen, z. B.:
    // p01: "tv24-p01-21"
  };

  // 1. Prüfen, ob ?ref=... in der aktuellen URL steht
  const params = new URLSearchParams(window.location.search);
  const urlRef = (params.get("ref") || "").toLowerCase().trim();

  if (urlRef && REF_MAP[urlRef]) {
    sessionStorage.setItem("tv24_ref", urlRef);
  }

  // 2. Aktive Tracking-ID bestimmen
  const activeRef = sessionStorage.getItem("tv24_ref");
  const activeTag = activeRef && REF_MAP[activeRef] ? REF_MAP[activeRef] : DEFAULT_TAG;

  // Wenn Standard-ID aktiv ist, nichts umschreiben
  if (activeTag === DEFAULT_TAG) return;

  // 3. Amazon-Links automatisch auf die Social-ID umschreiben
  function rewriteAmazonLinks(root) {
    const links = (root || document).querySelectorAll('a[href*="amazon.de"]');
    links.forEach((a) => {
      try {
        const url = new URL(a.href);
        if (url.hostname.includes("amazon.de")) {
          url.searchParams.set("tag", activeTag);
          a.href = url.toString();
        }
      } catch (e) {
        // Ungültige URLs ignorieren
      }
    });
  }

  // Beim Laden der Seite ausführen
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => rewriteAmazonLinks(document));
  } else {
    rewriteAmazonLinks(document);
  }

  // Auch dynamisch nachgeladene Empfehlungen (z. B. nach Auswahl im Berater) erwischen
  const observer = new MutationObserver((mutations) => {
    for (const m of mutations) {
      if (m.addedNodes.length) {
        rewriteAmazonLinks(document);
        break;
      }
    }
  });
  observer.observe(document.documentElement, { childList: true, subtree: true });
})();
