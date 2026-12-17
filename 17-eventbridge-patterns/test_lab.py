import json
from compare import compare, read
from matcher import matches

correct = read('patterns/answer.json')
broken = read('patterns/mistaken-or.json')
both = read('patterns/both.json')
assert compare(correct) == 0
for name in ('text','archive','output'):
    assert matches(broken, read(f'fixtures/{name}.json'))
for folder in ('uploads','output'):
    for ext in ('csv','CSV','Csv','csv.bak'):
        event = read('fixtures/upload.json')
        event['detail']['object']['key'] = f'{folder}/january.{ext}'
        assert matches(both, event) == (folder == 'uploads' and ext in ('csv','CSV'))
print('Three false positives and mixed-case checks confirmed')
