# StillKnows: a tutor that forecasts what you’ll still know next month

Dec 28, 2026 · Rajarshi

**Maya and Dev score the same on Friday’s physics quiz. Maya crammed on Thursday night. Dev spread the same practice over two weeks. A week later, our model gives Dev a 79% chance of recalling an idea and Maya 4%. The gradebook shows two identical scores.**

Those figures come from an illustrative simulation, but the pattern behind them is real. StillKnows is a proposed tutor for high school and early college students. It forecasts what each student will still know weeks from now, then schedules practice to change that forecast. Its boldest part is a 3D human connectome: a map of the brain’s wiring, averaged from many people’s scans. We use it to ask a new kind of question: **can the brain’s wiring predict which skills help each other last?**

![Left side view of a glass-like human brain filled with thousands of white-matter fibre paths, with memory-related regions glowing blue](connectome-figure.png)

Our rendering of the average human brain’s fibre paths, traced from 1,065 adults’ scans. Blue marks regions that our model lights up for memory retrieval. This is a simulation, not a scan of a student. Data: HCP1065 atlas (Yeh 2022, CC BY-SA 4.0) and ENIGMA Toolbox.

## The problem: a right answer can hide fragile learning

Schools mostly record whether an answer was right today. They rarely record whether it will be right in a month, without help, on a new problem.

- **Grades rise while preparation slips.** The average US high school GPA rose from 3.00 in 2009 to 3.11 in 2019. Over the same decade, twelfth-grade math scores fell among students who took mid-level and rigorous courses ([NAGB 2022](https://www.nagb.gov/content/dam/nagb/en/documents/newsroom/press-releases/2022/20220311_NAGB_HSTSpressrelease_vF.pdf)). By 2024, 45% of twelfth graders scored below NAEP Basic in math ([NAGB 2025](https://www.nagb.gov/content/dam/nagb/en/documents/newsroom/press-releases/2025/2025-09-01-nagb-press-release-final.pdf)).
- **Today’s score can point the wrong way.** In one experiment, students who only restudied a passage beat self-testers after five minutes, 83% to 71%. A week later they lost, 40% to 61%, even though they had expected to remember more ([Roediger 2006](https://doi.org/10.1111/j.1467-9280.2006.01693.x)).
- **Help can hide the gap.** In a trial of about 1,000 high school students, an unguarded AI tutor raised practice scores by 48%. Once it was removed, those students scored 17% lower than peers who never had it. A guarded version avoided the harm but produced no exam gain ([Bastani 2025](https://doi.org/10.1073/pnas.2422633122)).

Students already behind have the most to lose. Since 2019, twelfth-grade math scores fell 5 points at the 10th and 25th percentiles, with no significant change at the 90th ([NAEP 2024](https://www.nationsreportcard.gov/reports/mathematics/2024/g12/national-trends/)).

None of this proves that grading or AI caused the decline. The narrower point is enough. Today’s score can mislead about what lasts, and students often cannot feel the difference.

## Thesis: judge a tutor by what survives without it

**A tutor should be judged by what a student can do weeks later, alone, on a new problem. A brain model belongs in that tutor only if it makes the forecast better.**

We began with a tempting question: could a tutor watch the brain rewire as a student learns? The research says no, not from a browser and not in one sitting. Two findings gave us a better design.

- **How students go wrong matters, not just how often.** Researchers scanned 107 physics students as they answered force questions. Accuracy showed no significant link to brain activity. Among 51 of those students, groups with different answer patterns did differ ([Bartley 2019](https://doi.org/10.1038/s41539-019-0059-8)). StillKnows therefore tags which misconception each wrong answer suggests.
- **One free question can nearly match a brain scanner.** In a small study, a memory model scored 0.64 at predicting recall, where 0.5 is chance and 1.0 is perfect. Adding learners’ own guesses about whether they would remember gave 0.73. Adding brain scans instead gave 0.75 ([Halpern 2018](https://davachilab.psychology.columbia.edu/sites/default/files/content/docs/Knowledge_Tracing_Using_the_Brain.pdf)). So StillKnows asks students, every time.

The second finding also sets the bar. If one question nearly matches a scanner, a brain model has to earn its place. Ours gets a fair test and can fail it.

## The solution: forecast, schedule, reveal

The first version covers force and motion, because its misconceptions are well studied. Here is one session.

1. **Answer alone.** Maya is asked what force keeps a puck gliding across smooth ice. She writes that the hit is still pushing it, and says she is sure. Then she rates how likely she is to know this next week.
2. **Forecast.** The tutor estimates a half-life for each idea: how many days until the chance of recalling it falls to 50%. It uses correctness, confidence, response time and days since practice. A lucky guess counts for less than a quick, confident answer.
3. **Schedule.** The next review lands when forecast recall drops to about 70%. Maya’s answer was wrong but confident, so she gets an explanation that confronts the idea directly, then an early recheck.
4. **Reveal.** She sees her forecast, how sure she felt against how often she was right, and a 3D brain showing the networks that her kind of question draws on.

Hints come only after an attempt, and they fade. At 7 and 28 days, Maya takes a check with all help switched off, including problems she has never seen. Those checks are the score that counts.

![System diagram: student answers feed a forecast, which picks the next activity; the connectome layer joins the forecast only if real wiring beats scrambled wiring](system-diagram.png)

## The big idea: borrow the brain’s own map

Tutors usually learn which skills are related from expert charts or huge piles of student data. The brain offers another source. Skills that use closely linked brain networks might support each other, so practice on one could help the other last. No study we found has tested this inside a tutor.

Here is how the connectome would enter the forecast.

1. **Tag.** Before seeing any student results, we label each skill with the mental processes it uses, such as retrieving a fact, picturing motion or resisting a wrong intuition.
2. **Map.** Published brain-imaging studies link each process to regions of the brain.
3. **Spread.** A signal starts in one skill’s regions and flows along the connectome. How much reaches another skill’s regions becomes a relatedness score for that pair.
4. **Nudge.** When Maya practices one skill, forecasts for related skills rise in proportion to that score. One fitted number, shared by all students, sets how strong the nudge is. If that number is zero, the brain adds nothing.

The anatomy is real data, not an artist’s drawing: 82 brain regions and 1,190 connections estimated from [Human Connectome Project scans](https://doi.org/10.1038/s41592-021-01186-4), plus about 10,400 fibre paths averaged from [1,065 adults](https://doi.org/10.1038/s41467-022-32595-4). It runs in a browser with [three.js](https://threejs.org), with no headset and no install.

### What it will never claim

- **It is not the student’s brain.** Everyone sees the same average connectome. A permanent label on screen says so.
- **It does not show rewiring.** Eight weeks of intensive reading training was linked to measurable white-matter changes in struggling readers ([Huber 2018](https://doi.org/10.1038/s41467-018-04627-5)). A 30-hour preschool trial found none, even though letter skills improved ([Caffarra 2025](https://doi.org/10.1371/journal.pone.0309574)). So the wires stay fixed and only the signal moves.
- **It does not choose lessons** unless it first passes the test below.

## First check: does this wiring carry real information?

Before testing the connectome on learning, we tested it on brains. Can a signal spreading along the wiring predict which regions are active together at rest? We compared the real connectome with 800 scrambled ones.

| Wiring | Cortex only (68 regions) | With deep structures (82 regions) |
| --- | --- | --- |
| **Real connectome** | **0.437** | **0.196** |
| Scrambled, same number of links per region | 0.208 average, 0.247 best | −0.035 average, −0.005 best |
| Scrambled, similar link lengths too | 0.397 average, 0.415 best | 0.141 average, 0.161 best |

Scores are rank correlations, where 1 is a perfect match and 0 is none. The real wiring beat every scrambled version in both tests. The strictest scrambles still shared about two-thirds of their links with the real one, so the margin is small and provisional. This says nothing yet about learning. It shows that the wiring holds usable information and that our test runs.

## Evaluation: three gates, each with a stopping rule

Every rule is written down before results are seen.

| Gate | Question | Data | Rule |
| --- | --- | --- | --- |
| A. Forecast | Does the model predict later answers, and does the wiring improve it? | Public practice logs in math (ASSISTments 2012, 29,018 learners after filtering) and English (EdNet, 784,309 students) | Keep the learner model only if it beats a simple logistic baseline. Keep the wiring only if it beats no wiring and 95% of 1,000 scrambles |
| B. Brain | Does our memory map match brain activity on exam questions that students understood better? (exploratory) | Scans of 20 computer science students ([Meshulam 2021](https://doi.org/10.1038/s41467-021-22202-3)), once we confirm access | Drop the map if it does no better than one without wiring, or than 95% of scrambles |
| C. Students | After 28 days, with help off, can students solve problems they have not seen? | Randomized trial against an equal-time tutor with fixed spacing | Pass if the 95% confidence interval is above zero. Stop if its upper end is below 0.2 standard deviations, or only the same-day score improves. Otherwise, inconclusive |

**Gate A decides whether the brain stays.** We replay old practice records through the same model with real wiring, scrambled wiring and none. Only the relatedness scores change, so any gain must come from the wiring. If real wiring does not win, it comes out, the 3D view is relabeled as an illustration, and we publish that result.

**Gate C decides whether the tutor works.** It needs 188 students, 94 per group, to finish with 75 each after 20% dropout. That gives an 80% chance of detecting a gain of 0.4 standard deviations, adjusting for pretest scores. For comparison, mixed practice raised scores by 0.83 in a trial of 54 seventh-grade classes ([Rohrer 2020](https://doi.org/10.1037/edu0000367)). Our control group also gets spaced practice, so our gain could be smaller.

**Public logs cannot test everything.** They hold no misconception tags or physics, and we found no confidence ratings in them. A 40-student pilot will test those parts of the design before the full trial.

## Build plan: cheapest test first

![2027 build plan: build Jan to Feb, Gate A Feb to Mar, usability pilot Mar to Apr, Gate B May to Jun, Gate C Sep to Nov, publish Dec](build-plan.png)

Gate A needs only public data and a laptop, so it runs before anyone is recruited. The two student stages need ethics approval, plus parental consent for minors, which we would seek in January. If Gate A removes the connectome, Gate B is dropped and the student trial tests the forecasting tutor alone.

**Done:** the connectome, brain surfaces and fibre atlas are downloaded and aligned, a first learner model runs in simulation, and the wiring check above is complete. **Next:** the skill tags, the relatedness scores, the question bank and the answer grader.

## Challenges and how we handle them

**“Isn’t the brain just decoration?”** This is the strongest objection. Irrelevant neuroscience makes weak explanations more satisfying to non-experts ([Weisberg 2008](https://doi.org/10.1162/jocn.2008.20040)). So the student’s results appear first, every lit region links to its evidence, and we compare the brain view with a plain chart. If it makes students more confident without helping them remember, it goes.

**“What if real and scrambled wiring give nearly the same scores?”** With only three broad processes, they do. The skill tags therefore need at least ten distinct processes. We will confirm that real and scrambled scores differ before looking at any student outcome, and report the idea as untestable at this resolution if they do not.

**“Spacing apps already exist.”** They do, and so do 3D brains for lessons and tutors that read EEG headsets. In a brief search, we found no tutor that tests whether brain wiring improves its forecasts.

**Written answers are hard to grade.** A language model can score short physics answers, but it will make mistakes. We will check it against human graders and report the agreement. Multiple choice is a weaker fallback, because lucky guesses blur the forecast.

**Students quit.** Spaced practice only works if they return. Sessions stay under ten minutes, and the pilot reports dropout as a result.

**Errors may be unequal.** We will report forecast accuracy separately for students with low prior scores, so a good average cannot hide a bad fit for those who need it most.

**Privacy.** Version one is for ages 13 and up and collects no brain, camera or headset data. Records use pseudonyms, students can delete them, and forecasts are never used for grades. School use would need a student-privacy (FERPA) review.

## What success looks like

If the wiring wins, tutors gain a new way to see which skills support each other, drawn from the brain itself. If it loses, students still get a tutor that tells them the truth about what will last, and the field gets a clear answer to a question that is easy to sell and rarely tested. Either way, Maya finds out in time to do something about it.

## Technical notes

**Forgetting curve.** The chance of recall p depends on the days since practice, Δ, and the half-life, h:

```
p = 2^(−Δ / h)
```

This builds on half-life regression, tested on 12.9 million Duolingo practice records ([Settles 2016](https://doi.org/10.18653/v1/P16-1174)). A harder successful recall raises h more than an easy one. With hand-set starting parameters, four correct answers in one evening give h = 1.5 days, and the same answers at gaps of 1, 2, 4 and 7 days give 20.6 days. Those values depend on our settings and must be refitted to student data. We chose a small model on purpose: an extended classical model performed about as well as deep knowledge tracing ([Khajah 2016](https://arxiv.org/abs/1604.02416)), and a teacher can read this one.

**Signal spread.** Activity x in each region follows leaky diffusion, where u is the starting signal and L is the normalized graph Laplacian of the connectome:

```
dx/dt = −αx − βLx + u
```

**Nudge.** The brain-informed half-life of skill i adds recent practice e on every other skill j, weighted by relatedness K and one fitted strength γ:

```
log₂ h_i(brain) = log₂ h_i + γ · Σ_(j≠i) K_ij · e_j
```

**Process map.** The first three processes and their evidence. These are group tendencies, and no region does only one job.

| Process | Regions | Evidence |
| --- | --- | --- |
| Memory retrieval | Hippocampus, precuneus, posterior cingulate, inferior parietal | Strong for the network, from a [meta-analysis of 167 memory studies](https://doi.org/10.1002/hipo.22387) |
| Reasoning about forces | Parietal and lateral prefrontal cortex | Mixed: [one study of 107 students](https://doi.org/10.1038/s41539-019-0059-8) |
| Resisting a wrong intuition | Inferior and middle frontal, inferior parietal | Contested: [supported in physicists](https://doi.org/10.1038/s41539-021-00091-x), [questioned in teenagers](https://doi.org/10.1162/jocn_a_01854) |

## Credits and disclosure

- **Connectome and brain surfaces:** ENIGMA Toolbox (BSD-3 license). **Fibre paths:** HCP1065 atlas, Yeh 2022 (CC BY-SA 4.0). Data were provided in part by the Human Connectome Project, WU-Minn Consortium.
- **Sources:** papers are linked where they are cited. Kim 2015 (the 167-study meta-analysis) and Weisberg 2008 were read as abstracts only. Several other figures were read through automated summaries of the full text.
- **AI use:** Claude (Anthropic) was used to search the literature, run the wiring check and draft this proposal.
