# ==============================================================================
# 【大標題 1】套件入口與標準化回應物件（對應筆記：@dataclass）
# ------------------------------------------------------------------------------
# 作用：統一定義登入與資料操作的回傳格式，避免只回傳 True/False 難以除錯。
# 邊界：只放資料結構，不碰 SQL、不碰 UI。
# ==============================================================================
from dataclasses import dataclass
from typing import Any, Optional


# --- 小標題：AuthResult ---
# 作用：登入／註冊標準回應
@dataclass
class AuthResult:
    success: bool
    message: str = ""
    user_id: Optional[int] = None
    username: str = ""
    initial_vault: float = 0.0
    error_code: str = ""


# --- 小標題：OpResult ---
# 作用：新增／刪除／停用／改星級標準回應
@dataclass
class OpResult:
    success: bool
    message: str = ""
    data: Any = None
    error_code: str = ""