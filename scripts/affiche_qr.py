"""Fabrique le QR code de Jaay et l'affiche à imprimer.

    pip install segno
    python scripts/affiche_qr.py https://d2j5zenqf4gl3l.cloudfront.net

Produit :
- vitrine/affiche.html   l'affiche A4 (servie aussi en ligne, à imprimer depuis le navigateur)
- docs/qr-jaay.png       le QR code seul, pour les diapositives de la démo
"""

import sys
from pathlib import Path

import segno

RACINE = Path(__file__).resolve().parent.parent
ORANGE, BRUN = "#c2410c", "#7c2d12"

adresse = sys.argv[1].rstrip("/") + "/"
qr = segno.make(adresse, error="h")   # correction H : le QR reste lisible malgré le logo au centre
couleurs = dict(dark=BRUN, finder_dark=ORANGE, alignment_dark=ORANGE, light="white")

qr.save(RACINE / "docs" / "qr-jaay.png", scale=24, border=2, **couleurs)
# omitsize : le dessin garde ses proportions (viewBox) et suit la largeur de la carte, sans être rogné.
svg = qr.svg_inline(scale=10, border=1, omitsize=True, **couleurs)

affiche = f"""<!doctype html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Jaay · Affiche</title>
  <style>
    @page {{ size: A4; margin: 0; }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: system-ui, sans-serif; background: #faf6f0; color: #2b2118;
           -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
    .page {{ max-width: 210mm; min-height: 297mm; margin: 0 auto; display: flex; flex-direction: column;
            background: #faf6f0; }}
    header {{ background: linear-gradient(135deg, {ORANGE}, {BRUN}); color: white; text-align: center;
             padding: 48px 24px 88px; }}
    header h1 {{ margin: 0; font-size: 72px; letter-spacing: 2px; }}
    header p {{ margin: 8px 0 0; font-size: 22px; opacity: .95; }}
    .carte {{ position: relative; margin: -64px auto 0; background: white; border-radius: 28px;
             padding: 28px; box-shadow: 0 12px 40px rgba(124,45,18,.25); width: min(80%, 380px); }}
    .carte svg {{ display: block; width: 100%; height: auto; }}
    .logo {{ position: absolute; top: 50%; left: 50%; transform: translate(-50%, -50%);
            width: 22%; aspect-ratio: 1; border-radius: 22%; background: {ORANGE}; color: white;
            display: grid; place-items: center; font-weight: 800; font-size: clamp(24px, 6vw, 44px);
            border: 6px solid white; }}
    .appel {{ text-align: center; font-size: 26px; font-weight: 700; margin: 28px 16px 8px; }}
    .adresse {{ text-align: center; color: #6b5e52; font-size: 15px; word-break: break-all; margin: 0 16px; }}
    .deux {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin: 32px 24px; }}
    .deux div {{ background: white; border-radius: 16px; padding: 18px; border-top: 6px solid {ORANGE}; }}
    .deux h2 {{ margin: 0 0 8px; font-size: 20px; color: {BRUN}; }}
    .deux p {{ margin: 0; line-height: 1.45; }}
    footer {{ margin-top: auto; text-align: center; font-size: 13px; color: #6b5e52; padding: 20px; }}
    .imprimer {{ display: block; margin: 0 auto 24px; padding: 12px 24px; border: 0; border-radius: 999px;
                background: {ORANGE}; color: white; font-size: 16px; cursor: pointer; }}
    @media print {{ .imprimer {{ display: none; }} }}
    @media (max-width: 520px) {{
      header h1 {{ font-size: 52px; }}
      header p {{ font-size: 18px; }}
      .deux {{ grid-template-columns: 1fr; margin: 24px 16px; }}
    }}
  </style>
</head>
<body>
  <div class="page">
    <header>
      <h1>Jaay</h1>
      <p>Le marché Tilène, dans votre poche</p>
    </header>
    <div class="carte">
      {svg}
      <div class="logo">J</div>
    </div>
    <p class="appel">Scannez pour entrer au marché</p>
    <p class="adresse">{adresse}</p>
    <section class="deux">
      <div>
        <h2>🛍️ Clients</h2>
        <p>Parcourez les produits par rayon et posez vos questions à l'assistant.</p>
      </div>
      <div>
        <h2>🧺 Vendeuses</h2>
        <p>Touchez « Espace vendeuse » : une photo, un vocal, et votre produit est prêt à publier.</p>
      </div>
    </section>
    <button class="imprimer" onclick="window.print()">Imprimer l'affiche</button>
    <footer>Données fictives · Projet Cloud &amp; IA · Orange Digital Center</footer>
  </div>
</body>
</html>
"""
(RACINE / "vitrine" / "affiche.html").write_text(affiche, encoding="utf-8")
print("vitrine/affiche.html et docs/qr-jaay.png écrits pour", adresse)
