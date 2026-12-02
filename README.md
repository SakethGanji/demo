# Card Concierge Robot — concept animation

A 3D concept animation of a stationed robot that helps customers start a co-brand card
application in a warehouse checkout line and at an airport gate. Everything is generated
by code: the robot, people, sets, lighting and camera moves are built with three.js.

Illustrative only. Offers, numbers and screens are placeholders, not real product terms.

## View

Open `index.html` in a browser. It is a single self-contained file (three.js is inlined),
so it works offline and can be emailed or dropped into a shared drive.

## Edit

```
npm install
npm run build      # bundles src/ into index.html
```

| File | What it holds |
| --- | --- |
| `src/main.js` | Story text, timeline, camera shots, overlays |
| `src/robot.js` | The robot model and its chest screen |
| `src/people.js` | Figures, suitcase, shopping cart |
| `src/sets.js` | Warehouse and airport gate sets, lighting |
| `src/template.html` | Page layout, captions, phone screen, styles |

Every frame is a pure function of time, so `index.html?capture` plus
`window.__seek(scene, seconds)` renders any moment exactly. That is how the MP4 is exported.
