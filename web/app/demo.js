// Demo mode only: a scripted sample student, played through the normal API.
// Practice questions only; answers to 7 and 28 day check questions are not stored here.
import { api } from "/api.js";

// question id: [answer, how sure, will know it next week]
const SCRIPT = {
  inertia_1: ["a", 1, 0.75],
  net_1: ["c", 0.75, 0.75],
  second_1: ["c", 1, 0.75],
  third_1: ["a", 0.75, 0.75],
  fall_1: ["c", 0.5, 0.5],
  proj_1: ["d", 0.25, 0.25],
  friction_1: ["a", 0.75, 0.5],
  graph_1: ["a", 1, 1],
  inertia_2: ["It keeps a constant velocity, the same speed in a straight line, because there is no net force on it.", 0.75, 0.75],
  net_2: ["Gravity pulls it down and the table's normal force pushes it up. They balance, so the net force is zero.", 0.75, 0.75],
  second_2: ["The acceleration stays the same because a = F/m and both doubled.", 1, 0.75],
  third_2: ["The wall pushes on the skater with an equal and opposite force.", 0.5, 0.5],
  fall_2: ["Velocity is zero for an instant but acceleration is still 9.8 downwards because gravity still acts.", 0.75, 0.75],
  proj_2: ["It falls straight down behind the plane.", 0.75, 0.5],
  friction_2: ["Friction is 50 N so it pushes back harder.", 0.5, 0.5],
  graph_2: ["The acceleration is 2 and the distance is 16 m.", 0.75, 0.75],
};
const TOTAL = Object.keys(SCRIPT).length;

/** Returns how many days the demo clock was moved. */
export async function loadSample(progress, current) {
  let moved = 0;
  for (let n = 0; n < TOTAL && current(); n++) {
    let data = await api.next();
    // Halfway through, or with nothing due, let a simulated day pass.
    if ((data.done || n === 12) && moved < 2) {
      await api.advance(1);
      moved += 1;
      data = await api.next();
    }
    if (data.done) break;
    const q = data.question;
    const [answer, confidence, jol] = SCRIPT[q.id]
      ?? [q.kind === "mc" ? q.choices[0].id : "I am not sure yet.", 0.25, 0.25];
    await api.attempt({ question_id: q.id, answer, confidence, jol, response_s: 20 });
    progress(`Sample student is answering: ${n + 1} of ${TOTAL}…`);
  }
  return moved;
}
