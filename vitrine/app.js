/* Jaay — l'application : Marché, Awa (assistant), Vendre (dépôt + suivi en direct), Valider.
 *
 * Fonctions appelées (adresses dans config.js, contrat dans CONTRAT.md) :
 *   catalogue  GET                           → produits publiés
 *   assistant  POST {question}               → {reponse, produits, bloque, mode?}
 *   depot      POST + x-code-vendeuse        → {id, photo, vocal} (autorisations de dépôt S3)
 *   validation GET / PUT + x-code-vendeuse   → brouillons, puis publication
 *   coulisses  GET                           → activité des fonctions, lue dans CloudWatch
 *
 * Sécurité : tout texte venu des fonctions est posé avec textContent (jamais innerHTML),
 * et le code vendeuse ne reste qu'en mémoire, le temps de la visite.
 */
(function () {
  "use strict";

  const API = window.CONFIG || {};
  const reduit = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const RAYONS = {
    "fruits-legumes": { nom: "Fruits et légumes", emoji: "🥭" },
    "epices": { nom: "Épices", emoji: "🌶️" },
    "tissus": { nom: "Tissus", emoji: "🧵" },
    "artisanat": { nom: "Artisanat", emoji: "🧺" },
    "cosmetiques": { nom: "Cosmétiques", emoji: "🧴" },
  };
  const UNITES = ["kilo", "sachet", "litre", "mètre", "pièce", "tas"];
  const SUGGESTIONS = [
    "Avez-vous du bissap à moins de 1 500 F ?",
    "Qu'avez-vous comme fruits ?",
    "Quels tissus avez-vous ?",
    "Vous me livrez demain à Ouakam ?",
  ];

  // Étiquettes de Rekognition (en anglais, de la plus sûre à la moins sûre) → nom de produit en français.
  // Les catégories trop générales (Food, Fruit, Plant, Produce…) sont volontairement absentes.
  const TRADUCTIONS = {
    Mango: "Mangue", Banana: "Banane", Orange: "Orange", Lemon: "Citron", Lime: "Citron vert", Apple: "Pomme",
    Pineapple: "Ananas", Watermelon: "Pastèque", Melon: "Melon", Papaya: "Papaye", Coconut: "Noix de coco",
    Avocado: "Avocat", Grapes: "Raisin", Tomato: "Tomate", Onion: "Oignon", Potato: "Pomme de terre",
    "Sweet Potato": "Patate douce", Carrot: "Carotte", Cabbage: "Chou", Lettuce: "Salade", "Bell Pepper": "Poivron",
    Pepper: "Piment", Okra: "Gombo", Eggplant: "Aubergine", Cucumber: "Concombre", Garlic: "Ail", Ginger: "Gingembre",
    Peanut: "Arachide", Nut: "Noix", Bean: "Haricots", Rice: "Riz", Hibiscus: "Bissap", Tea: "Thé", Honey: "Miel",
    Fish: "Poisson", Egg: "Œufs", Bread: "Pain", Soap: "Savon", Lotion: "Crème", Perfume: "Parfum",
    Cosmetics: "Cosmétique", Basket: "Panier", Pottery: "Poterie", Jar: "Jarre", Vase: "Vase", Bowl: "Bol",
    Necklace: "Collier", Bracelet: "Bracelet", Earring: "Boucles d'oreilles", Jewelry: "Bijou", Bead: "Perles",
    Handbag: "Sac à main", Bag: "Sac", Shoe: "Chaussures", Sandal: "Sandales", Hat: "Chapeau", Scarf: "Foulard",
    Dress: "Robe", Shirt: "Chemise", Textile: "Tissu", Fabric: "Tissu", Drum: "Djembé", Mask: "Masque",
    Sculpture: "Sculpture", Spice: "Épices", Pumpkin: "Courge", Corn: "Maïs", Chili: "Piment",
  };

  const memoire = {
    produits: null,
    code: "",
    vendeuse: localStorage.getItem("jaay.vendeuse") || "",
    salue: {},
  };

  // ----------------------------------------------------------------- outils
  function h(balise, proprietes, ...enfants) {
    const el = document.createElement(balise);
    for (const [cle, valeur] of Object.entries(proprietes || {})) {
      if (valeur == null || valeur === false) continue;
      if (cle === "class") el.className = valeur;
      else if (cle === "style") el.style.cssText = valeur;
      else if (cle.startsWith("on") && typeof valeur === "function") el.addEventListener(cle.slice(2), valeur);
      else if (cle === "value") el.value = valeur;
      else el.setAttribute(cle, valeur === true ? "" : valeur);
    }
    for (const enfant of enfants.flat(Infinity)) {
      if (enfant == null || enfant === false) continue;
      el.append(enfant instanceof Node ? enfant : document.createTextNode(String(enfant)));
    }
    return el;
  }
  const pause = ms => new Promise(ok => setTimeout(ok, ms));
  const fmt = n => new Intl.NumberFormat("fr-FR").format(n);
  const capitaliser = t => (t ? t.charAt(0).toUpperCase() + t.slice(1) : "");
  const initiale = t => (t || "?").trim().charAt(0).toUpperCase();
  const sansAccents = t => (t || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const normaliserPrenom = t => sansAccents(t).trim().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 30);
  const article = u => (u === "pièce" ? "la" : "le");
  const prixTexte = p => (p.prix != null ? `${fmt(p.prix)} F / ${p.unite || "pièce"}` : "Prix à venir");
  const nomDepuisPhoto = etiquettes => {
    for (const e of etiquettes || []) if (TRADUCTIONS[e]) return TRADUCTIONS[e];
    return null;
  };

  // Photo convertie en JPEG de 1 280 px au plus avant l'envoi : Rekognition n'accepte que JPEG et PNG,
  // et l'autorisation de dépôt refuse les fichiers de plus de 5 Mo.
  async function lireImage(fichier) {
    if (window.createImageBitmap) {
      try { return await createImageBitmap(fichier, { imageOrientation: "from-image" }); } catch (e) { /* essai suivant */ }
    }
    const url = URL.createObjectURL(fichier);
    try {
      const img = new Image();
      img.src = url;
      await img.decode();
      return img;
    } finally {
      URL.revokeObjectURL(url);
    }
  }

  async function compresser(fichier, cote = 1280, qualite = 0.82) {
    const image = await lireImage(fichier);
    const largeur = image.naturalWidth || image.width;
    const hauteur = image.naturalHeight || image.height;
    if (!largeur || !hauteur) throw new Error("Image vide.");
    const echelle = Math.min(1, cote / Math.max(largeur, hauteur));
    const toile = document.createElement("canvas");
    toile.width = Math.round(largeur * echelle);
    toile.height = Math.round(hauteur * echelle);
    const ctx = toile.getContext("2d");
    ctx.fillStyle = "#fff";                       // un PNG transparent devient blanc, pas noir
    ctx.fillRect(0, 0, toile.width, toile.height);
    ctx.drawImage(image, 0, 0, toile.width, toile.height);
    if (image.close) image.close();
    const jpeg = await new Promise(ok => toile.toBlob(ok, "image/jpeg", qualite));
    if (!jpeg) throw new Error("Conversion en JPEG impossible.");
    return jpeg;
  }

  function toast(texte, erreur) {
    const t = h("div", { class: "toast" + (erreur ? " erreur" : "") }, texte);
    document.getElementById("toasts").append(t);
    setTimeout(() => { t.classList.add("sortie"); setTimeout(() => t.remove(), 300); }, 3600);
  }

  function confettis() {
    if (reduit) return;
    const couleurs = ["#c2410c", "#f59e0b", "#1e3a8a", "#15803d", "#fde68a", "#ea580c"];
    for (let i = 0; i < 70; i++) {
      const c = h("span", { class: "confetti" });
      c.style.left = Math.random() * 100 + "vw";
      c.style.background = couleurs[i % couleurs.length];
      c.style.setProperty("--dx", (Math.random() * 240 - 120) + "px");
      c.style.setProperty("--rot", (Math.random() * 1080 - 540) + "deg");
      c.style.setProperty("--duree", (1.8 + Math.random() * 1.6) + "s");
      c.style.animationDelay = Math.random() * .3 + "s";
      document.body.append(c);
      setTimeout(() => c.remove(), 4000);
    }
  }

  function animerNombre(el, cible) {
    if (reduit || cible < 2) { el.textContent = String(cible); return; }
    const debut = performance.now();
    (function tic(t) {
      const avance = Math.min(1, (t - debut) / 900);
      el.textContent = String(Math.round(cible * (1 - Math.pow(1 - avance, 3))));
      if (avance < 1) requestAnimationFrame(tic);
    })(debut);
  }

  async function appeler(url, options) {
    if (!url) throw new Error("Adresse du service manquante dans config.js.");
    let reponse;
    try {
      reponse = await fetch(url, options);
    } catch (e) {
      throw new Error("Pas de connexion au service. Vérifiez votre réseau.");
    }
    let donnees = {};
    try { donnees = await reponse.json(); } catch (e) { /* corps vide */ }
    if (!reponse.ok) {
      const erreur = new Error(donnees.erreur || "Le service ne répond pas pour le moment.");
      erreur.statut = reponse.status;
      throw erreur;
    }
    return donnees;
  }

  const validation = (methode, corps) => appeler(API.validation, {
    method: methode,
    headers: { "x-code-vendeuse": memoire.code, "content-type": "application/json" },
    body: corps ? JSON.stringify(corps) : undefined,
  });

  async function chargerCatalogue() {
    if (!memoire.produits) {
      const d = await appeler(API.catalogue);
      memoire.produits = d.produits || [];
    }
    return memoire.produits;
  }

  function champ(libelle, entree, aide) {
    return h("div", { class: "champ" }, h("label", { for: entree.id }, libelle), entree, aide ? h("span", { class: "aide" }, aide) : null);
  }

  function choix(options, valeur, auChangement) {
    const boutons = options.map(([v, libelle]) => {
      const b = h("button", { type: "button", class: "puce" + (v === valeur ? " actif" : "") }, libelle);
      b.addEventListener("click", () => { boutons.forEach(x => x.classList.toggle("actif", x === b)); auChangement(v); });
      return b;
    });
    return h("div", { class: "puces" }, boutons);
  }

  function vide(emoji, texte, action) {
    return h("div", { class: "vide", style: "grid-column:1/-1" }, h("div", { class: "grand" }, emoji), h("p", {}, texte), action || null);
  }

  // ----------------------------------------------------------------- cartes et fiche
  function carteProduit(p, i) {
    const r = RAYONS[p.rayon] || { nom: "Marché", emoji: "🛍️" };
    const photo = h("div", { class: "carte-photo", "data-emoji": r.emoji });
    if (p.photo_url) {
      const img = h("img", { src: p.photo_url, alt: p.produit || "Produit", loading: "lazy" });
      img.addEventListener("error", () => { img.remove(); photo.classList.add("sans-photo"); });
      photo.append(img);
    } else {
      photo.classList.add("sans-photo");
    }
    if (p.prix != null) photo.append(h("span", { class: "carte-prix-badge" }, `${fmt(p.prix)} F`));
    return h("button", { class: "carte", style: `--i:${i || 0}`, type: "button", onclick: () => ouvrirFiche(p) },
      photo,
      h("div", { class: "carte-corps" },
        h("span", { class: "carte-rayon" }, `${r.emoji} ${r.nom}`),
        h("h3", {}, p.produit || "Produit"),
        h("span", { class: "aide" }, p.unite ? `le ${p.unite}` : ""),
        p.vendeuse ? h("span", { class: "carte-vendeuse" }, h("span", { class: "avatar" }, initiale(p.vendeuse)), capitaliser(p.vendeuse)) : null));
  }

  function ouvrirFiche(p) {
    const r = RAYONS[p.rayon] || { nom: "Marché", emoji: "🛍️" };
    const photo = h("div", { class: "fiche-photo", "data-emoji": r.emoji });
    if (p.photo_url) {
      const img = h("img", { src: p.photo_url, alt: p.produit || "Produit" });
      img.addEventListener("error", () => { img.remove(); photo.classList.add("sans-photo"); });
      photo.append(img);
    } else photo.classList.add("sans-photo");
    const fermer = h("button", { class: "fermer", type: "button", "aria-label": "Fermer" }, "✕");
    photo.append(fermer);
    const fiche = h("div", { class: "fiche", role: "dialog", "aria-modal": "true", "aria-label": p.produit || "Produit" },
      photo,
      h("div", { class: "fiche-corps" },
        h("span", { class: "etiquette etiquette-terre" }, `${r.emoji} ${r.nom}`),
        h("h2", {}, p.produit || "Produit"),
        h("div", { class: "fiche-prix" }, prixTexte(p)),
        h("p", { class: "fiche-description" }, p.description || "La vendeuse n'a pas encore écrit de description."),
        p.vendeuse ? h("p", { class: "carte-vendeuse" }, h("span", { class: "avatar" }, initiale(p.vendeuse)), `Vendu par ${capitaliser(p.vendeuse)} · marché Tilène`) : null,
        h("div", { class: "actions" },
          h("a", { class: "btn btn-primaire", href: "#/assistant?q=" + encodeURIComponent(`Parle-moi de ${p.produit || "ce produit"}`) }, "💬 Demander à Awa"))));
    const voile = h("div", { class: "voile" }, fiche);
    const clavier = e => { if (e.key === "Escape") fermerFiche(); };
    function fermerFiche() { voile.remove(); document.removeEventListener("keydown", clavier); }
    voile.addEventListener("click", e => { if (e.target === voile) fermerFiche(); });
    fermer.addEventListener("click", fermerFiche);
    fiche.querySelector("a").addEventListener("click", fermerFiche);
    document.addEventListener("keydown", clavier);
    document.body.append(voile);
    fermer.focus();
    Awa.etat("regarde");
    setTimeout(() => Awa.etat("repos"), 1800);
  }

  // ----------------------------------------------------------------- vue : Marché
  function vueMarche() {
    let filtre = "";
    let texte = "";
    const grille = h("div", { class: "grille" }, Array.from({ length: 6 }, () => h("div", { class: "squelette" })));
    const compte = { produits: h("b", {}, "–"), vendeuses: h("b", {}, "–"), rayons: h("b", {}, "–") };
    const resume = h("span", { class: "aide" });

    const recherche = h("input", {
      class: "entree-texte", type: "search", placeholder: "Bissap, mangue, wax, karité…", "aria-label": "Rechercher un produit",
      oninput: e => { texte = e.target.value; afficher(); },
    });
    const puces = choix([["", "✨ Tout"], ...Object.entries(RAYONS).map(([id, r]) => [id, `${r.emoji} ${r.nom}`])], "", v => { filtre = v; afficher(); });

    function correspond(p) {
      if (!texte.trim()) return true;
      const tout = sansAccents([p.produit, p.description, p.vendeuse, (RAYONS[p.rayon] || {}).nom].join(" "));
      return sansAccents(texte).split(/\s+/).filter(Boolean).every(m => tout.includes(m));
    }

    function afficher() {
      const tous = memoire.produits || [];
      const liste = tous.filter(p => (!filtre || p.rayon === filtre) && correspond(p));
      resume.textContent = tous.length ? `${liste.length} produit${liste.length > 1 ? "s" : ""}` : "";
      if (!liste.length) {
        grille.replaceChildren(tous.length
          ? vide("🔎", "Rien ne correspond. Essayez un autre mot, ou demandez à Awa.", h("a", { class: "btn btn-fantome", href: "#/assistant" }, "💬 Demander à Awa"))
          : vide("🧺", "Le marché s'installe : les premiers produits arrivent.", h("a", { class: "btn btn-primaire", href: "#/vendre" }, "📷 Je suis vendeuse")));
      } else {
        grille.replaceChildren(...liste.map(carteProduit));
      }
    }

    chargerCatalogue()
      .then(produits => {
        animerNombre(compte.produits, produits.length);
        animerNombre(compte.vendeuses, new Set(produits.map(p => p.vendeuse).filter(Boolean)).size);
        animerNombre(compte.rayons, new Set(produits.map(p => p.rayon).filter(Boolean)).size);
        afficher();
      })
      .catch(() => grille.replaceChildren(vide("📡", "Le catalogue ne répond pas. Réessayez dans un instant.")));

    const etapes = [
      ["📷", "Une photo", "Amazon Rekognition reconnaît le produit et choisit le rayon."],
      ["🎤", "Un vocal", "Amazon Transcribe écoute le nom, le prix et l'unité, en français."],
      ["✍️", "Une description", "Amazon Bedrock rédige deux ou trois phrases, sous garde-fou."],
      ["✅", "La vendeuse valide", "Rien n'est publié sans son accord. Puis Awa répond aux clients."],
    ];

    const noeud = h("div", {},
      h("section", { class: "hero" },
        h("div", { class: "flotteurs", "aria-hidden": "true" }, h("span", {}, "🥭"), h("span", {}, "🧺"), h("span", {}, "🌶️"), h("span", {}, "🧵"), h("span", {}, "🧴")),
        h("p", { class: "hero-sur" }, "Marché Tilène · Dakar"),
        h("h1", {}, "Le marché, ", h("em", {}, "dans votre poche.")),
        h("p", { class: "hero-texte" }, "Des produits photographiés et décrits par les vendeuses elles-mêmes. Une question ? Awa, notre assistante, vous répond à toute heure."),
        h("div", { class: "hero-actions" },
          h("a", { class: "btn btn-blanc", href: "#/assistant" }, "💬 Parler à Awa"),
          h("a", { class: "btn btn-fantome", href: "#/vendre" }, "📷 Je suis vendeuse"))),
      h("div", { class: "chiffres" },
        h("div", { class: "chiffre" }, compte.produits, h("span", {}, "produits")),
        h("div", { class: "chiffre" }, compte.vendeuses, h("span", {}, "vendeuses")),
        h("div", { class: "chiffre" }, compte.rayons, h("span", {}, "rayons"))),
      h("div", { class: "barre-outils" }, h("div", { class: "recherche" }, recherche), puces),
      h("div", { class: "titre-section" }, h("h2", {}, "Sur les étals aujourd'hui"), resume),
      grille,
      h("div", { class: "titre-section" }, h("h2", {}, "Comment ça marche")),
      h("div", { class: "grille" }, etapes.map(([e, t, d], i) =>
        h("div", { class: "chiffre", style: `text-align:left;animation:monter .6s var(--doux) both;animation-delay:${i * 90}ms` },
          h("div", { style: "font-size:2rem" }, e), h("h3", { style: "margin:.4rem 0 .2rem" }, t), h("span", {}, d)))),
      h("p", { class: "aide", style: "text-align:center;margin-top:40px" }, "Données fictives · Projet Cloud & IA · Orange Digital Center"));

    return {
      noeud,
      monte() {
        Awa.allerVers(null);
        if (!memoire.salue.marche) {
          memoire.salue.marche = true;
          setTimeout(() => Awa.dire("Bienvenue au marché Tilène ! Je suis Awa. Touche-moi, ou pose-moi une question dans l'onglet Awa.", { pendant: "salut" }), 500);
        }
      },
    };
  }

  // ----------------------------------------------------------------- vue : Assistant
  function vueAssistant() {
    const fil = h("div", { class: "fil", "aria-live": "polite" });
    const entree = h("input", { type: "text", maxlength: "300", placeholder: "Avez-vous du bissap à moins de 1 500 F ?", "aria-label": "Votre question", enterkeyhint: "send" });
    const Reconnaissance = window.SpeechRecognition || window.webkitSpeechRecognition;
    const micro = Reconnaissance ? h("button", { class: "rond rond-clair", type: "button", "aria-label": "Poser la question à voix haute" }, "🎤") : null;
    const formulaire = h("form", { class: "composer" }, micro, entree, h("button", { class: "rond rond-terre", type: "submit", "aria-label": "Envoyer" }, "➤"));
    let occupe = false;
    let ecoute = null;

    function messageAwa(...contenu) {
      const m = h("div", { class: "message awa-msg" }, h("span", { class: "mini-awa", "aria-hidden": "true" }, "A"), h("div", { class: "contenu" }, contenu));
      fil.append(m);
      return m;
    }
    const defiler = () => fil.lastElementChild && fil.lastElementChild.scrollIntoView({ behavior: reduit ? "auto" : "smooth", block: "nearest" });

    async function poser(question) {
      question = (question || "").replace(/\s+/g, " ").trim();
      if (!question || occupe) return;
      occupe = true;
      entree.value = "";
      fil.append(h("div", { class: "message client" }, h("div", { class: "contenu" }, question)));
      const attente = messageAwa(h("span", { class: "points", "aria-label": "Awa réfléchit" }, h("i"), h("i"), h("i")));
      defiler();
      Awa.taire();
      Awa.etat("reflexion");
      try {
        const d = await appeler(API.assistant, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ question }) });
        attente.remove();
        const reponse = String(d.reponse || "").replace(/\s*\(Recherche simple[^)]*\)\s*$/, "");
        const contenu = [h("p", { style: "margin:0" }, reponse)];
        if (d.bloque) contenu.push(h("span", { class: "etiquette etiquette-indigo bouclier" }, "🛡️ Garde-fou : je ne parle que des produits du marché"));
        if (d.mode === "secours") contenu.push(h("span", { class: "etiquette etiquette-safran bouclier" }, "🔎 Recherche simple dans le catalogue"));
        if (d.produits && d.produits.length) contenu.push(h("div", { class: "cites" }, d.produits.map(carteProduit)));
        messageAwa(contenu);
        defiler();
        Awa.dire(reponse, { pendant: "parle", apres: d.produits && d.produits.length ? "montre" : "repos" });
      } catch (e) {
        attente.remove();
        messageAwa(h("p", { style: "margin:0" }, e.message));
        Awa.dire("Oups, je n'arrive pas à joindre le catalogue. Réessaie dans un instant.", { pendant: "reflexion" });
      }
      occupe = false;
    }

    formulaire.addEventListener("submit", e => { e.preventDefault(); poser(entree.value); });

    if (micro) {
      micro.addEventListener("click", () => {
        if (ecoute) { ecoute.stop(); return; }
        Awa.taire();
        ecoute = new Reconnaissance();
        ecoute.lang = "fr-FR";
        ecoute.interimResults = true;
        ecoute.onresult = e => { entree.value = Array.from(e.results).map(r => r[0].transcript).join(""); };
        ecoute.onerror = () => toast("Je n'ai pas pu utiliser le micro.", true);
        ecoute.onend = () => {
          micro.classList.remove("ecoute");
          ecoute = null;
          Awa.etat("repos");
          if (entree.value.trim()) poser(entree.value);
        };
        micro.classList.add("ecoute");
        Awa.etat("ecoute");
        ecoute.start();
      });
    }

    messageAwa(h("p", { style: "margin:0" }, "Bonjour ! Je connais tous les produits publiés du marché Tilène. Que cherchez-vous ?"));

    const noeud = h("div", { class: "discussion-zone" },
      h("header", { class: "entete-vue" },
        h("h1", {}, "Awa vous répond"),
        h("p", {}, "Prix, produits, rayons : Awa répond uniquement à partir du catalogue, et ne promet ni livraison ni remise.")),
      fil,
      h("div", { class: "puces" }, SUGGESTIONS.map(s => h("button", { class: "puce", type: "button", onclick: () => poser(s) }, s))),
      formulaire);

    return {
      noeud,
      monte() {
        Awa.allerVers(fil);
        const q = new URLSearchParams(location.hash.split("?")[1] || "").get("q");
        if (q) { poser(q); return; }
        if (!memoire.salue.assistant) {
          memoire.salue.assistant = true;
          Awa.dire("Pose-moi ta question, à l'écrit ou au micro !", { pendant: "salut" });
        }
        entree.focus({ preventScroll: true });
      },
      quitte() { if (ecoute) { ecoute.onend = null; ecoute.stop(); } },
    };
  }

  // ----------------------------------------------------------------- vue : Vendre
  function vueVendre() {
    const depot = { photo: null, vocal: null };
    const barres = [0, 1, 2, 3].map(() => h("span"));
    const scene = h("div");
    const nettoyages = [];
    let actif = true;

    function aller(n) {
      nettoyages.splice(0).forEach(f => f());
      barres.forEach((b, i) => b.classList.toggle("fait", i <= n));
      const vue = [etapeIdentite, etapePhoto, etapeVocal, etapeSuivi][n]();
      scene.replaceChildren(vue);
      setTimeout(() => Awa.allerVers(vue), 60);
    }

    // 1. Qui êtes-vous ?
    function etapeIdentite() {
      const prenom = h("input", { id: "v-prenom", value: memoire.vendeuse, autocomplete: "given-name", placeholder: "awa", autocapitalize: "off" });
      const code = h("input", { id: "v-code", type: "password", value: memoire.code, autocomplete: "off", placeholder: "Code de la coopérative" });
      const form = h("form", { class: "etape" },
        h("h2", {}, "Bonjour 👋"),
        h("p", {}, "Dites-nous qui vous êtes : votre prénom apparaîtra sur vos produits."),
        champ("Votre prénom", prenom, "Lettres et chiffres, par exemple « awa » ou « fatou-2 »."),
        champ("Code vendeuse", code, "Donné par la coopérative. Il n'est jamais enregistré sur ce téléphone."),
        h("div", { class: "actions" }, h("button", { class: "btn btn-primaire btn-large", type: "submit" }, "C'est parti →")));
      form.addEventListener("submit", e => {
        e.preventDefault();
        const n = normaliserPrenom(prenom.value);
        if (!n) { toast("Écrivez votre prénom.", true); prenom.focus(); return; }
        if (!code.value.trim()) { toast("Il faut le code vendeuse.", true); code.focus(); return; }
        memoire.vendeuse = n;
        memoire.code = code.value.trim();
        localStorage.setItem("jaay.vendeuse", n);
        aller(1);
      });
      Awa.dire("Bonjour ! Donne-moi ton prénom et le code de la coopérative.", { pendant: "salut" });
      return form;
    }

    // 2. La photo
    function etapePhoto() {
      const fichier = h("input", { type: "file", accept: "image/*", capture: "environment", hidden: true });
      const zone = h("label", { class: "depot-photo" }, fichier, h("span", { class: "grand" }, "📷"), h("span", {}, "Prendre ou choisir une photo"), h("span", { class: "aide" }, "Le produit bien visible, à la lumière du jour"));
      const suivant = h("button", { class: "btn btn-primaire", type: "button", disabled: !depot.photo, onclick: () => aller(2) }, "Suivant : le vocal →");
      const apercu = () => {
        let img = zone.querySelector("img");
        if (!img) { img = h("img", { alt: "Aperçu de la photo" }); zone.append(img); }
        img.src = URL.createObjectURL(depot.photo);
      };
      if (depot.photo) apercu();
      fichier.addEventListener("change", async () => {
        const f = fichier.files[0];
        if (!f) return;
        try {
          depot.photo = await compresser(f);
        } catch (e) {
          toast("Cette image n'a pas pu être lue. Essayez une autre photo.", true);
          return;
        }
        apercu();
        zone.classList.add("scan");
        Awa.dire("Je regarde ta photo…", { pendant: "regarde", apres: "regarde" });
        setTimeout(() => {
          zone.classList.remove("scan");
          suivant.disabled = false;
          Awa.dire("Belle photo ! Maintenant, le vocal.", { pendant: "joie" });
        }, 1700);
      });
      Awa.dire("Montre-moi ton produit en photo !", { pendant: "montre", apres: "montre" });
      return h("section", { class: "etape" },
        h("h2", {}, "Votre photo"),
        h("p", {}, "Awa va reconnaître le produit et choisir le bon rayon."),
        zone,
        h("div", { class: "actions" }, h("button", { class: "btn btn-fantome", type: "button", onclick: () => aller(0) }, "← Retour"), suivant));
    }

    // 3. Le vocal
    function etapeVocal() {
      const micro = h("button", { class: "micro", type: "button", "aria-label": "Enregistrer le vocal" }, depot.vocal ? "🔁" : "🎤");
      const minuteur = h("div", { class: "minuteur" }, "0:00");
      const lecteur = h("audio", { controls: true, hidden: !depot.vocal });
      if (depot.vocal) lecteur.src = URL.createObjectURL(depot.vocal);
      const envoyer = h("button", { class: "btn btn-primaire btn-large", type: "button", disabled: !depot.vocal }, "Envoyer à Awa ✨");
      let enregistreur = null;
      let flux = null;
      let contexte = null;
      let boucle = 0;
      let chrono = 0;

      function arreter() {
        clearInterval(chrono);
        cancelAnimationFrame(boucle);
        if (contexte) contexte.close().catch(() => {});
        contexte = null;
        if (flux) flux.getTracks().forEach(piste => piste.stop());
        flux = null;
        micro.classList.remove("enregistre");
        micro.style.setProperty("--niveau", 0);
      }

      micro.addEventListener("click", async () => {
        if (enregistreur && enregistreur.state === "recording") { enregistreur.stop(); return; }
        Awa.taire();
        try {
          flux = await navigator.mediaDevices.getUserMedia({ audio: true });
        } catch (e) {
          toast("Micro indisponible : autorisez-le dans le navigateur.", true);
          return;
        }
        const morceaux = [];
        enregistreur = new MediaRecorder(flux);
        enregistreur.ondataavailable = e => { if (e.data && e.data.size) morceaux.push(e.data); };
        enregistreur.onstop = () => {
          arreter();
          depot.vocal = new Blob(morceaux, { type: enregistreur.mimeType || "audio/webm" });
          lecteur.src = URL.createObjectURL(depot.vocal);
          lecteur.hidden = false;
          envoyer.disabled = false;
          micro.textContent = "🔁";
          micro.setAttribute("aria-label", "Recommencer le vocal");
          Awa.dire("C'est noté ! Tu peux réécouter, puis envoyer.", { pendant: "joie" });
        };
        try {
          contexte = new (window.AudioContext || window.webkitAudioContext)();
          const analyse = contexte.createAnalyser();
          analyse.fftSize = 256;
          contexte.createMediaStreamSource(flux).connect(analyse);
          const tampon = new Uint8Array(analyse.frequencyBinCount);
          (function mesurer() {
            analyse.getByteTimeDomainData(tampon);
            let crete = 0;
            for (const v of tampon) crete = Math.max(crete, Math.abs(v - 128));
            micro.style.setProperty("--niveau", Math.min(1, crete / 55).toFixed(2));
            boucle = requestAnimationFrame(mesurer);
          })();
        } catch (e) { /* pas d'indicateur de niveau : l'enregistrement marche quand même */ }
        const debut = Date.now();
        chrono = setInterval(() => {
          const s = Math.floor((Date.now() - debut) / 1000);
          minuteur.textContent = `0:${String(s).padStart(2, "0")}`;
          if (s >= 30 && enregistreur.state === "recording") enregistreur.stop();
        }, 250);
        enregistreur.start();
        micro.classList.add("enregistre");
        micro.textContent = "⏹";
        micro.setAttribute("aria-label", "Arrêter l'enregistrement");
        Awa.dire("Je t'écoute…", { pendant: "ecoute", apres: "ecoute", voix: false, garder: 60000 });
      });

      nettoyages.push(() => {
        if (enregistreur && enregistreur.state === "recording") { enregistreur.onstop = null; enregistreur.stop(); }
        arreter();
      });

      envoyer.addEventListener("click", () => aller(3));
      Awa.dire("Appuie sur le micro et dis le nom, le prix et l'unité. Par exemple : mangues de Casamance, mille francs le kilo.", { pendant: "parle", apres: "ecoute" });

      return h("section", { class: "etape" },
        h("h2", {}, "Votre vocal"),
        h("p", {}, "Dites le nom du produit, son prix et l'unité. 30 secondes au plus."),
        h("div", { class: "exemple" }, "« Mangues de Casamance, mille francs le kilo »"),
        h("div", { class: "micro-zone" }, micro, minuteur, lecteur),
        envoyer,
        h("div", { class: "actions" },
          h("button", { class: "btn btn-fantome", type: "button", onclick: () => aller(1) }, "← Retour"),
          h("button", { class: "btn btn-lien", type: "button", onclick: () => { depot.vocal = null; aller(3); } }, "Envoyer sans vocal")));
    }

    // 4. Le suivi en direct
    function etapeSuivi() {
      const avecVocal = !!depot.vocal;
      const ligne = (icone, titre, detail) => {
        const pastille = h("span", { class: "pastille" }, icone);
        const texte = h("p", {}, detail);
        const li = h("li", {}, pastille, h("div", {}, h("h3", {}, titre), texte));
        return {
          li,
          etat(classe, nouveau, citation) {
            li.className = classe;
            if (nouveau != null) { texte.textContent = nouveau; texte.classList.toggle("citation", !!citation); }
            if (classe === "fait") pastille.textContent = "✓";
            if (classe === "attention") pastille.textContent = "!";
          },
        };
      };
      const E = {
        envoi: ligne("📤", avecVocal ? "Envoi de la photo et du vocal" : "Envoi de la photo", "Connexion sécurisée…"),
        vision: ligne("👁️", "Awa regarde la photo", "Amazon Rekognition analyse l'image"),
        voix: avecVocal ? ligne("👂", "Awa écoute le vocal", "Amazon Transcribe transcrit en français") : null,
        prix: avecVocal ? ligne("🏷️", "Nom, prix et unité", "Tirés de vos paroles") : null,
        texte: avecVocal ? ligne("✍️", "Description", "Rédigée à partir de la photo et du vocal") : null,
        pret: ligne("✅", "Prêt à valider", "Vous relisez, corrigez et publiez"),
      };
      const fin = h("div", { class: "actions cache" },
        h("a", { class: "btn btn-primaire btn-large", href: "#/valider" }, "Vérifier et publier →"),
        h("button", { class: "btn btn-fantome", type: "button", onclick: () => { depot.photo = null; depot.vocal = null; aller(1); } }, "📷 Un autre produit"));
      const section = h("section", { class: "etape" },
        h("h2", {}, "Awa s'occupe de tout"),
        h("p", {}, "Suivez en direct : chaque service AWS fait sa part."),
        h("ol", { class: "suivi" }, Object.values(E).filter(Boolean).map(l => l.li)),
        fin);

      async function deposer(autorisation, fichier) {
        const formulaire = new FormData();
        Object.entries(autorisation.fields).forEach(([cle, valeur]) => formulaire.append(cle, valeur));
        formulaire.append("file", fichier);
        const r = await fetch(autorisation.url, { method: "POST", body: formulaire });
        if (!r.ok) throw new Error(r.status === 400 ? "Fichier trop lourd (5 Mo au plus)." : "Le dépôt du fichier a échoué.");
      }

      function formatDuVocal() {
        const type = ((depot.vocal && depot.vocal.type) || "").toLowerCase();
        if (type.includes("mp4") || type.includes("m4a")) return "mp4";
        if (type.includes("ogg")) return "ogg";
        return "webm";
      }

      function terminer(message, classe) {
        E.pret.etat(classe || "fait", message);
        fin.classList.remove("cache");
        Awa.allerVers(fin);
      }

      async function suivre(id) {
        const debut = Date.now();
        const vus = new Set();
        let finVoix = 0;
        while (actif && Date.now() - debut < 150000) {
          await pause(2500);
          if (!actif) return;
          let p;
          try {
            p = ((await validation("GET")).produits || []).find(x => x.id === id);
          } catch (e) { continue; }
          if (!p) continue;

          if (!vus.has("vision") && "rayon" in p) {
            vus.add("vision");
            const r = RAYONS[p.rayon];
            const nom = nomDepuisPhoto(p.etiquettes);
            if (r) {
              E.vision.etat("fait", `${nom ? "Je reconnais : " + nom + " · " : ""}rayon ${r.emoji} ${r.nom} (${Math.round(Number(p.confiance) || 0)} %)`);
              Awa.dire(nom ? `Je reconnais : ${nom.toLowerCase()} ! Rayon ${r.nom.toLowerCase()}.` : `C'est pour le rayon ${r.nom.toLowerCase()} !`,
                { pendant: "joie", apres: avecVocal ? "ecoute" : "repos" });
            } else {
              E.vision.etat("attention", "Je ne reconnais pas bien le produit : vous choisirez le rayon.");
              Awa.dire("Hmm, je ne reconnais pas bien ce produit. Tu choisiras le rayon toi-même.", { pendant: "reflexion" });
            }
          }

          if (avecVocal && !vus.has("voix") && (p.transcription || p.transcription_erreur)) {
            vus.add("voix");
            finVoix = Date.now();
            if (p.transcription) {
              E.voix.etat("fait", `« ${p.transcription} »`, true);
              if (p.prix != null) {
                E.prix.etat("fait", `${p.produit || "Nom à compléter"} · ${fmt(p.prix)} F / ${p.unite || "?"}`);
                const unite = p.unite ? ` ${article(p.unite)} ${p.unite}` : "";
                await pause(1200);
                Awa.dire(`J'ai entendu : ${p.produit || "ton produit"}, ${fmt(p.prix)} francs${unite}.`, { pendant: "parle", apres: "reflexion" });
              } else {
                E.prix.etat("attention", `${p.produit || "Nom à compléter"} · prix à compléter`);
                Awa.dire("J'ai écouté ton vocal, mais je n'ai pas bien compris le prix. Tu le taperas.", { pendant: "reflexion" });
              }
              E.texte.etat("en-cours");
            } else {
              E.voix.etat("attention", "Le vocal n'a pas pu être transcrit.");
              E.prix.etat("attention", "À compléter à la validation");
              E.texte.etat("attention", "À écrire à la validation");
              vus.add("texte");
            }
          }

          if (avecVocal && vus.has("voix") && !vus.has("texte")) {
            if (p.description) {
              vus.add("texte");
              E.texte.etat("fait", p.description, true);
            } else if (Date.now() - finVoix > 20000) {
              vus.add("texte");
              E.texte.etat("attention", "À écrire à la validation");
            }
          }

          if (vus.has("vision") && (!avecVocal || vus.has("texte"))) {
            terminer("Tout est prêt. Relisez et publiez !");
            confettis();
            await pause(600);
            Awa.dire("Tout est prêt ! Il ne reste qu'à vérifier et publier.", { pendant: "joie" });
            return;
          }
        }
        if (actif) terminer("C'est plus long que prévu : retrouvez votre produit dans « Valider ».", "attention");
      }

      (async () => {
        E.envoi.etat("en-cours");
        Awa.dire("J'envoie tout ça…", { pendant: "reflexion", apres: "reflexion" });
        let autorisation;
        try {
          autorisation = await appeler(API.depot, {
            method: "POST",
            headers: { "x-code-vendeuse": memoire.code, "content-type": "application/json" },
            body: JSON.stringify({ vendeuse: memoire.vendeuse, format_vocal: formatDuVocal() }),
          });
          await deposer(autorisation.photo, depot.photo);
          if (avecVocal) await deposer(autorisation.vocal, depot.vocal);
        } catch (e) {
          E.envoi.etat("attention", e.message);
          Awa.dire("Oups, l'envoi n'a pas marché. " + e.message, { pendant: "reflexion" });
          if (e.statut === 403) { toast("Code vendeuse refusé.", true); setTimeout(() => actif && aller(0), 1800); }
          return;
        }
        E.envoi.etat("fait", "Bien reçu · fiche n° " + autorisation.id);
        E.vision.etat("en-cours");
        if (avecVocal) E.voix.etat("en-cours");
        Awa.dire("C'est envoyé ! Je regarde ta photo…", { pendant: "parle", apres: "regarde" });
        suivre(autorisation.id);
      })();

      return section;
    }

    const noeud = h("div", { class: "assistant-depot" },
      h("header", { class: "entete-vue" },
        h("h1", {}, "Vendre au marché"),
        h("p", {}, "Une photo, un vocal : Awa reconnaît le produit, écoute le prix et prépare la fiche. Rien n'est publié sans vous.")),
      h("div", { class: "progression", "aria-hidden": "true" }, barres),
      scene);
    aller(memoire.vendeuse && memoire.code ? 1 : 0);

    return {
      noeud,
      monte() { Awa.allerVers(scene.firstElementChild); },
      quitte() { actif = false; nettoyages.splice(0).forEach(f => f()); },
    };
  }

  // ----------------------------------------------------------------- vue : Valider
  function vueValider() {
    const code = h("input", { id: "val-code", type: "password", value: memoire.code, placeholder: "Code vendeuse", autocomplete: "off", "aria-label": "Code vendeuse" });
    const liste = h("div", { class: "brouillons" });
    let seulementMiens = !!memoire.vendeuse;
    const filtre = memoire.vendeuse
      ? choix([[true, `👤 Mes produits (${memoire.vendeuse})`], [false, "👥 Toute la coopérative"]], true, v => { seulementMiens = v; charger(); })
      : null;
    const formulaire = h("form", { class: "composer" }, code, h("button", { class: "btn btn-sombre", type: "submit" }, "Voir les brouillons"));
    formulaire.addEventListener("submit", e => { e.preventDefault(); memoire.code = code.value.trim(); charger(); });

    async function charger() {
      if (!memoire.code) { code.focus(); return; }
      liste.replaceChildren(h("div", { class: "squelette", style: "aspect-ratio:auto;height:220px" }), h("div", { class: "squelette", style: "aspect-ratio:auto;height:220px" }));
      Awa.etat("reflexion");
      try {
        let produits = (await validation("GET")).produits || [];
        if (seulementMiens) produits = produits.filter(p => p.vendeuse === memoire.vendeuse);
        rendre(produits);
      } catch (e) {
        liste.replaceChildren(vide("🔒", e.statut === 403 ? "Code vendeuse refusé." : e.message));
        Awa.dire(e.statut === 403 ? "Ce code ne marche pas. Vérifie-le auprès de la coopérative." : "Je n'arrive pas à charger les brouillons.", { pendant: "reflexion" });
      }
    }

    function rendre(produits) {
      if (!produits.length) {
        liste.replaceChildren(vide("🎉", "Aucun brouillon en attente : tout est publié !", h("a", { class: "btn btn-primaire", href: "#/vendre" }, "📷 Ajouter un produit")));
        Awa.dire("Rien à valider pour l'instant. Tout est en vitrine !", { pendant: "joie" });
        return;
      }
      liste.replaceChildren(...produits.map(carteBrouillon));
      Awa.dire(produits.length > 1 ? `Tu as ${produits.length} produits à vérifier.` : "Tu as un produit à vérifier.", { pendant: "montre", apres: "repos" });
      Awa.allerVers(liste.firstElementChild);
    }

    function carteBrouillon(p, i) {
      const suggestion = nomDepuisPhoto(p.etiquettes);
      const nom = h("input", { id: "n-" + p.id, value: p.produit || suggestion || "", placeholder: "Nom du produit" });
      const prix = h("input", { id: "p-" + p.id, type: "number", inputmode: "numeric", min: "1", step: "1", value: p.prix != null ? String(p.prix) : "", placeholder: "1000" });
      const description = h("textarea", { id: "d-" + p.id, placeholder: "Deux ou trois phrases pour donner envie…" });
      description.value = p.description || "";
      let unite = p.unite || "";
      let rayon = p.rayon || "";
      const unites = UNITES.includes(unite) || !unite ? UNITES : [unite, ...UNITES];

      const photo = h("div", { class: "brouillon-photo" });
      if (p.photo_url) photo.append(h("img", { src: p.photo_url, alt: "Photo déposée" }));

      const publier = h("button", { class: "btn btn-primaire btn-large", type: "button" }, "Publier dans la vitrine ✨");
      const carte = h("article", { class: "brouillon", style: `--i:${i || 0}` },
        photo,
        h("div", { class: "brouillon-corps" },
          h("div", { class: "puces" },
            p.vendeuse ? h("span", { class: "etiquette etiquette-indigo" }, `👤 ${capitaliser(p.vendeuse)}`) : null,
            p.statut === "signale" ? h("span", { class: "etiquette etiquette-safran" }, "⚠️ Photo à vérifier") : null,
            p.confiance != null ? h("span", { class: "etiquette etiquette-feuille" }, `👁️ ${Math.round(Number(p.confiance))} % sûr`) : null),
          p.transcription ? h("div", { class: "entendu" }, h("b", {}, "Vous avez dit"), `« ${p.transcription} »`) : null,
          suggestion ? h("div", { class: "reconnu" }, "📷 Reconnu sur la photo :",
            h("button", { type: "button", class: "puce", onclick: () => { nom.value = suggestion; nom.focus(); } }, suggestion)) : null,
          champ("Nom du produit", nom),
          h("div", { class: "deux-colonnes" }, champ("Prix en F CFA", prix), h("div", { class: "champ" }, h("label", {}, "Unité"), choix(unites.map(u => [u, u]), unite, v => { unite = v; }))),
          h("div", { class: "champ" }, h("label", {}, "Rayon"), choix(Object.entries(RAYONS).map(([id, r]) => [id, `${r.emoji} ${r.nom}`]), rayon, v => { rayon = v; })),
          champ("Description", description, p.description ? "Proposée automatiquement : relisez-la." : null),
          publier));

      publier.addEventListener("click", async () => {
        const corps = { id: p.id, produit: nom.value.trim(), prix: parseInt(prix.value, 10), unite, rayon, description: description.value.trim() };
        if (!corps.produit || !(corps.prix > 0) || !unite || !rayon) {
          toast("Il manque le nom, le prix, l'unité ou le rayon.", true);
          Awa.dire("Il manque encore une information : le nom, le prix, l'unité ou le rayon.", { pendant: "reflexion" });
          return;
        }
        publier.disabled = true;
        publier.textContent = "Publication…";
        try {
          await validation("PUT", corps);
          memoire.produits = null;
          carte.classList.add("publie");
          confettis();
          toast(`« ${corps.produit} » est en vitrine !`);
          Awa.dire(`Bravo ! ${corps.produit} est maintenant en vitrine.`, { pendant: "joie" });
          setTimeout(() => { carte.remove(); if (!liste.children.length) rendre([]); else Awa.allerVers(liste.firstElementChild); }, 650);
        } catch (e) {
          publier.disabled = false;
          publier.textContent = "Publier dans la vitrine ✨";
          toast(e.message, true);
        }
      });
      return carte;
    }

    const noeud = h("div", {},
      h("header", { class: "entete-vue" },
        h("h1", {}, "Valider mes produits"),
        h("p", {}, "Relisez ce qu'Awa a préparé, corrigez si besoin, puis publiez. C'est le seul chemin vers la vitrine.")),
      h("div", { style: "display:grid;gap:12px;margin-top:18px;max-width:620px" }, formulaire, filtre),
      liste);
    if (memoire.code) charger();

    return {
      noeud,
      monte() {
        if (!memoire.code) {
          Awa.allerVers(formulaire);
          Awa.dire("Entre le code de la coopérative pour voir les brouillons.", { pendant: "montre" });
          code.focus({ preventScroll: true });
        }
      },
    };
  }

  // ----------------------------------------------------------------- vue : Coulisses
  const ICONES_FONCTIONS = {
    "jaay-depot": "🔑", "jaay-vision": "📷", "jaay-transcription": "🎙️", "jaay-extraction": "🔎",
    "jaay-redaction": "✍️", "jaay-validation": "✅", "jaay-catalogue": "🛍️", "jaay-assistant": "💬",
  };
  const TABLEAU_CLOUDWATCH = "https://us-east-1.console.aws.amazon.com/cloudwatch/home?region=us-east-1#dashboards/dashboard/jaay";

  function depuis(iso) {
    if (!iso) return "jamais";
    const minutes = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
    if (minutes < 5) return "à l'instant";
    if (minutes < 60) return `il y a ${minutes} min`;
    const heures = Math.round(minutes / 60);
    return `il y a ${heures} h`;
  }

  function vueCoulisses() {
    const tuiles = {
      appels: h("b", {}, "–"), erreurs: h("b", {}, "–"), duree: h("b", {}, "–"), actives: h("b", {}, "–"),
    };
    const chiffres = h("div", { class: "chiffres chiffres-4" },
      h("div", { class: "chiffre" }, tuiles.appels, h("span", {}, "appels en 24 h")),
      h("div", { class: "chiffre" }, tuiles.erreurs, h("span", {}, "erreurs en 24 h")),
      h("div", { class: "chiffre" }, tuiles.duree, h("span", {}, "durée moyenne")),
      h("div", { class: "chiffre" }, tuiles.actives, h("span", {}, "fonctions actives (2 h)")));
    const liste = h("div", { class: "fonctions" }, Array.from({ length: 4 }, () => h("div", { class: "squelette", style: "aspect-ratio:auto;height:74px" })));
    const etat = h("p", { class: "aide coulisses-maj" }, "Lecture de CloudWatch…");
    let precedent = null;
    let minuteur = null;
    let actif = true;

    function ligne(f, i, nouveau) {
      const max = Math.max(1, ...f.serie);
      const recent = f.serie.slice(-2).some(n => n > 0);
      const barres = h("div", { class: "etincelle", "aria-hidden": "true" },
        f.serie.map(n => h("span", { class: n ? "plein" : "", style: `--h:${Math.max(6, Math.round((n / max) * 100))}%` })));
      return h("div", { class: "fonction" + (nouveau ? " flash" : ""), style: `--i:${i}` },
        h("span", { class: "fonction-ico" }, ICONES_FONCTIONS[f.nom] || "⚙️", recent ? h("i", { class: "pouls", title: "Active à l'instant" }) : null),
        h("div", { class: "fonction-nom" }, h("b", {}, f.role), h("code", {}, f.nom)),
        barres,
        h("div", { class: "fonction-chiffres" },
          h("span", { class: "etiquette etiquette-indigo" }, `${fmt(f.appels)} appel${f.appels > 1 ? "s" : ""}`),
          h("span", { class: "etiquette " + (f.erreurs ? "etiquette-safran" : "etiquette-feuille") }, f.erreurs ? `⚠️ ${f.erreurs} erreur${f.erreurs > 1 ? "s" : ""}` : "✓ 0 erreur"),
          h("span", { class: "aide" }, f.duree_ms != null ? `${fmt(f.duree_ms)} ms · ${depuis(f.dernier_appel)}` : depuis(f.dernier_appel))));
    }

    async function charger() {
      try {
        const d = await appeler(API.coulisses);
        if (!actif) return;
        const anciens = {};
        (precedent ? precedent.fonctions : []).forEach(f => { anciens[f.nom] = f.appels; });
        const nouveaux = precedent ? d.fonctions.filter(f => f.appels > (anciens[f.nom] || 0)) : [];
        liste.replaceChildren(...d.fonctions.map((f, i) => ligne(f, i, nouveaux.includes(f))));
        animerNombre(tuiles.appels, d.totaux.appels);
        tuiles.erreurs.textContent = String(d.totaux.erreurs);
        tuiles.erreurs.classList.toggle("alerte", d.totaux.erreurs > 0);
        tuiles.duree.textContent = d.totaux.duree_ms != null ? `${fmt(d.totaux.duree_ms)} ms` : "–";
        tuiles.actives.textContent = `${d.fonctions.filter(f => f.serie.some(n => n > 0)).length} / ${d.fonctions.length}`;
        etat.textContent = `Données CloudWatch de ${new Date(d.maj).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })} · actualisation automatique toutes les 30 secondes`;
        if (!precedent) {
          Awa.dire(d.totaux.erreurs
            ? `En 24 heures : ${d.totaux.appels} appels, et ${d.totaux.erreurs} erreur${d.totaux.erreurs > 1 ? "s" : ""} à regarder.`
            : `Tout va bien : ${d.totaux.appels} appels en 24 heures, aucune erreur.`, { pendant: d.totaux.erreurs ? "reflexion" : "joie" });
        } else if (nouveaux.length) {
          Awa.dire(`Ça bouge : ${nouveaux.map(f => f.role.toLowerCase()).join(", ")} !`, { pendant: "montre", voix: false });
          Awa.allerVers(liste.querySelector(".flash"));
        }
        precedent = d;
      } catch (e) {
        if (!actif) return;
        if (!precedent) liste.replaceChildren(vide("🛠️", e.message));
        etat.textContent = "CloudWatch ne répond pas, nouvel essai dans 30 secondes.";
      }
      if (actif) minuteur = setTimeout(charger, 30000);
    }

    const noeud = h("div", {},
      h("header", { class: "entete-vue" },
        h("h1", {}, "Coulisses"),
        h("p", {}, "Ce qui se passe dans AWS : chaque ligne est une fonction Lambda, dans l'ordre du voyage d'un produit. Les chiffres viennent de CloudWatch, gratuitement.")),
      chiffres,
      h("div", { class: "titre-section" }, h("h2", {}, "Le fil rouge en direct"), h("span", { class: "aide" }, "appels par tranche de 5 min, sur 2 h")),
      liste,
      etat,
      h("p", { class: "aide" }, "Pour l'équipe : ", h("a", { href: TABLEAU_CLOUDWATCH, target: "_blank", rel: "noopener" }, "tableau de bord CloudWatch « jaay »"), " (connexion AWS demandée)."));
    charger();

    return {
      noeud,
      monte() { Awa.allerVers(chiffres); },
      quitte() { actif = false; clearTimeout(minuteur); },
    };
  }

  // ----------------------------------------------------------------- navigation
  const VUES = { "": vueMarche, assistant: vueAssistant, vendre: vueVendre, valider: vueValider, coulisses: vueCoulisses };
  let quitter = null;

  function naviguer() {
    const nom = location.hash.replace(/^#\/?/, "").split(/[?/]/)[0];
    const cle = Object.prototype.hasOwnProperty.call(VUES, nom) ? nom : "";
    if (quitter) { try { quitter(); } catch (e) { /* rien */ } quitter = null; }
    if (window.Awa) Awa.taire();
    document.querySelectorAll(".voile").forEach(v => v.remove());

    const rendre = () => {
      const zone = document.getElementById("vue");
      const vue = VUES[cle]();
      zone.classList.remove("entree");
      zone.replaceChildren(vue.noeud);
      if (!document.startViewTransition || reduit) { void zone.offsetWidth; zone.classList.add("entree"); }
      window.scrollTo(0, 0);
      document.querySelectorAll(".nav a").forEach(a => a.classList.toggle("actif", a.dataset.vue === cle));
      quitter = vue.quitte || null;
      if (vue.monte) setTimeout(vue.monte, 380);
    };
    if (document.startViewTransition && !reduit) document.startViewTransition(rendre);
    else rendre();
  }

  function demarrer() {
    const bouton = document.getElementById("son");
    const majSon = () => {
      const actif = Awa.son();
      bouton.textContent = actif ? "🔊" : "🔇";
      bouton.setAttribute("aria-label", actif ? "Couper la voix d'Awa" : "Activer la voix d'Awa");
    };
    bouton.addEventListener("click", () => { Awa.son(!Awa.son()); majSon(); toast(Awa.son() ? "Awa parle à voix haute." : "Awa se tait."); });
    majSon();
    window.addEventListener("hashchange", naviguer);
    naviguer();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", demarrer);
  else demarrer();
})();
