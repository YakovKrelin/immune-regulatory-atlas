import pytest

from bioos.discovery.clinical_trials import ClinicalTrials
from bioos.discovery.knowledge_gaps import KnowledgeGaps
from bioos.discovery.patents import Patents
from bioos.discovery.publications import Publications
from bioos.discovery.retractions import Retractions

CLASSES_AND_SLUGS = [
    (Publications, "publications"),
    (ClinicalTrials, "clinical_trials"),
    (Patents, "patents"),
    (KnowledgeGaps, "knowledge_gaps"),
    (Retractions, "retractions"),
]

@pytest.mark.parametrize(('cls', 'slug'), CLASSES_AND_SLUGS)
def test_discovery_module_apply_and_validation(cls, slug):
    ctrl = cls()
    assert ctrl.validate_payload({}) == ['payload must be a non-empty dict']
    with pytest.raises(ValueError):
        ctrl.apply({})
    result = ctrl.apply({'source': 'pubmed', 'status': 'ready'})
    assert result['module'] == slug
    assert len(result['digest']) == 64
    assert result['keys'] == ['source', 'status']
