#!/usr/bin/env python3
"""模型后端模块"""

from .base import ModelBackend
from .api import APIModelBackend

__all__ = ["ModelBackend", "APIModelBackend"]
