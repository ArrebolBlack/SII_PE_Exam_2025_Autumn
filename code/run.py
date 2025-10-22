import json
import asyncio
import math
import logging
from tqdm import tqdm
from openai import AsyncOpenAI
import re
import csv
import os
from datetime import datetime
import numpy as np
from typing import List, Dict, Tuple, Any, Optional


# -------------- 匹配与mask工具 ---------------
def exact_match(pred, gt):
    """
    完全匹配：形状一致且每个元素都相等。
    pred, gt: List[List[int]]
    """
    if not isinstance(pred, list) or not isinstance(gt, list):
        return False
    if len(pred) != len(gt):
        return False
    for r1, r2 in zip(pred, gt):
        if not isinstance(r1, list) or not isinstance(r2, list):
            return False
        if len(r1) != len(r2):
            return False
        for a, b in zip(r1, r2):
            if a != b:
                return False
    return True


def mask_arc_sample(d):
    """
    生成对模型可见的样本副本：仅保留 test 的 input，去掉 test 的 output。
    原数据不修改。
    """
    from copy import deepcopy
    x = deepcopy(d)
    # 只保留 train 原样 + test 仅含 input
    x["test"] = [{"input": d["test"][0]["input"]}]
    return x



# -------------- 高效评测函数 ---------------




# 异步请求函数 
async def query_deepseek_async(client, prompt_messages, model="deepseek-chat", temperature=1.0, max_tokens=8192):
    try:
        response = await client.chat.completions.create(
            model=model,
            messages=prompt_messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        output_text = response.choices[0].message.content
        logging.info(f"DeepSeek API 异步请求 - 模型输出:\n{output_text}")
        return output_text
    except Exception as e:
        logging.error(f"DeepSeek API 异步请求失败: {e}")
        raise



# 设置日志
def setup_logging(log_dir: str = "logs_eval_per_sample", log_name: Optional[str] = None) -> None:
    os.makedirs(log_dir, exist_ok=True)
    if log_name is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_name = f"evaluation_{timestamp}.log"
    log_file = os.path.join(log_dir, log_name)
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler()
        ]
    )
    logging.info("日志系统初始化完成")


# 核心评估函数
async def evaluate_arc(
        val_data: List[Dict[str, Any]],
        api_key: str,
        construct_prompt_func: callable,
        parse_output_func: callable,
        num_trials: int = 10,
        max_concurrency: int = 10,
        model: str = "deepseek-chat",
        temperature: float = 1.0,
        result_dir: str = "results_arc"
) -> Tuple[Dict[str, Any], List[Dict[str, float]]]:
    """
    对 ARC 样本做多次采样评估：唯一指标为 Exact Match 的准确率（accuracy）。
    - 不将 test 的答案泄露给模型（mask_arc_sample）
    - 每次 trial 对所有样本并发查询
    - 产出 overall/trial/sample 三级统计，并保存 JSON/CSV
    """
    import os, json, csv
    from datetime import datetime
    from tqdm import tqdm
    import numpy as np
    import asyncio

    logging.info(f"\n===== 开始 ARC 评估 ======")
    os.makedirs(result_dir, exist_ok=True)

    semaphore = asyncio.Semaphore(max_concurrency)
    client = AsyncOpenAI(api_key=api_key, base_url="https://api.deepseek.com")

    num_samples = len(val_data)
    # 为每个样本记录每个 trial 的 0/1 准确率
    sample_scores = {i: [] for i in range(num_samples)}

    for trial in range(num_trials):
        logging.info(f"开始第 {trial + 1}/{num_trials} 次评估")

        async def worker(sample_idx: int, sample: Dict[str, Any]) -> float:
            async with semaphore:
                try:
                    # 只把 test input 给模型
                    visible = mask_arc_sample(sample)
                    prompt = construct_prompt_func(visible)

                    output_text = await query_deepseek_async(
                        client,
                        prompt,
                        model=model,
                        temperature=temperature,
                        max_tokens=8192
                    )

                    pred_grid = parse_output_func(output_text)  # 需返回 List[List[int]]
                    if not pred_grid:
                        logging.warning(f"样本 {sample_idx} 输出解析失败，记 0 分。原始输出:\n{output_text}")
                        return 0.0

                    gt_grid = sample["test"][0]["output"]  # 仅用于本地评估，不会给到模型
                    acc = 1.0 if exact_match(pred_grid, gt_grid) else 0.0
                    logging.info(f"样本 {sample_idx} (Trial {trial + 1}): ACC = {acc:.1f}")
                    return acc
                except Exception as e:
                    logging.error(f"样本 {sample_idx} (Trial {trial + 1}) 出错: {e}")
                    return 0.0

        tasks = [worker(idx, sample) for idx, sample in enumerate(val_data)]
        # tqdm 包装 as_completed，以显示每次 trial 的进度
        trial_scores = []
        for coro in tqdm(asyncio.as_completed(tasks), total=num_samples, desc=f"Trial {trial + 1}"):
            trial_scores.append(await coro)

        # 写入到每个样本的轨迹里
        for idx, acc in enumerate(trial_scores):
            sample_scores[idx].append(acc)

        # 本次 trial 的平均准确率
        trial_acc = sum(trial_scores) / len(trial_scores) if trial_scores else 0.0
        logging.info(f"Trial {trial + 1} 平均准确率: {trial_acc:.4f}")

    # 统计每个 trial 的均值（这里就是每个 trial 的整体准确率）
    trial_avg_scores = []
    for trial in range(num_trials):
        acc_scores = [sample_scores[idx][trial] for idx in range(num_samples)]
        trial_avg = sum(acc_scores) / len(acc_scores) if acc_scores else 0.0
        trial_avg_scores.append({"accuracy": trial_avg})

    # 总体平均：对所有试验的平均准确率再取均值
    overall_avg_metrics = {
        "accuracy": sum([t["accuracy"] for t in trial_avg_scores]) / len(trial_avg_scores)
        if trial_avg_scores else 0.0
    }
    logging.info(f"总体平均准确率: {overall_avg_metrics['accuracy']:.4f}")

    # 每个样本在 num_trials 次中的均值与方差（可用于分析稳定性）
    sample_stats = {}
    for idx in range(num_samples):
        arr = np.array(sample_scores[idx], dtype=float)
        sample_stats[idx] = {
            "mean_acc": float(np.mean(arr)),
            "std_acc": float(np.std(arr)),
        }

    detailed_result = {
        "overall_avg_metrics": overall_avg_metrics,
        "trial_avg_scores": trial_avg_scores,
        "sample_stats": sample_stats,
        "num_trials": num_trials,
        "num_samples": num_samples,
        "metric": "exact_match_accuracy",
        "model": model,
        "temperature": temperature,
        "result_dir": result_dir,
    }

    # 保存 JSON
    result_file = os.path.join(result_dir, f"arc_eval_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
    with open(result_file, 'w', encoding='utf-8') as f:
        json.dump(detailed_result, f, indent=2, ensure_ascii=False)
    logging.info(f"详细结果已保存至: {result_file}")

    # 保存 CSV（逐样本统计）
    csv_file = os.path.join(result_dir, f"sample_accuracy.csv")
    with open(csv_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        header = ["Sample_ID"] + [f"Trial_{i+1}" for i in range(num_trials)] + ["Mean_Acc", "Std_Acc"]
        writer.writerow(header)
        for idx in range(num_samples):
            row = [idx] + [f"{acc:.4f}" for acc in sample_scores[idx]] + [
                f"{sample_stats[idx]['mean_acc']:.4f}",
                f"{sample_stats[idx]['std_acc']:.4f}",
            ]
            writer.writerow(row)
    logging.info(f"样本逐次准确率 CSV 已保存至: {csv_file}")

    return detailed_result, trial_avg_scores


# 示例主函数
if __name__ == "__main__":
    setup_logging(log_dir="logs_eval", log_name="arc_eval.log")

    API_KEY = "sk-f3f8d944fe0c49e5a695f52de166b909"
    VAL_PATH = "E:/PE_Exam_2025_Autumn/val.jsonl"

    from Answer_test import construct_prompt, parse_output

    with open(VAL_PATH, 'r', encoding='utf-8') as f:
        val_data = [json.loads(line.strip()) for line in f]

    results = asyncio.run(
        evaluate_arc(
            val_data=val_data,
            api_key=API_KEY,
            construct_prompt_func=construct_prompt,
            parse_output_func=parse_output,  
            num_trials=5,            
            max_concurrency=50,      
            model="deepseek-chat",   
            temperature=1.0,         
            result_dir="results_arc"
        )
    )

    logging.info("ARC 评估完成")