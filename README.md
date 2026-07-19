# SII_PE_Exam_2025_Autumn

从 [SII_PE_2025_summer](https://github.com/ArrebolBlack/SII_PE_2025_summer) 中抽取出的**通用 Prompt Engineering 考试代码框架**，方便直接使用，快速高效地修改 prompt，完成考试，不重复造轮子。

当前任务：ARC 网格谜题（Abstraction and Reasoning Corpus），评估指标为 exact match accuracy。

## 快速开始

1. 在 `Answer.py` 中实现 `construct_prompt(d)` 和 `parse_output(text)` 两个函数
2. 运行评估：`python code/run.py`
3. 查看结果：`code/results_arc/` 目录下的 JSON 和 CSV 文件

参考实现见 `code/Answer_test.py`。

如果对你有帮助，请点个 star 谢谢！

## 最佳实践

基于本项目提炼的自动化 Prompt Engineering 优化框架，支持多策略自动优化 prompt：
请移步 [SII_PE_best-practice](https://github.com/ArrebolBlack/SII_PE_best-practice)

## Star History

<a href="https://www.star-history.com/?type=date&repos=ArrebolBlack%2FSII_PE_Exam_2025_Autumn">
 <picture>
   <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/chart?repos=ArrebolBlack/SII_PE_Exam_2025_Autumn&type=date&theme=dark&legend=top-left&sealed_token=8eYDvXooOM5K85HcNs94wVo5Gn7M34p9j3Zv9WwLWBHHzNA7fwoIjF4c-UDghOagkhMUe0XS2oSYdQ3Ts5VhiJgDZBwy3TcJawZjFMgI80Jm8jZQbl671w" />
   <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/chart?repos=ArrebolBlack/SII_PE_Exam_2025_Autumn&type=date&legend=top-left&sealed_token=8eYDvXooOM5K85HcNs94wVo5Gn7M34p9j3Zv9WwLWBHHzNA7fwoIjF4c-UDghOagkhMUe0XS2oSYdQ3Ts5VhiJgDZBwy3TcJawZjFMgI80Jm8jZQbl671w" />
   <img alt="Star History Chart" src="https://api.star-history.com/chart?repos=ArrebolBlack/SII_PE_Exam_2025_Autumn&type=date&legend=top-left&sealed_token=8eYDvXooOM5K85HcNs94wVo5Gn7M34p9j3Zv9WwLWBHHzNA7fwoIjF4c-UDghOagkhMUe0XS2oSYdQ3Ts5VhiJgDZBwy3TcJawZjFMgI80Jm8jZQbl671w" />
 </picture>
</a>
