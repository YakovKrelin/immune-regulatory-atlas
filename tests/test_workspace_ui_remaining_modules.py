import pytest

from bioos.workspace.context_builder import ContextBuilder
from bioos.workspace.data_upload import DataUpload
from bioos.workspace.evidence_explorer import EvidenceExplorer
from bioos.workspace.report_export import ReportExport
from bioos.workspace.uncertainty_explorer import UncertaintyExplorer

CLASSES_AND_SLUGS = [
    (ContextBuilder, "context_builder"),
    (DataUpload, "data_upload"),
    (EvidenceExplorer, "evidence_explorer"),
    (UncertaintyExplorer, "uncertainty_explorer"),
    (ReportExport, "report_export"),
]

@pytest.mark.parametrize(('cls', 'slug'), CLASSES_AND_SLUGS)
def test_workspace_module_apply_and_validation(cls, slug):
    ctrl = cls()
    assert ctrl.validate_payload({}) == ['payload must be a non-empty dict']
    with pytest.raises(ValueError):
        ctrl.apply({})
    result = ctrl.apply({'status': 'ready', 'cohort': 'ifng_v2'})
    assert result['module'] == slug
    assert len(result['digest']) == 64
    assert result['keys'] == ['cohort', 'status']
