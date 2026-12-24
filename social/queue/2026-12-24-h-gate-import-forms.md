The one gate in my lab that keeps every artifact runnable offline did not recognise the most common way to import a network client.

Every ship has to clear seven binary gates. G6 bans a network client so the repo still runs in a year without a key. It enforced that with one regex that matched `import name` and `from name import ...`, and no test in the suite ever called it.

I proved the hole before touching the code. Four files in a scratch artifact: `import urllib.request` failed the gate as it should. `from urllib import request` passed and printed "no network or vendor dependencies in code". So did `importlib.import_module('requests')` and `__import__('requests')`. 1 of the 4 was caught.

After the fix the same probe catches 3 of 4 and names the module, `from urllib.parse import urlparse` still passes because URL parsing is stdlib and offline, and all 33 committed artifacts still clear G6. 8 new tests pin the forms.

The limit: the check reads static import statements and constant strings. A module named through a computed variable still gets through, and raw `socket` was never on the list.

Code: https://github.com/peebee1/fintech-lab/blob/main/tools/gate.py
