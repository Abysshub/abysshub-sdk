# The cover

The listing's thumbnail is the Widget's cover. It is the first thing a stranger sees: on the Widgets page, on the Widget's own page, and in the link card when the Widget's link is shared. A cover answers one question in one second: *what would this do for me?*

A cover is a picture made for this one Widget. It is never the output made small: no crop of the report, no table, no Result set out as a card.

## Make it in five moves

1. **Say the job in one line.** Verb, thing, what you get: "Finds the rows two spreadsheets disagree on." Take it from the Done List's "What one run does", or from the description.
2. **Find the picture: one subject.** Look in three places, write one idea from each, and keep the strongest:
   - *the moment*: the instant the job is done, as a thing you could photograph;
   - *the object*: a real thing in the world that does this job (a baggage scanner, a stencil, a zipper);
   - *the saying*: a figure of speech taken literally (a roast is on a fire, a stress test is under a press).

   Say the picture in six words. If the six words fit another Widget too, the picture is too general. So no robot, brain, sparkle, rocket, gear wheel or glowing network.
3. **Take the look from the subject's own world.** Ask where this subject lives outside a computer, and what printed or made things look like there: a ledger, a seed packet, a road sign, a butcher's chart, a blueprint. That world gives the medium (flat shapes, cut paper, line engraving, a technical drawing, a type-only poster, a map), two to four colours with one loud one, and one type family. Do not use Abyss's colours, and do not repeat the look of the Creator's last cover.
4. **Look at the shelf.** Put the plan beside the Creator's other covers (ask for their Studio's link, or for the pictures). The new cover must differ from each neighbour in at least two of: light, dark or coloured ground; main colour; medium; composition. If it does not, change the look and keep the picture. Covers share no frame, footer, logo or palette: each stands alone.
5. **Draw it, then judge it small.** Draw it with code: one HTML file whose body is exactly 1600 × 1000 px, with inline SVG or CSS, and fonts under an open licence. Render it to a PNG with a headless browser (Playwright, Puppeteer, or Chrome's own `--headless --screenshot`). Then look at it at 211 × 132 px, which is its size on the Widgets page, on a dark ground and on a light one, beside two other covers. Fix what is weak at that size and render again.

## Check it before you show it

- **One subject,** read in one second at 211 × 132.
- **It needs no words.** A few are allowed when they are part of the thing in the picture (a label, a sign, a stamp). It never carries the Widget's title, because the title stands beside the cover everywhere.
- **It is true.** It shows only what the Widget does. It carries no real company's logo or name, and names no model or service the Widget does not use.
- **Its numbers are honest.** A number that reads as the Widget's result (a score, a count) comes from the Test Run's input as your local run produced it. A made-up number is allowed only when it is plainly part of the drawing, such as a price tag.
- **The top-left corner is quiet** (about a quarter of the width and a seventh of the height). A Creator's mark sits there on the Widget's page and on the link card.
- **The subject sits in the middle of the height.** A link card cuts about a twelfth off the top and off the bottom.
- **1600 × 1000, PNG or JPEG, at most 5 MB.** Use little grain or noise: the link card is squeezed to a small file, and grain turns to blocks.

Keep the HTML file beside the picture in `port/`, so the cover can be changed later. Show the Creator the cover, at full size and at card size, before you publish. They may have a picture of their own instead.
