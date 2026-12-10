# Second round: cinema concepts D to G

Read `brief.md` first. It gives the audience, the cinema mood, the values ("souverain", family) and the art direction.
The first round (concepts A, B and C) was too close to a user interface, a mood without meaning, or a plain logo animation.
The second round must give the chills of a studio intro: monumental, abstract, a strong camera move, a light reveal, one big impact.

## Common rules for every concept

### Format

- 1920x1080, 30 fps, about 8.5 s (255 frames). Frame 1 and the last 12 frames are close to black: `assemble.sh` adds a 0.2 s fade in and a 0.4 s fade out.
- One script for each concept: `scripts/concept_<letter>_<name>.py`, in the style of `concept_c_monogram.py`. It writes frames to `build/renders/<letter>/`.

### Shared code

- `scripts/lib.py` is shared. Do not change it. If you need a different helper, write it in your concept script.
- `import_monogram(width, center)` gives the two A of the favicon as curve objects. The turned A has its origin at its own centre, so you can rotate it by pi.
- `text()` uses static fonts: `Newsreader-Static.ttf` (title) and `JetBrainsMono-Static.ttf`.

### Rendering

- Render ONLY through `scripts/render.sh <script>`. It holds a lock file, so only one Blender render runs at a time on this machine. Other agents render at the same time as you, and your call waits for theirs.
- Never start Blender directly. Never run two renders yourself at the same time. Never kill a Blender process that you did not start.
- Use `STILLS=<frame>,<frame>,...` for checks, and look at the PNG files. Render the full animation only when the stills are good.
- Budget: EEVEE (`BLENDER_EEVEE_NEXT`), at most about 4 s for each frame on an Intel Iris Xe laptop. Keep volumetrics small, or fake them with emission cards and the compositor.
- Encode a silent preview with `scripts/assemble.sh <letter> 8.5 <letter>_preview.mp4`. Without `build/renders/<letter>.wav`, it makes a video without audio.

### Look

- Background black or #1b1b20. Indigo #a1b1ff is the only accent colour. Metal: brushed steel and dark graphite. Light: grazing, low, and with an anamorphic streak at the climax if possible (a horizontal glare: compositor Glare node, type `STREAKS` with 2 streaks, or `FOG_GLOW` plus a thin stretched emission card).
- AgX view transform ("AgX - Punchy" or "AgX - Base Contrast") for metal and light. The glare threshold must stay high: a white blow-out of the whole frame is a defect.
- The monogram is the two serif A of the favicon: the first A upright, the second A turned 180 degrees and indigo, the two overlapping.
- End card, the same for all concepts: the monogram, then "Anneraud" in Newsreader below it, then "CINÉMA SOUVERAIN" in small, widely spaced capitals (JetBrains Mono or Newsreader, subtle colour #9a9aa6). Hold the end card for at least 1.5 s.
- No copy of an existing studio intro (see the list in `brief.md`).

### Sound

The orchestrator makes the soundtrack after the picture. Deliver a cue list in `brief/cues_<letter>.md`: frame number and event (for example "frame 165: impact, the two A lock together"). The impact must be one clear frame.

## D. "Le Reflet souverain" (reflection)

The camera glides low over a black water mirror towards a tall A in brushed steel. It rises in an arc, and a grazing light makes the edges of the A shine. The indigo reflection of the A comes loose from the water, rises and locks against the steel A. That is the turned A of the monogram: the second A is upside down because it is a reflection. A flash of light marks the joint at the same time as the impact. Then the end card.

Meaning: the double that supports the first A is the family. The A that stands on its own horizon is the sovereign.

## E. "Les Turbines" (two servers that spin up)

| Time | Picture | Sound |
|---|---|---|
| 0 - 1.5 s | Black. Extreme close-up: one indigo LED lights on a brushed-metal front. The blades of a stopped fan show in grazing light. | Low hum, a relay click. |
| 1.5 - 4 s | Spin-up. The fans accelerate to a blur, like jet engines. The camera travels along the machine, filmed at a monumental scale, like a building at night. Rows of LEDs light in a cascade upwards, disk bays blink. | Turbine whine rises with strings, disk ticks. |
| 4 - 5.5 s | Far away in the dark, a second machine wakes and answers with its own LEDs. A thread of indigo light crosses the dark and links the two. | A second turbine, higher, as an echo. |
| 5.5 - 6.5 s | The camera pulls back fast. The silhouettes of the two machines, one upright and one upside down, line up and form the AA. Impact: the fans stop dead in a flash of light. | Orchestral and mechanical impact, sub-bass. |
| 6.5 - 8.5 s | The monogram in steel with an indigo edge, then the end card. | The fan air fades into reverb. |

The two machines are the two family servers: Bruxelles (the home server) and Luxembourg. Show both as physical machines.

## F. "Le Noyau des nôtres" (the core of our own)

Six heavy metal plates come from several directions and lock together one by one, with a deep impact at each contact. The plates form a solid block. When the block is complete, the AA monogram lights up in the empty space left at its centre (negative space), in indigo light that leaks through the joints. Then the end card.

Meaning: each plate is one member of the family. Together they form the core.

## G. "La Clé de voûte" (the keystone)

The camera comes out from under a stone arch, lit from inside like a hearth (warm light, but keep the frame dark and monumental). As it pulls back, it shows that the arch is the first A. The turned A comes down from the sky and fits between the legs of the first one like a keystone. Impact: dust and light at the joint. Then the end card.

Meaning: a shelter that stands without outside support.
