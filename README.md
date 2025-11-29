# MCP: Build Rich-Context AI Apps (Study Notes)

## 介绍

* 本项目为 [MCP: Build Rich-Context AI Apps with Anthropic - DeepLearning.AI](https://learn.deeplearning.ai/courses/mcp-build-rich-context-ai-apps-with-anthropic/lesson/fkbhh/introduction) 学习笔记。

* 本项目特点：调用 LLM 更新为使用 OpenAI SDK 实现。

* 更多 MCP 相关信息见官方文档：[Model Context Protocol Documentation - modelcontextprotocol.io](https://modelcontextprotocol.io/docs/getting-started/intro)。


## 大纲

* [01_Chatbot_Example](notebooks/01_Chatbot_Example.ipynb)：介绍一个 tool use 示例。

* [02_Creating_an_MCP_Server](notebooks/02_Creating_an_MCP_Server.ipynb)：将示例中的工具改造为基于本地通信协议 `stdio` 的 MCP Server，并使用官方提供的检测器来测试。

* [03_Creating_an_MCP_Client](notebooks/03_Creating_an_MCP_Client.ipynb)：将示例中与用户交互的应用部分改造为使用 MCP Client 与 MCP Server 进行通信实现工具调用。

* [04_Connecting_the_MCP_Chatbot_to_Reference_Servers](notebooks/04_Connecting_the_MCP_Chatbot_to_Reference_Servers.ipynb)：优化 MCP Client，通过读取 `json` 配置文件实现与多个 MCP Server 通信，扩展 LLM 可以调用的工具。

* [05_Adding_Prompt_Resource_Features](notebooks/05_Adding_Prompt_Resource_Features.ipynb)：优化 MCP Client 和 MCP Server，支持 Resource 和 Prompt 功能。

* [06_Creating_and_Deploying_SSE_Remote_Servers](notebooks/06_Creating_and_Deploying_SSE_Remote_Servers.ipynb)：修改 MCP Server 使用 SSE 进行远程通信，优化 MCP Client 支持兼容 SSE 远程通信。

* [07_Creating_and_Deploying_Streamable_Remote_Servers](notebooks/07_Creating_and_Deploying_Streamable_Remote_Servers.ipynb)：修改 MCP Server 使用 Streamable Http 进行远程通信，优化 MCP Client 支持兼容 Streamable Http 远程通信。
