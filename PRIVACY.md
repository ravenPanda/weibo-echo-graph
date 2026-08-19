# Privacy and Data Boundary

## Bundled data

The repository contains synthetic fixtures only. They do not represent real Weibo accounts, posts, comments, contacts or operational metrics.

## Live operation

EchoGraph processes only files an operator explicitly supplies. It does not autonomously sign in, scrape a browser, read cookies, upload evidence, contact users or publish content.

For live Weibo work:

- use official read interfaces and the minimum required fields;
- pseudonymize public authors before analysis;
- do not collect phone numbers, email addresses, messaging handles, precise locations or private profiles;
- do not join identities across platforms;
- keep raw exports in an access-controlled workspace and publish only redacted aggregates;
- set a retention period and delete or archive raw evidence according to the operator's policy;
- never commit live exports or receipts containing account identifiers to this public repository.

The operator is responsible for lawful collection, platform compliance, notices, retention and access control.

