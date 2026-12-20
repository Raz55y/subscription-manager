# ==============================================================================
# 【大標題 1】heapq 二元堆積樹排序層
# ------------------------------------------------------------------------------
# 作用：支援 8 欄升／降冪排序，O(N log N)，None 值排最後防 TypeError。
# 邊界（允許）：純記憶體排序。
# 邊界（嚴禁）：不可碰 SQL、不可碰 UI。
# ==============================================================================
import heapq

CYCLE_RANK = {None: 0, "DAY": 1, "WEEK": 2, "MONTH": 3, "YEAR": 4}


# --- 小標題：_DescString ---
# 作用：讓 heapq 對字串做降冪比較（反轉小於符號）
class _DescString:
    __slots__ = ("val",)

    def __init__(self, val):
        self.val = str(val)

    def __lt__(self, other):
        return self.val > other.val


class TreeSorter:
    # --- 小標題：sort_transactions ---
    # 作用：依指定欄位排序交易清單
    @staticmethod
    def sort_transactions(transactions, sort_by, descending=False):
        non_none, none_list = [], []
        for idx, tx in enumerate(transactions):
            if sort_by == "next_billing_date":
                val = tx.get("display_next_billing")
            elif sort_by == "status":
                is_active = int(tx.get("is_active", 1))
                days = int(tx.get("inactive_days") or 0)
                val = (1 - is_active) * 10000 + days
            elif sort_by == "cycle_unit":
                val = tx.get("cycle_unit")
            else:
                val = tx.get(sort_by)

            # 針對行：空值／None 一律移到最後，避免型別比較崩潰
            if val is None or val == "":
                none_list.append((idx, tx))
                continue

            if sort_by in ("amount", "necessity_stars", "status"):
                num = float(val)
                key = -num if descending else num
            elif sort_by == "cycle_unit":
                num = float(CYCLE_RANK.get(val, 0))
                key = -num if descending else num
            elif sort_by in ("start_date", "next_billing_date"):
                sval = str(val)
                key = _DescString(sval) if descending else sval
            else:
                sval = str(val).lower()
                key = _DescString(sval) if descending else sval

            non_none.append((key, idx, tx))

        # 針對行：heapify 建堆、heappop 依序取出即為排序結果
        heapq.heapify(non_none)
        sorted_list = []
        while non_none:
            _, _, tx = heapq.heappop(non_none)
            sorted_list.append(tx)
        none_list.sort(key=lambda x: x[0])
        sorted_list.extend([tx for _, tx in none_list])
        return sorted_list