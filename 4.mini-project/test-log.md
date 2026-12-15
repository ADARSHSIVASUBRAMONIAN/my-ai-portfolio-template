# Test Log — AI-11

Record actual results after running the app with your Groq key. Do not mark tests as passed until you have run them.

| # | Test input / case | Expected result | Actual result | Pass / Fail |
|---|---|---|---|---|
| 1 | Java description with Java and Spring Boot | Only mentioned skills returned | Pending | Pending |
| 2 | Description uses JS | JavaScript normalised if JS is returned | Pending | Pending |
| 3 | Description uses ML | Machine Learning normalised if ML is returned | Pending | Pending |
| 4 | Very short description: “Python” | Python only; no inferred skills | Pending | Pending |
| 5 | Bullet-point description | Mentioned bullet skills extracted | Pending | Pending |
| 6 | Empty description | Empty skill arrays; no crash | Pending | Pending |
| 7 | Description mentions only soft skills | Soft skills shown | Pending | Pending |
| 8 | Model returns a skill absent from description | Skill dropped by verifier | Pending | Pending |
| 9 | CSV missing the role column | Clear validation error | Pending | Pending |
| 10 | Empty CSV | Clear validation error | Pending | Pending |

## Prompt improvement experiment

- Original prompt: see `prompts/skill_extraction_prompt.txt`.
- Change exactly one prompt instruction, rerun the same test set, and record evidence here.
- Improvement made: Pending.
- Did it help? Pending — complete only after retesting.
