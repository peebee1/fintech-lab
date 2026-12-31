My portability gate read every Python file in an artifact and never opened the JavaScript.

The gate is G6: no network or vendor dependencies, so every demo in the lab still runs a year from now without a key. It walked `*.py`. The lab's one UI artifact ships 4 ES modules and an HTML page, 434 lines of code against its 70 lines of Python, and its pytest drives those modules through node. So I pointed the gate at a scratch artifact with a `fetch()` in the module, an `openai` import in a script and a remote script tag in the page. It printed "no network or vendor dependencies in code".

It now reads the JS and the page as well: fetch, XMLHttpRequest, WebSocket, EventSource, sendBeacon, any JS import that is not relative, absolute or a `node:` builtin, and remote script or stylesheet tags. All 36 committed artifacts still clear it, including the UI artifact whose 5 front end files it had never opened.

1514 tests pass, 9 of them new.

The limit: these are regexes over source text, so a call reached through a computed property or a URL assembled from parts still slips through, and the HTML rule reads script and stylesheet tags only.

Code: https://github.com/peebee1/fintech-lab/blob/main/tools/gate.py
