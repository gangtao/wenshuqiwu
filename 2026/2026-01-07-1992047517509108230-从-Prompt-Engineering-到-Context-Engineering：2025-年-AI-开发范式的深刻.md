# 从 Prompt Engineering 到 Context Engineering：2025 年 AI 开发范式的深刻变革

- 链接：https://zhuanlan.zhihu.com/p/1992047517509108230
- 发表日期：2026-01-07
- 赞同：5　收藏：27　评论：0

---

> Context Engineering 实际上是构建 AI Agent 工程师的第一职责

如果你还在纠结如何写出完美的提示词，那你可能已经落后了。 2025 年 AI 应用开发的核心能力已从”如何措辞”转向”提供什么信息”——这正是从 Prompt Engineering 到 Context Engineering 的本质飞跃。Andrej Karpathy 将其定义为”用恰到好处的信息填充上下文窗口的精妙艺术与科学”，而 LangChain 创始人 Harrison Chase 则强调这是”构建动态系统，在正确时间以正确格式提供正确信息和工具”的工程学科。当 Shopify CEO Tobi Lütke 在 2025 年 6 月公开表示”Context Engineering 比 Prompt Engineering 更准确地描述了核心技能”时，整个行业意识到：一场范式转移正在发生。

---

## 为什么行业正在抛弃”Prompt Engineering”这个术语

Simon Willison（Django 框架创建者）一针见血地指出了问题：”很多人认为 Prompt Engineering 是’往聊天机器人里打字’的华丽说法。” 这个术语的”推断定义”与实际工作严重脱节。事实上，当你构建一个能够自主完成复杂任务的 AI Agent 时，仅仅优化提示词的措辞还远远不够——你需要管理对话历史、检索外部知识、调用工具、维护长期记忆，并在有限的上下文窗口中精准编排这一切。

**Prompt Engineering 的局限性**体现在三个方面：首先，它是**静态的**——一个固定的提示模板无法适应动态变化的任务需求；其次，它**缺乏系统性**——只关注”怎么问”而忽视”提供什么信息”；最后，它**难以扩展**——当 Agent 需要跨越多轮对话、整合多源数据时，单一提示的优化捉襟见肘。

**Context Engineering 的本质差异**可以用一个简单类比理解：如果把 LLM 比作新一代操作系统，那么上下文窗口就是 RAM（工作内存）。Prompt Engineering 关注的是写入 RAM 的那一行指令，而 Context Engineering 关注的是整个内存管理系统——什么信息应该加载、什么应该持久化到硬盘、什么应该从外部检索、什么应该压缩或丢弃。

LangChain 在官方博客中明确指出二者的关系：**Prompt Engineering 是 Context Engineering 的子集**。即使你有了所有上下文，如何在提示中组装它仍然重要——但这只是整个系统设计的一部分。

---

## Context Engineering 的七大核心组件

Phil Schmid（Hugging Face 技术专家）将 Context Engineering 的核心组件系统化为以下框架：

| 组件 | 说明 | 典型实现 |
|---|---|---|
| 指令/系统提示 | 定义模型行为的初始规则 | 系统提示词、示例、约束条件 |
| 用户输入 | 即时任务或问题 | 当前对话轮次的用户消息 |
| 短期记忆 | 当前对话历史 | 最近 N 轮对话的消息序列 |
| 长期记忆 | 跨会话持久知识 | 用户偏好、历史项目摘要、学习到的模式 |
| 检索信息（RAG） | 外部知识增强 | 文档检索、API 返回、数据库查询 |
| 可用工具 | 模型可调用的能力 | 函数定义、MCP 工具、外部 API |
| 结构化输出 | 响应格式约束 | JSON Schema、类型化输出 |

这七个组件共同构成了 LLM 推理时的”信息宇宙”。Context Engineering 的核心挑战是：**如何从这个不断演化的信息宇宙中，精准筛选出最小但最高信号的 token 集合，最大化期望结果的可能性？**

![source ：https://www.philschmid.de/context-engineering](images/1992047517509108230/01.jpg)

*source ：https://www.philschmid.de/context-engineering*

---

## 从 RAG 到 Agent 的全链路

### RAG 技术 2025 年的进化

**基础 RAG**（检索-增强-生成）已经从”新技术”变成了”标配”。2025 年的前沿是**高级 RAG 技术栈**：

- **GraphRAG**：微软开源的知识图谱增强检索，通过构建实体-关系图谱支持”全局性问题”（如”这个项目的主要主题有哪些？”），在主题分析任务上准确率可达 **99%**
- **Agentic RAG**：将 RAG 流程交给 Agent 自主控制，支持反思、策略调整和多步检索，适用于合规审查、复杂任务分解等场景
- **Self-RAG**：模型自主决定何时检索，并对自身输出进行批判性评估，显著提升事实准确性

**向量数据库选型**方面，Pinecone、Qdrant、Weaviate 形成三足鼎立：Pinecone 以 **50K/秒**的插入速度和亚 50 毫秒延迟领先；Qdrant 以 Rust 实现的高性能和灵活部署著称；Weaviate 则以内置混合搜索（向量+BM25）和 GraphQL 接口见长。

### 上下文窗口：能力与陷阱并存

2025 年见证了上下文窗口的指数级增长：**Gemini 2.5 Pro 达到 2M tokens**，**Llama 4 Scout 达到 10M tokens**，**Magic LTM-2-Mini 甚至声称支持 100M tokens**（理论值）。Epoch AI 研究显示，自 2023 年中期以来，最长上下文窗口每年以约 **30 倍**的速度增长。

![source ： https://epoch.ai/data-insights/context-windows](images/1992047517509108230/02.jpg)

*source ： https://epoch.ai/data-insights/context-windows*

但这里有一个关键认知：**声称的上下文窗口 ≠ 有效上下文窗口**。NoLiMa 研究确认，模型性能会随上下文增长而退化——一个声称 200K 的模型通常在 **130K 左右**开始变得不可靠。Anthropic 的研究发现了”**context rot**“（上下文腐烂）现象：随着 token 数量增加，模型准确回忆信息的能力下降。

**最佳实践**：将上下文视为有**递减边际回报**的有限资源。Google 建议避免”context dumping”——不要把大数据直接塞入上下文，而是使用 Artifact 句柄模式引用外部存储。

### Memory 系统：短期与长期的协奏

现代 AI Agent 的记忆系统遵循 **CoALA 框架**的三层架构：

1. **短期记忆（STM）**：当前会话的对话历史，直接存储在上下文窗口中
2. **长期记忆（LTM）**：跨会话的持久知识，使用向量数据库或知识图谱存储
3. **情景记忆（Episodic）**：特定事件的回忆，带时间戳标记

**Mem0** 是 2025 年最受关注的记忆框架之一，其核心创新是**记忆压缩引擎**——可将聊天历史压缩为优化的记忆表示，减少高达 **80%** 的 prompt tokens。NeurIPS 2025 发表的 **A-MEM**（Agentic Memory）更进一步，采用 Zettelkasten 方法构建动态互联的知识网络，新记忆会触发历史记忆的上下文表示更新。

### MCP：AI 工具调用的”USB-C 标准”

**Model Context Protocol（MCP）** 是 Anthropic 于 2024 年 11 月发布、2025 年由 Linux Foundation 托管的开放标准，被誉为”AI 的 USB-C”——解决了 LLM 连接外部工具的 N×M 集成问题。

2025 年 3 月 OpenAI 正式采纳；5 月 Microsoft、GitHub 加入指导委员会；11 月发布新规范支持异步操作和服务器身份验证；12 月捐赠给 Agentic AI Foundation。

社区已构建数千个 MCP 服务器，Python 和 TypeScript SDK 月下载量突破 **9700 万次**。主流 IDE（Cursor、VS Code、Zed）和企业（Block、Apollo、Replit）均已集成。

Anthropic 工程博客展示了通过”代码执行优化 MCP”的案例——让模型编写代码调用工具而非直接调用，可将上下文消耗从 **150,000 tokens 降至 2,000 tokens**（减少 98.7%）。

---

## 框架与云厂商的 2025 年战略布局

### LangChain：从库到平台的蜕变

[LangChain](https://www.langchain.com/) 1.0 GA 于 2025 年 10 月发布，标志着其从快速迭代的库转型为稳定的企业平台。核心产品矩阵包括：

- **LangChain 核心库**：月下载量超 **7000 万次**，超过 OpenAI SDK
- **LangGraph**：Agent 编排框架，Uber、LinkedIn、Klarna 生产环境使用
- **LangSmith**：AI 可观测性平台，支持全栈成本追踪
- **MCP Adapters 0.2.0**：支持多模态工具的 MCP 集成

Harrison Chase 在 Interrupt 2025 大会上提出了”**Deep Agents**“概念：更长时间跨度运行、更复杂的开放式任务、规划作为可调用工具、文件系统作为上下文管理器。这代表了 Agent 架构从简单循环向复杂系统的演进。

### LlamaIndex：RAG 的垂直深耕者

[LlamaIndex](https://www.llamaindex.ai/) 明确将 Context Engineering 定位为 2025 年核心概念，推出了：

- **LlamaAgents**：一键部署文档 Agent，支持发票处理、合同审查等企业场景
- **LlamaCloud**：托管 RAG 流水线，直通率达 **90%+**（传统 OCR 仅 60-70%）
- **NotebookLlama**：开源 NotebookLM 替代品

创始人 Jerry Liu 特别强调了**Workflow Engineering** 与 Context Engineering 的并重——”光有上下文技术是不够的，还需要编排整个调用序列”。

### DSPy：声明式编程的另一条路

Stanford NLP 的 [DSPy](https://dspy.ai/) 3.0 提出了”**Programming, not prompting**“的理念：通过声明式 Signatures 定义输入/输出行为，让编译器自动优化提示词和示例选择。其 Optimizers 系统（BootstrapFewShot、MIPROv2、BootstrapFinetune）可自动进行 few-shot 学习和模型微调，GitHub 星标超过 **16,000**。

### 云厂商的差异化策略

| 厂商 | 核心策略 | 关键产品 |
|---|---|---|
| OpenAI | API 精简化 | Responses API 替代 Assistants API，Agents SDK 开源 |
| Anthropic | 协议标准化 | MCP 成为事实标准，Claude 200K 上下文 |
| Google | 超长上下文 | Gemini 2.5 Pro 2M tokens，Context Caching 降本 |
| AWS | 企业全 | AgentCore 六大服务（Runtime/Memory/Gateway/Identity/Policy/Evaluations） |
| Microsoft | 生态整合 | Semantic Kernel + AutoGen 合并为 Microsoft Agent Framework |

---

## 四大核心策略：实战方法论

LangChain 提出的 **Write/Select/Compress/Isolate** 框架是目前最被广泛采用的 Context Engineering 方法论：

### 策略一：Write（写入）

将信息保存到上下文窗口之外，供 Agent 后续使用：

- **Scratchpad（便签本）**：任务执行期间的临时存储
- **Long-term Memory**：跨会话的持久化知识库
- **实现示例**：使用 LangGraph 的 Checkpointing 持久化状态

### 策略二：Select（选择）

将相关信息精准拉入上下文窗口：

- **RAG 检索**：基于语义相似度获取相关文档
- **工具 RAG**：动态选择最相关的工具子集（可提升工具选择准确率 **3 倍**）
- **记忆检索**：从长期记忆中选择相关片段

### 策略三：Compress（压缩）

保留完成任务所需的最小 token 集：

- **Context Summarization**：使用 LLM 压缩历史对话
- **Context Trimming**：基于规则删除旧消息
- **Tool Result Clearing**：清除不再需要的工具调用结果

### 策略四：Isolate（隔离）

拆分上下文以提高效率和可管理性：

- **多 Agent 架构**：每个子 Agent 有独立的上下文窗口
- **沙箱环境**：将大数据存储在环境中而非上下文
- **状态隔离**：使用状态对象分离不同类型的上下文

---

## Manus 的生产实践：百万用户验证的六大原则

Manus AI 在服务百万用户后总结了六大生产级 Context Engineering [原则](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus)：

1. **围绕 KV-Cache 设计**：缓存命中率是最重要的生产指标，直接影响延迟和成本（Claude Sonnet 缓存 token 成本仅为未缓存的 **1⁄10**）。保持提示前缀稳定，使上下文只追加（append-only）
2. **遮蔽而非移除**：不要动态添加/移除工具，而是使用状态机通过 logits masking 控制可用动作——这样能保持 KV-cache 稳定
3. **文件系统作为上下文**：将文件系统视为无限大小、持久化的外部记忆，压缩策略应设计为可恢复的（只要 URL 被保留，网页内容可从上下文中删除）
4. **通过复述操纵注意力**：使用 todo.md 等文件不断复述目标，将全局计划推入模型的近期注意力范围，避免”迷失在中间”
5. **保留错误信息**：将错误保留在上下文中帮助模型学习——错误恢复是真正 Agent 行为的最清晰指标
6. **避免被 Few-shot 困住**：在上下文中引入结构化变化（不同模板、替代措辞），上下文越统一 Agent 越脆弱

![](images/1992047517509108230/03.jpg)

---

## 开发范式变革：从单次调用到系统架构

### 架构演进路径

```
静态 Prompt → RAG 增强 → Agent 循环 → 多 Agent 编排 → Context Engineering 系统
```

**传统方式**：

```
response = llm.complete(prompt="创建一个登录页面")
```

**Context Engineering 方式**：

```
# 1. 动态组装上下文
context = ContextEngine()
context.add_system_instructions(project_patterns)
context.add_retrieved_docs(relevant_components)
context.add_conversation_history(recent_messages, max_tokens=4000)
context.add_user_profile(user_preferences)
context.add_available_tools(filtered_tools)

# 2. 执行推理
response = llm.complete(context.build())
```

### AI 工程师技能要求的根本性变化

| 维度 | Prompt Engineer | Context Engineer |
|---|---|---|
| 核心技能 | 提示词编写、Few-shot 设计 | 系统架构、信息流设计 |
| 关注点 | 单次交互优化 | 多轮对话、长期任务管理 |
| 工具使用 | 基础 API 调用 | RAG、记忆系统、多 Agent 编排 |
| 评估方式 | 输出质量评估 | 系统性能、成本、可靠性评估 |
| 领域知识 | 语言模型特性 | 分布式系统、数据管道、缓存策略 |

**Gartner 预测**：到 2027 年，至少 **50%** 的企业 AI 用例将需要 Context Engineering 能力才能实现。[Cognizant](https://news.cognizant.com/2025-08-29-Cognizant-to-Deploy-1,000-Context-Engineers,-Powered-by-ContextFabric-TM-,-to-Industrialize-Agentic-AI) 已宣布部署 **1,000 名 Context Engineer**，薪资预期达到 **$250K+**（高端）。

---

## 常见陷阱与避坑指南

| 陷阱 | 表现 | 解决方案 |
|---|---|---|
| Context Dumping | 将大量原始数据直接放入上下文 | 使用 Artifact/句柄模式引用外部存储 |
| Context Poisoning | 幻觉信息污染上下文 | 实施验证和清理机制 |
| Context Distraction | 无关上下文干扰输出 | 精确检索、相关性排序 |
| 工具爆炸 | 过多工具定义导致选择困难 | 工具 RAG、最小可行工具集 |
| 忽视 KV-Cache | 频繁变更提示前缀 | 保持前缀稳定，只追加策略 |

---

## 未来展望：Context Engineering 的发展方向

Harrison Chase 提出的”**Deep Agents**“代表了下一阶段方向：运行时间更长、任务更开放、规划作为可调用工具、文件系统作为上下文管理器。值得注意的是，即使模型能力不断提升，**将上下文视为珍贵、有限的资源仍将是构建可靠 Agent 的核心**——这是 Anthropic 工程团队的明确立场。

从技术角度看，有以下的突破点

1. **Context Compression 技术**：Cognition 使用 fine-tuned 模型进行更高效的摘要和修剪
2. **动态工具选择**：RAG 应用于工具描述，提升选择准确率
3. **多 Agent 协调**：上下文在 Agent 间的高效传递和隔离
4. **多模态原生支持**：文本、图像、音视频的统一上下文处理

---

## 结语：从工艺到工程的成熟

Context Engineering 代表了 AI 应用开发从”艺术”到”工程”的成熟。正如 MIT Technology Review 所总结的，2025 年见证了从”vibe coding”到”系统化上下文管理”的转变。

- Context Engineering 是 Prompt Engineering 的**超集和自然演进**
- 现代 AI Agent 的成功关键在于**上下文质量**，而非模型能力 （模型虽然各有千秋，但是能力都很强，用好才是关键）
- 采用 **Write/Select/Compress/Isolate** 四策略框架
- **KV-Cache 命中率**是生产系统的关键指标
- 大多数成功系统是**确定性代码 + 战略性 LLM 决策点**的组合

Cognition AI 的一句话或许最能概括这场变革的本质：”**Context Engineering 实际上是构建 AI Agent 工程师的第一职责**。” 如果你正在构建 AI 应用，是时候将视野从那一行提示词扩展到整个信息架构了。
