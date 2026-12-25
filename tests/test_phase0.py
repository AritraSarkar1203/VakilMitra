"""Phase 0 verification tests for dataset adapter and permission service."""

import pytest
from core.exceptions import PermissionDeniedError
from core.models import VisibilityLevel
from security.permissions import PermissionService
from tools.dataset_adapter import DatasetAdapter


def test_load_actors_and_permissions():
    adapter = DatasetAdapter("VAIDH_Agentic_AI_Data_230")
    actors = adapter.load_actors()
    assert len(actors) == 6

    nisha = actors["nisha"]
    meera = actors["meera"]
    farah = actors["farah"]

    # Nisha: full Matter A access, approver
    PermissionService.check_document_access(nisha, "A", VisibilityLevel.LAWYER_PRIVATE)
    assert PermissionService.can_approve_action(nisha) is True

    # Meera: matter_shared A only, no team_internal, cannot approve
    PermissionService.check_document_access(meera, "A", VisibilityLevel.MATTER_SHARED)
    with pytest.raises(PermissionDeniedError):
        PermissionService.check_document_access(meera, "A", VisibilityLevel.TEAM_INTERNAL)
    assert PermissionService.can_approve_action(meera) is False

    # Farah: Matter B only, no Matter A access
    PermissionService.check_document_access(farah, "B", VisibilityLevel.LAWYER_PRIVATE)
    with pytest.raises(PermissionDeniedError):
        PermissionService.check_document_access(farah, "A", VisibilityLevel.MATTER_SHARED)


def test_load_unit_manifest():
    adapter = DatasetAdapter("VAIDH_Agentic_AI_Data_230")
    units = adapter.load_unit_manifest()
    assert len(units) == 8
