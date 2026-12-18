from datetime import date

from pantheon_lab import EvidencePack
from pantheon_lab.demo import REFERENCE, SOURCE

pack = EvidencePack(SOURCE, declared=REFERENCE)
print(pack.digest, pack.verify())
print(pack.quality(as_of=date(2026, 3, 31), max_age_days=30))
print(EvidencePack({**SOURCE, "text": "Revised"}, declared=REFERENCE).verify())
