# Demo video script (about 2 minutes)

## Before recording

1. Start demo mode: `powershell -ExecutionPolicy Bypass -File run_demo.ps1`, open http://127.0.0.1:8000/ in a private window.
2. Browser zoom 110 to 125%, window about 1280 wide, notifications off.
3. Rehearse once. Record shot by shot; cut the waiting (loading the sample takes several clicks' worth of time).
4. Keep the "SIMULATION" and "Sample data" labels visible whenever they are on screen. Do not crop them.

Narration is about 270 words. Speak at an easy pace.

## Shots

| Time | On screen | Say |
| --- | --- | --- |
| 0:00–0:20 | Landing page: headline, then scroll to the Maya and Dev card with its SIMULATION label | "Maya crams on Thursday night. Dev spreads the same practice over two weeks. Both can score the same on Friday. In our simulation, a week later, Maya has a four percent chance of recalling the idea. Dev has eighty-two. A gradebook can't see that." |
| 0:20–0:28 | "Why this matters" card | "Grades record what's right today, not what will last. StillKnows is a prototype tutor built around that gap." |
| 0:28–0:52 | Click "I am 13 or older: start". Curling stone question. Choose the answer that includes the force of the throw, "Certain", "Probably". Submit | "You answer alone first, and say how sure you are. I'm certain the throw is still pushing this stone. I'm wrong, and the tutor names the idea behind the mistake: that moving things carry a force." |
| 0:52–1:04 | "Show a hint", then "Try once more", pick the right answer, submit. Show the half-life tile | "Hints open only after you try. Each idea gets a memory half-life and a review date." |
| 1:04–1:22 | "Delete my data", then "load a sample forecast" (cut the loading). Show "What's tripping you up" and the confidence chart | "This is a scripted sample student, not a real one. They see which wrong ideas keep coming back, and whether feeling sure matched being right." |
| 1:22–1:36 | Press "+7 days", open Practice, show the "7-day check" banner | "A week later, new questions, with every hint and explanation switched off. That's the score that counts." |
| 1:36–1:52 | Forecast page, 3D brain. Rotate it. Keep "Average brain, not yours" in frame | "This is an average brain, not yours. We asked whether its wiring can help the forecast. It stays switched off until it beats scrambled wiring on real data, which we haven't tested yet." |
| 1:52–2:10 | "How we know" page, then the scheduler table in docs/EVALUATION.md | "We also stress-tested our own scheduler. In simulation it mostly loses to cramming or fixed spacing for a quiz on a set date, because it ignores that date. Saving one practice for quiz day helps, but not enough yet. Next: a better schedule, then real data, then real students. StillKnows: find out what you'll still know." |

## Notes

- The sample student's forecast table shows "under 1%" for almost every skill at 28 days, because one sitting gives very short half-lives in this unfitted model. Do not linger on that table. If you show it, say why.
- The video ends slightly over two minutes. To trim, cut shot 2.
- Upload as unlisted or public, check it plays in a signed-out window, then paste the link into Devpost.
