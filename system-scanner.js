(function () {
  const AMAZON_TAG = "techverglei00-21";
  const PS_COMMAND =
    'Get-CimInstance Win32_ComputerSystem | Select Manufacturer,Model; Get-CimInstance Win32_PhysicalMemory | Select Capacity,Speed,SMBIOSMemoryType; Get-CimInstance Win32_VideoController | Select Name';

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function amazonUrl(query) {
    return `https://www.amazon.de/s?k=${encodeURIComponent(query)}&tag=${AMAZON_TAG}`;
  }

  function detectBrowserHardware() {
    let gpu = "Nicht direkt vom Browser freigegeben";
    try {
      const canvas = document.createElement("canvas");
      const gl = canvas.getContext("webgl") || canvas.getContext("experimental-webgl");
      if (gl) {
        const dbg = gl.getExtension("WEBGL_debug_renderer_info");
        if (dbg) {
          const raw = gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) || "";
          const cleaned = raw
            .replace(/ANGLE \([^,]+,\s*/i, "")
            .replace(/\s*\(0x[0-9a-f]+\).*/i, "")
            .replace(/Direct3D.*$/i, "")
            .trim();
          if (cleaned) gpu = cleaned;
        }
      }
    } catch (e) {}

    const cores = navigator.hardwareConcurrency || null;
    const approxRam = navigator.deviceMemory || null;
    const ua = navigator.userAgent || "";
    let os = "Unbekannt";
    let isMobile = false;

    if (/Android/i.test(ua)) {
      os = "Android";
      isMobile = true;
    } else if (/iPhone|iPad|iPod/i.test(ua)) {
      os = "iOS";
      isMobile = true;
    } else if (/Windows/i.test(ua)) {
      os = "Windows";
    } else if (/Mac OS/i.test(ua)) {
      os = "macOS";
    } else if (/Linux/i.test(ua)) {
      os = "Linux";
    }

    return { gpu, cores, approxRam, os, isMobile };
  }

  function parsePowerShellOutput(text) {
    const lines = text
      .split(/\r?\n/)
      .map((l) => l.trim())
      .filter(Boolean);

    let manufacturer = "";
    let model = "";
    let totalBytes = 0;
    let speedMhz = 0;
    let memTypeCode = 0;
    let sticks = 0;
    let gpuName = "";

    for (const line of lines) {
      if (
        /^Manufacturer/i.test(line) ||
        /^Capacity/i.test(line) ||
        /^Name$/i.test(line) ||
        /^-+/.test(line)
      ) {
        continue;
      }

      const ramMatch = line.match(/^(\d{9,12})\s+(\d{3,4})\s+(\d{1,2})$/);
      if (ramMatch) {
        totalBytes += Number(ramMatch[1]);
        speedMhz = Math.max(speedMhz, Number(ramMatch[2]));
        memTypeCode = Number(ramMatch[3]);
        sticks += 1;
        continue;
      }

      if (/NVIDIA|GeForce|Radeon|AMD|Intel\(R\)\s+(UHD|Iris|Arc)/i.test(line)) {
        if (!gpuName || /NVIDIA|GeForce|Radeon|Arc/i.test(line)) {
          gpuName = line;
        }
        continue;
      }

      if (!manufacturer && /^[A-Za-z0-9]/.test(line) && !/^\d+$/.test(line)) {
        const parts = line.split(/\s{2,}/);
        if (parts.length >= 2) {
          manufacturer = parts[0].trim();
          model = parts.slice(1).join(" ").trim();
        } else {
          const words = line.split(/\s+/);
          manufacturer = words[0] || "";
          model = words.slice(1).join(" ");
        }
      }
    }

    const totalRamGB = totalBytes > 0 ? Math.round(totalBytes / (1024 ** 3)) : 0;
    let ramGen = "";
    if (memTypeCode === 34 || speedMhz >= 4400) ramGen = "DDR5";
    else if (memTypeCode === 26 || (speedMhz >= 2133 && speedMhz < 4400)) ramGen = "DDR4";
    else if (memTypeCode === 24) ramGen = "DDR3";

    return {
      manufacturer,
      model,
      totalRamGB,
      speedMhz,
      ramGen,
      sticks,
      gpuName,
    };
  }

  function slugify(text) {
    return String(text || "")
      .toLowerCase()
      .trim()
      .replace(/ä/g, "ae")
      .replace(/ö/g, "oe")
      .replace(/ü/g, "ue")
      .replace(/ß/g, "ss")
      .replace(/[^a-z0-9\-]+/g, "-")
      .replace(/-{2,}/g, "-")
      .replace(/^-+|-+$/g, "");
  }

  async function findMatchingModel(manufacturer, model) {
    if (!manufacturer && !model) return null;
    try {
      const res = await fetch("modelle.json");
      if (!res.ok) return null;
      const list = await res.json();
      const needle = `${manufacturer} ${model}`.toLowerCase().trim();
      const tokens = needle.split(/\s+/).filter((t) => t.length >= 2);

      let best = null;
      let bestScore = 0;
      for (const item of list) {
        const hay = `${item.hersteller || ""} ${item.titel || ""}`.toLowerCase();
        let score = 0;
        for (const t of tokens) {
          if (hay.includes(t)) score += t.length;
        }
        if (score > bestScore && score >= 6) {
          bestScore = score;
          best = item;
        }
      }
      return best;
    } catch (e) {
      return null;
    }
  }

  function renderScannerWidget() {
    const main = document.querySelector("main");
    if (!main || document.getElementById("tv24-scanner-box")) return;

    const section = document.createElement("section");
    section.id = "tv24-scanner-box";
    section.className =
      "bg-white border-2 border-emerald-500/70 rounded-xl p-5 md:p-6 shadow-md space-y-4";

    section.innerHTML = `
      <div class="flex flex-wrap items-center justify-between gap-2">
        <div class="flex items-center gap-2">
          <span class="bg-emerald-600 text-white text-[11px] font-bold uppercase px-2.5 py-0.5 rounded-full">🔍 Smart-Hardware-Check</span>
          <span class="text-[11px] text-gray-500">100 % lokal im Browser · DSGVO-konform</span>
        </div>
        <button id="tv24-scan-btn" type="button" class="w-full sm:w-auto bg-emerald-700 hover:bg-emerald-600 text-white font-bold text-xs px-4 py-2.5 rounded-lg transition shadow-sm">
          ⚡ Mein Gerät jetzt prüfen
        </button>
      </div>

      <p class="text-xs text-gray-600 leading-relaxed">
        Lasse deine Gerätedaten direkt lokal im Browser erkennen und finde sofort passende Upgrades oder den optimalen Nachfolger.
      </p>

      <div id="tv24-scan-result" class="hidden space-y-4 pt-2 border-t border-gray-100"></div>
    `;

    const firstChild = main.children[1] || main.firstElementChild;
    if (firstChild && firstChild.nextSibling) {
      main.insertBefore(section, firstChild.nextSibling);
    } else {
      main.prepend(section);
    }

    const scanBtn = document.getElementById("tv24-scan-btn");
    const resultDiv = document.getElementById("tv24-scan-result");

    scanBtn.addEventListener("click", () => {
      const hw = detectBrowserHardware();
      resultDiv.classList.remove("hidden");

      if (hw.isMobile) {
        resultDiv.innerHTML = `
          <div class="bg-slate-50 border border-slate-200 rounded-lg p-4 space-y-2.5 text-xs">
            <div class="font-bold text-slate-900">📱 Smartphone erkannt (${escapeHtml(hw.os)}):</div>
            <ul class="space-y-1 text-slate-700">
              <li><strong>Grafik-Einheit:</strong> ${escapeHtml(hw.gpu)}</li>
              <li><strong>CPU-Kerne:</strong> ${hw.cores ? hw.cores + " Kerne" : "Systemstandard"}</li>
            </ul>
            <p class="text-gray-600 pt-1">
              Du bist gerade am Smartphone unterwegs. Wähle direkt den passenden Schnell-Berater:
            </p>
            <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1">
              <a href="smartphone-berater.html" class="text-center bg-indigo-600 hover:bg-indigo-700 text-white font-bold px-3.5 py-2.5 rounded-lg transition">
                📱 Neues Smartphone finden →
              </a>
              <a href="berater.html" class="text-center bg-slate-800 hover:bg-slate-700 text-white font-bold px-3.5 py-2.5 rounded-lg transition">
                💻 PC / Laptop RAM prüfen →
              </a>
              <a href="ratgeber-ps5-ssd.html" class="text-center bg-slate-100 hover:bg-slate-200 text-slate-900 font-bold px-3.5 py-2 rounded-lg transition">
                🎮 PS5 Speicher erweitern
              </a>
              <a href="ratgeber-steam-deck-ssd.html" class="text-center bg-slate-100 hover:bg-slate-200 text-slate-900 font-bold px-3.5 py-2 rounded-lg transition">
                🕹️ Steam Deck / ROG Ally SSD
              </a>
            </div>
          </div>
        `;
        return;
      }

      const gpuUpgradeQuery = /RTX\s*30|RTX\s*20|GTX|RX\s*5|RX\s*6/i.test(hw.gpu)
        ? "NVIDIA RTX 4070 Super 12GB Grafikkarte"
        : "PCIe 4.0 NVMe SSD 2TB M.2 2280";

      resultDiv.innerHTML = `
        <div class="bg-slate-50 border border-slate-200 rounded-lg p-4 space-y-2 text-xs">
          <div class="font-bold text-slate-900">✅ Schnell-Erkennung abgeschlossen (${escapeHtml(hw.os)}):</div>
          <ul class="space-y-1 text-slate-700">
            <li><strong>Erkannte Grafik-Einheit:</strong> ${escapeHtml(hw.gpu)}</li>
            <li><strong>CPU-Threads (Kerne):</strong> ${hw.cores ? hw.cores + " logische Kerne" : "Unbekannt"}</li>
            <li><strong>Browser-RAM-Hinweis:</strong> ${hw.approxRam ? (hw.approxRam >= 8 ? "Mindestens 8 GB RAM erkannt" : "Ca. " + hw.approxRam + " GB RAM erkannt") : "Nicht freigegeben"}</li>
          </ul>
          <div class="pt-2 flex flex-wrap gap-2">
            <a href="${amazonUrl(gpuUpgradeQuery)}" target="_blank" rel="nofollow sponsored noopener noreferrer" class="inline-block bg-amber-500 hover:bg-amber-600 text-white font-bold px-3 py-1.5 rounded transition">
              Passende Upgrade-Hardware prüfen *
            </a>
          </div>
        </div>

        <div class="bg-indigo-50/70 border border-indigo-200 rounded-lg p-4 space-y-3 text-xs">
          <div class="font-bold text-indigo-950">🎯 Exaktes Notebook-/PC-Modell &amp; RAM-Typ (DDR4/DDR5) auslesen:</div>
          <p class="text-gray-700 leading-relaxed">
            Aus Sicherheitsgründen dürfen Browser den exakten Laptop-Namen und freie RAM-Slots nicht allein auslesen. Kopiere diesen Windows-Befehl, füge ihn kurz in die <strong>Windows PowerShell</strong> ein und kopiere das Ergebnis hier hinein:
          </p>
          <div class="flex flex-col sm:flex-row gap-2">
            <code id="tv24-ps-cmd" class="flex-1 bg-slate-900 text-emerald-300 p-2.5 rounded text-[11px] overflow-x-auto select-all">${escapeHtml(PS_COMMAND)}</code>
            <button id="tv24-copy-ps" type="button" class="shrink-0 bg-slate-800 hover:bg-slate-700 text-white font-bold px-3 py-2 rounded transition">
              Befehl kopieren
            </button>
          </div>

          <textarea id="tv24-ps-input" rows="4" placeholder="Ergebnis aus PowerShell hier einfügen (z. B. Lenovo 21HD... / 8589934592 3200 26)..." class="w-full border border-gray-300 rounded-lg p-2.5 text-xs bg-white focus:outline-none focus:border-indigo-600"></textarea>

          <button id="tv24-analyze-ps" type="button" class="bg-indigo-600 hover:bg-indigo-700 text-white font-bold px-4 py-2 rounded-lg transition">
            🔍 Eingefügte Systemdaten analysieren
          </button>

          <div id="tv24-ps-analysis" class="hidden pt-2"></div>
        </div>
      `;

      document.getElementById("tv24-copy-ps").addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(PS_COMMAND);
          document.getElementById("tv24-copy-ps").textContent = "✓ Kopiert!";
        } catch (e) {
          document.getElementById("tv24-copy-ps").textContent = "Bitte markieren & Strg+C";
        }
      });

      document.getElementById("tv24-analyze-ps").addEventListener("click", async () => {
        const rawText = document.getElementById("tv24-ps-input").value.trim();
        const outDiv = document.getElementById("tv24-ps-analysis");
        if (!rawText) return;

        const parsed = parsePowerShellOutput(rawText);
        const matchedModel = await findMatchingModel(parsed.manufacturer, parsed.model);

        const ramGen = parsed.ramGen || "DDR4";
        const zielRam = parsed.totalRamGB >= 32 ? 64 : 32;
        const ramQuery = `${zielRam}GB ${ramGen} RAM Kit`;
        const ssdQuery = "2TB M.2 2280 NVMe SSD";

        let modelHtml = "";
        if (matchedModel) {
          const slug = slugify(
            matchedModel.id || `${matchedModel.hersteller}-${matchedModel.titel}`
          );
          modelHtml = `
            <div class="bg-emerald-50 border border-emerald-400 rounded-lg p-3 space-y-1.5">
              <div class="font-bold text-emerald-900">🎉 Modell in unserer Datenbank gefunden: ${escapeHtml(matchedModel.hersteller)} ${escapeHtml(matchedModel.titel)}</div>
              <p class="text-gray-700">Maximaler RAM: <strong>bis zu ${escapeHtml(matchedModel.maxRamGB)} GB ${escapeHtml(matchedModel.ramTyp)}</strong> (${escapeHtml(matchedModel.slotsInfo)})</p>
              <a href="modelle/upgrade-${slug}.html" class="inline-block bg-emerald-700 hover:bg-emerald-600 text-white font-bold px-3 py-1.5 rounded transition">
                Zur kompletten Upgrade-Anleitung für dein Modell →
              </a>
            </div>
          `;
        }

        outDiv.classList.remove("hidden");
        outDiv.innerHTML = `
          <div class="bg-white border border-indigo-300 rounded-lg p-4 space-y-3">
            <div class="font-bold text-gray-900">📊 Auswertung deiner Systemdaten:</div>
            <ul class="space-y-1 text-gray-700">
              ${parsed.manufacturer || parsed.model ? `<li><strong>Gerät / Mainboard:</strong> ${escapeHtml(parsed.manufacturer)} ${escapeHtml(parsed.model)}</li>` : ""}
              ${parsed.totalRamGB ? `<li><strong>Aktueller RAM:</strong> ${parsed.totalRamGB} GB ${escapeHtml(parsed.ramGen)} (${parsed.sticks} Modul${parsed.sticks === 1 ? "" : "e"}${parsed.speedMhz ? ", " + parsed.speedMhz + " MHz" : ""})</li>` : ""}
              ${parsed.gpuName ? `<li><strong>Grafikkarte:</strong> ${escapeHtml(parsed.gpuName)}</li>` : ""}
            </ul>

            ${modelHtml}

            <div class="flex flex-wrap gap-2 pt-1">
              <a href="${amazonUrl(ramQuery)}" target="_blank" rel="nofollow sponsored noopener noreferrer" class="bg-amber-500 hover:bg-amber-600 text-white font-bold px-3.5 py-2 rounded-lg transition">
                Passenden ${zielRam} GB ${escapeHtml(ramGen)} RAM prüfen *
              </a>
              <a href="${amazonUrl(ssdQuery)}" target="_blank" rel="nofollow sponsored noopener noreferrer" class="bg-slate-900 hover:bg-slate-800 text-white font-bold px-3.5 py-2 rounded-lg transition">
                Passende 2TB M.2 NVMe SSD prüfen *
              </a>
            </div>
          </div>
        `;
      });
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", renderScannerWidget);
  } else {
    renderScannerWidget();
  }
})();
