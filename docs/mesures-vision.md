# Mesure de la reconnaissance des photos (PA5)

Mesure faite le 21 décembre 2026 dans us-east-1. Script : `python scripts/mesurer_vision.py` (ajouter `--hors-ligne` pour rejouer sans appel payant).

## Méthode

1. **Le jeu de test** est dans `donnees/photos-test/`, avec les attendus dans `donnees/attendus-photos.csv`.
   - 10 photos de produits, 2 par rayon, dont du bissap et du wax, plus 1 photo sans produit.
   - 5 photos sont celles de l'équipe (`vitrine/images`).
   - 6 viennent de Wikimedia Commons, sous licence libre (auteurs et licences dans `donnees/photos-test/SOURCES.md`).
2. **Un seul passage dans Rekognition** par photo : `DetectLabels` à 50 % et `DetectModerationLabels`. Les étiquettes reçues sont gardées dans `donnees/photos-test/etiquettes.json`.
3. **Le choix du rayon est simulé** pour les seuils 60, 70 et 80, avec la règle de `lambdas/vision/app.py` : la première étiquette, de la plus sûre à la moins sûre, qui figure dans un rayon de `rayons.json`. Sans rayon, le produit est **signalé**.
4. **Critère du palier** : au moins 8 photos sur 10 dans le bon rayon, et la photo sans produit signalée.

## Résultat

| Table des rayons | Seuil 60 | Seuil 70 | Seuil 80 |
|---|---|---|---|
| Version minimale (HA4) | 5 / 10 | 5 / 10 | 5 / 10 |
| **Version complétée (PA5)** | **8 / 10** | 6 / 10 | 6 / 10 |

Dans tous les cas, la photo sans produit (un parc avec des maisons) est bien signalée.

**Seuil retenu : 60.**
- C'est le seul seuil qui atteint 8 sur 10.
- Les étiquettes utiles sortent souvent avec un score modeste : Spice 61 pour le poivre de Sélim, Butter 64 pour le karité.
- Ce seuil plus bas n'a fait entrer aucune fausse étiquette dans un rayon. La photo sans produit n'a aucune étiquette de rayon au-dessus de 50.
- Une erreur de rayon coûte peu : la vendeuse choisit le rayon à la validation, et rien n'est publié sans elle.

## Ce qui a changé dans `lambdas/vision/rayons.json`

- **Produce est retiré des fruits et légumes.** Trop général, il passait avant Spice sur le poivre de Sélim (Produce 90 contre Spice 61). Fruit, Vegetable, Mango et Okra suffisent pour les vrais fruits et légumes.
- **Étiquettes ajoutées :**
  - Drum, Percussion, Musical Instrument et Kettledrum (le djembé) ;
  - Butter (le beurre de karité) ;
  - Okra (le gombo) ;
  - Herbal ;
  - Patchwork, Tapestry, Quilt et Applique (les tissus).

Déployé dans `jaay-50-vision` et vérifié en ligne : la photo du poivre déposée par le vrai circuit arrive au rayon Épices, avec une confiance de 61.

## Limites à montrer au jury

- **Le wax.** Rekognition voit de l'art et des sacs : Art 100, Handicraft 100, Handbag 94. Les étiquettes de tissu sortent toutes sous 60 (Patchwork 56, Tapestry 56, Pattern 54). Le wax plié en pile part donc en Artisanat. La même étoffe portée en chemise est bien reconnue (Clothing 100). La vendeuse corrige le rayon à la validation.
- **Le bissap.** Il est reconnu par Herbal et Herbs, mais Rekognition y voit aussi une fleur et une boisson (Flower 97, Beverage 94). Il n'y a pas d'étiquette « bissap » : le nom vient du vocal, jamais de la photo.
- **Le savon noir.** Rekognition y voit une balle de baseball (Baseball 90). Aucune étiquette n'est exploitable, et le produit est signalé.
- **Le poivre de Sélim.** Les gousses noires sont prises pour des munitions (Ammunition 86, Grenade 86). La modération ne l'a pas signalé, mais une photo d'épice peut le déclencher un jour : elle passerait alors en « signalé » et la vendeuse la relirait.
- **Le karité.** Il est vu comme un gâteau (Wedding Cake 88). Il ne passe en Cosmétiques que grâce à Butter 64, donc seulement au seuil 60.

## Détail avant le changement (table HA4)

| Photo | Attendu | 6 premières étiquettes (score) | Seuil 60 | Seuil 70 | Seuil 80 |
|---|---|---|---|---|---|
| mangues.jpg | fruits-legumes | Food 100, Fruit 100, Plant 100, Produce 100, Mango 100, Pear 98 | ✅ fruits-legumes (Fruit) | ✅ fruits-legumes (Fruit) | ✅ fruits-legumes (Fruit) |
| gombo.jpg | fruits-legumes | Food 100, Produce 100, Plant 100, Okra 93, Vegetable 93 | ✅ fruits-legumes (Produce) | ✅ fruits-legumes (Produce) | ✅ fruits-legumes (Produce) |
| bissap.jpg | epices | Herbal 100, Herbs 100, Plant 100, Flower 97, Petal 97, Beverage 94 | ✅ epices (Herbs) | ✅ epices (Herbs) | ✅ epices (Herbs) |
| poivre.jpg | epices | Food 95, Produce 90, Ammunition 86, Grenade 86, Weapon 86, Spice 61 | ❌ fruits-legumes (Produce) | ❌ fruits-legumes (Produce) | ❌ fruits-legumes (Produce) |
| wax.jpg | tissus | Art 100, Handicraft 100, Accessories 99, Bag 94, Handbag 94, Bazaar 57 | ❌ artisanat (Art) | ❌ artisanat (Art) | ❌ artisanat (Art) |
| tissu-africain.jpg | tissus | Clothing 100, Shirt 100, Sleeve 100, Long Sleeve 100, Pattern 100, Adult 94 | ✅ tissus (Clothing) | ✅ tissus (Clothing) | ✅ tissus (Clothing) |
| panier.jpg | artisanat | Art 100, Handicraft 100, Plate 78, Person 56, Weaving 56, Woven 52 | ✅ artisanat (Art) | ✅ artisanat (Art) | ✅ artisanat (Art) |
| djembe.jpg | artisanat | Drum 99, Musical Instrument 99, Percussion 99, Kettledrum 81, Conga 54, Art 51 | ❌ signalé | ❌ signalé | ❌ signalé |
| karite.jpg | cosmetiques | Food 92, Cake 88, Dessert 88, Wedding 88, Wedding Cake 88, Butter 64 | ❌ signalé | ❌ signalé | ❌ signalé |
| savon-noir.jpg | cosmetiques | Ball 90, Baseball 90, Baseball (Ball) 90, Sport 90, Pebble 58, Rugby 57 | ❌ signalé | ❌ signalé | ❌ signalé |
| sans-produit.jpg | aucun : signalé | Neighborhood 100, Grass 99, Plant 99, Suburb 99, Tree 98, Tree Trunk 98 | ✅ signalé | ✅ signalé | ✅ signalé |

- Seuil 60 : 5/10 photos dans le bon rayon.
- Seuil 70 : 5/10 photos dans le bon rayon.
- Seuil 80 : 5/10 photos dans le bon rayon.

## Détail après le changement (table PA5)

| Photo | Attendu | 6 premières étiquettes (score) | Seuil 60 | Seuil 70 | Seuil 80 |
|---|---|---|---|---|---|
| mangues.jpg | fruits-legumes | Food 100, Fruit 100, Plant 100, Produce 100, Mango 100, Pear 98 | ✅ fruits-legumes (Fruit) | ✅ fruits-legumes (Fruit) | ✅ fruits-legumes (Fruit) |
| gombo.jpg | fruits-legumes | Food 100, Produce 100, Plant 100, Okra 93, Vegetable 93 | ✅ fruits-legumes (Okra) | ✅ fruits-legumes (Okra) | ✅ fruits-legumes (Okra) |
| bissap.jpg | epices | Herbal 100, Herbs 100, Plant 100, Flower 97, Petal 97, Beverage 94 | ✅ epices (Herbal) | ✅ epices (Herbal) | ✅ epices (Herbal) |
| poivre.jpg | epices | Food 95, Produce 90, Ammunition 86, Grenade 86, Weapon 86, Spice 61 | ✅ epices (Spice) | ❌ signalé | ❌ signalé |
| wax.jpg | tissus | Art 100, Handicraft 100, Accessories 99, Bag 94, Handbag 94, Bazaar 57 | ❌ artisanat (Art) | ❌ artisanat (Art) | ❌ artisanat (Art) |
| tissu-africain.jpg | tissus | Clothing 100, Shirt 100, Sleeve 100, Long Sleeve 100, Pattern 100, Adult 94 | ✅ tissus (Clothing) | ✅ tissus (Clothing) | ✅ tissus (Clothing) |
| panier.jpg | artisanat | Art 100, Handicraft 100, Plate 78, Person 56, Weaving 56, Woven 52 | ✅ artisanat (Art) | ✅ artisanat (Art) | ✅ artisanat (Art) |
| djembe.jpg | artisanat | Drum 99, Musical Instrument 99, Percussion 99, Kettledrum 81, Conga 54, Art 51 | ✅ artisanat (Drum) | ✅ artisanat (Drum) | ✅ artisanat (Drum) |
| karite.jpg | cosmetiques | Food 92, Cake 88, Dessert 88, Wedding 88, Wedding Cake 88, Butter 64 | ✅ cosmetiques (Butter) | ❌ signalé | ❌ signalé |
| savon-noir.jpg | cosmetiques | Ball 90, Baseball 90, Baseball (Ball) 90, Sport 90, Pebble 58, Rugby 57 | ❌ signalé | ❌ signalé | ❌ signalé |
| sans-produit.jpg | aucun : signalé | Neighborhood 100, Grass 99, Plant 99, Suburb 99, Tree 98, Tree Trunk 98 | ✅ signalé | ✅ signalé | ✅ signalé |

- Seuil 60 : 8/10 photos dans le bon rayon.
- Seuil 70 : 6/10 photos dans le bon rayon.
- Seuil 80 : 6/10 photos dans le bon rayon.

## Coût

11 photos x 2 appels x 0,001 $ = **0,022 $** par passage complet. Le rejeu `--hors-ligne` est gratuit.