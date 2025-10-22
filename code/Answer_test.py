import json
import re


def construct_prompt(d):
    """
    构造用于大语言模型的提示词（DeepSeek/Chat 等）。
    只依赖 d 中的 train 与 test[0]['input']；评测时 test 不含答案。
    返回 OpenAI/DeepSeek Chat API 的 messages 列表。
    """
    # ---- 小工具：把二维整数网格转成紧凑字符串 ----
    def grid_to_str(g):
        # 每行用空格分隔，行与行用换行；另提供 Python 列表文字，方便模型复制
        rows_txt = "\n".join(" ".join(str(x) for x in row) for row in g)
        py_txt = repr([[int(x) for x in row] for row in g])
        return rows_txt, py_txt

    # 组装 few-shot：把每个训练样本写成明确的“输入 -> 规则应用 -> 输出”
    train_chunks = []
    for ex in d["train"]:
        in_rows, in_list = grid_to_str(ex["input"])
        out_rows, out_list = grid_to_str(ex["output"])
        chunk = (
            "【训练样本】\n"
            "输入（行列皆为离散颜色 0-9）：\n"
            f"{in_rows}\n"
            f"Python列表：{in_list}\n"
            "→ 目标：找出从输入到输出的**通用变换规则**并应用。\n"
            "输出（唯一正确答案）：\n"
            f"{out_rows}\n"
            f"Python列表：{out_list}\n"
        )
        train_chunks.append(chunk)

    # 测试输入
    test_input = d["test"][0]["input"]
    t_rows, t_list = grid_to_str(test_input)

    # 统一的解题约束与输出协议（强约束，便于 parse）
    protocol = (
        "【解题协议（务必遵守）】\n"
        "1) 仅使用训练样本中蕴含的抽象规则，**不能猜测新颜色**，保持形状/尺寸一致（除非规则本身要求变化）。\n"
        "2) 先在内部推理得到规则，再将规则**仅应用于测试输入**。\n"
        "3) 最终响应**只输出**预测网格的 Python 列表文字，置于一对标记中：\n"
        "   <grid> [[...],[...],...] </grid>\n"
        "4) **不要输出任何解释、前后缀、代码块、额外文字或空行**；标记内外都不允许多余字符。\n"
    )

    user_msg = (
        "你是 ARC（Abstraction and Reasoning Corpus）任务专家。"
        "下面给出若干训练样本（input→output），请抽象出**可泛化的变换规则**，"
        "并将该规则应用到测试输入上，给出**唯一**输出网格。\n\n"
        + "\n".join(train_chunks)
        + "\n【测试样本】\n"
        "输入（行列皆为离散颜色 0-9）：\n"
        f"{t_rows}\n"
        f"Python列表：{t_list}\n\n"
        + protocol
    )

    messages = [
        {
            "role": "system",
            "content": (
                "你是一个严格的 ARC 评测助手。"
                "你的唯一职责是依据训练样本抽象规则并将其应用于测试输入。"
                "禁止输出与最终网格无关的任何文字。"
                "输出必须是 <grid> 与 </grid> 包裹的 Python 列表文字。"
            ),
        },
        {
            "role": "user",
            "content": user_msg,
        },
    ]
    return messages


def parse_output(text):
    """
    解析大模型输出为二维整数列表。
    解析顺序：<grid>…</grid> > 代码块/纯文本中的首个 [[...],[...],...]
    仅用标准库。解析失败返回 []。
    """
    # 延迟导入以满足“模板文件仅含两函数”也可运行的风格
    import re, ast

    if not isinstance(text, str):
        return []

    # 1) 优先抓取 <grid> ... </grid>（允许大小写与空白）
    m = re.search(r"<\s*grid\s*>\s*(.*?)\s*<\s*/\s*grid\s*>", text, flags=re.IGNORECASE | re.DOTALL)
    candidate = m.group(1) if m else None

    # 2) 若无，则在全文中搜首个双层列表的 Python 文字
    if candidate is None:
        # 允许跨行、空格与逗号
        m2 = re.search(
            r"\[\s*(\[\s*(?:-?\d+\s*,\s*)*-?\d+\s*\]\s*(?:,\s*\[\s*(?:-?\d+\s*,\s*)*-?\d+\s*\]\s*)+)\s*\]",
            text,
            flags=re.DOTALL,
        )
        if m2:
            candidate = "[" + m2.group(1) + "]"

    if candidate is None:
        return []

    # 3) 安全解析为 Python 对象
    try:
        obj = ast.literal_eval(candidate)
    except Exception:
        return []

    # 4) 规范化为二维整数网格；若格式不符，返回 []
    if not (isinstance(obj, list) and all(isinstance(r, list) for r in obj) and len(obj) > 0):
        return []
    try:
        grid = [[int(x) for x in row] for row in obj]
    except Exception:
        return []

    # 5) 额外一致性检查：行长度一致
    w = len(grid[0])
    if any(len(row) != w for row in grid):
        return []

    return grid
