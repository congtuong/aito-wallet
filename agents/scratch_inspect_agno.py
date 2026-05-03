
import asyncio
from agno.agent import Agent
from agno.models.openai import OpenAIChat

async def main():
    agent = Agent(
        model=OpenAIChat(id="gpt-4o"),
        show_tool_calls=True,
    )

    @agent.tool
    def get_weather(city: str):
        return f"The weather in {city} is sunny."

    print("Running agent...")
    # run_response = await agent.arun("What is the weather in Tokyo?")
    # print(f"Type of run_response: {type(run_response)}")
    # print(f"Attributes: {dir(run_response)}")

    async for chunk in agent.arun("What is the weather in Tokyo?", stream=True):
        print(f"Chunk type: {type(chunk)}")
        print(f"Chunk content: {chunk.content if hasattr(chunk, 'content') else 'no content'}")
        if hasattr(chunk, 'tools'):
            print(f"Chunk tools: {chunk.tools}")
        if hasattr(chunk, 'tool_calls'):
            print(f"Chunk tool_calls: {chunk.tool_calls}")

if __name__ == "__main__":
    # Mocking environment for the script
    import os
    os.environ["OPENAI_API_KEY"] = "sk-..." # Not actually running, just for imports/analysis if possible
    try:
        asyncio.run(main())
    except Exception as e:
        print(f"Error: {e}")
