"""Numerical ImageNet-V2 labels: do not use lexical folder enumeration as labels."""
from collections import defaultdict
from pathlib import Path
import random

from PIL import Image
from torch.utils.data import Dataset


def stratified_split(paths, seed=42, calibration_per_class=2):
    classes = defaultdict(list)
    for path in paths:
        label = int(Path(path).parent.name)
        classes[label].append(str(path))
    calibration, evaluation = [], []
    rng = random.Random(seed)
    for label in sorted(classes):
        members = sorted(classes[label])
        if len(members) <= calibration_per_class:
            raise ValueError('Not enough class examples for disjoint splits')
        rng.shuffle(members)
        calibration.extend(members[:calibration_per_class])
        evaluation.extend(members[calibration_per_class:])
    assert not set(calibration) & set(evaluation)
    return calibration, evaluation


class Images(Dataset):
    def __init__(self, paths, transform):
        self.paths, self.transform = list(paths), transform

    def __len__(self): return len(self.paths)

    def __getitem__(self, index):
        path = Path(self.paths[index])
        with Image.open(path) as image:
            value = self.transform(image.convert('RGB'))
        return value, int(path.parent.name), index
