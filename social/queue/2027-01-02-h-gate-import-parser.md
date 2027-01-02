My portability gate read every Python import one token per line, so the same import could walk past it.

G6 certifies that every artifact in the lab runs with no key, no network and no service. It checked Python imports with line regexes, one per banned module, and each regex read only the token directly after `import` or `from`. I pointed it at a scratch artifact with `import json, requests`, then `import os; import requests`, then `import http.client` and `import socket`. It printed "no network or vendor dependencies in code" for all of them. The same build failed a docstring whose usage example read `import requests`.

It parses each file with ast now and reads every module from Import, ImportFrom and a constant string passed to `import_module` or `__import__`. `http.client`, `urllib3` and `socket` are on the banned list, relative imports are skipped, and a file that does not parse falls back to the old line patterns.

1555 tests pass, 9 of them new, and all 37 committed artifacts still clear G6.

The limit: a module imported under a name computed at runtime still passes. The parser reads the syntax of an import, not what the imported code does.

Code: https://github.com/peebee1/fintech-lab/blob/main/tools/gate.py
