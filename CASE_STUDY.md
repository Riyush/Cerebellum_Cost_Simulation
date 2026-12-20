# When does paying per token beat renting a GPU?

## Overview
I built the [Cerebellum Cost Simulator](https://cerebellum-cost-simulation.streamlit.app/) to answer whether it is preferable to pay for inference per token or per GPU Hour. Dedicated hourly GPU rentals incur charges while provisioned, including idle periods while Cerebellum charges for exact usage via input/output tokens. This tool allows a company to test their exact workflow on a custom traffic schedule and outputs a final monthly cost estimation based on the per token model. It is especially useful as a Cerebellum sales tool because it predicts a potential Cerebellum customer's monthly inference bill with some key assumptions. The tool works by sending requests to a preconfigured Cerebellum endpoint over a predetermined traffic schedule and extrapolating the cost of that traffic over a 1 month horizon.

## Key Findings
In a simulated customer support ticket classification workload, I projected that processing approximately 2.1 million monthly inference requests would cost $205.27 using Cerebellum Cloud, compared with $928.80 for a continuously provisioned Lambda A10.

That represents potential savings of 77.9%, assuming a single A10 can serve the workload. The analysis also identified a break-even point of approximately 159 billed GPU hours per month.

## First Test Setup
My first test with the tool was a simulated production workload where the Qwen2.5-7B-Instruct model is used to  classify customer support tickets as either 'billing', 'account access', or 'technical'. This simple task requires only text inputs and simple categorical outputs.

For example, a ticket may look like:

{
"ticket_name":"Can't login to my acct",
"ticket_contents":"I have tried multiple times but it says wrong password. I know it's right though Please help!",
"id":1,
}
The desired output here is: 
{
  "Classification": "account access"
}

Support tickets are variable length with an unpredictable number of input tokens required to process the query. In contrast, generated responses contain one of three classification labels. In addition to input and output schema, the tool allows the user to describe other workload details to better approximate a production inference environment. In the ticketing example, I specified: "About 70% are one or two sentences, 25% are a paragraph, and 5% are long email threads. 


## Why I chose support tickets
Imagine a company that routes incoming support tickets to billing, account access, or technical support. Most tickets need a short answer, often a single label. The inputs vary from a few words to a long email thread with typos and quoted replies.

The team can estimate ticket volume, but that alone tells it very little about the bill. With token pricing, a longer ticket costs more to process. With an hourly rental, a quiet hour costs as much as a busy one if the GPU stays online. I wanted a tool that lets a team confidently decide which approach is more cost effective for their workload.

## Selecting a traffic profile
The test requires the user to specify an idle period, a steady period and a spike period. This allows the endpoint to experience a cold start, a steady rate of incoming requests, and a sudden uptick in volume. For this specific test, the traffic profile is as follows:

| Phase | Duration | Requests per second | Requests scheduled |
| --- | ---: | ---: | ---: |
| Idle | 60 s | 0 | 0 |
| Steady | 30 s | 2 | 60 |
| Spike | 5 s | 10 | 50 |
| **Total** | **95 s** | | **110** |

The idea is to treat all 110 requests in this test as a representative sample of a user's traffic which can then be used for cost estimation. 

## How the test runs under the hood
After describing the task, the input fields, the expected JSON output, the traffic profile, and the mix of short, long, and messy tickets, the [data generator](src/simulate_test/sample_data.py) used OpenAI to create 110 fictional records and validated them against the input schema before starting the clock.

The [test runner](src/simulate_test/runner.py) sent each record, the task instructions, and the output schema to `qwen2.5-7b-instruct` on Cerebellum Cloud according to the traffic schedule. It scheduled requests independently of when earlier responses came back. Otherwise, a slow endpoint would quietly reduce the traffic it was being tested against.

The 95 seconds describe the sending schedule. The runner waited for outstanding responses afterward. It recorded HTTP status, response time, token counts when available, and whether the output matched the JSON schema. It did not retry rejected requests. By receiving these requests, we can report request latency, error rates, and estimated request cost. 

## What happened on the live endpoint

| Outcome | Requests | Share |
| --- | ---: | ---: |
| Successful response (HTTP 200) | 32 | 29.1% |
| Rate limited (HTTP 429) | 78 | 70.9% |

The provider console showed two cold responses taking **55.7 and 55.3 seconds**. Two rejected requests took about **35 milliseconds** each. Including those rejections in a latency average would make the service appear faster while most tickets went unanswered.

Upon further investigation, Cerebellum lists a limit of 32 simultaneous requests for a free account on its own-engine tier. At two requests a second, and the 429 error code, rate limiting is the source of failed requests. 

To get around this issue, I changed the traffic schedule to:

| Phase | Duration | Requests per second | Requests scheduled |
| --- | ---: | ---: | ---: |
| Idle | 15 s | 0 | 0 |
| Steady | 6 s | 2 | 12 |
| Spike | 1 s | 6 | 6 |
| **Total** | **22 s** | | **18** |

Restricting the traffic profile allows the test to avoid rate limiting, but it results in fewer requests being sent, thus lowering the predictive power of the test.
The new results are as follows:

| Outcome | Requests | Share |
| --- | ---: | ---: |
| Successful response (HTTP 200) | 18 | 100% |
| Rate limited (HTTP 429) | 0 | 0% |

All 18 requests completed successfully, with a median latency of 439.4 milliseconds. The 95th-percentile latency was 2.57 seconds. These successful responses provided the token usage data used to generate the following monthly cost projection.

### What one ticket actually cost
Two successful requests were almost the same length, yet one cost about a third less. The console showed why.

| Input tokens | Cached input tokens | Output tokens | Reported cost |
| ---: | ---: | ---: | ---: |
| 132 | 96 | 7 | $0.000079 |
| 135 | 0 reported | 8 | $0.000119 |

[Cerebellum discounts cached input tokens by 50%](https://www.cerebellumlabs.ai/cloud/docs/models/). In the first request, only 36 input tokens were billed at the full rate. I added an editable cache percentage to the simulator so a team can see what happens if fewer requests share the same prompt.

## What a month could cost

Repeating the live test's 18 requests every 22 seconds around the clock would generate about **2.1 million requests in 30 days**. That is demand. The live run showed why it would be misleading to use only successful requests to estimate how many tickets a company needs to process.

The following screenshot shows the result of this testing setup, and it can be reproduced with some variance depending on how well Cerebellum caches input tokens on your test run. 

![Illustrative monthly cost comparison and 12-month outlook for 2,120,727 requests](docs/forecast.png)

I assumed an average of 152.06 input tokens and 7.44 output tokens per ticket, with a 50% cached input token discount. At [Cerebellum's Small full-weight rates](https://www.cerebellumlabs.ai/cloud/docs/models/) of $0.75 per million input tokens and $2.25 per million output tokens, that comes to **$0.0968 per 1,000 tickets**.

| Scenario | Calculation | Monthly estimate |
| --- | --- | ---: |
| Cerebellum, all tickets served | 2,120,727/1000 × $0.0968 | **$205.27** |
| One [Lambda A10](https://lambda.com/instances), always on | 720 hours × $1.29 | **$928.80** |
| One A10, billed half the month | 360 hours × $1.29 | **$464.40** |
| Breakeven point: 159.12 GPU-Hours or roughly a quarter of a month | 160 hours x $1.29 | **$206.4** |

The always-on comparison puts Cerebellum **$723.53 lower** for the month. However, this claim rests on the assumption that the team can't batch the same work into 160 GPU-hours. But if the team can batch the same work into 160 GPU-hours and still meet its latency requirements, then the team should stick with the GPU-Hour model. The crucial question being answered is: What is the breakeven number of GPU-hours at which per token pricing becomes more cost effective.

This analysis gives a prospective customer a clear price point they can compare to their existing inference provider.

## Dashboard input tuning
The dashboard allows a user to tune parameters like the spike rate, token pricing, GPU-Hour Pricing, and other factors to predict pricing when traffic or other assumptions in the pricing model change. For example, decreasing the idle duration from 15 seconds to 7 seconds results in an expected cost of $322.57 per month.

## What I would verify before choosing a provider
- **Capacity and latency.** I did not benchmark an A10. Both rental scenarios assume one GPU can finish the full workload on time. I'd replay the same records on a rented A10 and compare completion rates, queue time, and 95th-percentile latency under the same deadline.
- **Recovery from rate limits.** I'd repeat the Cerebellum run with bounded concurrency and retries that respect `Retry-After`. I'd measure the time to finish all 110 tickets, including time spent waiting to retry.
- **Production costs and quality.** Real ticket lengths, cache hits, and output lengths change the token bill. The estimate excludes test data generation, taxes, and additional hosting costs. A valid JSON response can still route a ticket to the wrong team, so I'd score a labeled sample before deployment.

## Try your own workload

[Open the simulator](https://cerebellum-cost-simulation.streamlit.app/) or [run it locally](README.md#run-locally). After a test, change the idle gap while keeping ticket size fixed. Then change the billed GPU-hours. Those two controls show how much of the comparison depends on when work arrives and how long you keep capacity available.

Previews and live tests use paid APIs. Editing an existing forecast sends no additional inference requests. The [forecast calculations](src/preview_test/projections.py) are available in the repository.


## Current Limitations and Assumptions
- The tool uses the qwen2.5-7b-instruct to test a simulated production workflow when customers may use a different model better suited for their task. 
- It also introduces an idle period to observe potential cold-start behavior. Whether the endpoint is truly idle isn't known for certain. 
- The tool projects a monthly expense by conducting a live test of requests at both a steady rate and a spike rate. Then, it extrapolates the repeating traffic pattern over a month and illustrates possible daily variation. Extrapolating a 1 month cost from this data collected over a short test is error prone, but the tool implements a dashboard that allows users to change their usage parameters and see the resulting change in their monthly cost.
- The tool compares Cerebellum's per token usage cost to a GPU-hour cost by comparing to a single A10 instance assumed to be capable of running the customer workload. Whether or not a single A10 can handle the workload is dependent on latency requirements, peak usage rates, model size, and a variety of other factors.