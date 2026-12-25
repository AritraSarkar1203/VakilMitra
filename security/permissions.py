"""Centralized permission service for VAIDH."""

from core.exceptions import PermissionDeniedError
from core.models import Actor, VisibilityLevel


class PermissionService:
    """Enforces matter-level and visibility-level access control."""

    @staticmethod
    def can_access_matter(actor: Actor, matter_id: str) -> bool:
        return matter_id in actor.allowed_matters

    @staticmethod
    def can_access_visibility(actor: Actor, visibility: VisibilityLevel) -> bool:
        if visibility == VisibilityLevel.PUBLIC_RESEARCH:
            return True
        return visibility in actor.allowed_visibility

    @classmethod
    def check_document_access(
        cls, actor: Actor, matter_id: str, visibility: VisibilityLevel
    ) -> None:
        """Validate both matter and visibility permissions. Raises PermissionDeniedError if denied."""
        if visibility == VisibilityLevel.PUBLIC_RESEARCH:
            return
        if not cls.can_access_matter(actor, matter_id):
            raise PermissionDeniedError(
                f"Actor '{actor.actor_id}' does not have access to matter '{matter_id}'."
            )
        if not cls.can_access_visibility(actor, visibility):
            raise PermissionDeniedError(
                f"Actor '{actor.actor_id}' lacks '{visibility.value}' visibility permission."
            )

    @staticmethod
    def can_approve_action(actor: Actor) -> bool:
        return actor.may_approve_story_sandbox_actions

    @staticmethod
    def can_execute_action(actor: Actor) -> bool:
        return actor.may_execute_approved_story_actions
