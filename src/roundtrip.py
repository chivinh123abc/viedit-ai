"""Reassemble draft responses in source order and retain per-segment failures."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

type SegmentKey = tuple[str, str]
type Response = Mapping[str, object]


@dataclass(frozen=True)
class DraftAssembly:
    ordered: tuple[Response, ...]

    @property
    def drafts(self) -> tuple[Response, ...]:
        return tuple(response for response in self.ordered if response["status"] == "ok")

    @property
    def failures(self) -> tuple[Response, ...]:
        return tuple(response for response in self.ordered if response["status"] == "error")


def assemble_drafts(source_order: Iterable[SegmentKey], responses: Iterable[Response]) -> DraftAssembly:
    """Require one response per source key. Explicit failures keep a place in the order."""
    order = tuple(source_order)
    expected = set(order)
    if len(expected) != len(order):
        raise ValueError("Thứ tự nguồn có mã tác phẩm và đoạn bị trùng.")

    by_key: dict[SegmentKey, Response] = {}
    for response in responses:
        work, segment = response.get("work_id"), response.get("segment_id")
        if not isinstance(work, str) or not isinstance(segment, str):
            raise ValueError("Phản hồi thiếu mã tác phẩm hoặc mã đoạn.")
        key = (work, segment)
        label = f"{work}/{segment}"
        if key not in expected:
            raise ValueError(f"Phản hồi ngoài lô: {label}")
        if key in by_key:
            raise ValueError(f"Phản hồi trùng: {label}")
        status = response.get("status")
        if status == "ok":
            draft = response.get("draft_vi")
            if not isinstance(draft, str) or not draft.strip() or "error" in response:
                raise ValueError(f"Bản nháp không hợp lệ: {label}")
        elif status == "error":
            error = response.get("error")
            if not isinstance(error, str) or not error.strip() or "draft_vi" in response:
                raise ValueError(f"Phản hồi lỗi không hợp lệ: {label}")
        else:
            raise ValueError(f"Trạng thái phản hồi không hợp lệ: {label}")
        by_key[key] = dict(response)

    missing = expected - by_key.keys()
    if missing:
        labels = ", ".join(f"{work}/{segment}" for work, segment in order if (work, segment) in missing)
        raise ValueError(f"Thiếu phản hồi cho đoạn: {labels}")
    return DraftAssembly(tuple(by_key[key] for key in order))
