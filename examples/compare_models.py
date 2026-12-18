from pantheon_lab import EvidencePack, compare_research
from pantheon_lab.demo import sample

data = sample()
for pack in (None, EvidencePack(data["evidence"])):
    report = compare_research(data["responses"], evidence=pack)
    print(report["evidence_status"], report["disagreement_matrix"])
