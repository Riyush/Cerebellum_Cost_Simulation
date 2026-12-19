# Cerebellum Cost Simulator

**[Open the live simulator](https://cerebellum-cost-simulation.streamlit.app/)**

Test an inference workflow on Cerebellum, measure how it handles a burst of traffic, and compare the projected monthly bill with renting a GPU by the hour. The Streamlit dashboard lets you change traffic, pricing, and operating hours without running another paid test.

**The screenshots use synthetic results to illustrate the dashboard.** The latency, success rate, and cost difference shown here are examples.

![Dashboard showing monthly demand scenarios, a 12-month spending forecast, and an hourly GPU comparison](docs/forecast.png)

## Run a test

1. **Define the workflow.** Build request and output fields manually or upload JSON Schema Draft 2020-12 files with an object at the root. Describe the task, expected outputs, input lengths, and messy cases.
2. **Set the traffic pattern.** Choose an idle period, then set the request rate and duration for steady traffic and a spike.
3. **Preview test.** OpenAI generates a synthetic example from the request schema and workflow. Review the sample, schedule, and output schema before starting the run.
4. **Initiate test.** OpenAI generates a fresh batch. The simulator sends it to Cerebellum's `qwen2.5-7b-instruct` endpoint and records response times, HTTP errors, token usage, and whether the JSON output matches the schema.
5. **Explore the report.** Check failures and latency before comparing prices. Adjust the forecast inputs to model different usage levels. **Reset forecast** restores the test settings and default pricing.

Previewing a new sample can incur OpenAI charges. A live run can incur both OpenAI and Cerebellum charges. Use fictional examples and keep sensitive information out of schemas and workflow descriptions.

## Read the forecast

For example, a support team might classify tickets into billing, account access, and technical issues. The example below repeats an 80-second traffic cycle during operating hours.

| Phase | Duration | Requests per second | Requests |
| --- | ---: | ---: | ---: |
| Idle | 45 s | 0 | 0 |
| Steady | 30 s | 2 | 60 |
| Spike | 5 s | 12 | 60 |
| **Cycle** | **80 s** | **1.5 average** | **120** |

At 24 hours a day for 30 days, that averages **3,888,000 requests**. At the example rate of **$0.1278 per 1,000 requests**, the first month costs **$496.89**. The forecast uses full precision before rounding. The low and high estimates vary demand by the selected percentage.

Select **Sample Month** to see one possible distribution of that volume. Orange bars mark days at least 40% above the operating-day average. The blue line tracks cumulative spend. The daily pattern is illustrative and preserves the month-one total.

<img src="docs/sample-month.png" width="700" alt="Daily requests and cumulative spending with three busy days highlighted">

### What the comparison assumes

- **Cerebellum.** The forecast applies average input, cached input, and output token usage to all planned requests at the selected [token prices](https://www.cerebellumlabs.ai/cloud/docs/models.md). It uses successful responses with both token counts. If none are available, enter estimates manually. Unreported cache hits count as uncached.
- **GPU rental.** The default is one [Lambda A10](https://lambda.com/instances) at $1.29 per hour for 720 hours, or **$928.80 per month**. This assumes one A10 can serve the entire workload, including spikes. The simulator does not benchmark the GPU or automatically add capacity. Adjust GPU count, price, and billed hours to match a realistic deployment.
- **Service quality.** Latency statistics cover successful HTTP responses. Rate limits and other failures are reported separately. A lower forecast alone cannot establish equal throughput or latency. Schema validation checks response structure and constraints, not answer accuracy.

The comparison excludes OpenAI test data generation, taxes, and additional hosting costs.

## Run locally

From the repository root with Python 3.12, create a virtual environment and install the dependencies. These commands use PowerShell.

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

For live tests, set these environment variables or put them in a local `.env` file at the repository root. Use the exact capitalization shown.

```dotenv
OpenAI_API_KEY="your-openai-key"
CEREBELLUM_API_KEY="your-cerebellum-key"
```

Launch the dashboard in a browser.

```powershell
.\venv\Scripts\python.exe -m streamlit run streamlit_app.py
```

Run the offline tests without API keys.

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -v
```

## Deploy on Streamlit Community Cloud

Use `streamlit_app.py` as the entry point. Configure both keys in [Streamlit app secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management). Keep `.env` and `.streamlit/secrets.toml` out of Git. Community Cloud [updates the app](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app/edit-your-app) when changes reach the connected branch.

**Public access can generate charges.** Anyone with access can trigger paid previews and runs using the owner's credentials. The app limits each test to 1,000 inference requests and 50 requests per second. These limits do not cap repeated runs or total spending. Consider restricting access or setting provider-side spending controls before sharing.
