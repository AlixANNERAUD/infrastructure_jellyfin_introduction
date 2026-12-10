# Brief: Jellyfin intro video for the Anneraud family

## What the video is
A 4 to 7 second intro clip (like a streaming service logo sting) that a Jellyfin server plays before each movie.
The owner (Alix Anneraud, security engineer, self-hoster) runs it on the family media server.
Viewers: the family (parents, relatives, not technical) and close friends. It plays before EVERY movie, so it must stay short and pleasant on repeat.

## MOST IMPORTANT: cinema mood
The owner wants the same mood as the studio logo intros at the start of a film in a cinema: the moment that gives you chills and says
"the film starts now". Epic, monumental, vibrant, with a big sound (swelling orchestra or synth, brass or choir hit, deep sub-bass, big reverb),
a strong camera move and a light reveal. NOT cozy, NOT a cute motion-design sting.
Length can go up to about 8 to 10 s. It must NOT copy or recall any existing studio logo: no searchlights and monumental block letters
(20th Century), no rotating Earth (Universal), no mountain with stars (Paramount), no castle with fireworks, no rooster (Pathé), no roaring lion,
no Netflix "ta-dum" ribbon. It must be original and still carry "family" and "sovereign".

## Values to convey
- "Souverain" (sovereign): the family infrastructure motto. anneraud.fr says "Bienvenue sur les services souverains de la famille Anneraud !".
  Meaning: the family's digital services (cloud, passwords, messaging, media library, home automation, recipes, finances, archives) are self-hosted at home, not at big tech.
- Family. The intro is for the family first, so it must be understandable without any IT knowledge.

## Facts found on the two sites (anneraud.fr and alix.anneraud.fr)
- Servers are named after European capitals: Bruxelles (main TrueNAS server at the family home, ~20 W idle), Luxembourg, Pristina, Paris (desktop), Athènes.
- Services have plain French names with an emoji: 🌐 Nuage, 🏠 Maison, 🍴 Recettes, 📦 Archives, 💰 Finances, 🔑 Bitwarden, 💬 Messagerie, 🎥 Médiathèque (= Jellyfin).
- Father runs a small model-train shop (Mini Train Store). Alix builds an H0 digital model railway (DCC, ESP32 signal electronics) since 2019.
- At nine, Alix received an old refurbished PC to take apart: that started everything.
- He contributed to a Rust implementation of the French Republican calendar.

## Art direction (from the two sites)
- Dark background #1b1b20 (oklch 22% .008 285). Surface #26262d.
- Accent indigo #a1b1ff (dark mode) / #334fb8 (light mode). Text #e3e4ea, subtle text #9a9aa6.
- Display serif: Newsreader. Monospace: JetBrains Mono. Body: system sans. anneraud.fr itself uses VitePress default (Inter, indigo brand).
- Monogram (favicon): two serif capital A side by side, overlapping; the second A is rotated 180 degrees (upside down) and indigo.
- Portfolio home motif ("orbit"): a dotted grid background (1 px dots every 24 px), two elliptical rings (one dashed, one solid),
  small square "tiles" with a letter or glyph each (M, a, f, lightning) placed on the rings, thin indigo lines linking tiles, a soft spotlight that follows the cursor.
  Big title in Newsreader with one part in indigo. Calm, precise, tech-minimal.
- Emoji-heavy, friendly, plain French on anneraud.fr.

## Production constraints
- Made with Blender 4.3 (EEVEE) on a laptop with Intel Iris Xe: simple to medium 3D is fine, heavy volumetrics are slow (~25 s per frame).
- Sound: ElevenLabs sound effects plus local synthesis. Generated video is not used: it cannot render exact text or the monogram.
- 1920x1080, 30 fps, MP4. Must not be a recreation of any existing brand intro (no Netflix "ta-dum" copy, etc.).

## Already made (see the images next to this file)
- concept-a-stills.jpg: "tile field": a glowing jellyfish rises through a grid of rounded tiles, tiles light up to form "AA", the crisp monogram appears, the second A spins upside down, "Anneraud" + "anneraud.fr" appear. 6 s.
- concept-b-frame-165.png: "abyss": three 3D bioluminescent jellyfish in dark water with light rays, "Anneraud" title. 7 s.
- concept-c-stills.jpg: "monogram only": the two A are drawn as outlines, filled, the second A spins with an indigo pulse, "Anneraud". 4 s.
The jellyfish came from the Jellyfin plugin "Bloom" (jellyfish logo), but the owner said Bloom is only context and should not be the theme.

## Current new ideas from the lead designer
1. "Orbit of the home": the service tiles (Nuage, Maison, Recettes, Archives...) orbit on the portfolio rings, linked by indigo lines; the Médiathèque tile comes to the centre and turns into the AA monogram; "Anneraud". ~6 s.
2. "Gare d'Anneraud": a small H0 train enters a station at dusk, headlights on, a signal turns green, a French station sign lights up "Anneraud"; subtitle "Terminus : chez nous". ~6 s, most ambitious in 3D.
3. "Capitals": a dotted map of Europe; Paris, Bruxelles, Luxembourg, Athènes, Pristina light up and link with indigo lines, the light converges into AA. ~5 s.
4. "Family seal": indigo wax drop, the AA monogram is pressed into it like a family seal; "Anneraud" + small text. ~5 s.

## Ideas from another consulted designer (written before the cinema requirement)
5. "La maison s'allume": the windows of a house light up one by one, each with a service glyph, together drawing AA on the facade; "Anneraud"; line "Tout est chez nous."
6. "Le vieux PC": a beige 90s PC opens, indigo light rises from inside and forms AA (the origin story).
7. "La porte entrouverte": a door opens, warm light sweeps the frame, AA appears like a lamp.
