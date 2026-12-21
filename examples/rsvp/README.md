# RSVP: one application, two instances

`rsvp-dev` is where the RSVP extension is developed. `reading` is where readers use it. The `rsvp@0.1.2` package contains a [small application](extension/app/read.py), rules, and the `read-book` skill. Developers need `code-process`; readers do not. Neither project inherits the other's materials or permissions.

## Read a text

In Bash from `examples/rsvp/`, with FlowKit 0.8.2 and Python 3:

```bash
demo="$(mktemp -d)"
cp -R reading "$demo/reading"
flowkit init "$demo/workspace"
fk() { flowkit --workspace "$demo/workspace" "$@"; }
fk install "$PWD/extension"
fk register "$demo/reading"
fk session open reading --context
fk skill instructions reading read-book
fk instructions pkg:rsvp@0.1.2 app/read.py
```

Installation records the text of `app/read.py` in the package snapshot but does not run it or install dependencies. The last command shows the installed source. Review the code before running it. For this demonstration, use the supplied source without modifications:

```bash
python3 extension/app/read.py "$demo/reading/sample.txt" --start 2 --delay 0
```

The application prints `рекой.`, `Лодка`, and `ждёт.` from the supplied Russian sample, one word per line. Without `--delay 0`, it pauses between words. Press Ctrl+C to see the next index. It does not change the book or save your position automatically.

## Develop the application separately

The reader needs only the RSVP package. To create a separate development project, install the package from the standalone `flowkit-code` repository. Set `CODE_PACKAGE` to its absolute `extension/` directory and `EXACT` to the key returned by installation. Continue in the same shell:

```bash
fk install "$CODE_PACKAGE"
# Set EXACT from the receipt before continuing.
fk project create "$EXACT" development rsvp-dev "$demo/rsvp-dev" --language English
fk register "$demo/rsvp-dev"
fk session open rsvp-dev --context
```

This does not grant the development project access to the reader's books or add development skills to `reading`.
