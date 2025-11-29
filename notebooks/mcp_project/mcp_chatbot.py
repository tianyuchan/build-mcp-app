
from dotenv import load_dotenv
from openai import AsyncOpenAI
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.sse import sse_client
from mcp.client.streamable_http import streamablehttp_client
from contextlib import AsyncExitStack
import os
import json
import asyncio
# import nest_asyncio

# nest_asyncio.apply()

load_dotenv()
MODEL_NAME = os.getenv("MODEL_NAME", "qwen-max")
SPLIT_SERVER_TOOL_NAME_WITH = "#"

class MCP_ChatBot:
    def __init__(self):
        self.exit_stack = AsyncExitStack()
        self.openai = AsyncOpenAI()
        # Tools list required for Anthropic API
        self.available_tools = []
        # Prompts list for quick display 
        self.available_prompts = []
        # Sessions dict maps tool/prompt names or resource URIs to MCP client sessions
        self.sessions = {}

    async def connect_to_server(self, server_name, server_config):
        try:
            if 'url' in server_config:
                if 'sse' in server_config['url']:
                    sse_transport = await self.exit_stack.enter_async_context(
                                    sse_client(url=server_config['url'])
                                    )
                    read, write = sse_transport
                elif 'mcp' in server_config['url']:
                    streamable_transport = await self.exit_stack.enter_async_context(
                                    streamablehttp_client(url=server_config['url'])
                                    )
                    read, write, *_ = streamable_transport  # *_ to ignore extra values
            else:
                server_params = StdioServerParameters(**server_config)
                stdio_transport = await self.exit_stack.enter_async_context(
                    stdio_client(server_params)
                )
                read, write = stdio_transport

            session = await self.exit_stack.enter_async_context(
                ClientSession(read, write)
            )
            await session.initialize()


            try:
                # List available tools
                response = await session.list_tools()
                print(f"⚙️  Connected to {server_name} with tools:", [t.name for t in response.tools], "\n")
                for tool in response.tools:
                    tool_name = f"{server_name}{SPLIT_SERVER_TOOL_NAME_WITH}{tool.name}"
                    self.sessions[tool_name] = session
                    input_schema = tool.inputSchema if tool.inputSchema else {}
                    properties = input_schema.get('properties', {})
                    required = input_schema.get('required', [])
                    self.available_tools.append({
                        "type": "function",
                        "function": {
                            "name": tool_name,
                            "description": tool.description,
                            "parameters": {
                                "type": "object",
                                "properties": properties,
                                "required": required
                            }
                        }
                    })
            except Exception as e:
                print(f"Error {e}")

            try:
                # List available prompts
                prompts_response = await session.list_prompts()
                if prompts_response and prompts_response.prompts:
                    print(f"⚙️  Connected to {server_name} with prompts:", [p.name for p in prompts_response.prompts], "\n")
                    for prompt in prompts_response.prompts:
                        self.sessions[prompt.name] = session
                        self.available_prompts.append({
                            "name": prompt.name,
                            "description": prompt.description,
                            "arguments": prompt.arguments
                        })
            except Exception as e:
                pass  # server may not support prompts

            try:
                # List available resources
                resources_response = await session.list_resources()
                if resources_response and resources_response.resources:
                    print(f"⚙️  Connected to {server_name} with resources:", [str(r.uri) for r in resources_response.resources], "\n")
                    for resource in resources_response.resources:
                        resource_uri = str(resource.uri)
                        self.sessions[resource_uri] = session
            except Exception as e:
                pass  # server may not support resources

        except Exception as e:
            print(f"Error connecting to {server_name}: {e}")

    async def connect_to_servers(self):
        try:
            with open("server_config.json", "r") as file:
                data = json.load(file)
            servers = data.get("mcpServers", {})
            for server_name, server_config in servers.items():
                await self.connect_to_server(server_name, server_config)
        except Exception as e:
            print(f"Error loading server config: {e}")
            raise

    async def process_query(self, query: str):
        """
        Processes a user query by interacting with the OpenAI model and executing tools as needed.
        """

        system_prompt = f"""
        You are a helpful assistant capable of accessing external tools to assist the user.

        Please use these tools strictly when necessary to fulfill the user's request.
        """

        messages = [
            {'role': 'system', 'content': system_prompt},
            {'role': 'user', 'content': query}
        ]

        MAX_ROUNDS = 10
        current_round = 0

        while current_round < MAX_ROUNDS:  # Limit the maximum number of rounds to prevent dead loops
            current_round += 1
            response = await self.openai.chat.completions.create(
                model=MODEL_NAME,
                messages=messages,
                tools=self.available_tools,
                tool_choice="auto"
            )

            response_message = response.choices[0].message
            messages.append(response_message)  # Append the assistant's message

            if response_message.tool_calls:
                for tool_call in response_message.tool_calls:
                    # Splice service names and tool names to avoid tool name conflicts for different services
                    tool_name = tool_call.function.name
                    if SPLIT_SERVER_TOOL_NAME_WITH in tool_name:
                        server_name = tool_name.split(SPLIT_SERVER_TOOL_NAME_WITH)[0]
                        real_tool_name = tool_name.split(SPLIT_SERVER_TOOL_NAME_WITH)[-1]  # get original tool name
                    tool_args = json.loads(tool_call.function.arguments)
                    print(f"\n🔧 Calling {server_name} tool: {real_tool_name} with arguments: {tool_args}")

                    # Call a tool
                    #result = execute_tool(tool_name, tool_args)  # not anymore needed
                    # tool invocation through the client session
                    result = await self.sessions[tool_name].call_tool(name=real_tool_name, arguments=tool_args)
                    content_list = []
                    if result.content:
                        for item in result.content:
                            if hasattr(item, 'text'):
                                content_list.append(item.text)
                            else:
                                content_list.append(str(item))
                    final_tool_content = "\n".join(content_list)
                    print(f"💡 Result:\n{final_tool_content}")
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "name": tool_name,
                        "content": final_tool_content
                    })
            else:
                # If there are no more tool calls, the model has provided a final answer
                final_response = response_message.content
                print(f"\n🤖 Answer: {final_response}")
                break

    async def get_resource(self, resource_uri):
        session = self.sessions.get(resource_uri)

        # Fallback for papers URIs - try any papers resource session
        if not session and resource_uri.startswith("papers://"):
            for uri, sess in self.sessions.items():
                if uri.startswith("papers://"):
                    session = sess
                    break

        if not session:
            print(f"💻 Resource '{resource_uri}' not found.")
            return

        try:
            result = await session.read_resource(uri=resource_uri)
            if result and result.contents:
                print(f"\n💻 Resource: {resource_uri}")
                print("💻 Content:")
                print(result.contents[0].text)
            else:
                print("No content available.")
        except Exception as e:
            print(f"Error: {e}")

    async def list_prompts(self):
        """List all available prompts."""
        if not self.available_prompts:
            print("No prompts available.")
            return

        print("\n💻 Available prompts:")
        for prompt in self.available_prompts:
            print(f"- {prompt['name']}: {prompt['description']}")
            if prompt['arguments']:
                print(f"  Arguments:")
                for arg in prompt['arguments']:
                    arg_name = arg.name if hasattr(arg, 'name') else arg.get('name', '')
                    print(f"    - {arg_name}")

    async def execute_prompt(self, prompt_name, args):
        """Execute a prompt with the given arguments."""
        session = self.sessions.get(prompt_name)
        if not session:
            print(f"Prompt '{prompt_name}' not found.")
            return

        try:
            result = await session.get_prompt(prompt_name, arguments=args)
            if result and result.messages:
                prompt_content = result.messages[0].content

                # Extract text from content (handles different formats)
                if isinstance(prompt_content, str):
                    text = prompt_content
                elif hasattr(prompt_content, 'text'):
                    text = prompt_content.text
                else:
                    # Handle list of content items
                    text = " ".join(item.text if hasattr(item, 'text') else str(item) 
                                  for item in prompt_content)

                print(f"\nExecuting prompt '{prompt_name}'...")
                await self.process_query(text)
        except Exception as e:
            print(f"Error: {e}")

    async def chat_loop(self):
        print("\nMCP Chatbot Started!")
        print("Type your queries or 'quit' to exit.")
        print("Use @folders to see available topics")
        print("Use @<topic> to search papers in that topic")
        print("Use /prompts to list available prompts")
        print("Use /prompt <name> <arg1=value1> to execute a prompt")

        while True:
            try:
                query = input("\n😀 Query: ").strip()
                if not query:
                    continue

                if query.lower() == 'quit':
                    break

                # Check for @resource syntax first
                if query.startswith('@'):
                    # Remove @ sign  
                    topic = query[1:]
                    if topic == "folders":
                        resource_uri = "papers://folders"
                    else:
                        resource_uri = f"papers://{topic}"
                    await self.get_resource(resource_uri)
                    continue

                # Check for /command syntax
                if query.startswith('/'):
                    parts = query.split()
                    command = parts[0].lower()

                    if command == '/prompts':
                        await self.list_prompts()
                    elif command == '/prompt':
                        if len(parts) < 2:
                            print("Usage: /prompt <name> <arg1=value1> <arg2=value2>")
                            continue

                        prompt_name = parts[1]
                        args = {}

                        # Parse arguments
                        for arg in parts[2:]:
                            if '=' in arg:
                                key, value = arg.split('=', 1)
                                args[key] = value

                        await self.execute_prompt(prompt_name, args)
                    else:
                        print(f"Unknown command: {command}")
                    continue

                await self.process_query(query)

            except Exception as e:
                print(f"\nError: {str(e)}")

    async def cleanup(self):
        await self.exit_stack.aclose()


async def main():
    chatbot = MCP_ChatBot()
    try:
        await chatbot.connect_to_servers()
        await chatbot.chat_loop()
    finally:
        await chatbot.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
