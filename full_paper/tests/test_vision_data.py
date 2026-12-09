from collections import Counter
from pathlib import Path
from validation.vision_data import stratified_split


def test_numeric_labels_and_disjoint_balanced_split():
    paths = [f'images/{label}/{i}.jpeg' for label in [1,2,10,100] for i in range(10)]
    calibration, evaluation = stratified_split(paths)
    assert len(calibration) == 8 and len(evaluation) == 32
    assert not set(calibration) & set(evaluation)
    assert set(Counter(int(Path(p).parent.name) for p in calibration).values()) == {2}
    assert set(Counter(int(Path(p).parent.name) for p in evaluation).values()) == {8}
    assert stratified_split(list(reversed(paths))) == (calibration,evaluation)
