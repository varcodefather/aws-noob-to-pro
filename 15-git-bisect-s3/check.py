import json, sys
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path.cwd()))
try:
    from handler import handler
    event = json.loads(Path(__file__).with_name('event.json').read_text())
    cases = [('May_invoice.csv', 'May_invoice.csv'),
             (event['Records'][0]['s3']['object']['key'], 'May invoice.csv')]
    if '--extra' in sys.argv:
        cases.extend([('A%2BB.csv', 'A+B.csv'), ('May%2520invoice.csv', 'May%20invoice.csv')])
    bad = False
    for encoded, expected in cases:
        event['Records'][0]['s3']['object']['key'] = encoded
        actual = handler(event, None)
        bad |= actual != expected
        print('PASS' if actual == expected else 'FAIL', repr(actual), 'expected', repr(expected))
except Exception as error:
    print('Cannot run test:', error)
    sys.exit(125)
sys.exit(int(bad))
