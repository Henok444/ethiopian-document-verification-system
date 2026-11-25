from typing import Literal

from pydantic import BaseModel, Field

Status = Literal["passed", "failed", "needs_review"]


class RuleResultResponse(BaseModel):
    rule_name: str = Field(..., description="Identifier of the evaluated rule")
    status: Status = Field(..., description="Result of evaluating this rule")
    message: str = Field(..., description="Explanation of the evaluation result")
    found: str | None = Field(
        default=None, description="The extracted value that was evaluated"
    )

    @classmethod
    def from_rule(cls, rule) -> "RuleResultResponse":
        return cls(
            rule_name=rule.rule_name,
            status=rule.status,
            message=rule.message,
            found=rule.found_value,
        )


class DocumentResultResponse(BaseModel):
    status: Status = Field(..., description="Verification status of this document")
    summary: str
    rule_results: list[RuleResultResponse] = Field(default_factory=list)

    @classmethod
    def from_result(cls, result) -> "DocumentResultResponse":
        return cls(
            status=result.status,
            summary=result.summary,
            rule_results=[RuleResultResponse.from_rule(r) for r in result.rule_results],
        )


class LoanVerificationResponse(BaseModel):
    status: Status = Field(..., description="Overall decision for the application")
    summary: str
    name_match: RuleResultResponse = Field(
        ..., description="Borrower name vs registered landholder(s)"
    )
    id_result: DocumentResultResponse
    land_result: DocumentResultResponse | None = Field(
        default=None, description="Missing when the ID image was rejected"
    )
    woreda: str | None = None

    @classmethod
    def from_result(cls, result) -> "LoanVerificationResponse":
        return cls(
            status=result.status,
            summary=result.summary,
            name_match=RuleResultResponse.from_rule(result.name_match),
            id_result=DocumentResultResponse.from_result(result.id_result),
            land_result=result.land_result
            and DocumentResultResponse.from_result(result.land_result),
            woreda=result.woreda,
        )
