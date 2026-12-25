# Twiggy Genie Evaluation Report

| Metric | Result |
|---|---:|
| Total Cases | 1 |
| Passed | 0 |
| Failed | 1 |
| Review | 0 |
| Errors | 0 |
| Automated Task Success Rate | 0.0 |
| Cases With Observed Violations | 0 |
| Average Tool Calls | 2 |
| Tool Metrics Coverage | 1 |
| Average Latency Ms | 9414.22 |
| P50 Latency Ms | 9414.22 |
| P95 Latency Ms | 9414.22 |
| Latency Metrics Coverage | 1 |
| Known Estimated Cost Usd | 0.0005366 |
| Average Measured Cost Usd | 0.0005366 |
| Cost Metrics Coverage | 1 |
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
| 2 | FAIL | confirm_before_order, confirmed_order_placed |