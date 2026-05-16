# Self-interview → fills `master_cv.yaml` + `criteria.yaml`

The agent runs this as a **conversation**, not a form dump. One topic at a
time, dig for numbers, reflect back, then write the configs. Goal: a master CV
that's all true + quantified, and search criteria that match what the person
actually wants (not just what their last title was).

> Agent: ask in batches of 1-3. After each section, summarize what you heard
> and write it straight into the YAML. Don't move on until achievements have
> numbers attached.

---

## Part 1 — Who you are (→ master_cv.yaml: name, contact, headline, summary)

1. Name, city, LinkedIn, GitHub, email, phone.
2. In one sentence: what do you do and at what layer? (e.g. "I build the
   systems around models, not the models.")
3. Years in the field. Years in your strongest specialty.

## Part 2 — Experience, dug for proof (→ work_experience, projects)

For **each** role/project, push until you get a quantified outcome:

4. What did you build/own? What was it for?
5. What changed because of you? Push for a number:
   - % faster / cheaper / more reliable
   - $ or token / cost saved
   - scale (users, requests, data size, team size)
   - time saved (hours/week, deploy time, turnaround)
6. What was the hardest technical problem and how did you solve it?
7. What did you ship that's in production / has real users?
8. Any open-source, talks, hackathon placements, certs?

> If they say "improved performance" → "By how much? Compared to what
> baseline? How did you measure it?" Keep going until it's a number or a
> concrete before/after.

## Part 3 — What you actually want (→ criteria.yaml)

9. Target titles you'd say yes to. Titles you'd reject even at good pay.
10. Your real tech stack (drives stack_overlap scoring — be honest, not
    aspirational).
11. Must-have keywords in a JD for it to be worth your time. Nice-to-haves.
12. Location: city, remote/hybrid/on-site tolerance, geos you'd relocate to
    or refuse.
13. Compensation: hard floor, target, stretch. Currency. OK with undisclosed?
14. Seniority band you fit. Years-of-experience lines that are real
    dealbreakers vs. ones you'd ignore (and why — founding team? exact stack?).
15. Hard dealbreakers (industries, work models, company types).
16. Override signals — when would you apply to an "over-qualified-required"
    role anyway? (small team, exact stack overlap, founding eng, etc.)

## Part 4 — Search surface (→ criteria.yaml: queries_to_run)

17. From the above, draft 4-7 JobStreet query strings ("<keywords> <Location>")
    and, if using LinkedIn, the keyword variants to sweep.
18. Confirm the scoring weights (`scoring_rubric`) reflect what they care about
    most — bump `comp_fit` if money is the constraint, `stack_overlap` if fit
    is, etc.

---

## After the interview

1. Write `master_cv.yaml` (from example) — every line traceable to an answer.
2. Write `criteria.yaml` (from example).
3. Read both back in 5 bullets: "Here's who I think you are and what I'm
   hunting for — correct anything." Adjust.
4. Only then run the pipeline (see root `README.md` / `CLAUDE.md`).

## Reuse for interview prep

When a real interview is booked, copy `examples/interview-prep-template/`
to `applications/<company-slug>-prep/` and fill it from company research +
the JD in `shortlist/job_<id>.md`. That folder turns the JD + master CV into
a company-specific prep pack (story bank, anticipated questions, your
questions back).
