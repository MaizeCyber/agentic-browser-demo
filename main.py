from browser_use import Agent, Browser
from browser_use import ChatGoogle
from dotenv import load_dotenv
import asyncio
import os
import base64  # <-- Required to decode the screenshot string

load_dotenv()

# Access your variables as strings
db_port = os.getenv("GOOGLE_API_KEY")


async def main():
    browser = Browser(
        # use_cloud=True,  # Use a stealth browser on Browser Use Cloud
    )

    agent = Agent(
        task="Navigate to https://news.ycombinator.com and capture a screenshot of the site",
        llm=ChatGoogle(model='gemini-3-flash-preview'),
        browser=browser,
    )

    # 1. Capture the history returned when the agent finishes its execution
    history = await agent.run()

    # 2. Extract and save the final screenshot from the history logs
    screenshots = history.screenshots()
    if screenshots:
        # Get the last screenshot taken by the agent
        last_screenshot_base64 = screenshots[-1]
        output_path = "ycombinator.png"

        # Decode the base64 string and save it to the file system
        with open(output_path, "wb") as fh:
            fh.write(base64.b64decode(last_screenshot_base64))

        print(f"📸 Screenshot successfully saved to: {os.path.abspath(output_path)}")
    else:
        print("❌ No screenshots were captured by the agent during this run.")

    # 3. Clean up the browser session cleanly
    await browser.stop()


if __name__ == "__main__":
    asyncio.run(main())
