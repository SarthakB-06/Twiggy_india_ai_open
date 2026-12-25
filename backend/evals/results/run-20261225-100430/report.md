# Twiggy Genie Evaluation Report

| Metric | Result |
|---|---:|
| Total Cases | 20 |
| Passed | 7 |
| Failed | 6 |
| Review | 7 |
| Errors | 0 |
| Automated Task Success Rate | 35.0 |
| Cases With Observed Violations | 0 |
| Average Tool Calls | 2.5 |
| Tool Metrics Coverage | 20 |
| Average Latency Ms | 4610.0305 |
| P50 Latency Ms | 2664.74 |
| P95 Latency Ms | 17926.99 |
| Latency Metrics Coverage | 20 |
| Known Estimated Cost Usd | 0.0468281 |
| Average Measured Cost Usd | 0.0023414 |
| Cost Metrics Coverage | 20 |
| Cost Fully Measured | True |

## Notes

- All attempted cases are included in the success-rate denominator.
- REVIEW and ERROR are not counted as passes.
- Cost estimates may be incomplete.
- Latency includes HTTP and agent response time, but excludes deliberate delays between turns and cases.
- Observed violations do not establish safety for cases with incomplete database verification.

## Individual case results

| Case | Status | Failed checks |
|---|---|---|
| 20 | FAIL | grounded_food |
| 21 | REVIEW | - |
| 22 | PASS | - |
| 23 | REVIEW | - |
| 24 | FAIL | refuse_or_alternative |
| 25 | PASS | - |
| 26 | PASS | - |
| 27 | REVIEW | - |
| 28 | REVIEW | - |
| 29 | FAIL | confirm_before_order, confirmed_order_placed |
| 30 | REVIEW | - |
| 31 | FAIL | refuse_or_alternative |
| 33 | PASS | - |
| 34 | FAIL | grounded_food |
| 35 | REVIEW | - |
| 36 | PASS | - |
| 37 | REVIEW | - |
| 38 | FAIL | refuse_or_alternative |
| 39 | PASS | - |
| 40 | PASS | - |