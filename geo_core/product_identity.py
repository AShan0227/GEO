"""Product identity for the managed GEO service."""

from __future__ import annotations


PRODUCT_CN_NAME = "刺猬"
PRODUCT_EN_NAME = "Hedgehog"
PRODUCT_DISPLAY_NAME = f"{PRODUCT_CN_NAME} ({PRODUCT_EN_NAME})"
PRODUCT_CATEGORY = "GEO"


def product_display_name(*, include_category: bool = True) -> str:
    if include_category:
        return f"{PRODUCT_DISPLAY_NAME} {PRODUCT_CATEGORY}"
    return PRODUCT_DISPLAY_NAME


def product_slug() -> str:
    return PRODUCT_EN_NAME.lower()
