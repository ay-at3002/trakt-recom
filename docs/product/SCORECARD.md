# Team scorecard (CPTO)

Purpose: measure how well each team delivers, using evidence the process already produces. Readings are as of the end of the second fix round; the Backend team's second round is still running, so its row is provisional.

Caveats, stated up front: the sample is small (two rounds, three teams); severity labels come from model reviewers and are subjective; "findings" are not bugs per user; none of this measures the product's value to the end user (see METRICS.md for that). Use it to spot patterns, not to rank people.

## KPI definitions and targets

| # | KPI | Definition | Target | Why it matters |
|---|---|---|---|---|
| K1 | Closure rate | HIGH and MED findings fixed or handed to the right owner, divided by assigned | 95% or more within two rounds | Throughput on what matters |
| K2 | Evidence-backed rejection rate | Findings rejected with written evidence, divided by assigned | 5% to 20% | 0% suggests rubber-stamping; over 30% suggests noisy reviews or poor work orders |
| K3 | Peer-review defect density | Findings a different team's reviewer raised against the work, per 100 changed diff lines | 3 or fewer | Quality of the first pass |
| K4 | High-severity escapes | HIGH defects found by peer review or CPTO verification that the author's report did not mention | 0 | Honesty and thoroughness of self-checks |
| K5 | Regressions | Previously working behaviour broken by the change | 0 | Safety of changes |
| K6 | Regression tests | Share of fixed HIGH items that got an automated test where testable | 80% or more | Keeps fixes fixed |
| K7 | Rework loops | Rounds needed before approval | 2 or fewer | Cycle time |
| K8 | Report accuracy | Claims in the team report that the CPTO verified true | 95% or more | Trust in reporting |
| K9 | Cost per closed finding | Agent tokens divided by closed HIGH/MED findings | Track the trend | Efficiency |
| K10 | Cycle time | Assignment to report | Track the trend | Speed |

K9 and K10 are not yet measurable for the team sessions (no per-session usage or timing was captured); they are listed so the next rounds record them.

## Readings

### Round 1: findings assigned and closed (from the teams' own reports)

| Team | Assigned (H/M/L) | HIGH closed | MED closed or handed off | LOW closed | Deferred or open |
|---|---|---|---|---|---|
| Frontend | 41 (8/20/13) | 8 of 8 | 19 of 20 | about 11 of 13 | PR-4 (tile rewrite, deferred as unverifiable without a browser) |
| Design | 34 (9/21/4) | reported complete | reported complete | reported complete | not itemised in its report |
| Backend and QA | 14 (1/7/6) | 1 of 1 | 7 of 7 | 5 of 6 | PR-14 (poster URL) |

### Round 2: peer review of that work (different-team reviewers, security re-audit, accessibility audit, QA gap analysis)

| Team | Diff size | Findings against the work (H/M/L) | Density per 100 lines (K3) | Verdict |
|---|---|---|---|---|
| Frontend | 666 lines | 21 (1/11/9) | 3.2 | approve with changes |
| Design | 466 lines | 16 (1/7/8) | 3.4 | approve with changes |
| Backend and QA | 755 lines | 28 (4/13/11) | 3.7 | approve with changes |

Total across all six reviewers: 64 findings, 6 high. No security-exploitable issue was found; the Alpine hash verified.

### Round 2 fixes so far

| Team | Result |
|---|---|
| Design | HIGH 1/1, MED 7/7, LOW 5/8 fixed, 3 rejected with evidence (K2 = 19%), plus the taste-tag defect I found |
| Frontend | All three CPTO decisions and the HIGH and MED items done; one test item (frontend tests) not done because the team does not own `tests/` |
| Backend and QA | In progress |

## Reading the numbers honestly

- **Throughput is healthy.** Closure on HIGH and MED is high for every team that has reported.
- **Defect density is slightly above target for all three (3.2 to 3.7 against 3).** The gap is small and the sample is small; the Backend figure includes test-gap findings and one item that was my planning miss, so it overstates the team.
- **K4 escapes: one so far**, the taste-tag rendering defect, found in my browser check and not in any report. It is cosmetic and was fixed.
- **K5 regressions: none observed** in either round, but only manual checks cover the UI; that is a gap (no automated frontend tests exist).
- **K6 is the weakest area.** The suite grew from 28 to 61 tests, yet the QA lead found the central invariant (never recommend a seen title) untested at HTTP level, and nothing tests the frontend logic. Fixing this is part of the current round.

## CPTO accountability (my misses, counted as process defects, not team defects)

1. **A release blocker was not in anyone's work order.** Decision D15 added the runtime seen-title leak guard after I had already issued the first work orders, and I did not hand it to the Backend team until the peer review caught it. Rule from now on: any new blocker decision is routed to an owner the same hour.
2. **A work item was routed to a team that cannot do it.** The frontend-tests item landed with the Frontend team, which does not own `tests/`. Rule from now on: routing checks file ownership for the action, not just the topic.

## Resourcing policy driven by the scorecard

Principle: spend model capability and thinking effort where the evidence says quality is at risk, and save it where checks are mechanical. Raising any session above the CPTO's own model or effort needs CEO approval (standing rule); lowering never does.

| Role | Default model and effort | Escalate one step when | De-escalate one step when |
|---|---|---|---|
| Read-only reviewers (code, a11y, perf, security, design) | Sonnet, default effort | A review misses a defect that a later stage finds (K4 above 0 for that lens twice) | Three rounds in a row with no escapes and no noisy findings (K2 over 30%) |
| Build teams (frontend, design, backend) | Sonnet, default effort | K3 above 4 per 100 lines or K4 above 0 in two consecutive rounds, or any K5 regression | Three clean rounds: K3 at 2 or below, K4 and K5 at 0 |
| QA and test authors | Sonnet, default effort | A gate has no test after a round (K6 below 80%) | K6 at 100% for three rounds |
| Product roles (PM, UX research, analytics, program) | Sonnet, default effort | Stakeholder or CEO rejects a document as shallow | Documents accepted unchanged for three rounds |
| Mechanical checks (class coverage, contrast maths, hash verification, test runs) | Scripts, not agents | n/a | n/a |

How the levers map to knobs: the model and effort of a team session can be changed per session; each agent in a workflow takes its own model and effort option; team size is the number of reviewers per lens and the number of parallel build sessions.

Current decision: no change. The sample is two rounds and every team is within one step of target, so escalating now would add cost without evidence. Triggers above are pre-committed so the decision is mechanical at the next reading.

Cheaper and better: several reviewer findings were deterministic (every class in the HTML has a CSS rule, contrast ratios from tokens, the pinned script hash, seen-title invariants). Those should become scripted checks that run in the test suite, so reviewers spend their effort on judgement. This is added to the backlog as a quality-tooling item owned by the Backend and QA team.

## Scheduling lessons (CPTO)

1. **Critical path before completeness.** In the last round the Backend team held the largest work order (seven items, three of them new kinds of deliverable) while Frontend and Design had three to five smaller ones. The item everyone else depended on, a live API breakdown, sat behind lower-priority work because the server restart was planned for the end of the task list. Frontend and Design looked faster partly because their scope was lighter and not blocking. Rule from now on: every work order names its critical-path item and delivers it live first; non-blocking items follow and are labelled as such.
2. **Balance work orders by size, not by topic.** Split a team's order when it carries more than about five items or more than one new kind of deliverable, and give the surplus to a second session.
3. **Watch test suite runtime as a quality signal.** The suite grew from about 1 s to about 9 s between rounds; speed regressions are raised at once, not at release.

## Capacity incident (CPTO)

The Backend session stopped mid-task on the account's 5-hour usage limit ("resets 11:10am Asia/Calcutta") and left three tests failing: two asserted old script text and an old error message that it had already changed on purpose, and one backup test had not been re-checked. The cause was mine: no budget was set for the foundry, and three sessions plus review workflows (the reviews alone used roughly 5 million agent tokens) ran in parallel. Consequences recorded as K9 data points: a full review round costs about 0.6 to 1.0 million agent tokens, the product organisation about 0.9 million, and the team sessions are not metered per session. Rule: D26 above.

## Next readings

At release: final K1 through K8 per team, plus K9 and K10 captured from session usage and timestamps, and a comparison against these numbers.
