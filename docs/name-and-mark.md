# The name and the mark

[README](../README.md) · [User guide](user-guide.md) · [Development guide](development.md) · [Design decisions](design-decisions.md) · **The name and the mark** · [Play Store listing](play-store-listing.md)

What "Renar" means, how it's said, what the spiral mark stands for and the colours it's drawn in.
This file is the reference. The app shows the same story on **Profile → About**
(`rust/crates/ui/about/src/name.rs` and `mark.rs`, translated in `src/renar_frontend/i18n/translations.py`, from which
`rust/scripts/texts.py` makes the Rust app's tables):
when one changes, change the other, in every language.

## The name

**Renar** = ***ren*** (journey, the course of a life) + ***-ar*** (vessel, the thing that holds and endures).
It names two things at once: the journey itself, the continuous thread of a life with every book, film,
city and encounter along it, and the vessel that keeps it, the record without which the journey would leave
no trace.

Renar is **not an attested historical word**. It is built to sound like one, inspired by the sound of
ancient Gallaecian and Proto-Celtic: a coherent invented history, not a claim to authenticity. The app
says so too.

### What is real in it

| Part | What the app says | What the sources say |
|---|---|---|
| *ren* | From a root for flowing and running its course, the one behind old Celtic river names such as the Rhine | True. The Rhine was Gaulish *Rēnos*, from Proto-Celtic *\*rēnos*, which also gave Old Irish *rían* ("sea; path, course") and modern Irish *rian* ("track, course"). The Germanic "run" verbs (Old Norse *renna*, German *rennen*) are a separate but similar line, from Proto-Germanic *\*rinnaną*. |
| *-ar* | A Latin suffix still alive in Galician: *pomar* (orchard, "place of apples"), *fogar* (hearth, "place of fire") | True as a suffix, but it is Latin, not Celtic: *pomar* < *pomarium*, *fogar* < *focaris*. It means "place of", which the story reads as "vessel"; no language has an *-ar* that means "vessel" as such. |

Sources: Wiktionary entries for [Old Irish *rían*](https://en.wiktionary.org/wiki/r%C3%ADan),
[Proto-Celtic *\*reteti*](https://en.wiktionary.org/wiki/Reconstruction:Proto-Celtic/reteti),
[Proto-Germanic *\*rinnaną*](https://en.wiktionary.org/wiki/Reconstruction:Proto-Germanic/rinnan%C4%85) and
[Latin *-arium*](https://en.wiktionary.org/wiki/-arium). Proto-Celtic *\*rēnos* rests on Wiktionary
(Matasović's *Etymological Dictionary of Proto-Celtic*); no second source was found.

### Pronunciation

REN-ar, /ˈre.nar/, with a rolled r, as in Galician.

## The mark

Every life shares the same few things: **a point** where it starts, **a line**, and **two rings** around
them. Everything else is personal: where the point sits, how big the circle is, how far apart the rings are,
how thick the line runs, how fast it thins, which way it goes and its colours. The Renar mark is one life
drawn that way.

- **The point: the start.** You, at birth. It is also the vessel (*-ar*): it goes with you and carries your
  record, whether that's an app like Renar, a diary or only memory. It can sit at the centre or nearer one
  edge, so some roads ahead are longer than others. It is the thick bronze dot at the centre of the mark.
- **The line: *ren*, your life.** It thins as it goes, like a crayon wearing down, because time is being
  spent. How thick it starts and how fast it thins differ for everyone. Some lines run straight from start
  to end: life to death, nothing more. Others loop and spiral, going in more directions and living more in
  the same time; it isn't more time, but it counts as more life. The finished line is **the renar**: the log
  of a life, showing where it started, how thick it was, how it thinned and where it turned.
- **The circle: the time you have.** The circle's size is the path you can take and the time you're given,
  and it differs for each person.
- **The rings: the end.** Reaching the inner ring is when the end is marked. The gap after it is extra time,
  like stoppage time in a football match when the referee adds minutes for time lost: some lives end right at
  the first ring, others get a few more minutes, but every line ends before the second. How far apart the
  rings are, that is how much extra time someone gets, differs too; everyone gets a little, even if they
  don't get to enjoy it.
- **Past the rings: the otherworld.** The rings are the threshold of the otherworld of Celtic, and above all
  Galician, lore, which the dead reach by a crossing, much as Charon ferried them in Greek myth. Galicia still
  says that whoever doesn't go to San Andrés de Teixido alive goes there dead (*a San Andrés de Teixido vai de
  morto quen non foi de vivo*).

### How the drawing matches it

The geometry is in `branding-tools/gen_logo.py` (and the app's draw/spin animations made from it):

- one line of 1.5 turns, thick at the centre with a bronze dot there, thinning to a fine point;
- the fine end stops **in the gap between the two rings** (radius halfway between ring 1 at 1.14 × and ring
  2 at 1.32 × the spiral's outer radius), never touching either;
- the "drawn" animation walks the line from the dot outward to the tip, the same way a life goes.

### The other reading (kept as a story)

The first proposal read the same drawing the other way round, and it still works as a second story: you can
start anywhere on the outside, between the rings, and travel any path inward; everyone ends at the centre,
which is death. The line grows thicker as it goes in, like years of experience gathering, and the dot is the
vessel, the moment experience stops passing through and becomes something kept. In that reading the loose
outer end is *ren*, the journey that isn't finished, and the weighted inner knot is *-ar*. The reading above
is the official one; this one is a backup.

### Where the shape comes from

The spiral and its ring take their shape from the cup-and-ring carvings (*petróglifos de cazoletas e aneis*)
left across Atlantic Galicia in the Bronze Age, long before anything we'd call Celtic knotwork, and from the
tradition of giving a seal or coin die a fixed boundary to live inside. The mark is one line drawn without
lifting.

## The palette

Granite and weathered bronze rather than terracotta and cream: colours worn by permanence, not warmed by
nostalgia.

| Colour | Light | Dark | Use |
|---|---|---|---|
| Slate ink | `#26282A` | `#E9E5DA` | The mark and the type |
| Patina | `#3F6C5F` | `#6FA391` | The single accent, used once per view; the rings |
| Bronze | `#A67A4F` | `#C99B6C` | Only the point where the line starts |
| Stone / slate ground | `#EDEBE4` | `#17191A` | The ground the mark rests on |

## Decisions

- **Legibility:** every size (16, 24, 32, 48, 96 px and up) is the same draw routine scaled; nothing is
  redrawn or simplified by hand, so a launcher icon has to survive at its real size.
- **Rejected: the literal vessel.** An amphora with one groove tracing its wall like a worn path. More
  literal and less ownable: it reads as "pottery app" before "Renar" and loses almost everything at favicon
  size.
