/* Awa, la mascotte de Jaay : une vendeuse du marché Tilène, dessinée en SVG.
 *
 *   Awa.etat("ecoute")             repos, salut, ecoute, reflexion, parle, joie, montre, regarde
 *   Awa.dire("Bonjour !")          bulle + voix du navigateur (si le son est activé) ; renvoie une promesse
 *   Awa.allerVers(element)         elle marche jusqu'à l'élément (null : retour dans son coin)
 *   Awa.son(true | false)          active ou coupe la voix
 *
 * Aucun texte venu de l'extérieur n'est lu comme du HTML : la bulle utilise textContent.
 */
(function () {
  "use strict";

  const DESSIN = `
<svg class="awa-svg" viewBox="0 0 200 270" aria-hidden="true">
  <defs>
    <pattern id="awa-wax" width="16" height="16" patternUnits="userSpaceOnUse">
      <rect width="16" height="16" fill="#1e3a8a"/>
      <circle cx="8" cy="8" r="4.4" fill="#f59e0b"/>
      <circle cx="8" cy="8" r="1.9" fill="#c2410c"/>
      <circle cx="0" cy="0" r="2.1" fill="#fde68a"/><circle cx="16" cy="0" r="2.1" fill="#fde68a"/>
      <circle cx="0" cy="16" r="2.1" fill="#fde68a"/><circle cx="16" cy="16" r="2.1" fill="#fde68a"/>
    </pattern>
    <pattern id="awa-foulard" width="14" height="14" patternUnits="userSpaceOnUse" patternTransform="rotate(35)">
      <rect width="14" height="14" fill="#f59e0b"/>
      <rect width="7" height="14" fill="#ea580c"/>
      <circle cx="10.5" cy="7" r="2" fill="#fff7ed"/>
    </pattern>
    <radialGradient id="awa-joue" cx="50%" cy="50%" r="50%">
      <stop offset="0" stop-color="#f08a6c" stop-opacity=".7"/>
      <stop offset="1" stop-color="#f08a6c" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <ellipse class="awa-ombre" cx="100" cy="259" rx="46" ry="7"/>
  <g class="awa-corps">
    <g class="awa-jambe awa-jambe-g">
      <rect x="84" y="220" width="11" height="32" rx="5" fill="#7a4a2a"/>
      <ellipse cx="88" cy="254" rx="10" ry="5" fill="#3b2416"/>
    </g>
    <g class="awa-jambe awa-jambe-d">
      <rect x="105" y="220" width="11" height="32" rx="5" fill="#7a4a2a"/>
      <ellipse cx="112" cy="254" rx="10" ry="5" fill="#3b2416"/>
    </g>
    <g class="awa-bras awa-bras-g">
      <path d="M77 140 Q63 162 61 190" stroke="url(#awa-wax)" stroke-width="19" stroke-linecap="round" fill="none"/>
      <circle cx="61" cy="196" r="8.5" fill="#8d5524"/>
    </g>
    <path class="awa-robe" d="M58 234 Q58 178 73 136 Q100 121 127 136 Q142 178 142 234 Q100 244 58 234Z" fill="url(#awa-wax)"/>
    <path d="M58 234 Q100 244 142 234" stroke="#f59e0b" stroke-width="4" fill="none" stroke-linecap="round"/>
    <path d="M86 128 Q100 142 114 128" stroke="#fbbf24" stroke-width="3.5" fill="none" stroke-linecap="round"/>
    <g class="awa-bras awa-bras-d">
      <path d="M123 140 Q137 162 139 190" stroke="url(#awa-wax)" stroke-width="19" stroke-linecap="round" fill="none"/>
      <circle cx="139" cy="196" r="8.5" fill="#8d5524"/>
    </g>
    <rect x="92" y="112" width="16" height="18" rx="6" fill="#7f4c22"/>
    <g class="awa-tete">
      <ellipse cx="69" cy="95" rx="5" ry="7.5" fill="#7f4c22"/>
      <ellipse cx="131" cy="95" rx="5" ry="7.5" fill="#7f4c22"/>
      <circle class="awa-boucle" cx="68.5" cy="106" r="3.6" fill="#fbbf24"/>
      <circle class="awa-boucle" cx="131.5" cy="106" r="3.6" fill="#fbbf24"/>
      <circle cx="100" cy="91" r="31" fill="#8d5524"/>
      <path d="M82 81 Q89 76.5 96 80" stroke="#2b1a10" stroke-width="2.6" fill="none" stroke-linecap="round"/>
      <path d="M104 80 Q111 76.5 118 81" stroke="#2b1a10" stroke-width="2.6" fill="none" stroke-linecap="round"/>
      <g class="awa-yeux">
        <g class="awa-oeil"><ellipse cx="89" cy="91" rx="4.3" ry="5.1" fill="#1b120c"/><circle cx="90.5" cy="89.2" r="1.5" fill="#fff"/></g>
        <g class="awa-oeil"><ellipse cx="111" cy="91" rx="4.3" ry="5.1" fill="#1b120c"/><circle cx="112.5" cy="89.2" r="1.5" fill="#fff"/></g>
      </g>
      <ellipse cx="80" cy="102" rx="7" ry="4.5" fill="url(#awa-joue)"/>
      <ellipse cx="120" cy="102" rx="7" ry="4.5" fill="url(#awa-joue)"/>
      <path d="M99 95 Q101.5 100 98 101" stroke="#5e3518" stroke-width="2" fill="none" stroke-linecap="round"/>
      <path class="awa-sourire" d="M90 107 Q100 116 110 107" stroke="#5b1f12" stroke-width="3" fill="none" stroke-linecap="round"/>
      <ellipse class="awa-bouche" cx="100" cy="109" rx="6" ry="5.2" fill="#5b1f12"/>
      <path class="awa-foulard" d="M66 87 Q60 44 100 40 Q142 40 134 87 Q128 62 100 60 Q74 60 66 87Z" fill="url(#awa-foulard)"/>
      <path d="M68 77 Q100 62 132 77" stroke="#c2410c" stroke-width="4" fill="none" opacity=".75"/>
      <path class="awa-noeud" d="M104 45 Q118 13 142 30 Q129 37 118 51Z" fill="url(#awa-foulard)"/>
      <path class="awa-noeud" d="M98 45 Q84 16 62 31 Q75 38 86 51Z" fill="url(#awa-foulard)"/>
    </g>
    <g class="awa-ondes" stroke="#c2410c" stroke-width="3.5" fill="none" stroke-linecap="round">
      <path d="M143 84 Q151 95 143 106"/><path d="M152 77 Q164 95 152 113"/><path d="M161 70 Q177 95 161 120"/>
    </g>
    <g class="awa-pensee" fill="#fff" stroke="#1f1712" stroke-width="2">
      <circle cx="144" cy="54" r="4"/><circle cx="157" cy="41" r="5.5"/><circle cx="173" cy="25" r="8"/>
    </g>
    <g class="awa-etincelles" fill="#f59e0b">
      <path d="M40 60 l3 8 8 3 -8 3 -3 8 -3 -8 -8 -3 8 -3z"/>
      <path d="M165 120 l2.5 6 6 2.5 -6 2.5 -2.5 6 -2.5 -6 -6 -2.5 6 -2.5z"/>
      <path d="M150 30 l2 5 5 2 -5 2 -2 5 -2 -5 -5 -2 5 -2z"/>
    </g>
  </g>
</svg>`;

  const ETATS = ["repos", "salut", "ecoute", "reflexion", "parle", "joie", "montre", "regarde"];
  const reduit = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const racine = document.createElement("div");
  racine.className = "awa";
  racine.dataset.etat = "repos";
  racine.innerHTML = '<div class="awa-bulle" role="status" aria-live="polite"><p></p></div><div class="awa-pivot">' + DESSIN + "</div>";
  const bulle = racine.querySelector(".awa-bulle");
  const texteBulle = bulle.querySelector("p");
  const pivot = racine.querySelector(".awa-pivot");

  let position = { x: -400, y: 0 };
  let cible = null;
  let sonActif = localStorage.getItem("jaay.son") !== "non";
  let interagi = false;
  let jeton = 0;
  let minuterieBulle = null;
  let minuterieMarche = null;

  const petit = () => window.innerWidth < 760;
  const taille = () => (petit() ? { l: 78, h: 105 } : { l: 132, h: 178 });

  function etat(nom) {
    if (ETATS.includes(nom)) racine.dataset.etat = nom;
  }

  function coin() {
    const t = taille();
    return { x: window.innerWidth - t.l - (petit() ? 10 : 28), y: window.innerHeight - t.h - (petit() ? 78 : 18) };
  }

  function placer(x, y, marcher) {
    const t = taille();
    x = Math.max(6, Math.min(x, window.innerWidth - t.l - 6));
    y = Math.max(70, Math.min(y, window.innerHeight - t.h - (petit() ? 74 : 10)));
    const distance = Math.hypot(x - position.x, y - position.y);
    if (distance < 4) return;
    pivot.classList.toggle("vers-gauche", x < position.x - 2);
    if (marcher && distance > 40 && !reduit) {
      racine.classList.add("marche");
      clearTimeout(minuterieMarche);
      minuterieMarche = setTimeout(() => racine.classList.remove("marche"), 1150);
    }
    racine.classList.toggle("suit", !marcher);
    position = { x, y };
    racine.style.setProperty("--x", x + "px");
    racine.style.setProperty("--y", y + "px");
    racine.style.setProperty("--l", t.l + "px");
    // La bulle part du côté où il y a le plus de place, pour ne pas cacher ce qu'Awa montre.
    // La bulle part à 30 % du bord d'Awa (voir .awa-bulle) ; elle ne dépasse jamais de l'écran.
    const placeDroite = window.innerWidth - (x + t.l * 0.3) - 8;
    const placeGauche = x + t.l * 0.7 - 8;
    const aDroite = placeDroite >= 300 || placeDroite > placeGauche;
    racine.classList.toggle("bulle-a-droite", aDroite);
    racine.style.setProperty("--bulle-max", Math.max(160, Math.min(300, aDroite ? placeDroite : placeGauche)) + "px");
  }

  function calculer(element) {
    if (!element || !element.isConnected) return coin();
    const r = element.getBoundingClientRect();
    const t = taille();
    if (petit()) return { x: r.left + r.width / 2 - t.l / 2, y: coin().y };
    let x = r.right + 18;
    if (x + t.l > window.innerWidth - 6) x = r.left - t.l - 18;
    if (x < 6) return coin();
    return { x, y: r.top + r.height / 2 - t.h * 0.55 };
  }

  function allerVers(element) {
    cible = element || null;
    const p = calculer(cible);
    placer(p.x, p.y, true);
  }

  let attente = false;
  function suivre() {
    if (attente) return;
    attente = true;
    requestAnimationFrame(() => {
      attente = false;
      const p = calculer(cible);
      placer(p.x, p.y, false);
    });
  }
  window.addEventListener("scroll", suivre, { passive: true });
  window.addEventListener("resize", suivre);

  // ----------------------------------------------------------------- voix
  let voix = null;
  function choisirVoix() {
    if (!("speechSynthesis" in window)) return;
    const francaises = speechSynthesis.getVoices().filter(v => (v.lang || "").toLowerCase().startsWith("fr"));
    voix = francaises.find(v => /amelie|audrey|denise|julie|marie|aurelie|google français|female|femme/i.test(v.name))
      || francaises[0] || null;
  }
  if ("speechSynthesis" in window) {
    choisirVoix();
    speechSynthesis.onvoiceschanged = choisirVoix;
  }
  window.addEventListener("pointerdown", () => { interagi = true; }, { once: true, capture: true });

  function pourLaVoix(texte) {
    return texte
      .replace(/[\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}\u{FE0F}]/gu, "")
      .replace(/«|»/g, "")
      .replace(/\bF CFA\b/g, "francs")
      .replace(/(\d)\s+(\d{3})/g, "$1$2")
      .trim();
  }

  function parler(texte, monJeton) {
    return new Promise(fin => {
      const parole = pourLaVoix(texte);
      const repli = () => setTimeout(fin, Math.min(6000, 1200 + parole.length * 45));
      if (!sonActif || !interagi || !("speechSynthesis" in window) || !parole) return repli();
      speechSynthesis.cancel();
      const enonce = new SpeechSynthesisUtterance(parole);
      enonce.lang = "fr-FR";
      if (voix) enonce.voice = voix;
      enonce.rate = 1.03;
      enonce.pitch = 1.08;
      let termine = false;
      const finir = () => { if (!termine) { termine = true; fin(); } };
      enonce.onend = finir;
      enonce.onerror = finir;
      setTimeout(finir, 2500 + parole.length * 90);     // filet de sécurité
      if (monJeton === jeton) speechSynthesis.speak(enonce);
      else finir();
    });
  }

  // ----------------------------------------------------------------- bulle
  async function dire(texte, options) {
    const o = Object.assign({ pendant: "parle", apres: "repos", garder: 4500 }, options || {});
    const monJeton = ++jeton;
    clearTimeout(minuterieBulle);
    texteBulle.textContent = "";
    bulle.classList.add("visible");
    etat(o.pendant);

    if (reduit) {
      texteBulle.textContent = texte;
    } else {
      let i = 0;
      const pas = Math.max(1, Math.round(texte.length / 60));
      (function taper() {
        if (monJeton !== jeton) return;
        i = Math.min(texte.length, i + pas);
        texteBulle.textContent = texte.slice(0, i);
        if (i < texte.length) setTimeout(taper, 18);
      })();
    }

    if (o.voix === false) await new Promise(fin => setTimeout(fin, Math.min(5000, 900 + texte.length * 40)));
    else await parler(texte, monJeton);
    if (monJeton !== jeton) return;
    texteBulle.textContent = texte;
    etat(o.apres);
    minuterieBulle = setTimeout(() => { if (monJeton === jeton) bulle.classList.remove("visible"); }, o.garder);
  }

  function taire() {
    jeton++;
    if ("speechSynthesis" in window) speechSynthesis.cancel();
    bulle.classList.remove("visible");
    etat("repos");
  }

  function son(actif) {
    if (typeof actif === "boolean") {
      sonActif = actif;
      localStorage.setItem("jaay.son", actif ? "oui" : "non");
      if (!actif && "speechSynthesis" in window) speechSynthesis.cancel();
    }
    return sonActif;
  }

  // Un clic sur Awa : elle salue
  const BONJOURS = [
    "Na nga def ? Moi c'est Awa, je t'aide à trouver les bons produits du marché.",
    "Pose-moi une question, je cherche dans le catalogue pour toi !",
    "Vendeuse ? Une photo, un vocal, et je m'occupe du reste.",
  ];
  let indexBonjour = 0;
  pivot.addEventListener("click", () => {
    interagi = true;
    dire(BONJOURS[indexBonjour++ % BONJOURS.length], { pendant: "salut", apres: "repos" });
  });

  function monter() {
    document.body.appendChild(racine);
    const p = coin();
    position = { x: window.innerWidth + 40, y: p.y };
    racine.style.setProperty("--x", position.x + "px");
    racine.style.setProperty("--y", position.y + "px");
    racine.style.setProperty("--l", taille().l + "px");
    requestAnimationFrame(() => requestAnimationFrame(() => allerVers(cible)));
  }
  if (document.body) monter(); else document.addEventListener("DOMContentLoaded", monter);

  window.Awa = { etat, dire, taire, allerVers, son };
})();
