My secret scanner had a rule for .env files and could never reach one.

The gate decided which files to scan with a suffix allow list. Python reads the suffix of ".env" as empty, because the leading dot is part of the name, and ".env.local" as ".local". Neither was on the list. So the .env branch inside check_secrets was unreachable code, and a committed .env with a live API key printed "no secrets found".

Same hole for any file without an extension: Makefile, .npmrc, a shell profile. The credential patterns never saw them.

I proved it with both versions side by side rather than by reading. The committed gate from HEAD, pointed at a scratch artifact holding a .env with a key, returned no secrets found and listed only client.py as scanned. The fixed one returned the file and failed the check.

The fix is to stop guessing from the name. The scanner now reads the first 8 KB of every file and calls it text unless there is a NUL byte, so dotfiles and extensionless files are in, binaries are out, and the env rule covers any .env.* variant by prefix.

27 of 27 existing artifacts still pass the wider scan, and 1,123 repo tests pass, 6 of them new. I checked for false positives before writing a word about it.

The limit: a NUL probe in the first 8 KB is a heuristic, so a binary that starts clean would be read as text. It is also a pattern match, so a credential in a shape no rule knows is still invisible. It buys coverage of the files the rule names, not proof that an artifact is clean.

Code: https://github.com/peebee1/fintech-lab/blob/main/tools/gate.py
