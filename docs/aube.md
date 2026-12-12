# Anneraud · La voûte de l’aube

Nouvelle version de « La Clé de voûte » pour le cinéma de la famille Anneraud.
Plan continu, 8,5 s, 255 images à 30 i/s. La caméra sort d’une nef éclairée
par un astrolabe. L’arche est le premier A. La clé indigo se pose à 4,800 s.
L’éclat remonte la jointure au lieu de recouvrir l’emboîtement.

## Modifier le projet

- **Géométrie et animation** : ouvrir `build/H/La_voute_de_l_aube.blend`
  avec Blender 4.3.2. Les cinq collections regroupent la nef, le foyer, la
  voûte, la clé et les contrôles. Les repères sont dans la timeline. Le
  modèle et la caméra sont éditables ; la vue solide sert de prévisualisation.
- **Rendu** : le MP4 n’est pas produit par F12. Les matières, le ciel et
  les reflets dans l’eau sont calculés dans `scripts/aube.cpp` avec Embree.
  Les étincelles, la lame de lumière, les halos et l’apparition des titres
  sont dans `scripts/optics.hpp`. L’ouverture et les vagues sont calculées
  dans l’espace de la scène, le titrage dans celui de l’objectif.
- **Titres** : les deux dernières lignes de `scripts/lettering.py` règlent
  le texte, la police, le corps et l’approche. La position et le fondu
  sont dans `titles()` de `scripts/optics.hpp`.
- **Son** : les six pistes stéréo 48 kHz flottantes sont alignées sur zéro
  dans `build/audio/01-…wav` à `06-…wav`. Ce sont les pistes avant traitement
  du bus. Le mix calibré est `build/audio/Aube.wav`. Le script
  `scripts/partition.py` règle instruments, couche d’impact, espace et niveaux.
  Il applique un gain fixe mesuré par le filtre EBU R128 de FFmpeg. Aucun
  appel à un service externe n’est nécessaire.

## Reconstruire sous Linux

Environnement utilisé : Blender 4.3.2, Python 3.12, GCC 14 avec OpenMP,
Embree 4.3, FFmpeg 7 avec libx264 et AAC. Prévoir 2 Go d’espace libre
pour les images non compressées. Sur Debian 13, installer les paquets
`g++ libembree-dev ffmpeg python3-venv`. Blender est facultatif si tu
utilises la géométrie et les mouvements déjà fournis dans `build/H`.

Depuis la racine du dossier :

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-aube.txt
# Depuis un clone Git (pas nécessaire avec les caches du ZIP) :
[ -f build/H/decor.bin ] || scripts/render.sh scripts/concept_h_aube.py
# Test rapide : largeur, échantillons, puis numéros ou intervalles d’images.
scripts/picture.sh 960 4 22 72 133 145-153 202
# Les images tests sont dans build/checks (format PPM).
python3 scripts/partition.py       # facultatif si le mix fourni est conservé
scripts/picture.sh                 # rendu HD complet
scripts/assemble_aube.sh           # MP4 + décodage de contrôle
```

Le fichier produit est `build/Anneraud-La-voute-de-l-aube.mp4`, en H.264
High 4.1, YUV 4:2:0 BT.709, 1920 × 1080 progressif, avec AAC stéréo.
Pour retoucher uniquement le son sans recalculer la vidéo :

```sh
ffmpeg -i Anneraud-La-voute-de-l-aube.mp4 -i build/audio/Aube.wav \
  -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 256k -t 8.5 \
  -movflags +faststart nouvelle-version.mp4
python3 scripts/check_aube.py nouvelle-version.mp4
```

### Deux chemins pour modifier la scène

1. **Édition Blender** : enregistrer les changements dans une copie, puis
   lancer `AUBE_SCENE=ma-copie.blend scripts/render.sh scripts/reexport_aube.py`.
   Ce script recrée les caches en tenant compte des transformations et des
   modificateurs. Il ne modifie pas le fichier Blender. Conserver les collections
   numérotées, les emplacements des matériaux et le pivot « Clé · pivot ».
   Les éléments du décor sont fixes, la clé suit son pivot. La lumière
   de contact est écrite pour la géométrie initiale : en cas de déplacement,
   adapter également `impact()` et le test de cadrage.
2. **Édition procédurale** : modifier `scripts/concept_h_aube.py` puis lancer
   `scripts/render.sh scripts/concept_h_aube.py`. Cette commande **régénère**
   le fichier Blender et les deux caches. Sauvegarder sa copie éditée ailleurs.
   Les trajectoires procédurales sont évaluées à 120 Hz ; la réexportation
   depuis Blender utilise l’interpolation entre les 255 images clés.

Relancer ensuite le test, le rendu et l’assemblage. Le contrôle de cadrage
vérifie que la clé reste visible pendant les 17 images avant le contact et
que les deux axes se rejoignent à l’image 145.

## Repères

| Image (base 1) | Événement |
|---:|---|
| 1–22 | L’anneau s’allume, les harmoniques du ré apparaissent. |
| 23–65 | Traversée des dix travées et sortie du portail. |
| 66–100 | Découverte du premier A au-dessus de l’eau. |
| 101–134 | Entrée de la clé indigo, puis suspension. |
| 135–145 | Chute et contact à 4,800 s, échantillon 230 400. |
| 146–161 | Gerbes latérales et lumière de bas en haut. |
| 156–188 | Apparition du nom, puis de la devise. |
| 188–236 | Signature complète et lisible. |
| 237–255 | Retombée sonore et fondu au noir. |

## Matériaux d’origine

Monogramme SVG, sons, fontes et fonctions de base : dépôt
[AlixANNERAUD/infrastructure_jellyfin_introduction](https://github.com/AlixANNERAUD/infrastructure_jellyfin_introduction),
révision d587858. Les fichiers MP3 sont ceux du projet d’origine. Les polices
Newsreader et JetBrains Mono sont fournies sous licence SIL OFL 1.1
(`fonts/OFL.txt`). La géométrie de la nef, le rendu, l’animation et le
nouveau mixage de cette version sont inclus ici.
