# Model selection: text-to-SQL on Amazon Bedrock

**Checked:** 30 December 2026
**Region:** us-east-1 (N. Virginia)
**Goal:** find the model with the best balance of SQL accuracy and cost.

## Decision

**Selected model: gpt-oss-120b** (`openai.gpt-oss-120b`)

It averaged **22.3 of 25 correct (89%)** over three runs, at about $0.41 per
1,000 questions. See [Evaluation results](#evaluation-results).

## Candidate models

Prices are USD per 1M tokens, Standard tier. Coding rank is the position out of
345 models on the LLM Stats coding leaderboard.

| # | Model            | Coding rank | Input | Output | Bedrock model ID                 | Why test it                                 |
| - | ---------------- | ----------- | ----- | ------ | -------------------------------- | ------------------------------------------- |
| 1 | MiniMax M2.5     | 100         | 0.30  | 1.20   | `minimax.minimax-m2.5`         | Best-ranked low-cost option                 |
| 2 | Qwen3 Coder Next | Not listed  | 0.50  | 1.20   | `qwen.qwen3-coder-next`        | Built for coding                            |
| 3 | gpt-oss-120b     | Not listed  | 0.15* | 0.60*  | `openai.gpt-oss-120b`          | Current default                             |
| 4 | DeepSeek V3.2    | 128         | 0.62  | 1.85   | `deepseek.v3.2`                | Good coding results                         |
| 5 | GLM 5.4          | Not listed  | 1.54  | 4.84   | `us.zai.glm-5.4`               | Newest GLM here; the older GLM 5.3 ranks 29 |
| 6 | Gemma 4 31B      | Not listed  | 0.14  | 0.40   | `google.gemma-4-31b`           | Cheap, different model family               |
| 7 | Nemotron 3 Super | 210         | 0.15  | 0.65   | `nvidia.nemotron-super-3-120b` | Cheap, different model family               |
| 8 | gpt-oss-20b      | Not listed  | 0.07* | 0.30*  | `openai.gpt-oss-20b`           | Low-cost baseline                           |

\* From earlier project notes (22-23 December 2026), not confirmed on the AWS pricing page.

**Estimated cost:** under $1 to run all 8 models on the original 20 questions,
assuming up to 4,000 output tokens per answer.

## Final shortlist: 4 models to test

| Model | Family | Role in the test | Est. cost per 1,000 questions* |
|---|---|---|---|
| MiniMax M2.5 | MiniMax | Highest coding rank of the 8 candidates (100) | $0.81 |
| gpt-oss-120b | OpenAI | Cheap all-rounder, already works in this account | $0.41 |
| Qwen3 Coder Next | Qwen | The only candidate built specifically for coding | $0.95 |
| Gemma 4 31B | Google | Cheapest of the four | $0.30 |

\* Estimate, assuming about 700 input and 500 output tokens per question. Models
that reason before answering will use more.

**Estimated cost of one full run:** about $0.30 for all 4 models on the
original 20 questions, assuming up to 4,000 output tokens per answer.

### Selection criteria

- Each model comes from a different family.
- Strong coding rank, designed for coding, or low cost.
- Suited to a small schema: 2 tables with 37 columns, not a production database.

### What the small schema means

- The whole schema fits in the prompt, so an expensive model is probably not
  needed. GLM 5.4 was left out for this reason.
- The hard part is the logic: missing values, ratios, minimum thresholds and
  cricket rules.
- If two models finish within one or two questions of each other, choose the
  cheaper one.
- The result applies to this kind of task. It may not hold for a large
  production database.

## Evaluation results

**Run on:** 30 December 2026, 25 questions (8 hard, 12 brutal, 5 expert).
An answer is correct when its SQL returns the same data as the reference SQL.

### Round 1: all 4 models, original schema prompt, one run each

| Model | Correct | Accuracy | Avg seconds | Cost per 1,000 questions |
|---|---|---|---|---|
| Gemma 4 31B | 19/25 | 76% | 1.9 | $0.11 |
| gpt-oss-120b | 18/25 | 72% | 2.9 | $0.35 |
| MiniMax M2.5 | 14/25 | 56% | 24.6 | $2.55 |
| Qwen3 Coder Next | 10/25 | 40% | 3.2 | $0.31 |

MiniMax hit the 4,000-token output limit on 7 questions. Many gpt-oss-120b
mistakes came from guessing how values are spelled in the database, so notes
listing the stored values were added to `schema.sql`.

### Round 2: top 2 models, with the schema notes

| Model | Run | Correct | Accuracy | Median seconds | Cost per 1,000 questions |
|---|---|---|---|---|---|
| gpt-oss-120b | 1 | 24/25 | 96% | 2.8 | $0.41 |
| gpt-oss-120b | 2 | 23/25 | 92% | 2.5 | $0.40 |
| gpt-oss-120b | 3 | 20/25 | 80% | 2.4 | $0.41 |
| **gpt-oss-120b** | **Average** | **22.3/25** | **89%** | **2.5** | **$0.41** |
| Gemma 4 31B | 1 | 17/25 | 68% | 2.1 | $0.17 |

### Why gpt-oss-120b

- Its lowest score (20) is above Gemma's score (17) with the same prompt.
- Gemma is cheaper, but the difference is only about $0.24 per 1,000 questions.

### Known weaknesses of gpt-oss-120b

It got 19 of the 25 questions right in all three runs. The other six:

| Question | Runs missed | Cause |
|---|---|---|
| #3 | 2 of 3 | Named a sum `total_runs`, which is also a column, so SQLite filtered on the column and returned 0 |
| #23 | 2 of 3 | Ignored normal balls, where `extras_type` is NULL |
| #10 | 1 of 3 | Same NULL mistake |
| #9 | 1 of 3 | Left out no-balls when only wides should be left out |
| #16 | 1 of 3 | Query too slow: stopped by the 30-second limit |
| #18 | 1 of 3 | Left out a no-result match. The question does not say whether to count it, so this answer is debatable |

### Limits of this result

- Scores change between runs even at temperature 0, so use the average, not the
  best run.
- Gemma had only one run with the schema notes.
- The schema notes were written after seeing mistakes on these same questions.
  Accuracy on new questions may be lower.

## Connection settings

| Models                   | Endpoint                                                                    |
| ------------------------ | --------------------------------------------------------------------------- |
| All except the two below | `https://bedrock-mantle.us-east-1.api.aws/v1`                             |
| Gemma 4 31B              | `https://bedrock-mantle.us-east-1.api.aws/openai/v1`                      |
| GLM 5.4                  | `https://bedrock-runtime.us-east-1.amazonaws.com` (not on bedrock-mantle) |

GLM 5.4 uses US cross-region inference, so a request may be processed in another
US region.

## Not confirmed yet

- **Account access:** the 4 shortlisted models work in this account. The other 4
  candidates were not run.
- **Credits:** no rule was found for AWS Community Builder credits. Check
  Billing > Credits after a small test.
- **SQL ability:** the coding rank mostly reflects general coding, not SQL.
  "Not listed" means no score, not a poor score. The winner was chosen from this
  project's own evaluation.

## Sources

- [AWS Bedrock model cards](https://docs.aws.amazon.com/bedrock/latest/userguide/model-cards.html)
- [AWS Bedrock pricing](https://aws.amazon.com/bedrock/pricing/)
- [LLM Stats coding leaderboard](https://llm-stats.com/leaderboards/best-ai-for-coding)
