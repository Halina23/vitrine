# Game day 007: payments failures fire the error budget alert

- **Date:** 2026-12-29
- **Type:** planned game day
- **Status:** completed
- **Goal:** prove that the `CheckoutErrorBudgetFastBurn` alert fires when payments fails,
  and that it resolves after the fix.

## Setup
- SLI: share of `POST /checkout` requests without a 5xx response.
- SLO: 99.9% over 30 days, so the error budget is 0.1%.
- Alert: burn rate above 14.4 on both the 1h and the 5m windows for 2 minutes.
- Traffic: a `loadgen` pod sends about 0.87 orders per second.

## Timeline (UTC-03:00, approximate)
- **21:58** PR #24 merged: `FAILURE_RATE=0.2` on payments.
- **~22:00** Argo CD rolls out payments. Checkout returns 502 for about 20% of orders.
- **~22:05** The 1h error ratio passes 1.44%. The alert goes **Pending**.
- **~22:07** The alert goes **Firing**. 1h error ratio: 2.23% (burn rate about 22).
- **22:12** PR #25 merged: revert of #24, `FAILURE_RATE=0`.
- **~22:14** Argo CD rolls out payments without failures.
- **~22:19** The 5m error ratio drops below 1.44%. The alert goes back to **Inactive**.

## Results
- Time from the failure to the alert: about 7 to 9 minutes.
- Time from the fix to the alert resolving: about 7 minutes.
- Error budget spent: about 146 failed orders (20% x 0.87/s x 14 min), close to 6.5% of
  the monthly budget (about 2,250 orders).

## What went well
- The whole chain worked: metrics, ServiceMonitor, recording rules, alert, Alertmanager.
- The failure and the fix both went through Git, so the game day has a full record.
- The 5m window made the alert resolve minutes after the fix, while the 1h ratio still
  carried the old errors.

## Findings
- The 1h window delays detection after a quiet hour. With 5% errors instead of 20%, the
  alert would take about 20 minutes. A slower alert with longer windows (6h, 3d) would catch
  smaller, steady burns.
- With selfHeal, a failure injected with `kubectl set env` would be reverted in seconds.
  Game days on this lab go through pull requests.
- Checkout p99 latency is about 350 ms, while p50 is about 20 ms (long tail). Suspected
  causes: a new connection to payments on every order, and the 200m CPU limit.

## Action items
- [ ] Phase 6.6: generate multiwindow SLO rules and a dashboard with Sloth.
- [ ] Phase 7: reuse the HTTP client in checkout and look at CPU throttling.
- [ ] Phase 8: route `severity="critical"` alerts in Alertmanager.
