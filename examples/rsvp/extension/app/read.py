"""Show words from a local UTF-8 book one at a time."""

import argparse
from pathlib import Path
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('book', type=Path)
    parser.add_argument('--start', type=int, default=0, help='zero-based index of the first word to show')
    parser.add_argument('--delay', type=float, default=0.25, help='seconds between words')
    args = parser.parse_args()
    if args.start < 0 or not 0 <= args.delay < float('inf'):
        parser.error('start must be nonnegative and delay must be finite and nonnegative')
    try:
        words = args.book.read_text(encoding='utf-8').split()
    except (OSError, UnicodeError) as error:
        parser.error(str(error))
    position = args.start
    try:
        for word in words[position:]:
            print(word, flush=True)
            position += 1
            time.sleep(args.delay)
    except KeyboardInterrupt:
        parser.exit(130, f'\nПродолжить: --start {position}\n')


if __name__ == '__main__':
    main()
