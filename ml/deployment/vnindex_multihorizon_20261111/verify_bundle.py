"""Check hashes, real sequential examples, and runtime input/state guards."""
import copy
import hashlib
import json
from pathlib import Path
import numpy as np
from inference import Forecaster


def main():
    root = Path(__file__).resolve().parent
    for line in (root/'SHA256SUMS.txt').read_text().splitlines():
        expected,name = line.split('  ',1)
        assert hashlib.sha256((root/name).read_bytes()).hexdigest() == expected,name
    for horizon in [20,60,120]:
        model = Forecaster(horizon)
        examples = json.loads((root/'examples'/f'T{horizon}.json').read_text())
        expected = json.loads((root/'examples'/f'T{horizon}_expected.json').read_text())
        state = None
        for payload,reference in zip(examples,expected):
            result,state = model.predict(payload,state)
            np.testing.assert_allclose(list(result['class_scores'].values()),list(reference['class_scores'].values()),atol=1e-8)
            assert result['prediction'] == reference['prediction']
            assert result['cold_start'] == reference['cold_start']
            same,same_state = model.predict(payload,state)
            assert same == result and same_state == state
        bad_cases = []
        missing = copy.deepcopy(examples[-1]); missing['features'].pop(next(iter(missing['features']))); bad_cases.append((missing,None))
        invalid = copy.deepcopy(examples[-1]); invalid['horizon_sigma'] = 0; bad_cases.append((invalid,None))
        empty = copy.deepcopy(examples[-1]); empty['features'] = dict.fromkeys(empty['features']); bad_cases.append((empty,None))
        wrong = copy.deepcopy(state); wrong['horizon_sessions'] = 999; bad_cases.append((examples[-1],wrong))
        bad_cases.append((examples[0],state))
        changed = copy.deepcopy(examples[-1]); changed['horizon_sigma'] *= 2; bad_cases.append((changed,state))
        for payload,old_state in bad_cases:
            try:
                model.predict(payload,old_state)
            except ValueError:
                pass
            else:
                raise AssertionError('Invalid input/state was accepted')
        print(f'T{horizon}: checksum, 3 sequential examples, idempotency, 6 rejection cases PASS')
    print('BUNDLE VERIFICATION PASS')


if __name__ == '__main__':
    main()
