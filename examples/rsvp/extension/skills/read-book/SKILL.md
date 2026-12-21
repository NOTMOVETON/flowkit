---
name: read-book
description: Shows one word at a time from the local book selected by the reader
---

First find out whether the reader wants to start the book from the beginning or resume. If they have already given the file and position, do not ask again. If there are multiple editions, confirm which file to use: matching titles do not guarantee matching word positions.

Retrieve the source with `flowkit instructions pkg:rsvp@0.1.2 app/read.py`. Installing the package does not run the code. Use a verified copy from the reader's environment: `python3 PATH_TO_READ.PY BOOK`. Open only the UTF-8 file the reader specified. The utility prints words one at a time and does not change the book.

Press Ctrl+C to stop reading. To resume, pass the displayed index to `--start`. The first word is at index 0. Spaces and line breaks separate words and do not occupy positions. The index applies to the same text.

For example, in “Across the river”, index 2 points to “river”. If an edit has shifted the position, help the reader find a familiar passage. Do not silently reset the position to zero or publish the book's contents for troubleshooting.
