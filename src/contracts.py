"""D12 · Một ca biên tập trong mỗi thông điệp JSON UTF-8.

Các kho trao đổi JSON qua frontend ↔ backend ↔ AI service. Dùng
schemas/contract-example.json làm mẫu, không import chéo giữa các kho.
Giữ nguyên work_id từ danh mục. segment_id chỉ duy nhất trong tác phẩm.
Đánh số đoạn từ s001, s002 đến s999 rồi s1000. Đánh số ca từ 1 riêng cho nhan đề (T) và đối thoại (D) trong từng tác phẩm.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

type WorkId = Annotated[str, Field(pattern=r"^[a-zA-Z0-9]+([_-][a-zA-Z0-9]+)*$")]
type SegmentId = Annotated[str, Field(pattern=r"^s(00[1-9]|0[1-9][0-9]|[1-9][0-9]{2,})$")]
type CaseId = Annotated[str, Field(pattern=r"^.+-[TD][1-9][0-9]*$")]
type Text = Annotated[str, Field(pattern=r"\S")]


class EditCase(BaseModel):
    """Đọc bằng EditCase.model_validate_json(payload). Giá trị chưa rõ dùng null."""

    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)

    schema_version: Literal["1.0"]
    work_id: WorkId
    segment_id: SegmentId
    task: Literal["title", "dialogue"]
    case_id: CaseId
    src: Text
    speaker: Text | None = None
    listener: Text | None = None
    cue: Text | None = None

    @field_validator("case_id")
    @classmethod
    def check_case_id(cls, value: str, info: ValidationInfo) -> str:
        work_id = info.data.get("work_id")
        task = info.data.get("task")
        if work_id and task:
            marker = "T" if task == "title" else "D"
            parent, suffix = value.rsplit("-", 1)
            if parent != work_id or suffix[0] != marker:
                raise ValueError("case_id phải khớp với work_id và task")
        return value
