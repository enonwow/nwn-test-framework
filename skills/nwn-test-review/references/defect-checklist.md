# Defect checklist for game UI frames

Go through every item on every frame. Look at the whole frame, then each panel and column down to its bottom edge.
Write each defect with the frame, the place in it and what is wrong, measured in pixels where possible.

## Text

- Cut off: a label, row or paragraph ends early, is clipped by its control, or ends in "..." where it should fit.
- Overlapping: text over other text, an icon, a button or the window border.
- Contrast: text readable against its background (aim for 4.5 : 1); no grey text on grey, no dark text on dark.
- Language: every string in the expected language; no mixed languages, raw string ids, placeholders or format codes.
- Repetition: the same name or number shown twice without a reason (title and first row, counter in two places).

## Layout

- Alignment: edges of controls in a column line up; labels and values share a baseline.
- Spacing rhythm: the same gap between the same kind of elements; no element crowded against another.
- Content inside the frame: nothing drawn over the border, corner decoration or title bar.
- Empty bands: no unused strip below the content or inside a panel; columns end on one line.
- Scrollbar: shown only when the content is longer than the list; no scrollbar over a short list.
- Grids: whole rows; no half-visible row or tile unless the list scrolls.
- The window fits the screen at every UI scale; popups sit on their parent, not off screen.

## Controls

- Clickable size: buttons, checkboxes and close buttons large enough to hit; not smaller than similar controls.
- States explained: an empty list shows one message; a disabled control shows why it is disabled.
- Same controls look the same across windows (buttons, tabs, fields, close and help buttons).
- Meaning not by colour alone: a state shown by colour also has a word, icon or shape.

## Data

- The number shown matches the content (a count of 5 with 4 rows is a defect).
- Values match what the bot did (amounts after an action, selected row, typed text).
- Images loaded: no blank square, default texture or stretched picture.

## Errors and strays

- Engine or script error text visible: error popup, red log text in the chat window, missing resource marker.
- Stray windows: debug or test windows, windows of other systems, an old window left open.
- A black, sky-only or loading-screen frame: the state was not reached; the frame shows nothing to review.

## How to write it

- Good: "sig_3.png, right panel, row 4: price text overlaps the coin icon by about 6 px".
- Not enough: "layout slightly off", "fine overall", "looks consistent".
