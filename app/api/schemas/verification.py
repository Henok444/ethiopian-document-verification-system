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


class KebeleListResponse(BaseModel):
    kebeles: list[str] = Field(
        default_factory=list, description="Kebeles with an ID name template"
    )


class NameCheckResponse(BaseModel):
    status: Status = Field(
        ..., description="Does the ID name match a registered landholder"
    )
    summary: str
    name_match: RuleResultResponse = Field(
        ..., description="Best match of the ID name against the landholder(s)"
    )
    id_name: str | None = Field(None, description="Name read from the ID card")
    land_names: list[str] = Field(
        default_factory=list, description="Landholder name(s) read from the certificate"
    )
    kebele: str

    @classmethod
    def from_result(cls, result, kebele: str) -> "NameCheckResponse":
        return cls(
            status=result.status,
            summary=result.summary,
            name_match=RuleResultResponse.from_rule(result.name_match),
            id_name=result.id_name,
            land_names=result.land_names,
            kebele=kebele,
        )
