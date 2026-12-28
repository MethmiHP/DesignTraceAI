# Demonstrates the complete Requirement Analysis pipeline using a sample
# healthcare project. The script sends the project description through the
# full service, including trained classifiers, rule-based checks, Gemini-based
# analysis, validation, and structured output generation.

import asyncio

from modules.requirement_analysis.schemas import (
    RequirementAnalysisRequest,
    ProjectContext,
)

from modules.requirement_analysis.service import (
    RequirementAnalysisService,
)


async def main():

    service = RequirementAnalysisService()

    request = RequirementAnalysisRequest(
        project_id="DEMO-V5-001",

        raw_description=(
            "Patients shall be able to book and cancel appointments online. "
            "The system shall encrypt all patient information. "
            "The system shall respond within 2 seconds. "
            "The user interface shall be easy to use."
        ),

        project_context=ProjectContext(
            domain="Healthcare",
            system_type="Web Application",
            primary_users=[
                "Patients",
                "Doctors",
                "Administrators"
            ]
        )
    )

    print("\n========== GEMINI INTEGRATION TEST ==========")

    print("\nInput description:")
    print(request.raw_description)

    result = await service.analyze(request)

    print("\n========== ANALYZED REQUIREMENTS ==========")

    for req in result.requirements:

        print("\nRequirement ID:", req.requirement_id)
        print("Original:", req.original_text)
        print("Normalized:", req.normalized_statement)
        print("Type:", req.requirement_type)
        print("Quality attribute:", req.quality_attribute)
        print("ASR:", req.asr)
        print("Confidence:", req.confidence)
        print("Quality issues:", req.quality_issues.model_dump())

        print("-" * 70)

    print("\n========== SUMMARY ==========")

    print(result.summary.model_dump_json(indent=2))

    print("\n========== VALIDATION ==========")

    print(result.validation.model_dump_json(indent=2))

    print("\n========== GENERATED SRS ==========")

    print(result.generated_srs)

    print("\n========== COMPLETE JSON OUTPUT ==========")

    print(result.model_dump_json(indent=2))

    print("\n========== INTEGRATION TEST COMPLETED ==========")


if __name__ == "__main__":

    asyncio.run(main())