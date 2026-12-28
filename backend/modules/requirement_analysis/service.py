# # Coordinates the complete Requirement Analysis workflow.
# #
# # Pipeline:
# # 1. Preprocess raw project description
# # 2. Run deterministic requirement-quality rules
# # 3. Ask Gemini to extract and analyse atomic requirements
# # 4. Use fine-tuned RoBERTa models for:
# #       - FR/NFR classification
# #       - NFR quality-attribute classification
# # 5. Merge deterministic + LLM quality analysis
# # 6. Assign deterministic requirement IDs
# # 7. Generate summary and SRS
# # 8. Validate final structured output
# # 9. Save final analysis result as JSON

# import json
# import re
# from pathlib import Path

# from modules.requirement_analysis.schemas import (
#     RequirementAnalysisRequest,
#     RequirementAnalysisResponse,
#     AnalyzedRequirement,
#     RequirementQualityIssues,
#     IssueDetail,
#     RequirementSummary,
#     RequirementValidationResult,
# )

# from modules.requirement_analysis.nlp import (
#     preprocess_text
# )

# from modules.requirement_analysis.rules import (
#     run_quality_rules
# )

# from modules.requirement_analysis.prompt import (
#     build_requirement_analysis_prompt
# )

# from modules.requirement_analysis.classifier_service import (
#     get_requirement_classifier
# )

# from modules.requirement_analysis.requirement_llm_client import (
#     get_requirement_llm_client
# )


# # OUTPUT DIRECTORY

# OUTPUT_DIR = (
#     Path(__file__).resolve().parents[2]
#     / "outputs"
#     / "requirement_analysis"
# )


# # REQUIREMENT ANALYSIS SERVICE

# class RequirementAnalysisService:

#     def __init__(
#         self,
#         llm=None,
#         classifier=None
#     ):

#         self.llm = (
#             llm
#             or get_requirement_llm_client()
#         )

#         self.classifier = (
#             classifier
#             or get_requirement_classifier()
#         )


#     # MAIN ANALYSIS PIPELINE

#     async def analyze(
#         self,
#         request: RequirementAnalysisRequest
#     ) -> RequirementAnalysisResponse:

#         # STEP 1 - PREPROCESS RAW TEXT

#         preprocessing = preprocess_text(
#             request.raw_description
#         )

#         cleaned_text = preprocessing[
#             "cleaned_text"
#         ]

#         sentences = preprocessing[
#             "sentences"
#         ]


#         # STEP 2 - RUN DETERMINISTIC QUALITY RULES

#         sentence_rule_results = []

#         for sentence in sentences:

#             result = run_quality_rules(
#                 sentence
#             )

#             sentence_rule_results.append({
#                 "sentence": sentence,
#                 "result": result
#             })


#         # STEP 3 - BUILD LLM PROMPT

#         prompt = build_requirement_analysis_prompt(

#             raw_description=
#                 cleaned_text,

#             project_context=(
#                 request
#                 .project_context
#                 .model_dump()
#             ),

#             rule_findings={
#                 "sentence_results":
#                     sentence_rule_results
#             }
#         )


#         # STEP 4 - ASK GEMINI FOR STRUCTURED ANALYSIS

#         llm_result = (
#             await self.llm.generate_structured(

#                 prompt=
#                     prompt,

#                 response_schema={
#                     "type": "object",

#                     "properties": {

#                         "requirements": {
#                             "type": "array",

#                             "items": {
#                                 "type": "object",

#                                 "properties": {

#                                     "original_text": {
#                                         "type": "string"
#                                     },

#                                     "normalized_statement": {
#                                         "type": "string"
#                                     },

#                                     # These are preserved in the
#                                     # schema for compatibility.
#                                     # Final FR/NFR and quality
#                                     # attribute values come from
#                                     # the trained RoBERTa models.
#                                     "requirement_type": {
#                                         "type": "string"
#                                     },

#                                     "quality_attribute": {
#                                         "type": "string"
#                                     },

#                                     "asr": {
#                                         "type": "boolean"
#                                     },

#                                     "quality_issues": {
#                                         "type": "object",

#                                         "properties": {

#                                             "ambiguous": {
#                                                 "type": "boolean"
#                                             },

#                                             "incomplete": {
#                                                 "type": "boolean"
#                                             },

#                                             "conflicting": {
#                                                 "type": "boolean"
#                                             },

#                                             "potentially_missing": {
#                                                 "type": "boolean"
#                                             }
#                                         },

#                                         "required": [
#                                             "ambiguous",
#                                             "incomplete",
#                                             "conflicting",
#                                             "potentially_missing"
#                                         ]
#                                     },

#                                     "issue_details": {
#                                         "type": "array",

#                                         "items": {
#                                             "type": "object",

#                                             "properties": {

#                                                 "issue_type": {
#                                                     "type": "string"
#                                                 },

#                                                 "evidence": {
#                                                     "type": "string"
#                                                 },

#                                                 "rationale": {
#                                                     "type": "string"
#                                                 },

#                                                 "recommendation": {
#                                                     "type": "string"
#                                                 }
#                                             }
#                                         }
#                                     }
#                                 },

#                                 "required": [
#                                     "original_text",
#                                     "normalized_statement",
#                                     "asr",
#                                     "quality_issues",
#                                     "issue_details"
#                                 ]
#                             }
#                         }
#                     },

#                     "required": [
#                         "requirements"
#                     ]
#                 },

#                 temperature=0.0
#             )
#         )


#         raw_requirements = (
#             llm_result.get(
#                 "requirements",
#                 []
#             )
#         )


#         # STEP 5 - PROCESS EACH EXTRACTED REQUIREMENT
#         requirements = []


#         for index, item in enumerate(
#             raw_requirements,
#             start=1
#         ):

#             # Deterministic requirement ID

#             requirement_id = (
#                 f"REQ-{index:03d}"
#             )


#             # Requirement text

#             original_text = item.get(
#                 "original_text",
#                 item.get(
#                     "normalized_statement",
#                     ""
#                 )
#             )


#             normalized_statement = item.get(
#                 "normalized_statement",
#                 original_text
#             )


#             if not normalized_statement:

#                 normalized_statement = (
#                     original_text
#                 )


#             # STEP 5A - FINE-TUNED ROBERTA CLASSIFICATION
#             classification = (
#                 self.classifier.classify(
#                     normalized_statement.strip()
#                     or original_text
#                 )
#             )


#             requirement_type = (
#                 classification[
#                     "requirement_type"
#                 ]
#             )


#             type_confidence = (
#                 classification[
#                     "type_confidence"
#                 ]
#             )


#             quality_attribute = (
#                 classification[
#                     "quality_attribute"
#                 ]
#             )


#             quality_confidence = (
#                 classification[
#                     "quality_confidence"
#                 ]
#             )


#             # STEP 5B - CLASSIFICATION CONFIDENCE

#             if (
#                 requirement_type == "NFR"
#                 and
#                 quality_confidence is not None
#             ):

#                 classification_confidence = min(
#                     type_confidence,
#                     quality_confidence
#                 )

#             else:

#                 classification_confidence = (
#                     type_confidence
#                 )


#             # STEP 5C - LLM QUALITY ANALYSIS
#             quality_data = item.get(
#                 "quality_issues",
#                 {}
#             )


#             # STEP 5D - DETERMINISTIC QUALITY ANALYSIS
#             deterministic_quality = (
#                 run_quality_rules(
#                     original_text
#                 )
#             )


#             # STEP 5E - PRESERVE ORIGINAL SOURCE RULE RESULTS

#             source_rule_quality = {}


#             if len(
#                 sentence_rule_results
#             ) == 1:

#                 source_rule_quality = (
#                     sentence_rule_results[0][
#                         "result"
#                     ]
#                 )

#             else:

#                 candidate_text = (
#                     original_text
#                     .strip()
#                     .lower()
#                 )


#                 for sentence_result in (
#                     sentence_rule_results
#                 ):

#                     source_sentence = (
#                         sentence_result[
#                             "sentence"
#                         ]
#                         .strip()
#                         .lower()
#                     )


#                     if (
#                         candidate_text
#                         in source_sentence

#                         or

#                         source_sentence
#                         in candidate_text
#                     ):

#                         source_rule_quality = (
#                             sentence_result[
#                                 "result"
#                             ]
#                         )

#                         break


#             # STEP 5F - MERGE QUALITY RESULTS

#             final_ambiguous = (

#                 quality_data.get(
#                     "ambiguous",
#                     False
#                 )

#                 or

#                 deterministic_quality.get(
#                     "ambiguous",
#                     False
#                 )

#                 or

#                 source_rule_quality.get(
#                     "ambiguous",
#                     False
#                 )
#             )


#             final_incomplete = (

#                 quality_data.get(
#                     "incomplete",
#                     False
#                 )

#                 or

#                 deterministic_quality.get(
#                     "incomplete",
#                     False
#                 )

#                 or

#                 source_rule_quality.get(
#                     "incomplete",
#                     False
#                 )
#             )


#             final_conflicting = (
#                 quality_data.get(
#                     "conflicting",
#                     False
#                 )
#             )


#             final_potentially_missing = (
#                 quality_data.get(
#                     "potentially_missing",
#                     False
#                 )
#             )


#             # STEP 5G - ISSUE DETAILS
#             issue_details = []


#             for issue in item.get(
#                 "issue_details",
#                 []
#             ):

#                 try:

#                     issue_details.append(
#                         IssueDetail(

#                             issue_type=
#                                 issue.get(
#                                     "issue_type"
#                                 ),

#                             evidence=
#                                 issue.get(
#                                     "evidence"
#                                 ),

#                             rationale=
#                                 issue.get(
#                                     "rationale",
#                                     "No rationale provided."
#                                 ),

#                             recommendation=
#                                 issue.get(
#                                     "recommendation"
#                                 )
#                         )
#                     )

#                 except Exception:

#                     # Ignore malformed optional issue detail
#                     # objects returned by the LLM.
#                     continue


#             # STEP 5H - CREATE FINAL REQUIREMENT
#             requirement = (
#                 AnalyzedRequirement(

#                     requirement_id=
#                         requirement_id,

#                     original_text=
#                         original_text,

#                     normalized_statement=
#                         normalized_statement,


#                     # Final classification values come
#                     # from the trained RoBERTa models.

#                     requirement_type=
#                         requirement_type,

#                     quality_attribute=
#                         quality_attribute,


#                     # ASR reasoning comes from Gemini.

#                     asr=
#                         item.get(
#                             "asr",
#                             False
#                         ),


#                     quality_issues=(
#                         RequirementQualityIssues(

#                             ambiguous=
#                                 final_ambiguous,

#                             incomplete=
#                                 final_incomplete,

#                             conflicting=
#                                 final_conflicting,

#                             potentially_missing=
#                                 final_potentially_missing,
#                         )
#                     ),

#                     issue_details=
#                         issue_details,

#                     confidence=
#                         float(
#                             classification_confidence
#                         )
#                 )
#             )


#             requirements.append(
#                 requirement
#             )


#         # STEP 6 - CREATE SUMMARY

#         summary = self._create_summary(
#             requirements
#         )


#         # STEP 7 - GENERATE SRS
#         generated_srs = (
#             self._generate_srs(

#                 project_id=
#                     request.project_id,

#                 requirements=
#                     requirements
#             )
#         )


#         # STEP 8 - VALIDATE FINAL OUTPUT
#         validation = (
#             self._validate_requirements(
#                 requirements
#             )
#         )


#         # STEP 9 - BUILD FINAL RESPONSE

#         result = RequirementAnalysisResponse(

#             project_id=
#                 request.project_id,

#             requirements=
#                 requirements,

#             summary=
#                 summary,

#             generated_srs=
#                 generated_srs,

#             validation=
#                 validation
#         )


#         # STEP 10 - SAVE RESULT
#         self._save_result(
#             result
#         )


#         return result


#     # SAVE RESULT

#     def _save_result(
#         self,
#         result: RequirementAnalysisResponse
#     ) -> Path:

#         OUTPUT_DIR.mkdir(
#             parents=True,
#             exist_ok=True
#         )


#         # Prevent characters such as / or \ in a project ID
#         # from accidentally creating additional directories.

#         safe_project_id = (
#             re.sub(
#                 r"[^A-Za-z0-9_-]+",
#                 "_",
#                 result.project_id
#             )
#             .strip("_")
#         )


#         if not safe_project_id:

#             safe_project_id = (
#                 "project"
#             )


#         output_file = (
#             OUTPUT_DIR
#             / (
#                 f"{safe_project_id}"
#                 "_requirement_analysis_result.json"
#             )
#         )


#         with output_file.open(
#             "w",
#             encoding="utf-8"
#         ) as file:

#             json.dump(
#                 result.model_dump(
#                     mode="json"
#                 ),
#                 file,
#                 indent=2,
#                 ensure_ascii=False
#             )


#         print(
#             "\nRequirement Analysis result saved to:"
#         )

#         print(
#             output_file
#         )


#         return output_file


#     # SUMMARY
#     def _create_summary(
#         self,
#         requirements: list[
#             AnalyzedRequirement
#         ]
#     ) -> RequirementSummary:

#         return RequirementSummary(

#             total_requirements=
#                 len(
#                     requirements
#                 ),

#             functional_requirements=
#                 sum(
#                     1
#                     for requirement
#                     in requirements
#                     if (
#                         requirement
#                         .requirement_type
#                         == "FR"
#                     )
#                 ),

#             non_functional_requirements=
#                 sum(
#                     1
#                     for requirement
#                     in requirements
#                     if (
#                         requirement
#                         .requirement_type
#                         == "NFR"
#                     )
#                 ),

#             asr_count=
#                 sum(
#                     1
#                     for requirement
#                     in requirements
#                     if requirement.asr
#                 ),

#             ambiguous_count=
#                 sum(
#                     1
#                     for requirement
#                     in requirements
#                     if (
#                         requirement
#                         .quality_issues
#                         .ambiguous
#                     )
#                 ),

#             incomplete_count=
#                 sum(
#                     1
#                     for requirement
#                     in requirements
#                     if (
#                         requirement
#                         .quality_issues
#                         .incomplete
#                     )
#                 ),

#             conflict_count=
#                 sum(
#                     1
#                     for requirement
#                     in requirements
#                     if (
#                         requirement
#                         .quality_issues
#                         .conflicting
#                     )
#                 ),

#             potentially_missing_count=
#                 sum(
#                     1
#                     for requirement
#                     in requirements
#                     if (
#                         requirement
#                         .quality_issues
#                         .potentially_missing
#                     )
#                 )
#         )


#     # VALIDATION
#     def _validate_requirements(
#         self,
#         requirements: list[
#             AnalyzedRequirement
#         ]
#     ) -> RequirementValidationResult:

#         issues = []


#         if not requirements:

#             issues.append(
#                 "No requirements were extracted."
#             )


#         ids = [
#             requirement.requirement_id
#             for requirement in requirements
#         ]


#         if len(
#             ids
#         ) != len(
#             set(
#                 ids
#             )
#         ):

#             issues.append(
#                 "Duplicate requirement IDs detected."
#             )


#         for requirement in requirements:

#             if not (
#                 requirement
#                 .normalized_statement
#             ):

#                 issues.append(
#                     f"{requirement.requirement_id}: "
#                     "normalized statement is empty."
#                 )


#             if (
#                 requirement.requirement_type
#                 == "NFR"
#                 and
#                 not requirement.quality_attribute
#             ):

#                 issues.append(
#                     f"{requirement.requirement_id}: "
#                     "NFR has no quality attribute."
#                 )


#         return RequirementValidationResult(

#             valid=
#                 len(
#                     issues
#                 ) == 0,

#             issues=
#                 issues
#         )


#     # SRS GENERATION
#     def _generate_srs(
#         self,
#         project_id: str,
#         requirements: list[
#             AnalyzedRequirement
#         ]
#     ) -> str:

#         functional = [
#             requirement
#             for requirement
#             in requirements
#             if (
#                 requirement
#                 .requirement_type
#                 == "FR"
#             )
#         ]


#         non_functional = [
#             requirement
#             for requirement
#             in requirements
#             if (
#                 requirement
#                 .requirement_type
#                 == "NFR"
#             )
#         ]


#         asrs = [
#             requirement
#             for requirement
#             in requirements
#             if requirement.asr
#         ]


#         lines = []


#         lines.append(
#             f"SOFTWARE REQUIREMENTS "
#             f"SPECIFICATION - "
#             f"{project_id}"
#         )


#         # FUNCTIONAL REQUIREMENTS

#         lines.append("")

#         lines.append(
#             "1. FUNCTIONAL REQUIREMENTS"
#         )


#         for requirement in functional:

#             lines.append(
#                 f"{requirement.requirement_id}: "
#                 f"{requirement.normalized_statement}"
#             )


#         # NON-FUNCTIONAL REQUIREMENTS
#         lines.append("")

#         lines.append(
#             "2. NON-FUNCTIONAL REQUIREMENTS"
#         )


#         for requirement in non_functional:

#             lines.append(
#                 f"{requirement.requirement_id}: "
#                 f"{requirement.normalized_statement} "
#                 f"[{requirement.quality_attribute}]"
#             )


#         # ARCHITECTURALLY SIGNIFICANT REQUIREMENTS
#         lines.append("")

#         lines.append(
#             "3. ARCHITECTURALLY "
#             "SIGNIFICANT REQUIREMENTS"
#         )


#         for requirement in asrs:

#             lines.append(
#                 f"{requirement.requirement_id}: "
#                 f"{requirement.normalized_statement}"
#             )


#         return "\n".join(
#             lines
#         )

"""
Coordinates the complete Requirement Analysis workflow.

Pipeline:
1. Preprocess raw project description
2. Run deterministic quality rules
3. Perform initial Gemini requirement analysis
4. Verify requirements and contextual quality issues
5. Perform RoBERTa classification
6. Merge deterministic and LLM quality findings
7. Assign deterministic requirement IDs
8. Generate summary and SRS
9. Validate final structured output
10. Save analysis results
"""

import json
import re

from pathlib import Path

from modules.requirement_analysis.schemas import (
    RequirementAnalysisRequest,
    RequirementAnalysisResponse,
    AnalyzedRequirement,
    RequirementQualityIssues,
    IssueDetail,
    RequirementSummary,
    RequirementValidationResult,
)

from modules.requirement_analysis.nlp import (
    preprocess_text,
)

from modules.requirement_analysis.rules import (
    run_quality_rules,
)

from modules.requirement_analysis.prompt import (
    build_requirement_analysis_prompt,
)

from modules.requirement_analysis.classifier_service import (
    get_requirement_classifier,
)

from modules.requirement_analysis.requirement_llm_client import (
    get_requirement_llm_client,
)

from modules.requirement_analysis.verification import (
    verify_requirement_candidates,
)


# ---------------------------------------------------------
# Output directory
# ---------------------------------------------------------

OUTPUT_DIR = (
    Path(__file__).resolve().parents[2]
    / "outputs"
    / "requirement_analysis"
)


# ---------------------------------------------------------
# Requirement Analysis Service
# ---------------------------------------------------------

class RequirementAnalysisService:

    def __init__(
        self,
        llm=None,
        classifier=None,
    ):

        self.llm = (
            llm or get_requirement_llm_client()
        )

        self.classifier = (
            classifier or get_requirement_classifier()
        )


    # -----------------------------------------------------
    # Main analysis pipeline
    # -----------------------------------------------------

    async def analyze(
        self,
        request: RequirementAnalysisRequest,
    ) -> RequirementAnalysisResponse:

        # STEP 1 - PREPROCESS RAW TEXT

        preprocessing = preprocess_text(
            request.raw_description
        )

        cleaned_text = preprocessing["cleaned_text"]

        sentences = preprocessing["sentences"]


        # STEP 2 - RUN DETERMINISTIC QUALITY RULES

        sentence_rule_results = []

        for sentence in sentences:

            result = run_quality_rules(sentence)

            sentence_rule_results.append({

                "sentence": sentence,

                "result": result,

            })


        # STEP 3 - BUILD INITIAL LLM PROMPT

        project_context = (
            request.project_context.model_dump()
        )

        rule_findings = {

            "sentence_results": sentence_rule_results

        }

        prompt = build_requirement_analysis_prompt(

            raw_description=cleaned_text,

            project_context=project_context,

            rule_findings=rule_findings,

        )


        # STEP 4 - INITIAL GEMINI ANALYSIS

        llm_result = await self.llm.generate_structured(

            prompt=prompt,

            response_schema={

                "type": "object",

                "properties": {

                    "requirements": {

                        "type": "array",

                        "items": {

                            "type": "object",

                            "properties": {

                                "original_text": {
                                    "type": "string"
                                },

                                "normalized_statement": {
                                    "type": "string"
                                },

                                # Retained for compatibility.
                                # Final classifications come
                                # from the RoBERTa models.

                                "requirement_type": {
                                    "type": "string"
                                },

                                "quality_attribute": {
                                    "type": "string"
                                },

                                "asr": {
                                    "type": "boolean"
                                },

                                "quality_issues": {

                                    "type": "object",

                                    "properties": {

                                        "ambiguous": {
                                            "type": "boolean"
                                        },

                                        "incomplete": {
                                            "type": "boolean"
                                        },

                                        "conflicting": {
                                            "type": "boolean"
                                        },

                                        "potentially_missing": {
                                            "type": "boolean"
                                        },

                                    },

                                    "required": [

                                        "ambiguous",

                                        "incomplete",

                                        "conflicting",

                                        "potentially_missing",

                                    ],

                                },

                                "issue_details": {

                                    "type": "array",

                                    "items": {

                                        "type": "object",

                                        "properties": {

                                            "issue_type": {
                                                "type": "string"
                                            },

                                            "evidence": {
                                                "type": "string"
                                            },

                                            "rationale": {
                                                "type": "string"
                                            },

                                            "recommendation": {
                                                "type": "string"
                                            },

                                        },

                                    },

                                },

                            },

                            "required": [

                                "original_text",

                                "normalized_statement",

                                "asr",

                                "quality_issues",

                                "issue_details",

                            ],

                        },

                    },

                },

                "required": ["requirements"],

            },

            temperature=0.0,

        )

        raw_requirements = llm_result.get(

            "requirements",

            [],

        )


        # STEP 4A - CONTEXTUAL AND SEMANTIC VERIFICATION
        #
        # Independently verify the initial requirements,
        # review contextual gaps, and correct unsupported
        # extraction or quality flags before classification.

        raw_requirements = await verify_requirement_candidates(

            llm=self.llm,

            raw_description=cleaned_text,

            project_context=project_context,

            candidates=raw_requirements,

            rule_findings=rule_findings,

        )


        # STEP 5 - PROCESS VERIFIED REQUIREMENTS

        requirements = []

        for index, item in enumerate(
            raw_requirements,
            start=1
        ):


            # Deterministic requirement ID

            requirement_id = f"REQ-{index:03d}"


            # Requirement text

            original_text = item.get(

                "original_text",

                item.get(
                    "normalized_statement",
                    ""
                ),

            )

            normalized_statement = item.get(

                "normalized_statement",

                original_text,

            )

            if not normalized_statement:

                normalized_statement = original_text


            # STEP 5A - ROBERTA CLASSIFICATION

            classification = self.classifier.classify(

                normalized_statement.strip()
                or original_text

            )

            requirement_type = classification[
                "requirement_type"
            ]

            type_confidence = classification[
                "type_confidence"
            ]

            quality_attribute = classification[
                "quality_attribute"
            ]

            quality_confidence = classification[
                "quality_confidence"
            ]


            # STEP 5B - CLASSIFICATION CONFIDENCE

            if (
                requirement_type == "NFR"
                and quality_confidence is not None
            ):

                classification_confidence = min(

                    type_confidence,

                    quality_confidence,

                )

            else:

                classification_confidence = (
                    type_confidence
                )


            # STEP 5C - VERIFIED LLM QUALITY ANALYSIS

            quality_data = item.get(

                "quality_issues",

                {},

            )


            # STEP 5D - DETERMINISTIC QUALITY ANALYSIS

            deterministic_quality = run_quality_rules(

                original_text

            )


            # STEP 5E - PRESERVE ORIGINAL SOURCE RULE RESULTS

            source_rule_quality = {}

            if len(sentence_rule_results) == 1:

                source_rule_quality = (

                    sentence_rule_results[0]["result"]

                )

            else:

                candidate_text = original_text.strip().lower()

                for sentence_result in sentence_rule_results:

                    source_sentence = (

                        sentence_result["sentence"]
                        .strip()
                        .lower()

                    )

                    if (

                        candidate_text in source_sentence

                        or

                        source_sentence in candidate_text

                    ):

                        source_rule_quality = (

                            sentence_result["result"]

                        )

                        break


            # STEP 5F - MERGE QUALITY RESULTS

            final_ambiguous = (

                quality_data.get(
                    "ambiguous",
                    False
                )

                or deterministic_quality.get(
                    "ambiguous",
                    False
                )

                or source_rule_quality.get(
                    "ambiguous",
                    False
                )

            )

            final_incomplete = (

                quality_data.get(
                    "incomplete",
                    False
                )

                or deterministic_quality.get(
                    "incomplete",
                    False
                )

                or source_rule_quality.get(
                    "incomplete",
                    False
                )

            )

            final_conflicting = quality_data.get(

                "conflicting",

                False,

            )

            final_potentially_missing = quality_data.get(

                "potentially_missing",

                False,

            )


            # STEP 5G - ISSUE DETAILS

            issue_details = []

            for issue in item.get(
                "issue_details",
                []
            ):

                try:

                    issue_details.append(

                        IssueDetail(

                            issue_type=issue.get(
                                "issue_type"
                            ),

                            evidence=issue.get(
                                "evidence"
                            ),

                            rationale=issue.get(

                                "rationale",

                                "No rationale provided.",

                            ),

                            recommendation=issue.get(
                                "recommendation"
                            ),

                        )

                    )

                except Exception:

                    # Preserve existing handling of
                    # malformed optional issue details.

                    continue


            # STEP 5H - CREATE FINAL REQUIREMENT

            requirement = AnalyzedRequirement(

                requirement_id=requirement_id,

                original_text=original_text,

                normalized_statement=normalized_statement,

                # Classifications from trained RoBERTa

                requirement_type=requirement_type,

                quality_attribute=quality_attribute,

                # ASR reasoning from Gemini

                asr=item.get("asr", False),

                # Hybrid requirement-quality results

                quality_issues=RequirementQualityIssues(

                    ambiguous=final_ambiguous,

                    incomplete=final_incomplete,

                    conflicting=final_conflicting,

                    potentially_missing=(
                        final_potentially_missing
                    ),

                ),

                issue_details=issue_details,

                confidence=float(
                    classification_confidence
                ),

            )

            requirements.append(requirement)


        # STEP 6 - CREATE SUMMARY

        summary = self._create_summary(
            requirements
        )


        # STEP 7 - GENERATE SRS

        generated_srs = self._generate_srs(

            project_id=request.project_id,

            requirements=requirements,

        )


        # STEP 8 - VALIDATE FINAL OUTPUT

        validation = self._validate_requirements(
            requirements
        )


        # STEP 9 - BUILD FINAL RESPONSE

        result = RequirementAnalysisResponse(

            project_id=request.project_id,

            requirements=requirements,

            summary=summary,

            generated_srs=generated_srs,

            validation=validation,

        )


        # STEP 10 - SAVE RESULT

        self._save_result(result)

        return result


    # -----------------------------------------------------
    # Save final requirement analysis result
    # -----------------------------------------------------

    def _save_result(
        self,
        result: RequirementAnalysisResponse,
    ) -> Path:

        OUTPUT_DIR.mkdir(

            parents=True,

            exist_ok=True,

        )

        # Prevent path separators and other special
        # characters from creating unwanted directories.

        safe_project_id = re.sub(

            r"[^A-Za-z0-9_-]+",

            "_",

            result.project_id,

        ).strip("_")

        if not safe_project_id:

            safe_project_id = "project"

        output_file = (

            OUTPUT_DIR

            / f"{safe_project_id}_requirement_analysis_result.json"

        )

        with output_file.open(

            "w",

            encoding="utf-8",

        ) as file:

            json.dump(

                result.model_dump(mode="json"),

                file,

                indent=2,

                ensure_ascii=False,

            )

        print(

            "\nRequirement Analysis result saved to:"

        )

        print(output_file)

        return output_file


    # -----------------------------------------------------
    # Generate requirement summary
    # -----------------------------------------------------

    def _create_summary(

        self,

        requirements: list[AnalyzedRequirement],

    ) -> RequirementSummary:

        return RequirementSummary(

            total_requirements=len(requirements),

            functional_requirements=sum(

                1

                for requirement in requirements

                if requirement.requirement_type == "FR"

            ),

            non_functional_requirements=sum(

                1

                for requirement in requirements

                if requirement.requirement_type == "NFR"

            ),

            asr_count=sum(

                1

                for requirement in requirements

                if requirement.asr

            ),

            ambiguous_count=sum(

                1

                for requirement in requirements

                if requirement.quality_issues.ambiguous

            ),

            incomplete_count=sum(

                1

                for requirement in requirements

                if requirement.quality_issues.incomplete

            ),

            conflict_count=sum(

                1

                for requirement in requirements

                if requirement.quality_issues.conflicting

            ),

            potentially_missing_count=sum(

                1

                for requirement in requirements

                if requirement.quality_issues.potentially_missing

            ),

        )


    # -----------------------------------------------------
    # Validate final requirement structure
    # -----------------------------------------------------

    def _validate_requirements(

        self,

        requirements: list[AnalyzedRequirement],

    ) -> RequirementValidationResult:

        issues = []

        if not requirements:

            issues.append(

                "No requirements were extracted."

            )

        ids = [

            requirement.requirement_id

            for requirement in requirements

        ]

        if len(ids) != len(set(ids)):

            issues.append(

                "Duplicate requirement IDs detected."

            )

        for requirement in requirements:

            if not requirement.normalized_statement:

                issues.append(

                    f"{requirement.requirement_id}: "
                    "normalized statement is empty."

                )

            if (

                requirement.requirement_type == "NFR"

                and not requirement.quality_attribute

            ):

                issues.append(

                    f"{requirement.requirement_id}: "
                    "NFR has no quality attribute."

                )

        return RequirementValidationResult(

            valid=len(issues) == 0,

            issues=issues,

        )


    # -----------------------------------------------------
    # Generate Software Requirements Specification
    # -----------------------------------------------------

    def _generate_srs(

        self,

        project_id: str,

        requirements: list[AnalyzedRequirement],

    ) -> str:

        functional = [

            requirement

            for requirement in requirements

            if requirement.requirement_type == "FR"

        ]

        non_functional = [

            requirement

            for requirement in requirements

            if requirement.requirement_type == "NFR"

        ]

        asrs = [

            requirement

            for requirement in requirements

            if requirement.asr

        ]

        lines = []

        lines.append(

            f"SOFTWARE REQUIREMENTS "
            f"SPECIFICATION - {project_id}"

        )


        # Functional requirements

        lines.append("")

        lines.append(

            "1. FUNCTIONAL REQUIREMENTS"

        )

        for requirement in functional:

            lines.append(

                f"{requirement.requirement_id}: "
                f"{requirement.normalized_statement}"

            )


        # Non-functional requirements

        lines.append("")

        lines.append(

            "2. NON-FUNCTIONAL REQUIREMENTS"

        )

        for requirement in non_functional:

            lines.append(

                f"{requirement.requirement_id}: "
                f"{requirement.normalized_statement} "
                f"[{requirement.quality_attribute}]"

            )


        # Architecturally significant requirements

        lines.append("")

        lines.append(

            "3. ARCHITECTURALLY "
            "SIGNIFICANT REQUIREMENTS"

        )

        for requirement in asrs:

            lines.append(

                f"{requirement.requirement_id}: "
                f"{requirement.normalized_statement}"

            )

        return "\n".join(lines)