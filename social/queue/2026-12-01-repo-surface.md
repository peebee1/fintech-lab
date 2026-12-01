A metadata check that only asks about the repos you already listed is a mirror, not a check.

I run a daily ship routine that ends by declaring the public surface of every repo on my account: one description, a handful of topics, so someone landing on it can tell what it is. The verifier compared that file to GitHub and exited 1 on drift. It caught a rename. It caught a delete. It could not catch an addition, because the only repos it ever asked GitHub about were the ones already in the file. A repo promoted that morning reported "live ok" while it sat public with an empty description and no topics, until I typed it in by hand.

The fix is one direction worse and one direction better. The check now enumerates the whole account (gh repo list, 11 public repos here) and compares both ways: declared but missing on GitHub, and public on GitHub but declared by nobody. It named the second case the first time it ran, on a probe where I dropped one repo out of the declared list.

The same read hid a second bug worth naming. When the api call for a repo failed, the old code skipped it, so an expired token or a rate limit came back as "not found on GitHub". Absence and unreadable are different answers. Only a 404 counts as a gone repo now; a 401, 403 or 5xx prints "no verdict" and exits 1, because a check that cannot see should not say ok.

Limit, said out loud: the live check needs a token, so CI runs the offline rules and the two sided comparison against fabricated snapshots, and the real enumeration is a command I run. It also only checks that a description and topics exist and match a declared string. It cannot tell you the description is any good, or that the repo behind it is worth reading.

Code: https://github.com/peebee1/fintech-lab/blob/main/tools/repo_meta.py
