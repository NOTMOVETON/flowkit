"""Return the signature of a text, made with a key that never leaves this process."""

import hashlib
import hmac
import json
import os
import sys

text = json.load(sys.stdin)["inputs"]["text"]
key = os.environ["FLOWKIT_SECRET_SIGNING_KEY"]
signature = hmac.new(key.encode(), text.encode(), hashlib.sha256).hexdigest()
json.dump({"result": {"signature": signature}}, sys.stdout)
