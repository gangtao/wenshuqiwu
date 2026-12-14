# Claude Managed Agents：Anthropic 正式进军 Agent 基础设施

- 链接：https://zhuanlan.zhihu.com/p/2028053100456424237
- 发表日期：2026-04-16
- 赞同：3　收藏：6　评论：1

---

[https://platform.claude.com/docs/en/managed-agents/overview](https://link.zhihu.com/?target=https%3A//platform.claude.com/docs/en/managed-agents/overview)

  

2026 年 4 月 8 日，Anthropic 以公开测试的形式发布了 Claude Managed Agents。这不是一个新模型，也不是一个轻量级的 SDK。它是一套完整的托管式 Agent 运行平台——从沙盒执行、状态持久化、凭证管理到错误恢复和可观测性，开发者过去要花几个月自行搭建的基础设施，现在由 Anthropic 一站式提供。

这个动作释放了一个明确的战略信号：Anthropic 正在从单纯的模型供应商，转型为 Agent 基础设施平台公司。

# 一个真实存在的工程困境

搭一个能跑的 Agent demo 不难。把它送到生产环境里稳定运行，是另一回事。

这个落差在 2026 年初的 AI Agent 领域里已经是公认的痛点。用 Claude API 写一个能对话、能调用工具的 Agent 原型，也许一个下午就够了。可是接下来呢？你得自己搞沙盒化的代码执行环境，确保 LLM 生成的代码不会把整个系统搞崩；你得设计状态管理机制，让 Agent 在长时间运行中不丢失上下文；你得建一个凭证保险箱，让 OAuth token 和 API key 不会被 Agent 运行的代码直接读取；你还得处理容器崩溃后的恢复、实现端到端的日志追踪……

这些工作没有一项跟 Agent 的业务逻辑有关。它们是纯粹的基础设施开发，而且每个团队都在重复造同样的轮子。

  

开源框架像 LangGraph 和 CrewAI 解决了编排层面的问题，但运行环境、安全和可靠性完全留给开发者。云平台像 AWS Bedrock Agents 提供了托管基础设施，但它的编排模式与具体模型之间缺乏深度整合。在 Managed Agents 出现之前，没有哪个方案同时做到了”托管运行时”和”模型提供商级别的深度集成”。

Anthropic 的工程团队用了一个操作系统的类比来解释这件事：就像操作系统用进程、文件、虚拟内存这些抽象层屏蔽了硬件的复杂性一样，Agent 基础设施也需要一组稳定的抽象，让它能够适应模型能力的快速变化、工具生态的演进，以及部署模式的迭代。

# Brain、Hands、session：三组件解耦架构

Managed Agents 在技术层面最值得关注的设计，是它把每个 Agent 拆成了三个可独立替换的组件。这个架构由 Anthropic 工程博客详细描述，作者是 Lance Martin、Gabe Cemaj 和 Michael Cohen。

**Session（会话日志）** 是一个只追加的事件流。用户消息、工具调用、返回结果、状态变更、错误信息——Agent 运行过程中发生的一切，都被记录在这个日志里。关键在于，Session 存在于 Claude 的上下文窗口之外。当上下文窗口被填满时，Session 仍然作为一个持久化的数据源存在。开发者可以通过 getEvents() 接口有选择地检索历史事件，而不用担心上下文压缩带来的信息损失。Session 是整个系统的”唯一真相源”。

**Harness（”大脑”）** 是调用 Claude、解析响应、路由工具调用的控制循环。它被设计为完全无状态——如果它崩溃了，一个新的实例可以通过 wake(sessionId) 从 Session 日志中恢复。多个 Harness 可以同时运行，也可以互相传递控制权。这为后续的多 Agent 协调功能打下了基础。

这个解耦带来了实实在在的性能提升。把 Harness 从容器中抽离出来之后，中位数首 token 延迟（p50 TTFT）降低了大约 60%，95 百分位延迟（p95 TTFT）降低了超过 90%。

安全模型也因此变得更清晰。OAuth token 和 API 凭证被存放在独立的保险箱中，通过代理访问，永远不会直接暴露给 Sandbox 里执行的 LLM 生成代码。这直接回应了自主 Agent 面临的一个持久性安全问题——对抗性提示注入可能导致凭证被泄露。

# 怎么用：API 结构与实际操作

Managed Agents 的 API 围绕四个资源类型展开：Agent、Environment、Session 和 Event。所有端点都需要 beta header anthropic-beta: managed-agents-2026-04-01，Python 和 TypeScript SDK 会自动设置。

使用流程是这样的：

你先创建一个 **Agent 定义**，指定模型（目前支持 claude-sonnet-4-6 和 claude-opus-4-6）、系统提示词、工具配置、MCP 服务器连接，以及最多 20 个 Skill。

```
curl -fsSL https://api.anthropic.com/v1/agents \
  -H "x-api-key: $ANTHROPIC_API_KEY" \
  -H "anthropic-version: 2023-06-01" \
  -H "anthropic-beta: managed-agents-2026-04-01" \
  -H "content-type: application/json" \
  -d '{
    "name": "Coding Assistant",
    "model": "claude-sonnet-4-6",
    "system": "You are a helpful coding agent.",
    "tools": [{"type": "agent_toolset_20260401"}]
  }'

```

然后配置一个 **Environment**——一个预装了 Python、Node.js、Go 等语言环境的容器模板，可以定义网络访问规则和挂载文件。接着启动 **Session**，把 Agent 和 Environment 关联起来。之后通过发送 **Event**（用户消息）与 Agent 交互，响应通过 SSE（Server-Sent Events）流式返回。Agent 在执行过程中可以被中断或引导。

agent_toolset_20260401 工具类型包括了一套完整的内置工具：Bash 命令执行、文件操作（读写、编辑、glob、grep）、网络搜索与抓取，以及 MCP 服务器连接。开发者也可以添加自定义工具，格式遵循 Claude 的标准 tool-use 协议。

**Skill** 是一种模块化的能力包，本质上是包含指令、脚本和资源的文件夹，Claude 可以按需动态加载。一个 Session 最多挂载 20 个 Skill，可以混合使用 Anthropic 提供的预置 Skill（如处理 Excel 文件的 xlsx）和开发者自定义的 Skill。

计费方面采用纯用量制：标准 Claude API token 费率（Sonnet 4.6：输入 百万，输出15/百万 token），加上 **会话小时的活跃运行时间费用（按毫秒计量，空闲时间不计费），以及10/千次网络搜索。速率限制为创建操作 60 次/分钟，读取操作 600 次/分钟。

# 三项仍在预览阶段的进阶功能

Managed Agents 最有想象力的能力目前还没有完全开放，需要单独申请 research preview 权限。

**多 Agent 协调**允许一个主 Agent 启动并指挥其他 Agent。这些子 Agent 拥有独立的上下文窗口，可以直接通信，共享任务列表。据报道，Notion 已经在使用这项功能同时运行数十个并行任务。

**Outcomes（结果评估）** 让开发者定义明确的成功标准。Claude 会根据这些标准进行自我评估，并自主迭代直到达标。在 Anthropic 内部基准测试中，这项功能将任务成功率提升了最多 10 个百分点，在最困难的任务上提升最为明显。

**Memory（记忆）** 提供跨会话的高级学习能力。

这三项功能的受限开放引来了不少批评。Hacker News 和 Medium 上的开发者指出，它们可以说是 Managed Agents 最具吸引力的差异化特性，但通用可用性的时间表尚不明确。

# 竞争格局：深度整合 vs. 生态开放

把 Managed Agents 放到 2026 年中期的 Agent 编排版图里来看，它占据的位置相当独特。

**对比开源框架：** LangGraph 是目前最接近生产可用的开源选项，具备基于图的状态机、内置检查点、通过 LangSmith 实现的时间旅行调试，以及深度 MCP 集成——但基础设施需要开发者自行搭建和维护。CrewAI 从想法到原型的速度最快，基于角色的设计很直观，但缺乏内置检查点，很多团队把它当作过渡方案。Managed Agents 彻底消除了基础设施负担，但代价是只支持 Claude 模型。在 Hacker News 的讨论中，有人直接说这个限制对需要混合使用不同厂商模型的复杂工作流来说是”致命的”。

**对比云平台服务：** AWS AgentCore（2025-2026 年推出）与框架无关，支持 CrewAI、LangGraph、LlamaIndex 等编排框架，提供大约 100 个基础模型的接入、VPC 连接的企业级安全，以及用于组织治理的 Agent Registry。Google 的方案跨越了 Agent Development Kit（代码优先）、Agent Engine（托管运行时）和 Agentspace（面向终端用户的企业产品），并且原生支持 Google 创建的 A2A 协议。这两个云平台都提供了 Managed Agents 无法匹配的模型多样性。Anthropic 的回应是：因为模型和 Harness 都是自己造的，所以能够进行第三方平台做不到的深度优化——60% 到 90% 的 TTFT 改善就是证据。

**对比 OpenAI Agents SDK：** 设计哲学截然相反。OpenAI 的 SDK（2025 年 3 月发布）走极简路线——四个核心原语（Agents、Handoffs、Guardrails、Tracing），默认状态是临时的，优化目标是简单和快速开发。Managed Agents 走全托管路线，从第一天就接管持久性、安全和扩展性。OpenAI 另外提供了一个可视化的 Agent Builder（Sam Altman 把它比作”建 Agent 的 Canva”），生态更开放。

**对比 Microsoft 的 Agent Framework（2026 年 4 月 GA 的 AutoGen 与 Semantic Kernel 合并版本）：** 差异化在于生态绑定。Microsoft 是唯一提供一流 .NET 支持的主要框架，深度集成 Azure AI Foundry 和 Entra ID 身份管理。已经深度投入 Microsoft 基础设施的组织，Microsoft 是默认选择。

  

# 早期采用者和真实案例

几个早期用户的经验值得关注。

Sentry 的工程团队报告说，他们基于 Claude 构建的调试 Agent——能分析根因、编写补丁、打开 Pull Request——开发周期从最初预估的几个月缩短到了几周。

Rakuten 在产品、销售、营销、财务和人力资源等多个职能部门部署了专门的 Agent。每个 Agent 的部署周期大约一周。其中一个 Agent 在 1250 万行代码的仓库中完成了一项复杂功能的实现，整个过程自主运行了七个小时。

Notion 和 Atlassian 也在首批采用者之列。Anthropic 官方博客中的表述是，这些客户利用 Managed Agents 实现了生产速度的显著提升。

# 市场反应与生态影响

发布当天的市场反应很直接。CNBC 在 4 月 9 日报道说，这个公告重新激起了投资者对 AI 冲击传统软件行业的担忧。Fastly、Akamai 和 Cloudflare 等基础设施公司的股票出现下跌。PYMNTS 把这件事描述为 Anthropic 对规模约 28 亿美元的 Agentic AI 创业类别施加的竞争压力。多家媒体同期提到，Anthropic 的年化收入在 2026 年 4 月据报已突破 300 亿美元。

一个值得注意的时间节点是：4 月 4 日，也就是 Managed Agents 发布前四天，Anthropic 封堵了第三方工具对 Claude 订阅的访问。这等于把开发者推向了 API 计费和新的平台。这个生态收紧的动作，叠加只支持 Claude 模型的限制，引发了开发者对供应商锁定的担忧。这也是 Hacker News 上 149 分、68 多条评论的讨论中反复出现的主题。有人把当前这个阶段类比为”PHP 出现之前的 Web”——只有 CGI 脚本，什么都不成熟，过早绑定任何一个平台都有风险。

两个开放标准可能在一定程度上缓解锁定风险。Anthropic 创建的 **MCP**（Model Context Protocol）现在归 Linux 基金会管理，每月 SDK 下载量达 9700 万次，已经成为 Agent 与工具通信的事实标准。Google 创建的 **A2A**（Agent-to-Agent Protocol）用于跨框架的 Agent 发现与协作。两者都由 Linux 基金会旗下的 Agentic AI Foundation 治理，联合创始成员包括 OpenAI、Anthropic、Google、Microsoft、AWS 和 Block。Managed Agents 是否会完整支持 A2A 以实现跨平台 Agent 通信，目前还不确定。

# 回到根本问题

Managed Agents 做出的本质选择是**深度换广度**。

它提供了与 Claude 模型最深的集成，以及从原型到生产最短的路径——但前提是你愿意完全绑定在 Anthropic 的生态里。在一个最佳 Agent 表现往往来自混合使用多家模型的领域，而且跨平台互操作协议仍在成熟过程中，这个约束并不轻。

不过从另一个角度看，Managed Agents 消除的工程痛苦是真实的。Brain/Hands/Session 的三组件解耦不仅仅是概念优雅——它带来了可测量的性能提升和一套直接回应生产安全风险的凭证隔离模型。Anthropic 把自己在 Claude Code 上跑了上百万次 Session 的实战经验打包成了托管基础设施，这种”先内部验证再外部开放”的可信度是纯编排框架很难复制的。

对于已经在 Claude 上构建并且接受单一供应商依赖的团队来说，Managed Agents 解决了一个实打实的工程问题。对于更广泛的市场来说，它树立了一个标杆——模型提供商原生 Agent 基础设施应该长什么样。

接下来的 12 个月会给出答案：深度整合的优势能否压过灵活性的缺失。或者说，Agent 生态的演进方向，最终是否会像云计算那样，奖励多供应商的可移植性，而非单一平台的纵向深度。
