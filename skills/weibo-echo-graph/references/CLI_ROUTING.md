# CLI routing

Use the authenticated dynamic Inventory as truth. The 2026-08-18 design snapshot found 67/67 commands available.

| Need | Preferred GET command | Notes |
|---|---|---|
| External topic search | `search statuses/limited` | Bind query, type, time range, page/count, and budget. |
| Own posts | `statuses user_timeline/biz` | Establish claims and content baseline. |
| Competitor/public account posts | `statuses user_timeline/other` or batch | Public evidence only; no identity enrichment. |
| Own-post comments | `comments show/biz` | Primary comment-product input. |
| Received comments | `comments to_me/biz` | Current-account feedback. |
| Mention comments | `comments mentions/biz` | Current-account mentions. |
| Public post comments | `comments show/all` | Use only to corroborate aggregate themes. |
| Reposts | `statuses repost_timeline/biz` | Observe how a claim is reframed. |
| Likes | `attitudes show/biz` | Aggregate observation only. |
| Creator metrics | `users statistic/biz`, `users behavior_trend`, `users receive_like_count` | May require paid plan; preflight budget. |

Do not invoke POST or DELETE routes in v1.
