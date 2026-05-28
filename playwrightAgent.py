import asyncio
from playwright.async_api import async_playwright
from PIL import Image, ImageDraw, ImageFont
from google import genai
from google.genai import types
from dotenv import load_dotenv
import os, json

load_dotenv()

# Access your variables as strings
API_KEY = os.getenv("GOOGLE_API_KEY")

async def main():
    async with async_playwright() as p:


        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()

        # 🚀 Set our target goal
        system = """You are an agent tasked with navigating a webpage. For each annotated screenshot provided, selected the element and the action appropriate for accomplishing your stated goal. Return the action, element, and a description of the screenshot provided to you in json format like this <json>{"target_id": 12, "action": "click", "description":"The home page of Y Combinator news"}</json> If the goal has been complete, just return <json>{"action": "complete", "description":"An article for a Generative AI company"}</json>"""
        goal = "Click on the first news item on the Y-Combinator news page."
        print(f"Goal: {goal}")

        user_parts = [{"text": goal}]
        model_parts = []

        await page.goto("https://news.ycombinator.com")

        # ⏳ Step 1: Ensure everything is settled
        await page.wait_for_load_state("networkidle")
        await asyncio.sleep(2)  # Give animations a moment to freeze

        i = 0
        while i < 5:
            # 📸 Step 2: Capture raw state
            raw_screenshot_path = "raw_screenshot.png"
            await page.screenshot(path=raw_screenshot_path)

            # 🔍 Step 3: Extract the visible element positions
            elements = await get_interactive_elements(page)

            # 🎨 Step 4: Annotate the screenshot (Set-of-Mark)
            annotate_screenshot(raw_screenshot_path, elements)
            print("Screenshot annotated successfully!")

            # 🧠 Step 5: (Next Step) Send to VLM
            # In a full loop, you would pass 'annotated_screenshot.png' and the 'elements'
            # list to your API (OpenAI/Anthropic), receive JSON like {"target_id": 12, "action": "click"},
            # map that ID back to the coordinates, execute page.mouse.click(x, y), and loop.

            with open('annotated_screenshot.png', 'rb') as f:
                image_bytes = f.read()


            http_options = types.HttpOptions(
                retry_options=types.HttpRetryOptions(
                    attempts=5,
                    initial_delay=2.0,
                    exp_base=2.0,
                    http_status_codes=[429, 503]
                )
            )

            client = genai.Client(api_key=API_KEY, http_options=http_options)
            config = types.GenerateContentConfig(
                response_mime_type="application/json",
                system_instruction=system
            )

            response = client.models.generate_content(
                model="gemini-2.5-flash",
                config=config,
                contents=[
                    types.Part.from_bytes(
                        data=image_bytes,
                        mime_type='image/jpeg',
                    ),
                    {"role": "user", "parts": user_parts},
                    {"role": "model", "parts": model_parts}
                ]
            )

            vlm_response = json.loads(response.text) #NEED TO FIX
            print(vlm_response)

            #user_parts.append({"text": goal})
            model_parts.append({"text": response.text})

            print(user_parts)
            print(model_parts)

            if vlm_response["action"] == "complete":
                final_screenshot_path = "final_screenshot.png"
                await page.screenshot(path=final_screenshot_path)
                await browser.close()
                return 0

            # 1. Find the element in our extracted list matching the target ID
            target_element = next((el for el in elements if el['id'] == vlm_response["target_id"]), None)

            if target_element:
                box = target_element['box']

                # 2. Calculate the center coordinates using your formula
                click_x = box['x'] + (box['w'] / 2)
                click_y = box['y'] + (box['h'] / 2)

                print(f"Executing {vlm_response['action']} at center point ({click_x}, {click_y})")

                # 3. Use Playwright's mouse API to click the exact coordinates
                await page.mouse.click(click_x, click_y)
            else:
                print("Error: VLM provided an ID that wasn't found in the element tree.")

            await asyncio.sleep(5)

            i+=1


async def get_interactive_elements(page):
    # This JavaScript function runs directly inside the browser context
    js_script = """
    () => {
        // 1. Target all common interactive elements
        const selectors = 'a, button, input, select, textarea, [role="button"], [tabindex="0"]';
        const elements = document.querySelectorAll(selectors);
        const interactiveElements = [];

        elements.forEach((el, index) => {
            const rect = el.getBoundingClientRect();

            // 2. Apply our visibility checks
            const isVisible = (
                rect.width > 0 &&
                rect.height > 0 &&
                rect.top >= 0 &&
                rect.bottom <= window.innerHeight &&
                rect.left >= 0 &&
                rect.right <= window.innerWidth
            );

            if (isVisible) {
                interactiveElements.push({
                    id: index,
                    tagName: el.tagName.toLowerCase(),
                    text: el.innerText.trim() || el.getAttribute('placeholder') || '',
                    box: {
                        x: rect.left,
                        y: rect.top,
                        w: rect.width,
                        h: rect.height
                    }
                });
            }
        });
        return interactiveElements;
    }
    """
    return await page.evaluate(js_script)





def annotate_screenshot(image_path, elements, output_path="annotated_screenshot.png"):
    # Open the raw screenshot captured by Playwright
    with Image.open(image_path) as img:
        draw = ImageDraw.Draw(img)

        # Loop through each element we extracted in Phase 2
        for el in elements:
            box = el['box']
            # Define the corners of our rectangle
            x0, y0 = box['x'], box['y']
            x1, y1 = x0 + box['w'], y0 + box['h']

            # 🔴 Draw a bounding box around the element
            draw.rectangle([x0, y0, x1, y1], outline="red", width=2)

            # 🏷️ Draw a small label background for the ID number
            label = str(el['id'])
            draw.rectangle([x0, y0 - 15, x0 + 20, y0], fill="red")
            draw.text((x0 + 2, y0 - 15), label, fill="white")

        img.save(output_path)
        print(f"Annotated image saved to {output_path}")


if __name__ == "__main__":
    asyncio.run(main())