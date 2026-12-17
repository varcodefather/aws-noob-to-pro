"""Compare a lab rule with seven expected decisions or explore extra names."""
import argparse
import json
from pathlib import Path
from matcher import matches

def read(path):
    return json.loads(Path(path).read_text())

def compare(pattern, extra=False):
    if extra:
        for key in ('uploads/january.CSV', 'uploads/january.csv.bak',
                    'output/enriched.CSV', 'uploads/january.Csv', 'uploads-old/january.csv'):
            event = read('fixtures/upload.json')
            event['detail']['object']['key'] = key
            print(f'{key:32} {"MATCH" if matches(pattern, event) else "ignore"}')
        return 0

    misses = 0
    print(f'{"Object key":30} {"Case":12} {"Expected":10} {"Actual":10} Test')
    for name in ('upload', 'nested', 'text', 'archive', 'output', 'other', 'delete'):
        event = read(f'fixtures/{name}.json')
        key = event['detail']['object']['key']
        expected = 'MATCH' if name in ('upload', 'nested') else 'ignore'
        actual = 'MATCH' if matches(pattern, event) else 'ignore'
        ok = actual == expected
        misses += int(not ok)
        print(f'{key:30} {name:12} {expected:10} {actual:10} {"pass" if ok else "FAIL"}')
    print(f'\n{7-misses} passed, {misses} failed')
    return int(misses != 0)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('pattern')
    parser.add_argument('--extra', action='store_true')
    args = parser.parse_args()
    raise SystemExit(compare(read(args.pattern), args.extra))
