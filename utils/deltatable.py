import pandas as pd
from typing import List, Tuple


def _parse_value(val: str):
    val = val.strip()

    # 1️⃣ 显式字符串（优先级最高）
    if (
        (val.startswith('"') and val.endswith('"')) or
        (val.startswith("'") and val.endswith("'"))
    ):
        return val[1:-1]

    # 2️⃣ 布尔值
    lower = val.lower()
    if lower == "true":
        return True
    if lower == "false":
        return False

    # 3️⃣ 整数
    try:
        return int(val)
    except ValueError:
        pass

    # 4️⃣ 浮点数
    try:
        return float(val)
    except ValueError:
        pass

    # 5️⃣ 字符串兜底
    return val



def extract_partitions(
    df: pd.DataFrame,
    partition_expr: str,
) -> Tuple[pd.DataFrame, List[str], str]:
    """
    根据用户输入的 partition 表达式
    - 返回补列后的 df
    - 返回 partition 列顺序
    """
    df = df.copy()
    partition_cols: List[str] = []
    msg = "partition 表达式不能为空"

    if not partition_expr.strip():
        return df, partition_cols, msg

    parts = [p.strip() for p in partition_expr.split(",") if p.strip()]

    for part in parts:
        # 情况 1：a=6 或 a=Test
        if "=" in part:
            col, raw_val = part.split("=", 1)
            col = col.strip()
            value = _parse_value(raw_val)

            #if col not in df.columns:
            #    df[col] = value
            #else:
                # 如果列已存在，一般不建议覆盖
                # 这里可选择 raise 或忽略
            df[col] = value
            partition_cols.append(col)
       

        # 情况 2：直接是列名 a
        else:
            col = part
            if col not in df.columns:
                msg = f"分区'{col}' 不存在于 DataFrame 中"
                break

            partition_cols.append(col)

    return df, partition_cols, msg
