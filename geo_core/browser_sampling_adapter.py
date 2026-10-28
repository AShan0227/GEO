"""Browser/App UI sampling adapter boundary.

This module keeps real AI-entry UI sampling separate from API/proxy sampling.
The adapter accepts an injected executor so local tests can run without
opening a browser, while production can replace the executor with Playwright,
remote browser, mobile device farm, or a supervised app operator.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Mapping

from .provider_adapters import BaseProviderAdapter, ProviderRequest, ProviderResponse, ProviderUnavailableError


BrowserExecutor = Callable[[ProviderRequest], Mapping[str, Any] | ProviderResponse | str]


@dataclass(frozen=True)
class BrowserSamplingPlan:
    platform: str
    portal_url: str
    login_state_ref: str = ""
    requires_human_login: bool = False
    capture_screenshot: bool = True
    capture_page_snapshot: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)


class BrowserSamplingAdapter(BaseProviderAdapter):
    """Provider adapter for real web/app UI sampling.

    The executor must return raw answer text plus optional citations, screenshot
    path, page snapshot path, and platform metadata. If no executor is provided,
    the adapter is explicitly unavailable rather than pretending to sample.
    """

    sampling_mode = "ui"

    def __init__(
        self,
        plan: BrowserSamplingPlan,
        *,
        executor: BrowserExecutor | None = None,
        model_version: str = "ui-live",
    ) -> None:
        self.provider_name = plan.platform
        self.plan = plan
        self.executor = executor
        self.model_version = model_version

    def is_available(self) -> bool:
        return self.executor is not None and not self.plan.requires_human_login

    def sample(self, request: ProviderRequest) -> ProviderResponse:
        self._validate_request(request)
        if self.executor is None:
            raise ProviderUnavailableError(f"{self.provider_name} UI adapter has no browser/app executor configured")
        if self.plan.requires_human_login:
            raise ProviderUnavailableError(f"{self.provider_name} UI adapter requires human login before sampling")
        raw = self.executor(request)
        if isinstance(raw, ProviderResponse):
            return raw
        if isinstance(raw, str):
            return ProviderResponse(
                text=raw,
                provider_name=self.provider_name,
                sampling_mode="ui",
                model_version=self.model_version,
                metadata=self._base_metadata(),
            )
        return ProviderResponse(
            text=str(raw.get("text") or raw.get("answer_text") or ""),
            provider_name=str(raw.get("provider_name") or self.provider_name),
            sampling_mode="ui",
            model_version=str(raw.get("model_version") or self.model_version),
            native_citations=[str(item) for item in raw.get("citations", raw.get("native_citations", ()))],
            metadata={
                **self._base_metadata(),
                **dict(raw.get("metadata") or {}),
                "screenshot_path": raw.get("screenshot_path"),
                "page_snapshot_path": raw.get("page_snapshot_path"),
            },
        )

    def _base_metadata(self) -> dict[str, Any]:
        return {
            "adapter": "browser_sampling",
            "portal_url": self.plan.portal_url,
            "login_state_ref": self.plan.login_state_ref,
            "capture_screenshot": self.plan.capture_screenshot,
            "capture_page_snapshot": self.plan.capture_page_snapshot,
            **self.plan.metadata,
        }


def build_domestic_browser_sampling_plans() -> tuple[BrowserSamplingPlan, ...]:
    return (
        BrowserSamplingPlan("doubao", "https://www.doubao.com/chat/"),
        BrowserSamplingPlan("yuanbao", "https://yuanbao.tencent.com/"),
        BrowserSamplingPlan("deepseek", "https://chat.deepseek.com/"),
        BrowserSamplingPlan("kimi", "https://www.kimi.com/"),
    )
