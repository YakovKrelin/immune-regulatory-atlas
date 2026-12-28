import pytest

from bioos.learning.case_library import CaseLibrary
from bioos.learning.cell_atlas import CellAtlas
from bioos.learning.cytokine_atlas import CytokineAtlas
from bioos.learning.glossary import Glossary
from bioos.learning.pathway_atlas import PathwayAtlas
from bioos.learning.quiz_assessment import QuizAssessment
from bioos.learning.student_path import StudentPath
from bioos.learning.visual_learning import VisualLearning

CLASSES_AND_SLUGS = [
    (StudentPath, "student_path"),
    (CellAtlas, "cell_atlas"),
    (PathwayAtlas, "pathway_atlas"),
    (CytokineAtlas, "cytokine_atlas"),
    (CaseLibrary, "case_library"),
    (VisualLearning, "visual_learning"),
    (QuizAssessment, "quiz_assessment"),
    (Glossary, "glossary"),
]

@pytest.mark.parametrize(('cls', 'slug'), CLASSES_AND_SLUGS)
def test_learning_module_apply_and_validation(cls, slug):
    ctrl = cls()
    assert ctrl.validate_payload({}) == ['payload must be a non-empty dict']
    with pytest.raises(ValueError):
        ctrl.apply({})
    result = ctrl.apply({'track': 'immunology_core', 'status': 'ready'})
    assert result['module'] == slug
    assert len(result['digest']) == 64
    assert result['keys'] == ['status', 'track']
