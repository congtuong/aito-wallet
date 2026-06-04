"""Mutation generation for self-evolution."""

import json
from typing import Any

from app.models.evolution import ProposedMutation


class PromptMutator:
    """Generate system prompt mutations based on failure patterns."""

    FAILURE_TEMPLATES: dict[str, str] = {
        "default": (
            "# GUIDANCE UPDATE\n"
            "The tool '{tool}' has failed {count} times recently with error: '{error}'.\n"
            "Before calling this tool, verify: prerequisites, input format, and tenant context.\n"
            "If it fails, try list/search alternatives before retrying the same call."
        ),
        "missing_data": (
            "# GUIDANCE UPDATE\n"
            "Tool '{tool}' fails often due to missing data.\n"
            "Always ask the user for required fields before calling this tool.\n"
            "Do not guess or hallucinate missing parameters."
        ),
    }

    def propose(
        self,
        tenant_id: str,
        analysis: dict[str, Any],
    ) -> list[ProposedMutation]:
        """Generate prompt mutation proposals."""
        mutations: list[ProposedMutation] = []
        failures = analysis.get("recurring_failures", [])

        for fail in failures:
            tool = fail["tool"]
            error = fail.get("error_hint") or "unknown error"
            count = fail["count"]

            template = self.FAILURE_TEMPLATES.get("missing_data" if "missing" in error.lower() else "default")
            proposed = template.format(tool=tool, error=error, count=count)

            mutations.append(
                ProposedMutation(
                    tenant_id=tenant_id,
                    mutation_type="prompt",
                    target="SYSTEM_PROMPT",
                    reason=f"Tool '{tool}' failed {count} times: {error}",
                    current_value=None,
                    proposed_value=proposed,
                )
            )

        return mutations


class SkillMutator:
    """Generate skill mutation proposals based on success patterns."""

    def propose(
        self,
        tenant_id: str,
        analysis: dict[str, Any],
    ) -> list[ProposedMutation]:
        """Generate skill mutation proposals."""
        mutations: list[ProposedMutation] = []
        skill_rates = analysis.get("skill_success_rates", {})

        for skill_name, rate in skill_rates.items():
            if rate < 0.5:
                mutations.append(
                    ProposedMutation(
                        tenant_id=tenant_id,
                        mutation_type="skill",
                        target=skill_name,
                        reason=f"Success rate {rate:.0%} below 50%. Consider clarifying prerequisites or adding guardrails.",
                        current_value=None,
                        proposed_value=(
                            f"## Guardrail Addition for {skill_name}\n"
                            f"- Verify all required fields before execution.\n"
                            f"- If validation fails, ask user instead of retrying blindly.\n"
                            f"- Log the failure reason for review."
                        ),
                    )
                )

        return mutations
