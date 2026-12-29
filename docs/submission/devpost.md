# Devpost write-up (ready to paste)

**Project name:** StillKnows

**Elevator pitch (as on Devpost):** Two students, same score, but only one will remember it next week, and StillKnows helps teachers and students see which one in time to fix it.

**Try it:** https://github.com/rajarshi51382/StillKnows (runs locally; setup in the README)

**Built with:** python, fastapi, sqlite, numpy, scipy, javascript, three.js, claude-code

Paste everything below this line into "About the project".

---

## The problem

Maya crams on Thursday night. Dev spreads the same practice over two weeks. Both can walk into Friday's quiz and get the same score. The gradebook cannot tell them apart, and often neither can they.

Schools mostly record whether an answer was right today. They rarely record whether it will still be right in a month, without help. In the US, average high school GPA rose from 3.00 in 2009 to 3.11 in 2019, while twelfth-grade math scores fell for students in mid-level and rigorous courses ([NAGB 2022](https://www.nagb.gov/content/dam/nagb/en/documents/newsroom/press-releases/2022/20220311_NAGB_HSTSpressrelease_vF.pdf)).

Today's score can even point the wrong way. In one experiment, students who restudied a passage beat students who tested themselves after five minutes, 83% to 71%. A week later they lost, 40% to 61%, though they had expected to remember more ([Roediger & Karpicke 2006](https://doi.org/10.1111/j.1467-9280.2006.01693.x)). Help can hide the gap too. An unguarded AI tutor raised high school students' practice scores by 48%, but once it was taken away they scored 17% lower than students who never had it ([Bastani et al. 2025](https://doi.org/10.1073/pnas.2422633122)).

If students cannot feel the difference between "I got it right" and "I will still know it", they stop practising too early. That is the problem we are working on.

## Inspiration

We started with a tempting question: could a tutor watch your brain rewire as you learn? The research we read said no, not from a browser and not in one sitting. It suggested better questions. Which wrong idea does a student hold? What will they still know next month? And can the brain's average wiring tell us which skills help each other last, or is that just a pretty picture?

## What it does

StillKnows is a prototype tutor for force and motion, for ages 13 and up. You answer each question alone and say how sure you are, and "I don't know yet" is a valid answer. If you are wrong, it matches your answer to a likely misconception, such as "moving things carry a force that keeps them going", and answers that idea directly. Hints open only after you try, and there are fewer of them as you succeed.

Each skill then gets a forecast of how long you are likely to remember it, based on whether you were right, how sure you were, how long you took and how long it has been since you practised. The next review is set for when your forecast chance of recall drops to about 70%. After 7 and 28 days you get new, held-back questions with no hints and no explanations. Those are the scores that count.

Instead of a grade, you see what to do next: up to three actions, each with its reason. Beside them is a 3D average human brain whose glow follows your forecast. It is not your brain, and the screen says so.

The opening page tells Maya and Dev's story as a labelled simulation. A week later, five correct answers in one evening leave a 4% forecast of recall, and five correct answers spread over two weeks leave 82%. Those numbers come from our own model with settings we chose by hand. They are not student results.

## How we built it

The memory model is a small forgetting curve that a teacher could read, building on half-life regression ([Settles & Meeder 2016](https://doi.org/10.18653/v1/P16-1174)). The content covers 8 skills with 48 questions and 22 common misconceptions. The app runs on FastAPI and SQLite, with plain JavaScript and three.js in the browser. Written answers are graded by matching key ideas, so by default nothing a student types is sent to an outside service.

The brain is drawn from public group-average data: 82 regions and 1,190 connections from the ENIGMA Toolbox, and 9,999 fibre paths from the HCP1065 atlas. Claude (Anthropic), including Claude Code agents, searched the literature, drafted the proposal and this write-up, and wrote much of the code and learning content.

## Testing our own big idea

It is easy to put a glowing brain in an education app, and research suggests that irrelevant neuroscience makes explanations more satisfying to non-experts ([Weisberg et al. 2008](https://doi.org/10.1162/jocn.2008.20040)). So the brain has to earn its place. By default it changes nothing: not your forecast, and not your questions.

First we asked whether the wiring carries real information. We spread a signal along the real connections and checked how well it matched which regions are active together at rest, then did the same with 800 scrambled versions of the wiring. With settings fixed in advance, the real wiring won every time, with a rank correlation of 0.340 against 0.173 for the best scramble on 68 regions. When we also matched the lengths of the connections, the best scramble came much closer, at 0.330. With even stricter matching, tried afterwards, 78 of 800 scrambles did at least as well as the real wiring. None of this says anything about learning.

Then we asked whether our skills could even feel the wiring. At first they could not. Our scores for how related two skills are came out almost identical with real and scrambled wiring, so any "brain-powered" gain would have been an illusion. We changed the definition before looking at any learning data, and the new one does respond to the wiring. Whether it predicts anything is still untested.

## Our scheduler lost its own test

We simulated 500 students practising each skill five times over two weeks, and compared our schedule with cramming, even spacing and widening gaps. This is simulation only, not evidence about students. One day after a shared quiz date, our schedule trailed the best alternative for all 8 types of simulated learner. A week after, it still lost to cramming for 6 of the 8. The likely reason is that it ignores the quiz date and uses up its practice in the first few days.

So we tried holding one practice back for quiz day, still in simulation. That beat our current schedule for all 8 learner types one day after the quiz and for 7 of 8 a week after, but it still usually trailed the best simple schedule. The app does not do this yet. The full tables are in [our evaluation report](https://github.com/rajarshi51382/StillKnows/blob/master/docs/EVALUATION.md).

## Challenges

Our early proposal reported stronger wiring results than we could reproduce. A fresh version, with settings fixed in advance, gave lower numbers, and those are the ones we report here. Grading written physics answers privately was also hard, because matching key ideas can miss a good answer. On 120 test answers written by AI agents, not students, and kept out of tuning, the grader gave the intended mark 91.7% of the time, up from 86.7%.

## What we are proud of

The whole loop works: answer, feedback on the wrong idea, forecast, next steps, and checks with help off. We are just as proud that we built tests that could remove our most eye-catching feature.

## What we learned

A right answer is weak evidence of lasting learning. And an impressive visual is not evidence at all until something could prove it useless.

## What's next

No student has used StillKnows in a study, and we have no evidence yet that it improves learning. The scheduler comes first, because it needs to know the quiz date and holding back one practice was not enough.

After that we have three tests, each with a rule for stopping. The first asks whether our forecast predicts later answers in public practice records better than a simple baseline, and whether the wiring adds anything. If the wiring does not beat scrambled wiring there, it comes out, and we publish that. The second asks whether our memory map matches brain activity on exam questions. The third is a randomized trial asking whether, after 28 days and with help off, students solve new problems better than with fixed spacing. We have built the software for the first and tried it on made-up data, but none of the three has been run on real data. Before any trial with students, we need a physics teacher to review the content, ethics approval, parental consent and a small pilot.

Brain data: ENIGMA Toolbox (BSD-3) and the HCP1065 atlas, Yeh 2022 (CC BY-SA 4.0). Data were provided in part by the Human Connectome Project, WU-Minn Consortium.
